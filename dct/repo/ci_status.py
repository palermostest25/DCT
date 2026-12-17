#!/usr/bin/env python3
"""Collect real CI facts for the status page from the GitHub API (no fabricated results)."""
import json
import os
from pathlib import Path
import sys
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'dct/repo'))
import upstream  # noqa: E402

REPOSITORY = os.environ.get('GITHUB_REPOSITORY', 'palermostest25/DCT')


def runs(workflow, **filters):
    query = '&'.join(f'{k}={v}' for k, v in filters.items())
    try:
        return upstream.api(f'repos/{REPOSITORY}/actions/workflows/{workflow}/runs?per_page=20&{query}').get('workflow_runs', [])
    except urllib.error.HTTPError as error:
        if error.code == 404:  # workflow not created yet
            return []
        raise
    return upstream.api(f'repos/{REPOSITORY}/actions/workflows/{workflow}/runs?per_page=20&{query}').get('workflow_runs', [])


def last(workflow, conclusion='success'):
    for run in runs(workflow, status='completed'):
        if conclusion is None or run['conclusion'] == conclusion:
            return {'time': run['updated_at'], 'url': run['html_url'], 'conclusion': run['conclusion'], 'branch': run['head_branch']}
    return None


def main():
    latest = upstream.releases()
    issues = upstream.api(f'repos/{REPOSITORY}/issues?state=open&labels=dct-integration&per_page=20')
    release = json.loads((ROOT / 'dct/release.json').read_text())
    import ast, re
    table = re.search(r'PVE_MINIMUMS = (\{.*\})', (ROOT / 'scripts/dctlib/requirements.py').read_text()).group(1)
    supported = [f'{a}.{b} (pve-manager >= {".".join(map(str, m))})' for (a, b), m in sorted(ast.literal_eval(table).items())]
    status = {
        'supported_pve': supported,
        'upstream_latest': latest[-1]['version'] if latest else None,
        'upstream_latest_prerelease': latest[-1]['prerelease'] if latest else None,
        'integrated_upstream': release['upstream'],
        'last_sync': last('dct-sync.yml'),
        'last_sync_attempt': last('dct-sync.yml', None),
        'last_integration_test': last('dct-ci.yml'),
        'last_integration_test_attempt': last('dct-ci.yml', None),
        'awaiting_fixes': [{'title': i['title'], 'url': i['html_url']} for i in issues],
    }
    print(json.dumps(status, indent=2))


if __name__ == '__main__':
    main()
