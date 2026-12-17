# Installation

Run on each Proxmox VE node as root:

```bash
curl -fsSL https://palermostest25.github.io/DCT/install.sh | bash
```

| Option | Effect |
| --- | --- |
| `--inspect` | Report what is installed (package, runtime, DCT count, channel) and stop. |
| `--dry-run` | Show the plan and stop. Nothing changes. |
| `--channel=enhanced\|original\|experimental` | Update channel. Default: the current channel, or `enhanced`. |
| `--runtime=rootless\|rootful` | Docker runtime for a new installation. Default `rootless`. Existing nodes keep theirs. |
| `--repo-only` | Configure the repository and `dct-distribution` only. |
| `--yes` | Do not ask for confirmation (needed when there is no terminal). |

Pass options after `-s --`, for example `curl -fsSL …/install.sh | bash -s -- --dry-run`.

## What it does

1. Writes the repository key to `/usr/share/keyrings/dct-archive-keyring.gpg` (embedded in the installer, fingerprint `D963 CFE5 BFC5 9E8C 3EE1 9896 ED1B 849F AEE9 65E0`) and a deb822 source, `/etc/apt/sources.list.d/dct.sources`, with `Signed-By`.
2. Installs `dct-distribution`: the channel configuration, the release-signing trust used by Dockers for PVE, the APT hook for Original-channel packages, the `dct-distribution` command and the panel API.
3. Installs `proxmox-betterdockers`:
   - **New node:** prepares Docker exactly as upstream does, with upstream's `docker-install.sh` from the package (rootful keeps Proxmox VE's forwarding policy; rootless masks the host-root daemon first), then installs the package. Its post-install step applies the Proxmox VE integration and reloads the web and API services.
   - **Installed with upstream's `install.sh`:** APT takes over the existing installation. The runtime mode, DCTs, IDs and data are kept; the package re-runs upstream's repair.
   - **Upstream's DEB package:** upgraded in place to the DCT build of the same upstream version.
   - **DCT already installed:** repairs the repository configuration and upgrades if the channel has a newer version.

The installer never removes containers, Compose stacks, volumes, images or Docker configuration, and running it again is safe.

## Supported versions

DCT supports exactly what the integrated upstream release supports. Today: Proxmox VE **9.2** (pve-manager ≥ 9.2.21) and **9.3** (pve-manager ≥ 9.3.1) on Debian 13 with a PVE kernel ≥ 7.0.14-23. The live list is on the [status page](https://palermostest25.github.io/DCT/).

## Uninstall

Switch to the original packages first if you want to keep Dockers for PVE ([channels](channels-and-switching.md)). To remove everything, follow upstream's uninstall requirements (no DCTs left), then:

```bash
apt purge proxmox-betterdockers dct-microvm dct-distribution
```

`dct-distribution` removes its repository file, APT hook, DCT key and settings when purged. Upstream's release key in `/etc/betterdocker` stays, because upstream's own installer uses the same pinned key.
