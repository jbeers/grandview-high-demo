#!/bin/bash
# Run on the configured workshop VM before students log in. Restarts student SSH.
set -euo pipefail
cd "$(dirname "$0")"
root=/srv/cloudlab
node=/opt/cloudlab/node
pkg=$node/lib/node_modules/@earendil-works/pi-coding-agent
[[ -x $node/bin/node && -f $pkg/dist/bundle/cli.js ]]
mapfile -t users < <(python3 -c 'import json; print(*json.load(open("/srv/cloudlab/config.json"))["users"], sep="\n")')
((${#users[@]} > 0))
install -m644 gateway.py /opt/cloudlab/
install -m755 pictl /usr/local/sbin/
install -m644 cloudlab-pi.service /etc/systemd/system/
install -m600 /dev/null /etc/cloudlab-pi.seats
for user in "${users[@]}"; do
  jail=$root/$user
  [[ -d $jail/work/web ]]
  mkdir -p "$jail"/{opt,etc/pi}
  [[ -d $jail/opt/pi ]] || cp -al "$pkg" "$jail/opt/pi"
  [[ -e $jail/bin/node ]] || ln "$node/bin/node" "$jail/bin/node"
  cp -L --parents /lib/x86_64-linux-gnu/{libpthread.so.0,libdl.so.2,libm.so.6,libstdc++.so.6,libgcc_s.so.1} "$jail/"
  [[ -c $jail/dev/urandom ]] || mknod -m444 "$jail/dev/urandom" c 1 9
  mkdir -p "$jail/tmp"
  if ! mountpoint -q "$jail/tmp"; then
    grep -Fq " $jail/tmp " /etc/fstab || printf 'tmpfs %s tmpfs size=3M,nr_inodes=256,uid=%s,gid=%s,mode=0700,nodev,nosuid,noexec 0 0\n' "$jail/tmp" "$(id -u "$user")" "$(id -g "$user")" >> /etc/fstab
    mount "$jail/tmp"
  fi
  install -m755 pi "$jail/bin/pi"
  echo '{"providers":{"opencode-go":{"baseUrl":"http://127.0.0.1:943/v1"}}}' > "$jail/etc/pi/models.json"
  [[ -s $jail/etc/pi/seat ]] || openssl rand -hex 24 > "$jail/etc/pi/seat"
  chown root:"$user" "$jail/etc/pi/seat"
  chmod 640 "$jail/etc/pi/seat"
  cat "$jail/etc/pi/seat" >> /etc/cloudlab-pi.seats
done
rule='ip daddr 127.0.0.1 tcp dport 943 accept'
grep -Fxq "$rule" /etc/cloudlab.nft || sed -i "1a $rule" /etc/cloudlab.nft
nft -c -f /etc/cloudlab.nft
mkdir -p /etc/systemd/system/cloudlab-ssh.service.d
printf '%s\n' '[Service]' 'MemoryMax=2800M' 'CPUQuota=150%' 'LimitNPROC=40' 'TasksMax=480' 'LimitCORE=0' > /etc/systemd/system/cloudlab-ssh.service.d/pi.conf
systemctl daemon-reload
systemctl try-restart cloudlab-ssh
