# Compatibility protection

Dockers for PVE extends files that Proxmox VE updates replace, so an update can deactivate the integration. Upstream already handles this, and DCT keeps all of it:

- **dpkg triggers** reapply the integration after any Proxmox VE package update. They never make the PVE update fail.
- **`apt-guard.py`** (APT `DPkg::Pre-Install-Pkgs`) stops an upgrade to a `pve-manager` version the installed release does not support while DCTs exist, before any package changes. If `/etc/pve` is not mounted the DCTs cannot be counted and the upgrade stops. `BETTERDOCKER_ALLOW_UNSUPPORTED_PVE=1` is upstream's explicit override; DCT never sets it.
- **No upper `pve-manager` bound** in the package, so APT never holds Proxmox VE back or proposes removing the extension.

DCT adds **transaction awareness** (`transaction-aware-upgrade-guard`): when the same APT run also installs a newer Dockers for PVE that supports the target Proxmox VE, the guard accepts it, so *Upgrade* in the Updates window can move both at once. The guard reads the incoming package's `PVE_MINIMUMS` table as data; no code from the incoming package runs.

Nothing in DCT creates package holds, downgrades Proxmox VE or removes Dockers for PVE to make an upgrade succeed. Unrelated Debian and security updates are never blocked.

## Tested on every release

In a disposable Proxmox VE VM (no-subscription repository, current packages) for both runtimes:

- fresh Original-channel installation and a running DCT,
- the Updates window listing the DCT package, and *Upgrade* (`apt-get dist-upgrade`) moving to Enhanced with the DCT still running,
- Switch to Original through the API the button uses, and switching back with the installer,
- reboot persistence,
- an upgrade to an unsupported Proxmox VE version being stopped with nothing changed,
- dpkg consistency (`dpkg --audit`, `apt-get check`).

Not covered automatically: mixed-version clusters, upgrades between Proxmox VE minor series (they need two repository snapshots), and hardware passthrough. See [limitations](limitations.md).
