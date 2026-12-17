# MicroVMs (experimental)

## What was evaluated

| Technology | Linux server / Proxmox VE | Use in DCT |
| --- | --- | --- |
| **Kata Containers** (OCI runtime, `io.containerd.kata.v2`) | Yes: official static releases for x86_64, works with Docker Engine through containerd's shim API. Needs KVM. | **Implemented** as `dct-microvm`. |
| Firecracker | Hypervisor only; used through Kata (`kata-fc`) or firecracker-containerd. No Docker integration of its own. | Through Kata, not separately. |
| Cloud Hypervisor | Hypervisor; available as a Kata hypervisor. | Through Kata, not separately. |
| gVisor (`runsc`) | Yes, but a user-space kernel, not hardware virtualization. | Not offered as "hardware isolated". |
| Docker VMM | Docker Desktop for Mac only. | Not applicable. |
| Docker Sandboxes (`docker sandbox`) | A Docker Desktop feature for AI agents; no supported Linux server engine integration. | Not integrated; see below. |

## Use

```bash
apt install dct-microvm
dct-microvm status     # CPU virtualization, /dev/kvm, runtime mode, installed version
dct-microvm install    # downloads the pinned Kata release, checks its SHA-256, registers runtime "kata"
dct-microvm test       # starts a throwaway microVM and checks it runs its own kernel
```

Then, in a DCT's Compose file (Standard security policy):

```yaml
services:
  app:
    image: nginx
    runtime: kata
```

Registering the runtime reloads Docker's configuration (`SIGHUP`); running containers are not restarted. Existing `daemon.json` settings are kept and backed up.

## Rules

- Standard Docker stays the default. Only services that say `runtime: kata` run in a microVM.
- No silent fallback: if the runtime is missing, Docker refuses to start the service.
- Rootful nodes only. Kata needs root access to KVM; upstream's rootless runtime cannot use it.
- Hardened policy DCTs cannot set `runtime` (upstream rule), so microVMs use the Standard policy.
- A node with microVM DCTs cannot switch to the Original distribution until those services stop using `runtime: kata`.
- `dct-microvm remove` refuses while any DCT uses the runtime.

## Tested

CI runs `dct-microvm install` and `dct-microvm test` on a GitHub runner with KVM: the microVM reports its own kernel, different from the host's, and start-up time and memory are recorded in the run summary.

Not yet tested inside the Proxmox VE integration VM: DCT endpoint networking with Kata, snapshots, backup and restore, migration, GPU and device passthrough. Until those pass, treat microVM DCTs as experimental and keep regular backups. The DCT creation wizard does not yet have a runtime selector; use the Compose file.

## Docker Sandboxes

Docker's sandbox feature for AI coding agents (Claude Code, Codex and similar) runs agents in microVMs managed by Docker Desktop. There is no supported way to run it on a Proxmox VE host, so DCT does not install it. For isolated agent environments today, run a normal Proxmox VE VM with Docker Desktop for Linux or the agent's own container image, or use a `runtime: kata` DCT for an agent container. This stays experimental and does not affect DCT installation or upgrades.
