#!/usr/bin/env python3
"""Build DCT packages.

  build.py enhanced --out DIR [--experimental N]
      Run upstream's packaging/build-deb.sh and build-release.sh unchanged, then adapt
      the package for APT delivery (version, maintainer, Pre-Depends, preinst). The
      result is an unsigned staging tree; nothing here needs a secret.

  build.py sign --stage DIR --key KEY --out DIR
      Check the staged payload against the source archive, write DCT-signed release
      metadata into /opt/betterdocker and build the final .deb. Runs in the protected
      release job with only the metadata key.

  build.py companion NAME --version V --out DIR
      Build dct-distribution or dct-microvm.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
DCT = ROOT / 'dct'
PACKAGE = 'proxmox-betterdockers'
INSTALLED = ('assets', 'frontend', 'backend', 'scripts', 'systemd', 'install.sh', 'start.sh')


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def file_sha256(path):
    with open(path, 'rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def settings():
    """Repository identity; forks get their own URLs from GITHUB_REPOSITORY."""
    repository = os.environ.get('GITHUB_REPOSITORY') or 'palermostest25/DCT'
    owner, name = repository.split('/')
    # Integration tests point everything at a local site signed with throwaway keys.
    site = os.environ.get('DCT_SITE') or f'https://{owner.lower()}.github.io/{name}'
    host = re.sub(r'^\w+://([^/:]+).*$', r'\1', site)
    return {'repository': site + '/apt', 'site': site, 'origin_host': host,
            'project_url': f'https://github.com/{repository}',
            'upstream_releases': 'https://github.com/GDLev/Dockers-for-PVE/releases',
            'maintainer': f'DCT maintainers <{owner.lower()}@users.noreply.github.com>'}


def key_file(name):
    """Public key files; DCT_KEYS points at a directory of throwaway test keys."""
    return Path(os.environ.get('DCT_KEYS') or DCT / 'keys') / name


def release_info():
    info = json.loads((DCT / 'release.json').read_text())
    declared = re.search(r"VERSION = '([^']+)'", (ROOT / 'scripts/dctlib/version.py').read_text()).group(1)
    if declared != info['upstream']:
        raise SystemExit(f'dct/release.json names upstream {info["upstream"]} but the source is {declared}')
    return info


def debian_version(experimental=None):
    info = release_info()
    version = f'{info["upstream"]}+dct{info["revision"]}'
    return version + (f'~exp{experimental}' if experimental else '')


def run(args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def control_set(text, field, value):
    pattern = re.compile(rf'^{field}:.*(?:\n[ \t].*)*$', re.M)
    line = f'{field}: {value}'
    return pattern.sub(line, text) if pattern.search(text) else text.rstrip('\n') + '\n' + line + '\n'


ENHANCED_PREINST = '''#!/bin/sh
# DCT enhanced build. APT authenticates this package (signed InRelease -> Packages ->
# package checksum). The payload carries DCT-signed release metadata that the
# postinst verifies with scripts/release.py before any integration step runs.
set -eu
case "$1" in
    install|upgrade)
        key=/etc/betterdocker/trusted-keys.d/dct.pem
        test -f "$key" && test -f /etc/betterdocker/release-key.pem || {
            echo 'DCT release trust is missing. Install dct-distribution first: apt install dct-distribution' >&2
            exit 1
        } ;;
esac
'''


def enhanced(args):
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    version = debian_version(args.experimental)
    upstream = release_info()['upstream']
    with tempfile.TemporaryDirectory(prefix='dct-build-') as folder:
        folder = Path(folder)
        run(['bash', str(ROOT / 'packaging/build-deb.sh'), str(folder)])
        run(['bash', str(ROOT / 'packaging/build-release.sh'), str(folder)])
        stage = out / 'stage'
        if stage.exists():
            shutil.rmtree(stage)
        run(['dpkg-deb', '-R', str(folder / f'{PACKAGE}_{upstream}_all.deb'), str(stage)])
        shutil.copy2(folder / f'betterdockers-{upstream}.tar.gz', out / f'dct-source-{version}.tar.gz')
    control_path = stage / 'DEBIAN/control'
    control = control_path.read_text()
    config = settings()
    control = control_set(control, 'Version', version)
    control = control_set(control, 'Maintainer', config['maintainer'])
    control = control_set(control, 'Pre-Depends', 'dct-distribution')
    control = control_set(control, 'Homepage', config['project_url'])
    control = re.sub(r'^Description: (.*)$', lambda m: 'Description: ' + m.group(1) + ' (DCT enhanced build)\n'
                     ' Dockers for PVE by GDLev and contributors, built by the independent DCT\n'
                     ' distribution with its tested enhancements: native APT updates, distribution\n'
                     ' switching and optional microVM runtimes. Upstream: ' + upstream + '.', control, flags=re.M)
    control_path.write_text(control)
    (stage / 'DEBIAN/preinst').write_text(ENHANCED_PREINST)
    (stage / 'DEBIAN/preinst').chmod(0o755)
    copyright_path = stage / 'usr/share/doc' / PACKAGE / 'copyright'
    copyright_path.write_text('DCT enhanced build of Dockers for PVE.\nDCT changes: ' + config['project_url'] +
                              '\nUpstream: https://github.com/GDLev/Dockers-for-PVE\n\n' + copyright_path.read_text())
    (out / 'build-info.json').write_text(json.dumps({
        'package': PACKAGE, 'version': version, 'upstream': upstream, 'experimental': args.experimental,
        'commit': subprocess.run(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip(),
        'source_archive': f'dct-source-{version}.tar.gz',
    }, indent=2) + '\n')
    print(f'Staged {PACKAGE} {version} in {stage}')


def archive_tree(path, prefix):
    result = {}
    with tarfile.open(path) as archive:
        for member in archive:
            if member.isfile():
                result[str(Path(member.name).relative_to(prefix))] = sha256(archive.extractfile(member).read())
            elif not member.isdir():
                raise ValueError('Source archive contains a special file: ' + member.name)
    return result


def stage_tree(root):
    result = {}
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise ValueError('Payload contains a symbolic link: ' + str(path))
        if path.is_file() and path.name not in ('.release.json', '.release.sig'):
            result[str(path.relative_to(root))] = file_sha256(path)
    return result


def sign(args):
    stage_dir, out = Path(args.stage).resolve(), Path(args.out).resolve()
    key = Path(args.key).resolve()
    if key.is_relative_to(ROOT):
        raise SystemExit('Private signing key must be outside the repository')
    info = json.loads((stage_dir / 'build-info.json').read_text())
    version, upstream = info['version'], info['upstream']
    stage = stage_dir / 'stage'
    source_archive = stage_dir / info['source_archive']
    source = archive_tree(source_archive, f'betterdockers-{upstream}')
    payload = stage_tree(stage / 'opt/betterdocker')
    expected = {name: sha for name, sha in source.items() if name.split('/')[0] in INSTALLED}
    if payload != expected:
        missing = sorted(set(expected) ^ set(payload))[:10]
        raise SystemExit('Package payload differs from the source archive: ' + ', '.join(missing))
    if re.search(r"VERSION = '([^']+)'", (stage / 'opt/betterdocker/scripts/dctlib/version.py').read_text()).group(1) != upstream:
        raise SystemExit('Payload version differs from build information')
    metadata = {'format': 1, 'version': upstream, 'source': source,
                'artifacts': {info['source_archive']: file_sha256(source_archive)},
                'downstream': {'name': 'dct', 'revision': int(re.search(r'\+dct(\d+)', version).group(1)),
                               'debian_version': version, 'commit': info['commit']}}
    if info.get('experimental'):
        metadata['downstream']['experimental'] = info['experimental']
    raw = json.dumps(metadata, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    out.mkdir(parents=True, exist_ok=True)
    manifest = stage / 'opt/betterdocker/.release.json'
    manifest.write_bytes(raw)
    run(['openssl', 'dgst', '-sha256', '-sign', str(key), '-out', str(stage / 'opt/betterdocker/.release.sig'), str(manifest)])
    for name in ('.release.json', '.release.sig'):
        (stage / 'opt/betterdocker' / name).chmod(0o644)
    shutil.copy2(manifest, out / 'RELEASE.json')
    shutil.copy2(stage / 'opt/betterdocker/.release.sig', out / 'RELEASE.sig')
    deb = out / f'{PACKAGE}_{version}_all.deb'
    build_deb(stage, deb)
    if source_archive.parent != out:
        shutil.copy2(source_archive, out / source_archive.name)
    print(f'Signed {deb.name}')


def normalise(root):
    for path in [root, *root.rglob('*')]:
        if path.is_dir():
            path.chmod(0o755)
        elif path.stat().st_mode & 0o111:
            path.chmod(0o755)
        else:
            path.chmod(0o644)


def build_deb(root, output):
    normalise(root)
    epoch = os.environ.get('SOURCE_DATE_EPOCH') or subprocess.run(['git', '-C', str(ROOT), 'log', '-1', '--format=%ct'],
                                                                   capture_output=True, text=True).stdout.strip() or '0'
    run(['dpkg-deb', '--root-owner-group', '-Zxz', '--build', str(root), str(output)],
        env=dict(os.environ, SOURCE_DATE_EPOCH=epoch))


def companion(args):
    name, version, out = args.name, args.version, Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    source = DCT / 'companions' / name
    config = settings()
    with tempfile.TemporaryDirectory(prefix='dct-companion-') as folder:
        root = Path(folder)
        builder = source / 'layout.py'
        run([sys.executable, str(builder), str(root), version, json.dumps(config)], cwd=source)
        (root / 'usr/share/doc' / name).mkdir(parents=True, exist_ok=True)
        (root / 'usr/share/doc' / name / 'copyright').write_text(
            f'{name}: part of the DCT distribution of Dockers for PVE\n{config["project_url"]}\n'
            'Licensed under the GNU Affero General Public License, version 3 or later.\n\n' + (ROOT / 'LICENSE').read_text())
        control = (root / 'DEBIAN/control').read_text()
        control = control.replace('@VERSION@', version).replace('@MAINTAINER@', config['maintainer']).replace('@HOMEPAGE@', config['project_url'])
        (root / 'DEBIAN/control').write_text(control)
        arch = re.search(r'^Architecture: (\S+)', control, re.M).group(1)
        build_deb(root, out / f'{name}_{version}_{arch}.deb')
    print(f'Built {name} {version}')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('enhanced'); p.add_argument('--out', required=True); p.add_argument('--experimental', type=int)
    p = sub.add_parser('sign'); p.add_argument('--stage', required=True); p.add_argument('--key', required=True); p.add_argument('--out', required=True)
    p = sub.add_parser('companion'); p.add_argument('name', choices=('dct-distribution', 'dct-microvm'))
    p.add_argument('--version', required=True); p.add_argument('--out', required=True)
    p = sub.add_parser('version'); p.add_argument('--experimental', type=int)
    args = parser.parse_args()
    if args.command == 'version':
        print(debian_version(args.experimental))
    else:
        globals()[args.command](args)


if __name__ == '__main__':
    main()
