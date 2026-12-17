#!/usr/bin/env bash
# One-time setup on a NEW, disposable Ubuntu 24.04 Droplet.
set -euo pipefail
umask 022
cd "$(dirname "$0")"
source /etc/os-release
[[ $EUID == 0 && $ID == ubuntu && $VERSION_ID == 24.04 ]] || { echo 'Use root on Ubuntu 24.04'; exit 1; }
host=${1:?Usage: sudo bash install.sh DROPLET_IP 24}
count=${2:-24}
[[ $host =~ ^[a-zA-Z0-9.-]+$ && $count =~ ^([1-9]|[12][0-9]|3[0-6])$ ]] || { echo 'Use an IPv4 address or DNS name and 1–36 seats'; exit 1; }
origin="https://$host"
if [[ $host =~ ^[0-9.]+$ ]]; then
  python3 -c 'import ipaddress, sys; ipaddress.IPv4Address(sys.argv[1])' "$host"
  # Explicit HTTP avoids Caddy issuing a locally trusted certificate for an IP.
  origin="http://$host"
fi
root=/srv/cloudlab
[[ ! -e $root ]] || { echo 'Already installed or partial install; use a fresh Droplet'; exit 1; }
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y openssh-server nano ncurses-term caddy python3 procps nftables
mkdir -p "$root" /opt/cloudlab
install -m644 server.py home.html index.html deck.css deck.js /opt/cloudlab/
install -m755 roundctl /usr/local/sbin/
python3 - "$host" "$count" "$origin" > "$root/config.json" <<'PY'
import json, sys
from server import ELEMENTS
print(json.dumps(dict(host=sys.argv[1], origin=sys.argv[3], users=ELEMENTS[:int(sys.argv[2])], speaker='Jacob')))
PY
mapfile -t users < <(python3 -c 'import json; print(*json.load(open("/srv/cloudlab/config.json"))["users"], sep="\n")')
[[ ${#users[@]} == "$count" ]]
groupadd cloudclass
# Keep classroom credentials out of the regular admin service, including SFTP.
printf 'DenyGroups cloudclass\n' > /etc/ssh/sshd_config.d/00-cloudclass.conf
sshd -t
systemctl reload ssh
install -m600 /dev/null /root/seats.txt
base=$root/template
mkdir -p "$base"/{dev,etc,work,bin,usr/share}
for bin in bash ls find nano cat; do
  cp -L "$(command -v "$bin")" "$base/bin/$bin"
  ldd "$base/bin/$bin" | awk '/=> \// {print $3} /^[[:space:]]*\// {print $1}' | while read -r lib; do
    cp -L --parents "$lib" "$base/"
  done
done
if [[ -d /lib/terminfo ]]; then
  cp -a /lib/terminfo "$base/lib/"
fi
cp -a /usr/share/terminfo "$base/usr/share/"
mkdir -p "$base/work/"{archive/blue,studio/sound,library/maps,vault/keys}
printf 'Welcome! Try: ls, then cd web. Use exit to leave.\n' > "$base/work/README.txt"
printf 'export PATH=/bin HOME=/work LANG=C PS1="\\u:\\w$ "\n' > "$base/etc/profile"
for user in "${users[@]}"; do
  useradd -M -U -G cloudclass -d /work -s /bin/bash "$user"
  pass=$(python3 -c 'import secrets; print(secrets.token_hex(6))')
  printf '%s:%s\n' "$user" "$pass" | chpasswd
  printf '%s    %s\n' "$user" "$pass" >> /root/seats.txt
  jail=$root/$user
  cp -a --reflink=auto "$base" "$jail"
  getent passwd "$user" > "$jail/etc/passwd"
  getent group "$user" > "$jail/etc/group"
  mknod -m666 "$jail/dev/null" c 1 3
  web=$jail/work/web
  mkdir "$web"
  printf 'tmpfs %s tmpfs size=2M,nr_inodes=128,uid=%s,gid=%s,mode=0755,nodev,nosuid,noexec 0 0\n' "$web" "$(id -u "$user")" "$(id -g "$user")" >> /etc/fstab
  mount "$web"
  test "$(stat -c %U "$web")" = "$user"
done
# Bash supports network redirection. Block student-originated connections, including metadata.
{
  echo 'table inet cloudlab { chain output { type filter hook output priority 0; policy accept;'
  for user in "${users[@]}"; do printf 'meta skuid %s reject\n' "$user"; done
  echo '}'
  echo '}'
} > /etc/cloudlab.nft
printf '%s\n' 'Port 2222' 'PidFile /run/cloudlab-sshd.pid' 'ListenAddress 0.0.0.0' 'HostKey /etc/ssh/ssh_host_ed25519_key' \
  'AllowGroups cloudclass' 'PermitRootLogin no' 'PasswordAuthentication yes' 'UsePAM no' \
  'PubkeyAuthentication no' 'KbdInteractiveAuthentication no' 'DisableForwarding yes' \
  'PermitUserRC no' 'PermitTunnel no' 'MaxSessions 1' 'MaxStartups 50:30:100' \
  'ClientAliveInterval 10' 'ClientAliveCountMax 2' 'ChrootDirectory /srv/cloudlab/%u' \
  'ForceCommand /bin/bash -l' > /etc/ssh/cloudlab.conf
/usr/sbin/sshd -t -f /etc/ssh/cloudlab.conf
tee /etc/systemd/system/cloudlab-ssh.service >/dev/null <<'UNIT'
[Unit]
Description=Classroom SSH only
After=network.target nftables.service
[Service]
ExecStartPre=-/usr/sbin/nft delete table inet cloudlab
ExecStartPre=/usr/sbin/nft -f /etc/cloudlab.nft
ExecStart=/usr/sbin/sshd -D -e -f /etc/ssh/cloudlab.conf
KillMode=control-group
TimeoutStopSec=2
LimitNPROC=24
LimitFSIZE=2M
TasksMax=320
MemoryMax=768M
CPUQuota=85%
UNIT
tee /etc/systemd/system/cloudlab.service >/dev/null <<'UNIT'
[Unit]
Description=Cloud lab slides and live scoreboard
[Service]
ExecStart=/usr/bin/python3 /opt/cloudlab/server.py --live
DynamicUser=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
Restart=on-failure
[Install]
WantedBy=multi-user.target
UNIT
printf '%s {\n  reverse_proxy 127.0.0.1:8787\n}\n' "$origin" > /etc/caddy/Caddyfile
systemctl daemon-reload
/usr/local/sbin/roundctl practice
systemctl enable --now cloudlab
systemctl enable --now caddy
systemctl reload caddy
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
echo "Deck: $origin  |  Print privately: /root/seats.txt"
