# Security

## Keys

| Key | Purpose | Fingerprint | Stored |
| --- | --- | --- | --- |
| DCT archive key (RSA 4096, OpenPGP) | Signs `InRelease`/`Release.gpg` of the APT repository | `D963CFE5BFC59E8C3EE19896ED1B849FAEE965E0` | GitHub Actions secret `APT_SIGNING_KEY` in the protected `release` environment (main only) |
| DCT release key (RSA 3072) | Signs `RELEASE.json` of DCT builds, verified by `release.py` on install and repair | SHA-256 of DER `3c302fb5215caef850bd0422fbb4094ae900d27091465e145f51f4889eb1a482` | Secret `RELEASE_METADATA_KEY` in the same environment |
| Upstream release key | Verifies upstream releases before the Original channel takes them | `8f1983fa57cf5e003b0cd1e8885472c20a8f5fd7f3b376b6d154714a97fc77ff` | Pinned in `dct/keys` (same value as upstream's `install.sh`) |

Public keys are in [`dct/keys`](../dct/keys) and on the [site](https://palermostest25.github.io/DCT/dct-archive-keyring.asc).

## Chain of trust

- APT: the installer embeds the archive key; the source uses `Signed-By`, never `apt-key` or global trust. `InRelease` → `Packages` → package checksum.
- Enhanced packages carry `RELEASE.json` signed with the DCT release key. Upstream's `release.py` (with DCT's `multi-key-release-trust`) verifies every installed file against it before the integration is applied, as it does for upstream releases. The DCT key lives in `/etc/betterdocker/trusted-keys.d`; upstream's key stays the primary key.
- Original packages are upstream's exact bytes. `dct/repo/upstream.py` checks upstream's signature with the pinned key before mirroring, `site.py` checks again before publishing, and the `dct-distribution` APT hook checks again on the node before upstream's own preinst runs.
- The installer itself is fetched over HTTPS from GitHub Pages, the same trust model as upstream's installer from GitHub.
- Kata Containers releases are not signed by their project. `dct-microvm` pins the SHA-256 GitHub reports for the reviewed asset and refuses other bytes.

## Supply chain

- Builds run without secrets. Signing runs in a separate job in the `release` environment, which only `main` can use, from the checked-out commit's own scripts, on the built artifacts.
- Third-party actions are pinned to commit SHAs; workflows default to read-only permissions.
- Published packages are immutable: the publisher refuses to change or drop any package the live repository serves. Releases record the upstream version, DCT revision and commit.
- Pull requests run only unprivileged tests on GitHub-hosted runners, never on private infrastructure.

## Rotation

1. Generate the new key offline. 2. Add its public part to `dct/keys` and ship a `dct-distribution` release that trusts both keys (for the archive key: a keyring file with both). 3. Wait until nodes have updated (status page shows the release age). 4. Switch the secret to the new key. 5. Remove the old key in a later release. The archive key expires on 2029-12-16; rotate before then.

Report vulnerabilities in DCT's own code through GitHub's private vulnerability reporting on this repository. Report issues in Dockers for PVE itself to upstream (see upstream's SECURITY.md).
