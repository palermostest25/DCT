#!/usr/bin/env python3
"""Release notes for a DCT release: upstream changes, DCT enhancements, compatibility, tests."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dct/repo'))
import upstream  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--tag', required=True)
    parser.add_argument('--channel', required=True)
    parser.add_argument('--tests')
    parser.add_argument('--tests-url', required=True)
    args = parser.parse_args()
    info = json.loads((ROOT / 'dct/release.json').read_text())
    version = args.tag[1:]
    sys.path.insert(0, str(ROOT / 'dct/packaging'))
    import build
    settings = build.settings()
    release = next((r for r in upstream.releases() if r['tag'] == info['upstream_tag']), None)
    minimums = re.search(r'PVE_MINIMUMS = (\{.*\})', (ROOT / 'scripts/dctlib/requirements.py').read_text()).group(1)
    out = []
    if args.channel == 'experimental':
        out.append('> [!WARNING]\n> Experimental build: the Proxmox VE integration tests could not run for it. It is published only '
                   'to the opt-in Experimental channel.\n')
    out.append(f'DCT `{version}` is Dockers for PVE **{info["upstream"]}** by GDLev with DCT\'s tested enhancements '
               f'(DCT revision {info["revision"]}).\n')
    out.append('## Update\n\nProxmox VE → *Node* → **Updates** → **Refresh** → **Upgrade**. New installations and switching back from the '
               f'original packages:\n\n```bash\ncurl -fsSL {settings["site"]}/install.sh | bash\n```\n')
    out.append(f'## Upstream {info["upstream"]}\n')
    if release:
        notes = release['notes'].strip() or '(no upstream notes)'
        out.append(f'From the [upstream release]({release["url"]}){" (marked prerelease upstream)" if release["prerelease"] else ""}:\n')
        out.append('\n'.join('> ' + line if line else '>' for line in notes.splitlines()) + '\n')
    out.append('## DCT enhancements\n')
    out.append(subprocess.run([sys.executable, str(ROOT / 'dct/enhancements.py'), 'markdown'], capture_output=True, text=True, check=True).stdout)
    out.append(f'## Compatibility\n\nSupported Proxmox VE (from upstream `PVE_MINIMUMS`): `{minimums}` (series: minimum pve-manager). '
               'Upgrades to unsupported Proxmox VE versions stop before APT changes anything while DCTs exist.\n')
    out.append('## Tests\n')
    results = sorted(Path(args.tests).glob('results-*.txt')) if args.tests and Path(args.tests).exists() else []
    if results:
        for path in results:
            out.append(f'**Proxmox VE, {path.stem.removeprefix("results-")} runtime** (disposable VM):\n')
            out.append('\n'.join(re.sub(r'^PASS ', '- ✅ ', re.sub(r'^FAIL ', '- ❌ ', line)) for line in path.read_text().splitlines()) + '\n')
    else:
        out.append('No Proxmox VE integration results were attached to this release.\n')
    out.append(f'Full logs: {args.tests_url}\n')
    out.append('## Known limitations\n\nSee [docs/limitations.md](' + settings['project_url'] + '/blob/main/docs/limitations.md).\n')
    out.append('## Verify\n\nPackages are served from the signed APT repository. `RELEASE.json` is signed with the DCT release key '
               '(`dct-release-key.pem`, SHA-256 of DER `' + (ROOT / 'dct/keys/dct-release-key.sha256').read_text().strip() + '`); '
               '`SHA256SUMS` lists every asset.\n')
    print('\n'.join(out))


if __name__ == '__main__':
    main()
