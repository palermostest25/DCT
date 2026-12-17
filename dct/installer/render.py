#!/usr/bin/env python3
"""Render dct/installer/install.sh from install.sh.in with this repository's site and key."""
import base64
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'packaging'))
import build  # noqa: E402

here = Path(__file__).resolve().parent
keys = build.key_file('x').parent
keyring = subprocess.run(['gpg', '--dearmor'], input=(keys / 'dct-archive-keyring.asc').read_bytes(), capture_output=True, check=True).stdout
fingerprint = subprocess.run(['gpg', '--show-keys', '--with-colons'], input=keyring, capture_output=True, check=True).stdout.decode()
fingerprint = next(line.split(':')[9] for line in fingerprint.splitlines() if line.startswith('fpr'))
encoded = base64.encodebytes(keyring).decode().strip()
text = (here / 'install.sh.in').read_text().replace('@SITE@', build.settings()['site']).replace('@FINGERPRINT@', fingerprint).replace('@KEYRING_BASE64@', encoded)
output = Path(sys.argv[1]) if len(sys.argv) > 1 else here / 'install.sh'
output.write_text(text)
output.chmod(0o755)
