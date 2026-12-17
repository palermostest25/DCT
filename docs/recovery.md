# Recovery

Running DCTs never depend on the DCT repository: it is only read when APT runs.

| Situation | What to do |
| --- | --- |
| Check a node | `dct-distribution doctor` and `dct-distribution status` |
| Integration inactive after a Proxmox VE update | `bash /opt/betterdocker/start.sh repair` (upstream's repair; DEB installations) |
| Interrupted APT/dpkg run | `dpkg --configure -a`, then `apt-get -f install`. A leftover `/var/lib/betterdocker/installer/deb-authorization` is removed automatically on the next APT run. |
| Reinstall a known-good version | `apt-cache policy proxmox-betterdockers` lists every retained version; `apt install proxmox-betterdockers=0.20.3+dct1`. Going back to an older **upstream** version needs `BETTERDOCKER_ALLOW_DOWNGRADE=1` and should only be done if that version can read your data. |
| Repository configuration broken | Rerun the installer; it rewrites the key and source. |
| Wrong channel selected | `dct-distribution channel enhanced` (or `original`), then `apt update`. |
| Switch failed | The previous channel is restored automatically. Read the task log (or `/var/log/dct/distribution.log`), fix the cause, retry. |
| Web interface or API down | `systemctl restart pveproxy pvedaemon`; if the integration is the cause, run repair. Upstream keeps backups of every patched file in `/var/backups/betterdocker`. |
| Repository offline | Nothing breaks; updates wait. Installed packages and DCTs keep working. |
| Verify existing containers | `dct list`, `dct status <id>`. |
| Restore DCT configuration | DCT configuration lives in `/etc/pve/betterdocker` (cluster filesystem) and is covered by upstream's backup and restore through PVE storage. |

DCT never downgrades automatically and never performs destructive rollbacks.
