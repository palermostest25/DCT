<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../dct/assets/dct-dark.svg">
    <img src="../dct/assets/dct-light.svg" alt="DCT" width="220">
  </picture>
</p>

<p align="center"><b>Docker containers in Proxmox VE. Easier updates. Optional stronger isolation.</b></p>

<p align="center">
  <a href="https://github.com/palermostest25/DCT/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/palermostest25/DCT?display_name=tag&style=flat-square&label=release"></a>
  <a href="https://github.com/palermostest25/DCT/actions/workflows/dct-sync.yml"><img alt="Upstream sync" src="https://img.shields.io/github/actions/workflow/status/palermostest25/DCT/dct-sync.yml?branch=main&style=flat-square&label=upstream%20sync"></a>
  <a href="https://github.com/palermostest25/DCT/actions/workflows/dct-ci.yml"><img alt="Integration tests" src="https://img.shields.io/github/actions/workflow/status/palermostest25/DCT/dct-ci.yml?branch=main&style=flat-square&label=integration%20tests"></a>
  <a href="../LICENSE"><img alt="License: AGPL-3.0-or-later" src="https://img.shields.io/badge/license-AGPL--3.0--or--later-blue?style=flat-square"></a>
</p>

DCT is an independently maintained, enhanced distribution of [Dockers for PVE](https://github.com/GDLev/Dockers-for-PVE) by GDLev. It follows the original project automatically and adds native APT updates, a one-click way back to the original packages, and optional microVM isolation.

Dockers for PVE brings Docker images and Compose stacks into the Proxmox VE interface as **DCT** guests, next to VMs and containers. Everything it does, DCT does too.

## Why DCT?

- **Update through Proxmox.** DCT comes from a signed APT repository, so new releases show up in *Node → Updates* with the rest of Proxmox VE.
- **Upstream features arrive automatically.** New upstream releases are merged, tested on a real Proxmox VE install and released without manual work.
- **Safe upgrades.** Upstream's protection against unsupported Proxmox VE versions stays in place, and DCT extends it to judge the whole APT transaction.
- **No lock-in.** *Switch to Original DCT* in the web interface moves a node to the unmodified upstream packages. Your DCTs keep running.
- **Optional microVMs (experimental).** Run selected services inside their own Kata Containers virtual machine.

<p align="center">
  <img src="../docs/images/dct-panel.png" width="49%" alt="The DCT panel on a Proxmox VE 9.3 node: distribution, versions, update channel and compatibility">
  <img src="../docs/images/dct-switch-plan.png" width="49%" alt="The Switch to Original DCT dialog listing what will change before confirmation">
</p>
<p align="center"><sub>Screenshots from the automated Proxmox VE 9.3 integration test.</sub></p>

## Install

On each Proxmox VE node, as root:

```bash
curl -fsSL https://palermostest25.github.io/DCT/install.sh | bash
```

The installer shows what it found and what it will do, then asks before changing anything. Add `-s -- --dry-run` to only preview, `--runtime=rootful` for the host-root Docker runtime (rootless is the default), or `--channel=original` for unmodified upstream packages.

**Requirements:** Proxmox VE 9.2 or 9.3 on Debian 13, fully updated, as required by [upstream](https://github.com/GDLev/Dockers-for-PVE#requirements). It works on fresh nodes, on nodes installed with upstream's `install.sh`, and on nodes using upstream's DEB package. In a cluster, install it on every node, one node at a time. Details: [installation](../docs/installation.md).

## Update

**Proxmox VE → Node → Updates → Refresh → Upgrade.** That's it. `apt update && apt full-upgrade` works too.

If an upgrade would move Proxmox VE to a version the installed release does not support while DCTs exist, it stops before any package changes. See [compatibility](../docs/compatibility.md).

## Switch back

*Node → DCT → **Switch to Original DCT*** explains what will change, checks compatibility and your workloads, asks for confirmation and switches that node to the unmodified upstream packages from DCT's Original channel. Containers, IDs, volumes, networks, backups and snapshots are kept.

To return to enhanced DCT, run the installer again:

```bash
curl -fsSL https://palermostest25.github.io/DCT/install.sh | bash
```

To leave DCT entirely and use upstream's own installation method, see [return to upstream](../docs/channels-and-switching.md#leave-dct-completely).

## MicroVMs

`dct-microvm` (experimental) registers [Kata Containers](https://katacontainers.io/) as a Docker runtime on rootful nodes with KVM. A service then opts in with `runtime: kata` in its Compose file and runs in its own lightweight VM, with its own kernel. Containers never fall back to ordinary isolation silently. See [microVMs](../docs/microvm.md) for what is tested and what is not.

## Upstream

DCT tracks [GDLev/Dockers-for-PVE](https://github.com/GDLev/Dockers-for-PVE) every hour. Its changes are kept small and listed in [`dct/enhancements.json`](../dct/enhancements.json), and every new upstream release must pass upstream's own checks, DCT's checks and the Proxmox VE integration tests before it reaches the Enhanced channel. If an upstream release does not merge cleanly, the previous release stays current and an issue is opened. All credit for Dockers for PVE goes to GDLev and its contributors; please support the [original project](https://github.com/GDLev/Dockers-for-PVE).

Live status: **[palermostest25.github.io/DCT](https://palermostest25.github.io/DCT/)**

## Documentation

[Installation](../docs/installation.md) · [Channels and switching](../docs/channels-and-switching.md) · [Compatibility](../docs/compatibility.md) · [Recovery](../docs/recovery.md) · [Clusters](../docs/cluster.md) · [MicroVMs](../docs/microvm.md) · [Security](../docs/security.md) · [Limitations](../docs/limitations.md) · [Development](../docs/development.md)

Upstream's own guide still applies to everything inside Dockers for PVE: [README](../README.md), [API](../API_DOCS.md), [security model](../SECURITY.md).

## License

DCT is distributed under the [GNU Affero General Public License, version 3 or later](../LICENSE), like Dockers for PVE (copyright 2026 GDLev and contributors). DCT's own changes are under the same license; their source is this repository. Proxmox VE is a product of Proxmox Server Solutions GmbH. DCT is not affiliated with Proxmox or with the upstream project, and DCT's Original channel is not an official upstream repository.
