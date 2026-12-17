#!/usr/bin/env python3
"""Lay out the dct-microvm package: layout.py ROOT VERSION SETTINGS_JSON."""
from pathlib import Path
import shutil
import sys

here = Path(__file__).resolve().parent
root = Path(sys.argv[1])
for relative, source, mode in (('usr/sbin/dct-microvm', 'dct-microvm', 0o755), ('usr/share/dct-microvm/kata.json', 'kata.json', 0o644),
                               ('DEBIAN/control', 'debian/control', 0o644), ('DEBIAN/postinst', 'debian/postinst', 0o755),
                               ('DEBIAN/prerm', 'debian/prerm', 0o755), ('DEBIAN/postrm', 'debian/postrm', 0o755)):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(here / source, path)
    path.chmod(mode)
