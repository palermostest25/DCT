#!/usr/bin/env python3
"""Enhancement manifest checks.

  enhancements.py verify                 every enhancement is present in the working tree
  enhancements.py affected FILE...       which enhancements touch these files (conflict reports)
  enhancements.py upstream REF           enhancements that upstream REF may now implement
  enhancements.py markdown               table for documentation and release notes
"""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / 'dct/enhancements.json').read_text())['enhancements']


def verify():
    failures = []
    for item in MANIFEST:
        for path, needle in item['verify']:
            target = ROOT / path
            if not target.exists() or needle not in target.read_text():
                failures.append(f"{item['name']}: '{needle}' missing from {path}")
    for line in failures:
        print('MISSING ' + line)
    if failures:
        return 1
    print(f'All {len(MANIFEST)} enhancements present.')
    return 0


def affected(files):
    hits = [item['name'] for item in MANIFEST if any(f == p or f.startswith(p.rstrip('/') + '/') for f in files for p in item['files'])]
    print('\n'.join(hits))
    return 0


def upstream(ref):
    for item in MANIFEST:
        for path, needle in item.get('upstream_equivalent', []):
            shown = subprocess.run(['git', '-C', str(ROOT), 'show', f'{ref}:{path}'], capture_output=True, text=True)
            if shown.returncode == 0 and needle in shown.stdout:
                print(f"{item['name']}: upstream {ref} contains '{needle}' in {path}; check whether it now provides this feature.")
    return 0


def markdown():
    print('| Enhancement | Purpose | Upstream status |\n| --- | --- | --- |')
    for item in MANIFEST:
        status = 'accepted upstream' if item['accepted_upstream'] else ('experimental' if item.get('experimental') else 'DCT only')
        print(f"| `{item['name']}` | {item['purpose']} | {status} |")
    return 0


if __name__ == '__main__':
    command = sys.argv[1] if len(sys.argv) > 1 else ''
    if command == 'verify':
        sys.exit(verify())
    if command == 'affected':
        sys.exit(affected(sys.argv[2:]))
    if command == 'upstream' and len(sys.argv) == 3:
        sys.exit(upstream(sys.argv[2]))
    if command == 'markdown':
        sys.exit(markdown())
    raise SystemExit(__doc__)
