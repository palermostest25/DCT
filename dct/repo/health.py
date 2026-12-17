#!/usr/bin/env python3
"""Check the live DCT APT repository and automation. Exit 1 on any problem."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'dct/packaging'))
sys.path.insert(0, str(ROOT / 'dct/repo'))
import build  # noqa: E402
import upstream  # noqa: E402

SITE = build.settings()['site']
problems = []


def get(path):
    with urllib.request.urlopen(SITE + '/' + path, timeout=60) as response:
        return response.read()


def check(name, function):
    try:
        detail = function()
        print(f'ok    {name}' + (f': {detail}' if detail else ''))
    except Exception as error:  # report every failure, keep checking
        problems.append(name)
        print(f'FAIL  {name}: {error}')


def suite(name):
    def run():
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            keyring = folder / 'keyring.gpg'
            keyring.write_bytes(subprocess.run(['gpg', '--dearmor'], input=(ROOT / 'dct/keys/dct-archive-keyring.asc').read_bytes(),
                                               capture_output=True, check=True).stdout)
            (folder / 'InRelease').write_bytes(get(f'apt/dists/{name}/InRelease'))
            verified = subprocess.run(['gpgv', '--keyring', str(keyring), '--output', str(folder / 'Release'), str(folder / 'InRelease')],
                                      capture_output=True, text=True)
            if verified.returncode:
                raise ValueError('InRelease signature invalid: ' + verified.stderr.strip()[-300:])
            release = (folder / 'Release').read_text()
            hashes = {name: digest for digest, _, name in re.findall(r'^ ([0-9a-f]{64})\s+(\d+) (\S+)$', release, re.M)}
            index = 'main/binary-amd64/Packages.gz'
            data = get(f'apt/dists/{name}/{index}')
            if hashlib.sha256(data).hexdigest() != hashes.get(index):
                raise ValueError(f'{index} does not match Release')
            packages = gzip.decompress(data).decode()
            count = 0
            for stanza in packages.strip().split('\n\n'):
                if not stanza.strip():
                    continue
                fields = dict(re.findall(r'^([\w-]+): (.*)$', stanza, re.M))
                if hashlib.sha256(get('apt/' + fields['Filename'])).hexdigest() != fields['SHA256']:
                    raise ValueError(f'{fields["Filename"]} does not match its index')
                count += 1
            return f'{count} packages verified'
    return run


def installer():
    with tempfile.TemporaryDirectory() as folder:
        expected = Path(folder) / 'install.sh'
        subprocess.run([sys.executable, str(ROOT / 'dct/installer/render.py'), str(expected)], check=True)
        if get('install.sh') != expected.read_bytes():
            raise ValueError('published install.sh differs from dct/installer/install.sh.in on main')


def automation():
    status = json.loads(get('status.json'))
    generated = time.mktime(time.strptime(status['generated'][:19], '%Y-%m-%dT%H:%M:%S'))
    if time.time() - generated > 36 * 3600:
        raise ValueError(f'status.json is older than 36 hours ({status["generated"]})')
    repository = os.environ.get('GITHUB_REPOSITORY', 'palermostest25/DCT')
    runs = upstream.api(f'repos/{repository}/actions/workflows/dct-sync.yml/runs?status=success&per_page=1')['workflow_runs']
    if not runs:
        raise ValueError('no successful upstream sync yet')
    age = time.time() - time.mktime(time.strptime(runs[0]['updated_at'], '%Y-%m-%dT%H:%M:%SZ'))
    if age > 6 * 3600:
        raise ValueError(f'last successful upstream sync was {age / 3600:.1f} hours ago')
    return f'last sync {age / 60:.0f} minutes ago'


for name in ('enhanced', 'original', 'experimental'):
    check(f'{name} suite', suite(name))
check('installer', installer)
check('automation', automation)
sys.exit(1 if problems else 0)
