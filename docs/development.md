# Development

## Layout

| Path | Purpose |
| --- | --- |
| upstream tree | Dockers for PVE, unchanged except for the enhancements below |
| `dct/enhancements.json` | Machine-readable list of every DCT change: purpose, files, checks, tests, upstream status |
| `dct/packaging/build.py` | Builds the enhanced package from upstream's `build-deb.sh` output; signs release metadata; builds companions |
| `dct/companions/` | `dct-distribution` (repository, trust, switching, panel API) and `dct-microvm` |
| `dct/repo/` | Upstream release verification, APT repository and status site generation, health checks |
| `dct/installer/` | The one-line installer (`install.sh.in`, rendered by `render.py`) |
| `dct/sync.py` | Hourly upstream synchronisation |
| `dct/tests/` | Unit tests and the disposable Proxmox VE VM integration tests |
| `.github/README.md` | Project README (upstream's `README.md` stays untouched to avoid merge conflicts) |

## Branches

- `main`: upstream + DCT, what is released.
- `upstream-sync`: exact mirror of upstream's default branch. Never modified.
- `integration/vX.Y.Z`: temporary candidates for new upstream releases.
- Tags: `vX.Y.Z+dctN` for DCT releases, `upstream-vX.Y.Z` for verified upstream mirrors.
- GitHub Pages is deployed from workflow artifacts, so generated repository files never enter Git history.

## Workflows

| Workflow | When | What |
| --- | --- | --- |
| DCT Upstream Sync | hourly | mirror, verify and mirror upstream releases, merge candidates, open issues |
| DCT Integration Tests | push, PR, candidates | unit tests, upstream checks, package checks, Proxmox VE VM scenarios, promotion |
| DCT Release and Sign | `dct/release.json` changes, promotion | build, sign (protected), GitHub release with notes and test results |
| DCT Publish APT Repository | after releases, daily | regenerate and sign the repository and status page, deploy to Pages |
| DCT Repository Health | every 6 hours | verify the live repository like a client and check automation is alive |

## Releasing a DCT change

1. Change code; add or update its entry in `dct/enhancements.json` with `verify` patterns.
2. Bump `revision` in `dct/release.json`. Pushing to main builds, tests, signs and publishes `X.Y.Z+dct(N+1)`.

## Removing an enhancement after upstream adopts it

`python3 dct/enhancements.py upstream vX.Y.Z` reports enhancements upstream may now provide. Revert the enhancement's commits, delete its manifest entry, and bump the revision.

## Local checks

```bash
python3 dct/enhancements.py verify
python3 dct/tests/test_dct.py
dct/tests/build-test-site.sh /tmp/dct-site http://10.0.2.2:8080   # full site with throwaway keys
```

## Upstream contributions

Good candidates to offer upstream (only after maintainer approval): multi-key release trust, the transaction-aware upgrade guard, and an extension point for optional panels.
