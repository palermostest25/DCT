# Channels and switching

| Channel | Contains | Who should use it |
| --- | --- | --- |
| **Enhanced** (default) | Upstream release + DCT enhancements, published only after every test passed. Version `X.Y.Z+dctN`. | Everyone. |
| **Original** | Unmodified upstream packages, verified with upstream's signing key and mirrored. Version `X.Y.Z`. Not an official upstream repository. | Nodes that want exactly upstream, with Proxmox VE updates. |
| **Experimental** | Enhanced builds that could not complete the Proxmox VE integration tests. Version `X.Y.Z+dctN~expM`. | Explicit opt-in testing only. |

A node uses exactly one of Enhanced and Original, so the two never mix. Experimental is added on top of Enhanced. APT never downgrades by itself: leaving Experimental keeps the installed build until Enhanced is newer.

```bash
dct-distribution status            # what this node runs
dct-distribution channel original  # only changes APT sources; installs nothing
```

Version order: `0.20.3` (original) < `0.20.3+dct1~exp4` < `0.20.3+dct1` < `0.20.3+dct2` < `0.20.4`.

## Switch to Original DCT

![The Switch to Original DCT dialog](images/dct-switch-plan.png)

In the web interface: *Node → DCT → Switch to Original DCT*. From a shell: `dct-distribution plan original`, then `dct-distribution switch original`.

The switch:

1. Downloads the Original channel's index into a private directory and inspects the target package, without touching system APT state.
2. Refuses if the target does not support the running Proxmox VE, if it would lower the upstream version (data-format compatibility unknown), if any DCT uses a microVM runtime (original Dockers for PVE does not manage it, and silently weakening isolation is not allowed), or if the upstream installer is running.
3. Shows exactly what happens and needs confirmation. The confirmation carries the plan's ID; if anything changed meanwhile, the switch refuses.
4. Points APT at the Original channel and installs that exact version. Upstream's signed metadata is verified and staged for upstream's own preinst check by the `dct-distribution` APT hook. Package scripts reapply the integration (upstream's repair) and reload the PVE web and API services. Containers keep running.
5. Verifies the integration, the PVE services and that every DCT kept its state. If APT fails, the previous channel is restored.

It runs as a Proxmox VE task (`dctswitch`) in its own systemd unit, needs `Sys.Modify` on the node, takes no free-form input, is logged in `/var/log/dct/distribution.log`, and refuses to run concurrently with another switch or with upstream's installer. It changes one node; switch cluster nodes one at a time.

After switching, the node runs upstream's web interface, which has no DCT panel. `dct-distribution` stays installed so APT keeps updating the node from the Original channel.

## Switch back to Enhanced

```bash
curl -fsSL https://palermostest25.github.io/DCT/install.sh | bash
```

Or `dct-distribution switch enhanced`.

## Leave DCT completely

1. Switch to Original (above), so the installed package is upstream's.
2. `apt purge dct-distribution` removes DCT's repository, hook, key and settings. The upstream package stays installed and keeps its own dpkg triggers.
3. Use upstream's supported methods for future updates (`install.sh` or `release.py deb`, see upstream's README).
