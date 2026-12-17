#!/usr/bin/env python3
"""Hourly upstream synchronisation (run by .github/workflows/dct-sync.yml).

1. Mirror upstream's default branch to upstream-sync (fast-forward only).
2. Mirror every new upstream release, verified with upstream's pinned signing key, as an
   upstream-vX release for the Original channel. This never depends on DCT's own build.
3. For the newest upstream release DCT has not integrated: merge it into a candidate
   branch integration/vX with an ordinary three-way merge (never -X ours/theirs), check
   that every enhancement survived, bump dct/release.json, push, and start the
   integration tests with promotion. Conflicts or lost enhancements open an issue and
   leave main and the published packages untouched.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'dct/repo'))
import upstream  # noqa: E402

LABEL = 'dct-integration'
publish_needed = False


def git(*args, check=True, capture=True):
    result = subprocess.run(['git', '-C', str(ROOT), *args], text=True, capture_output=capture)
    if check and result.returncode:
        raise RuntimeError(f'git {" ".join(args)} failed:\n{result.stdout}{result.stderr}')
    return result.stdout.strip() if capture else ''


def gh(*args, check=True):
    # Always this repository: with an 'upstream' git remote, gh would otherwise pick the
    # upstream project as its default repository (and open issues or releases there).
    repository = os.environ.get('GITHUB_REPOSITORY') or 'palermostest25/DCT'
    env = dict(os.environ, GH_REPO=repository)
    result = subprocess.run(['gh', *args], text=True, capture_output=True, env=env)
    if check and result.returncode:
        raise RuntimeError(f'gh {" ".join(args)} failed:\n{result.stdout}{result.stderr}')
    return result


def version_key(value):
    return tuple(map(int, value.split('.')))


def issue(title, body, close=False):
    """Open or update one issue per title; close it when the problem is gone."""
    gh('label', 'create', LABEL, '--color', 'B60205', '--description', 'DCT automation needs attention', check=False)
    found = gh('issue', 'list', '--label', LABEL, '--state', 'open', '--search', f'"{title}" in:title', '--json', 'number,title').stdout
    existing = next((i['number'] for i in json.loads(found or '[]') if i['title'] == title), None)
    if close:
        if existing:
            gh('issue', 'close', str(existing), '--comment', body)
        return
    if existing:
        gh('issue', 'comment', str(existing), '--body', body)
    else:
        gh('issue', 'create', '--title', title, '--label', LABEL, '--body', body)
    print(f'Issue: {title}')


def mirror_branch():
    git('fetch', '--quiet', 'upstream', '--tags', '--force')
    git('fetch', '--quiet', 'origin', 'upstream-sync', check=False)
    remote = git('rev-parse', 'upstream/main')
    current = git('rev-parse', '--verify', '--quiet', 'origin/upstream-sync', check=False)
    if current and current != remote and subprocess.run(['git', '-C', str(ROOT), 'merge-base', '--is-ancestor', current, remote]).returncode:
        issue('Upstream history was rewritten', f'upstream/main ({remote}) does not contain upstream-sync ({current}). '
              'The mirror was not changed. Review upstream and reset upstream-sync deliberately.')
        return
    if current != remote:
        result = subprocess.run(['git', '-C', str(ROOT), 'push', 'origin', f'{remote}:refs/heads/upstream-sync'], text=True, capture_output=True)
        if result.returncode:
            workflow_permission(result.stderr, 'upstream-sync')
            return
        print(f'upstream-sync -> {remote[:12]}')


def workflow_permission(error, what):
    if 'workflow' in error:
        issue('Sync needs a token with workflow permission',
              f'Pushing {what} was refused because the upstream changes touch `.github/workflows`, which the default '
              'GITHUB_TOKEN may not change. Add a fine-grained personal access token for this repository with '
              '"Contents: read and write" and "Workflows: read and write" as the Actions secret `SYNC_TOKEN`.\n\n```\n' + error[-1500:] + '\n```')
    else:
        raise RuntimeError(error)


def mirror_releases(releases):
    global publish_needed
    existing = {r['tagName'] for r in json.loads(gh('release', 'list', '--limit', '1000', '--json', 'tagName').stdout)}
    for release in releases:
        tag = 'upstream-' + release['tag']
        if tag in existing:
            continue
        with tempfile.TemporaryDirectory() as folder:
            try:
                upstream.fetch(release['tag'], folder)
            except SystemExit as error:
                issue(f'Upstream {release["tag"]} could not be verified', f'The Original channel did not take {release["tag"]}: {error}')
                continue
            commit = git('rev-list', '-n1', release['tag'])
            notes = (f'Unmodified Dockers for PVE {release["version"]} by GDLev, mirrored for the DCT **Original** APT channel '
                     f'after verifying upstream\'s signature with the pinned upstream key.\n\nUpstream release: {release["url"]}\n\n'
                     'This is not an official upstream repository; DCT only redistributes the signed upstream packages.')
            files = [str(p) for p in Path(folder).iterdir() if p.name != 'release.json']
            gh('release', 'create', tag, '--target', commit, '--title', f'Upstream {release["version"]} (original, unmodified)',
               '--notes', notes, '--latest=false', *files)
            print(f'Mirrored {tag}')
            publish_needed = True


def integrate(releases):
    info = json.loads((ROOT / 'dct/release.json').read_text())
    newer = [r for r in releases if version_key(r['version']) > version_key(info['upstream'])]
    if not newer:
        print(f'DCT already integrates the newest upstream release ({info["upstream"]}).')
        return
    target = newer[-1]
    branch = f'integration/{target["tag"]}'
    main = git('rev-parse', 'origin/main')
    tag_commit = git('rev-list', '-n1', target['tag'])
    remote_branch = git('rev-parse', '--verify', '--quiet', f'origin/{branch}', check=False)
    if remote_branch:
        parents = git('rev-list', '--parents', '-n1', f'{remote_branch}~1', check=False).split()[1:]
        if parents == [main, tag_commit]:
            runs = json.loads(gh('run', 'list', '--workflow', 'dct-ci.yml', '--branch', branch, '--limit', '1', '--json', 'status,conclusion,url').stdout or '[]')
            if runs and runs[0]['status'] != 'completed':
                print(f'{branch}: tests are running ({runs[0]["url"]}).')
                return
            if runs and runs[0]['conclusion'] != 'success':
                issue(f'Upstream {target["tag"]} failed integration tests',
                      f'The candidate `{branch}` merged cleanly but failed testing: {runs[0]["url"]}\n\n'
                      'main and the published packages are unchanged; the Original channel already offers the upstream release. '
                      'Fix the candidate branch (or DCT on main) and the next sync retries.')
                return
    git('checkout', '--quiet', '-B', branch, 'origin/main')
    git('config', 'user.name', 'DCT sync'); git('config', 'user.email', 'dct-sync@users.noreply.github.com')
    merge = subprocess.run(['git', '-C', str(ROOT), 'merge', '--no-ff', '--no-edit', '-m', f'Integrate upstream {target["tag"]}', target['tag']],
                           text=True, capture_output=True)
    if merge.returncode:
        conflicts = git('diff', '--name-only', '--diff-filter=U', check=False).split()
        git('merge', '--abort', check=False)
        affected = subprocess.run([sys.executable, str(ROOT / 'dct/enhancements.py'), 'affected', *conflicts], text=True, capture_output=True).stdout.split()
        hints = subprocess.run([sys.executable, str(ROOT / 'dct/enhancements.py'), 'upstream', target['tag']], text=True, capture_output=True).stdout
        issue(f'Upstream {target["tag"]} needs manual integration',
              f'Merging upstream {target["tag"]} into main conflicts. Nothing was published; the last enhanced release stays '
              f'current and the Original channel already offers {target["version"]}.\n\n**Conflicting files**\n\n' +
              ''.join(f'- `{c}`\n' for c in conflicts) + '\n**Affected enhancements**: ' + (', '.join(f'`{a}`' for a in affected) or 'none') +
              ('\n\n**Upstream may now provide**\n\n' + hints if hints else '') +
              f'\n\nResolve locally:\n\n```bash\ngit fetch upstream --tags\ngit checkout -B {branch} origin/main\n'
              f'git merge {target["tag"]}\n# resolve, then\npython3 dct/enhancements.py verify\n```\nThen update `dct/release.json` and push to main.')
        return
    hints = subprocess.run([sys.executable, str(ROOT / 'dct/enhancements.py'), 'upstream', target['tag']], text=True, capture_output=True).stdout
    info.update(upstream=target['version'], upstream_tag=target['tag'], revision=1)
    (ROOT / 'dct/release.json').write_text(json.dumps(info, indent=2) + '\n')
    verify = subprocess.run([sys.executable, str(ROOT / 'dct/enhancements.py'), 'verify'], text=True, capture_output=True)
    if verify.returncode:
        issue(f'Upstream {target["tag"]} removed a DCT enhancement',
              f'The merge was clean, but these enhancements are missing afterwards, so it was not published:\n\n```\n{verify.stdout}\n```' +
              (f'\n\nUpstream may now provide them:\n\n{hints}' if hints else ''))
        return
    git('commit', '--quiet', '-am', f'Release DCT {target["version"]}+dct1 on upstream {target["tag"]}')
    push = subprocess.run(['git', '-C', str(ROOT), 'push', '--force', 'origin', f'HEAD:refs/heads/{branch}'], text=True, capture_output=True)
    if push.returncode:
        workflow_permission(push.stderr, branch)
        return
    gh('workflow', 'run', 'dct-ci.yml', '--ref', branch, '-f', 'promote=true')
    print(f'{branch}: merged cleanly, enhancements present, integration tests started.' + (f'\nNote:\n{hints}' if hints else ''))
    for title in (f'Upstream {target["tag"]} needs manual integration',):
        issue(title, 'Resolved: the merge is clean now.', close=True)


def main():
    mirror_branch()
    releases = upstream.releases()
    mirror_releases(releases)
    integrate(releases)
    if publish_needed:
        gh('workflow', 'run', 'dct-publish.yml', '--ref', 'main')


if __name__ == '__main__':
    main()
