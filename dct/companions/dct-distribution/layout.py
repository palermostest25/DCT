#!/usr/bin/env python3
"""Lay out the dct-distribution package: layout.py ROOT VERSION SETTINGS_JSON."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

here = Path(__file__).resolve().parent
import os
keys = Path(os.environ.get('DCT_KEYS') or here.parents[1] / 'keys')
upstream_keys = here.parents[1] / 'keys'
root, version, config = Path(sys.argv[1]), sys.argv[2], json.loads(sys.argv[3])


def put(relative, content=None, source=None, mode=0o644):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if source:
        shutil.copyfile(source, path)
    else:
        path.write_text(content) if isinstance(content, str) else path.write_bytes(content)
    path.chmod(mode)


put('usr/sbin/dct-distribution', source=here / 'lib/dct_distribution.py', mode=0o755)
put('usr/share/perl5/PVE/API2/DCTDistribution.pm', source=here / 'perl/DCTDistribution.pm')
put('usr/share/dct/defaults.json', json.dumps({k: config[k] for k in ('repository', 'site', 'origin_host', 'project_url', 'upstream_releases')}, indent=2) + '\n')
for name in ('upstream-release-key.pem', 'upstream-release-key.sha256'):
    put('usr/share/dct/keys/' + name, source=upstream_keys / name)
for name in ('dct-release-key.pem', 'dct-release-key.sha256'):
    put('usr/share/dct/keys/' + name, source=keys / name)
put('usr/share/dct/apt.conf', source=here / 'apt/79dct-distribution')
keyring = subprocess.run(['gpg', '--dearmor'], input=(keys / 'dct-archive-keyring.asc').read_bytes(), capture_output=True, check=True).stdout
put('usr/share/keyrings/dct-archive-keyring.gpg', keyring)
for name in ('control', 'postinst', 'prerm', 'postrm'):
    put('DEBIAN/' + name, source=here / 'debian' / name, mode=0o644 if name == 'control' else 0o755)
