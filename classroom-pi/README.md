# Optional classroom Pi

On `ghs`, run `ssh -t ghs pictl start` from the admin laptop. Enter a dedicated OpenCode Go key at the hidden prompt. Do not use `/login` in a student account. The relay checks the catalog for free text input/output and no training at startup. It only accepts `subq-savant-1.4-free`, one concurrent request per seat, with no paid fallback. Availability and quotas depend on the provider. Verify the provider permits classroom use and get school approval first. No training does not mean no retention. Prompts and file contents may leave the VM; do not include personal information or secrets.

Test in a student SSH session: `pi -p 'Reply with just OK'`. Then use `pi` interactively. The default tools are read, edit and write in `/work/web`. The student can change CLI options; the jail and network rules, not the prompt, enforce isolation. Sessions are not saved by default. The 24 seats share 2800 MiB and 150% CPU; size for about ten active seats, not 24 concurrent agents.

`ssh ghs pictl status` checks the service. `ssh ghs pictl stop` stops the relay without ending SSH. It also times out after two hours; start again with a key to reopen it. Close student SSH separately with `ssh ghs roundctl ready`. Revoke the key and destroy the VM after class.

## Installation on a fresh lab (already done on ghs)

After the main installer, place the official Node.js v24.24.0 Linux x64 distribution in `/opt/cloudlab/node` and verify its checksum. With `/opt/cloudlab/node/bin` first on PATH, run `npm install -g --ignore-scripts @earendil-works/pi-coding-agent@1.10.0`. Then run `bash classroom-pi/setup.sh` as root **before students connect**. This restarts student SSH, adds per-seat temporary mounts, shares root-owned Node and Pi files by hard link, and permits only the local relay on TCP 943 through the existing student outbound block. Do not expose 943 in UFW. The relay is not enabled on boot.

Run `python3 -m unittest discover -s classroom-pi -v` to check gateway request filtering without contacting the provider.
