# Cloud Lab — guest workshop

## Rehearse locally

Run `python3 server.py` (Python 3.10+), then open **http://127.0.0.1:8787/**. Set `PORT` to use another port. No packages, credentials or cloud account needed. This is a simulation; do not try to SSH to the example hostname.

- Use ← / →, the slide-number menu, or a URL like `/#6` (roll call), `/#14` (cheat sheet) or `/#16` (race). Students navigate independently. Hints toggle on the screen you click, so project your browser. They are memory aids, not locked secrets.
- The example login is `neon`. **Toggle SSH** changes its dot and **Save page** simulates publication. Try **Reset race → Go! → Finish seat** on the final slide. Reload to start over.
- Edit the introduction in `index.html` before deploying. Replace the “My turn” prompt with one specific story. The default first name is Jacob. Change `speaker` in `server.py` for preview and `install.sh` for live setup.
- Run `python3 -m unittest -v` for HTTP, scoring and session parsing checks. These do not provision a machine or exercise real SSH.

## Rehearse behind shared Traefik

Run `podman-compose up -d slides` as the same rootless Podman user as Traefik, with its external `proxy` network already available. Open **https://slides.gvh-ssh-demo.lab1.home.arpa/**. Stop with `podman-compose stop slides`.

The `gvh-ssh-demo` project serves the simulation only, with no published host ports or SSH accounts. Traefik supplies HTTPS. Clients need home-network DNS and trust in the local CA. The NAS Homepage Docker connection discovers **Applications → Cloud Lab** via labels. On another machine, set `HOMEPAGE_URL` to its generated HTTPS URL before starting Compose.

## Before booking the lesson

Ask the teacher to test a **student device on student Wi-Fi**. Do they have PowerShell, Terminal or an approved Chromebook SSH client? Can it reach TCP 2222? If not, arrange a permitted network/client with IT or use pairs and project the rehearsal. Get approval for public HTML and anonymous live attendance. Use a dedicated throwaway hostname with no sensitive parent-domain cookies. No real names, contact information, photos or school identifiers in pages. Have a second adult or a student volunteer try the full lab before class.

## One-time live setup

The installer is for a **fresh disposable Ubuntu 24.04 LTS Droplet only**. It modifies SSH configuration, installs packages, creates accounts and mounts, adds network rules and replaces the Caddy configuration. Do not use a shared or valuable server. Use an SSH key for administration. Do not place secrets, cloud API tokens or private-network resources on this machine. Chroots and limits reduce interference, but students still share one kernel and resources. This is a supervised lesson, not a hostile multi-tenant sandbox.

1. Create a new IPv4 Droplet (suggested starting point: 2 GB RAM, 1–2 CPUs). Point a DNS A record, e.g. `lab.your-domain.org`, directly to its IP. Use a short hostname. No proxy or stale AAAA record.
2. **Before installation**, attach a provider firewall: allow inbound TCP 22 only from your admin IP(s), TCP 2222 only from the school's approved public IP(s) and your rehearsal IP, and TCP 80/443 publicly for HTTPS. Deny other inbound traffic. Allow outbound for package downloads, DNS and certificate issuance. Confirm your admin IP at the venue. Keep your admin session open during setup.
3. From this directory on your laptop, replace the example IP and hostname. Last argument is seat count (1–36). The installer is not designed to be rerun; use a fresh Droplet after a partial install.

```sh
scp server.py index.html deck.css deck.js install.sh roundctl root@DROPLET_IP:/root/
ssh root@DROPLET_IP
bash /root/install.sh lab.your-domain.org 24
```

4. Save the printed ED25519 **SHA256 fingerprint** to show students. Retrieve it again with `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`. Confirm a second admin login works. Open `https://lab.your-domain.org/` and look for **Live**. Caddy may need a minute for TLS.
5. Privately print `/root/seats.txt` and cut it into individual slips. Do **not** project this file. Each student receives one username and password. Usernames are lowercase elements from `server.py` (neon, gold, iron, …). Ask students to replace `neon` with their own element in each example.

### Dress rehearsal on the actual Droplet

- In two separate terminals connect with `ssh -p 2222 neon@lab.your-domain.org` and `gold` respectively. Compare fingerprints before accepting. Watch `/#6` turn green. Type `exit` in one and verify only its dot changes. The dashboard samples Ubuntu 24.04 OpenSSH PTY process titles, not cached login records. An abrupt Wi-Fi loss may take a keepalive timeout to register.
- As neon, run `cd ~/web`, `ls`, `echo "<h1>Hello world</h1>" > test.html`, `ls`, then `cat test.html`. Run `nano test.html` and replace `Hello world` with `Pizza`, Ctrl+O, Enter, Ctrl+X. Open `/site/neon/test.html` on the deck host. In gold confirm `ls ~/web` is still empty and that publishing there leaves neon unchanged. Only `web/test.html` (≤64 KiB) is served. HTML is public, sandboxed, and scripts and external resources are blocked. Never enter private data. Pages live in small memory-backed folders and vanish on reboot.
- Test the complete race below. Confirm admin SSH and the slides stay up during reset, student sessions close, and login stays closed until GO. After testing, run `sudo roundctl practice`. To remove demo content before class, clear the page from nano or reserve your test seat as the demo seat.
- Troubleshooting: `sudo systemctl status cloudlab cloudlab-ssh caddy`, `sudo journalctl -u cloudlab -u cloudlab-ssh -u caddy -n 60`. After reboot, run `sudo roundctl practice` to reopen classroom SSH. The main admin service remains separate on port 22.

## Suggested 45-minute run of show

| Time | Slides | Activity |
|---|---|---|
| 0–6 min | 1–3 | Show the URL; ask where these slides came from. Tell your story. |
| 6–16 | 4–6 | Hand out slips. Model a login, including the invisible password. Wait for green dots; let everyone disconnect and reconnect. |
| 16–24 | 7–8 | Ask students to predict what `ls` will show. Practice finding and reading README.txt. |
| 24–35 | 9–13 | Create and check a file, publish a snack heading, append a line, and visit a neighbor's page. |
| 35–38 | 14–15 | Review the cheat sheet. Ask what `>>` does. Get everyone to save before reset. |
| 38–45 | 16 | Run the race. Let the first finisher explain their solution, then help the rest finish. |

## Race controls — **admin terminal**, never a student seat

1. `sudo roundctl ready` stops the entire student SSH service, disconnects all seats, closes logins, resets scores and creates one new target per seat at the same randomly selected relative path. This preserves saved web pages but **loses unsaved editor work**. Project `/#16` and wait for “Get ready…”.
2. `sudo roundctl go` starts timing and reopens student SSH. Reveal a hint every 30–45 seconds by clicking it on the projected slide. Each student starts in `/work` and runs `find . -name WIN_THE_GAME.txt`. If the result were `./library/maps/WIN_THE_GAME.txt`, iron would run `echo "iron" >> ./library/maps/WIN_THE_GAME.txt`.
3. The board checks for an exact username line in that seat’s real target. First observed valid writes are ranked by file modification time, not roster scan order. Results remain if a student disconnects. This checks the outcome, not which editor/command produced it. Scores are in memory: don't restart the dashboard mid-round. Refreshing the browser is fine.
4. Repeat `ready` then `go` for a rematch. `sudo roundctl practice` returns to unscored logins. To close access at the end, run `sudo roundctl ready`, then **destroy the Droplet**, remove the DNS record, discard slips, and delete any local credential copies. Stopping SSH alone leaves public pages online.
