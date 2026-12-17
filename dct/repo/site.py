#!/usr/bin/env python3
"""Build the DCT APT repository and project site from released packages.

GitHub Releases are the source of truth: every package that was ever released is
downloaded into --input and the whole repository is regenerated, so publication is
consistent and repeatable. Nothing is ever rebuilt here; packages are only indexed.

  --input DIR      one sub-directory per GitHub release, holding its assets and a
                   release.json written by the workflow ({"tagName", "isPrerelease"}).
  --output DIR     site root (deployed to GitHub Pages).
  --previous URL   live site; refuse to change or drop any published package.
  --gpg-key FPR    key in $GNUPGHOME used for InRelease and Release.gpg.
"""
import argparse
import os
import datetime
import email.utils
import gzip
import hashlib
import json
import lzma
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
KEYS = ROOT / 'dct/keys'
ARCHIVE_KEYS = Path(os.environ.get('DCT_KEYS') or KEYS)
SUITES = {
    'enhanced': ('DCT Enhanced', 'Enhanced DCT distribution of Dockers for PVE: upstream plus tested DCT enhancements.'),
    'original': ('DCT Original (unofficial mirror)', 'Unmodified upstream Dockers for PVE packages, signature-verified and '
                 'mirrored by DCT. Not an official upstream repository.'),
    'experimental': ('DCT Experimental', 'Opt-in DCT builds that have not completed production-readiness testing.'),
}
ARCHITECTURES = ['amd64']
UPSTREAM_PACKAGE = 'proxmox-betterdockers'


def sha256(path):
    with open(path, 'rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def field(deb, name):
    return subprocess.run(['dpkg-deb', '-f', str(deb), name], capture_output=True, text=True, check=True).stdout.strip()


def checksums(folder):
    sums = folder / 'SHA256SUMS'
    if not sums.exists():
        raise SystemExit(f'{folder.name}: SHA256SUMS missing')
    result = {}
    for line in sums.read_text().splitlines():
        digest, name = line.split(None, 1)
        result[name.lstrip('*')] = digest
    return result


def verify_upstream(folder, deb):
    key = KEYS / 'upstream-release-key.pem'
    subprocess.run(['openssl', 'dgst', '-sha256', '-verify', str(key), '-signature', str(folder / 'RELEASE.sig'),
                    str(folder / 'RELEASE.json')], check=True, capture_output=True)
    metadata = json.loads((folder / 'RELEASE.json').read_text())
    if metadata['artifacts'].get(deb.name) != sha256(deb):
        raise SystemExit(f'{deb.name}: not the signed upstream package')
    return metadata


def collect(input_dir):
    """Return {suite: [deb paths]} plus metadata for the status page."""
    suites = {name: [] for name in SUITES}
    companions = []
    releases = []
    for folder in sorted(p for p in input_dir.iterdir() if p.is_dir()):
        info = json.loads((folder / 'release.json').read_text())
        tag = info['tagName']
        sums = checksums(folder)
        debs = sorted(folder.glob('*.deb'))
        for deb in debs:
            if sums.get(deb.name) != sha256(deb):
                raise SystemExit(f'{tag}/{deb.name}: checksum differs from SHA256SUMS')
        if tag.startswith('upstream-v'):
            for deb in debs:
                verify_upstream(folder, deb)
                if '+' in field(deb, 'Version'):
                    raise SystemExit(f'{tag}/{deb.name}: original channel only takes unmodified upstream versions')
                suites['original'].append(deb)
            releases.append({'tag': tag, 'channel': 'original', 'version': tag.removeprefix('upstream-v'),
                             'published': info.get('publishedAt')})
            (folder / '.kind').write_text('original')
            continue
        channel = 'experimental' if info.get('isPrerelease') else 'enhanced'
        for deb in debs:
            package = field(deb, 'Package')
            if package == UPSTREAM_PACKAGE:
                suites[channel].append(deb)
            else:
                companions.append(deb)
        releases.append({'tag': tag, 'channel': channel, 'version': tag.removeprefix('v'), 'published': info.get('publishedAt')})
    # Companion packages are channel-independent: every suite carries them so switching keeps them updated.
    # Experimental companions stay in the experimental suite.
    for deb in companions:
        experimental = '~exp' in field(deb, 'Version')
        for suite in (['experimental'] if experimental else list(SUITES)):
            suites[suite].append(deb)
    return suites, releases


def pool_path(deb):
    package = field(deb, 'Package')
    prefix = package[:4] if package.startswith('lib') else package[0]
    return Path('pool/main') / prefix / package / deb.name


def write_compressed(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    with gzip.GzipFile(path.with_name(path.name + '.gz'), 'wb', mtime=0) as handle:
        handle.write(data)
    path.with_name(path.name + '.xz').write_bytes(lzma.compress(data))


def by_hash(path):
    # APT fetches by the strongest hash in Release (SHA512), so publish both.
    data = path.read_bytes()
    for name in ('SHA256', 'SHA512'):
        directory = path.parent / 'by-hash' / name
        directory.mkdir(parents=True, exist_ok=True)
        (directory / hashlib.new(name.lower(), data).hexdigest()).write_bytes(data)


def build(args):
    input_dir, output = Path(args.input), Path(args.output)
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    apt = output / 'apt'
    suites, releases = collect(input_dir)
    placed = {}
    for suite, debs in suites.items():
        for deb in debs:
            target = apt / pool_path(deb)
            if target.exists():
                if sha256(target) != sha256(deb):
                    raise SystemExit(f'{target.name}: two different packages share one file name')
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(deb, target)
            placed[target.name] = target
    now = datetime.datetime.now(datetime.timezone.utc)
    for suite, (label, description) in SUITES.items():
        files = sorted({str(pool_path(deb)) for deb in debs_unique(suites[suite])})
        for arch in ARCHITECTURES:
            packages = b''.join(subprocess.run(['apt-ftparchive', '--md5=no', '--sha1=no', 'packages', name], cwd=apt,
                                               capture_output=True, check=True).stdout for name in files)
            index = apt / 'dists' / suite / 'main' / f'binary-{arch}' / 'Packages'
            write_compressed(index, packages)
            (index.parent / 'Release').write_text(f'Archive: {suite}\nOrigin: DCT\nLabel: {label}\nComponent: main\nArchitecture: {arch}\n')
        release = subprocess.run([
            'apt-ftparchive', '--md5=no', '--sha1=no',
            '-o', 'APT::FTPArchive::Release::Origin=DCT',
            '-o', f'APT::FTPArchive::Release::Label={label}',
            '-o', f'APT::FTPArchive::Release::Suite={suite}',
            '-o', f'APT::FTPArchive::Release::Codename={suite}',
            '-o', 'APT::FTPArchive::Release::Architectures=' + ' '.join(ARCHITECTURES),
            '-o', 'APT::FTPArchive::Release::Components=main',
            '-o', f'APT::FTPArchive::Release::Description={description}',
            '-o', 'APT::FTPArchive::Release::Acquire-By-Hash=yes',
            'release', '.'], cwd=apt / 'dists' / suite, capture_output=True, check=True, text=True).stdout
        release = re.sub(r'^Date: .*$', 'Date: ' + email.utils.format_datetime(now, usegmt=True), release, flags=re.M)
        release_path = apt / 'dists' / suite / 'Release'
        release_path.write_text(release)
        # by-hash copies after Release, so the listing only names the canonical indexes.
        for arch in ARCHITECTURES:
            index = apt / 'dists' / suite / 'main' / f'binary-{arch}' / 'Packages'
            for item in (index, index.with_name('Packages.gz'), index.with_name('Packages.xz')):
                by_hash(item)
        if args.gpg_key:
            sign = ['gpg', '--batch', '--yes', '--pinentry-mode', 'loopback', '--passphrase', '', '--local-user', args.gpg_key, '--digest-algo', 'SHA512']
            subprocess.run([*sign, '--clearsign', '--output', str(release_path.with_name('InRelease')), str(release_path)], check=True)
            subprocess.run([*sign, '--armor', '--detach-sign', '--output', str(release_path.with_name('Release.gpg')), str(release_path)], check=True)
    # Signed upstream metadata for the Original channel hook (dct-distribution apt-stage).
    for folder in sorted(p for p in input_dir.iterdir() if (p / '.kind').exists()):
        version = folder.name.removeprefix('upstream-v')
        target = output / 'metadata' / UPSTREAM_PACKAGE / version
        target.mkdir(parents=True, exist_ok=True)
        for name in ('RELEASE.json', 'RELEASE.sig'):
            shutil.copyfile(folder / name, target / name)
    # Public keys and the installer.
    shutil.copyfile(ARCHIVE_KEYS / 'dct-archive-keyring.asc', output / 'dct-archive-keyring.asc')
    shutil.copyfile(apt_keyring(), output / 'dct-archive-keyring.gpg')
    subprocess.run([sys.executable, str(ROOT / 'dct/installer/render.py'), str(output / 'install.sh')], check=True)
    for name in ('index.html', 'status.css', 'status.js', 'logo.svg'):
        source = ROOT / 'dct/repo/www' / name
        if source.exists():
            shutil.copyfile(source, output / name)
    (output / '.nojekyll').write_text('')
    status = {
        'generated': now.isoformat(timespec='seconds'),
        'channels': {suite: latest(suites[suite]) for suite in SUITES},
        'releases': sorted(releases, key=lambda r: r.get('published') or '', reverse=True)[:30],
        'packages': {suite: sorted({f'{field(d, "Package")} {field(d, "Version")}' for d in suites[suite]}) for suite in SUITES},
    }
    if args.status and Path(args.status).exists():
        status.update(json.loads(Path(args.status).read_text()))
    (output / 'status.json').write_text(json.dumps(status, indent=2) + '\n')
    if args.previous:
        check_previous(args.previous, apt)
    print('Site built:', ', '.join(f'{s}={len(set(map(str, suites[s])))}' for s in SUITES))


def debs_unique(debs):
    seen, result = set(), []
    for deb in debs:
        if deb.name not in seen:
            seen.add(deb.name)
            result.append(deb)
    return result


def latest(debs):
    best = {}
    for deb in debs:
        package, version = field(deb, 'Package'), field(deb, 'Version')
        if package not in best or subprocess.run(['dpkg', '--compare-versions', version, 'gt', best[package]]).returncode == 0:
            best[package] = version
    return best


def apt_keyring():
    target = Path(tempfile.mkdtemp()) / 'keyring.gpg'
    target.write_bytes(subprocess.run(['gpg', '--dearmor'], input=(ARCHIVE_KEYS / 'dct-archive-keyring.asc').read_bytes(),
                                      capture_output=True, check=True).stdout)
    return target


def parse_packages(text):
    result = {}
    for stanza in text.strip().split('\n\n'):
        fields = dict(re.findall(r'^([\w-]+): (.*)$', stanza, re.M))
        if 'Package' in fields:
            result[(fields['Package'], fields['Version'])] = fields.get('SHA256')
    return result


def check_previous(url, apt):
    """Published packages are immutable and never silently dropped."""
    problems = []
    for suite in SUITES:
        for arch in ARCHITECTURES:
            remote = f'{url.rstrip("/")}/apt/dists/{suite}/main/binary-{arch}/Packages'
            try:
                with urllib.request.urlopen(remote, timeout=30) as response:
                    old = parse_packages(response.read().decode())
            except urllib.error.HTTPError as error:
                if error.code == 404:
                    continue
                raise
            new = parse_packages((apt / 'dists' / suite / 'main' / f'binary-{arch}' / 'Packages').read_text())
            for key, digest in old.items():
                if key not in new:
                    problems.append(f'{suite}: {key[0]} {key[1]} would be removed')
                elif new[key] != digest:
                    problems.append(f'{suite}: {key[0]} {key[1]} would change content')
    if problems:
        raise SystemExit('Refusing to publish:\n  ' + '\n  '.join(problems))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--input', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--previous')
    parser.add_argument('--gpg-key')
    parser.add_argument('--status')
    build(parser.parse_args())


if __name__ == '__main__':
    main()
