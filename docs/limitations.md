# Known limitations

- **Integration tests use one node.** Cluster operations, mixed-version clusters and HA are covered by upstream's own tests only.
- **Proxmox VE versions under test** are whatever the no-subscription repository serves at test time. Older supported minor versions are not retested by DCT.
- **The DCT panel exists only in the enhanced build.** After switching to Original, switching back is the one-line installer, because unmodified upstream has no extension point for it.
- **MicroVMs are experimental** and not part of the Proxmox VE integration tests yet: see [microVMs](microvm.md). There is no runtime selector in the creation wizard yet.
- **Docker Sandboxes** are not supported on Proxmox VE hosts.
- **Upstream changes to `.github/workflows`** can only be synchronised automatically with a `SYNC_TOKEN` secret; without it, the sync opens an issue.
- **Upstream releases are mirrored as published.** Upstream currently marks its releases as prereleases; the Original and Enhanced channels follow them, as upstream recommends them for small, non-critical installations.
- **The repository does not set `Valid-Until`**, so a stale mirror cannot be detected by APT itself; the health check and status page watch freshness instead.
