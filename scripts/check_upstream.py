#!/usr/bin/env python3
"""Report drift between this port's ``skills/`` and upstream pstack.

Reads the repo-root ``UPSTREAM`` pin file, asks the GitHub API what changed
under ``pstack/skills/`` since the pinned commit, and prints a classified
drift report. The default output is Markdown shaped to be the body of the
``upstream-sync`` issue that ``.github/workflows/upstream-check.yml`` files;
``--json-out`` also writes the same report as JSON.

Drift is upstream-side: every local file is an adaptation, so we diff the
upstream tree at the pin against the upstream tree at head and annotate it
with what the local ``skills/`` inventory carries. Auth is optional: set
``GITHUB_TOKEN`` or ``GH_TOKEN`` when the 60/hr unauthenticated limit is a
problem (it is on shared CI egress IPs and busy local networks).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

API = 'https://api.github.com'
RAW = 'https://raw.githubusercontent.com'
MAX_COMMIT_PAGES = 10


class ApiError(Exception):
    pass


class PinError(Exception):
    pass


def parse_pin(text: str) -> dict[str, str]:
    """Parse the UPSTREAM pin file: `key: value` lines, `#` comments."""
    pin: dict[str, str] = {}
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        key, sep, value = line.partition(':')
        if not sep or not value.strip():
            raise PinError(f'UPSTREAM:{lineno}: expected "key: value", got {raw!r}')
        pin[key.strip()] = value.strip()
    for required in ('repo', 'path', 'commit', 'version'):
        if required not in pin:
            raise PinError(f'UPSTREAM: missing required key {required!r}')
    return pin


def parse_dropped(pin: dict[str, str]) -> set[tuple[str, str]]:
    """Parse the optional `dropped` pin key into (skill, relpath) pairs.

    Format: one comma-separated line of `<skill>/<relpath>` entries, where
    relpath is relative to the skill directory. Entries record upstream
    files that were adjudicated as deliberately not ported, so the report
    stops warning about them. An entry that no longer matches an unported
    upstream file is stale and gets flagged in the report.
    """
    raw = pin.get('dropped', '').strip()
    if not raw:
        return set()
    out: set[tuple[str, str]] = set()
    for entry in raw.split(','):
        entry = entry.strip()
        if not entry:
            continue
        skill, sep, relpath = entry.partition('/')
        if not sep or not relpath:
            raise PinError(
                f'UPSTREAM: dropped entry {entry!r} must look like "<skill>/<relpath>"'
            )
        out.add((skill.strip(), relpath.strip()))
    return out


def api_get(path: str, token: str | None):
    url = path if path.startswith('http') else f'{API}/{path}'
    req = urllib.request.Request(
        url,
        headers={
            'Accept': 'application/vnd.github+json',
            'User-Agent': 'devin-pstack-check-upstream',
            'X-GitHub-Api-Version': '2022-11-28',
        },
    )
    if token:
        req.add_header('Authorization', f'Bearer {token}')
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        if e.code == 403 and e.headers.get('X-RateLimit-Remaining') == '0':
            reset = e.headers.get('X-RateLimit-Reset', '?')
            raise ApiError(
                f'GitHub API rate limit exhausted (resets at epoch {reset}); '
                'set GITHUB_TOKEN or GH_TOKEN to authenticate'
            ) from e
        raise ApiError(f'GET {url}: HTTP {e.code} {e.reason}') from e
    except urllib.error.URLError as e:
        raise ApiError(f'GET {url}: {e.reason}') from e


def commits_touching(repo: str, path: str, token: str | None) -> list[dict]:
    """Newest-first commits touching `path`, up to MAX_COMMIT_PAGES * 100."""
    commits: list[dict] = []
    for page in range(1, MAX_COMMIT_PAGES + 1):
        batch = api_get(
            f'repos/{repo}/commits?path={path}&per_page=100&page={page}', token
        )
        if not isinstance(batch, list):
            raise ApiError(f'commits list for {repo}:{path} was not a list')
        commits.extend(batch)
        if len(batch) < 100:
            break
    return commits


def commits_since_pin(commits: list[dict], pin_sha: str) -> tuple[list[dict], bool]:
    """Split a newest-first commit list at the pin. (drift commits, pin_found)."""
    for i, commit in enumerate(commits):
        if commit['sha'] == pin_sha:
            return commits[:i], True
    return commits, False


def tree_skill_map(tree: dict, prefix: str) -> dict[str, dict[str, str]]:
    """Map skill -> {path-within-skill: blob sha} from a recursive git tree."""
    skills: dict[str, dict[str, str]] = {}
    for entry in tree['tree']:
        if entry['type'] != 'blob' or not entry['path'].startswith(prefix):
            continue
        rel = entry['path'][len(prefix):]
        skill, sep, frel = rel.partition('/')
        if sep:
            skills.setdefault(skill, {})[frel] = entry['sha']
    return skills


def skill_blobs_at(repo: str, base: str, sha: str, token: str | None) -> dict[str, dict[str, str]]:
    """Fetch the skill map for {base}/skills/** at `sha`."""
    tree = api_get(f'repos/{repo}/git/trees/{sha}?recursive=1', token)
    if tree.get('truncated'):
        raise ApiError(f'upstream tree at {sha} is truncated; cannot diff reliably')
    return tree_skill_map(tree, f'{base}/skills/')


def blob_sha(data: bytes) -> str:
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def local_skill_files(skills_dir: Path) -> dict[str, dict[str, str]]:
    """Map skill -> {path-within-skill: blob sha} for the local checkout.

    Reads through file symlinks, so a skill that reaches a shared script
    through a committed intra-repo symlink compares by content like upstream's
    real file.
    """
    skills: dict[str, dict[str, str]] = {}
    if not skills_dir.is_dir():
        return skills
    for skill_dir in sorted(skills_dir.iterdir()):
        if not skill_dir.is_dir() or skill_dir.name.startswith('.'):
            continue
        files: dict[str, str] = {}
        for dirpath, dirnames, filenames in os.walk(skill_dir):
            dirnames[:] = [d for d in dirnames if d not in {'.git', 'node_modules'}]
            for name in filenames:
                path = Path(dirpath) / name
                if path.is_symlink() and not path.exists():
                    continue  # broken symlink: nothing to compare
                try:
                    files[str(path.relative_to(skill_dir))] = blob_sha(path.read_bytes())
                except OSError:
                    continue
        skills[skill_dir.name] = files
    return skills


def upstream_file_diff(
    before: dict[str, str], after: dict[str, str]
) -> dict[str, list[str]]:
    """File-level diff between two upstream skill snapshots."""
    return {
        'added': sorted(after.keys() - before.keys()),
        'removed': sorted(before.keys() - after.keys()),
        'modified': sorted(p for p in before.keys() & after.keys() if before[p] != after[p]),
    }


def classify(
    local: dict[str, dict[str, str]],
    pin_tree: dict[str, dict[str, str]],
    head_tree: dict[str, dict[str, str]],
    dropped: set[tuple[str, str]] | None = None,
) -> dict:
    """Classify drift between local skills and upstream pin/head snapshots.

    Buckets:
    - new_skills: upstream head skills with no local counterpart.
    - removed_skills: skills we carry that upstream deleted since the pin.
    - changed_skills: per skill carried locally, the upstream pin->head diff.
    - unported_files: per skill carried locally, upstream head files missing
      locally (never ported or deliberately dropped — the reader judges).
    - local_only_skills: port-native skills with no upstream source.
    """
    local_names = set(local)
    pin_names = set(pin_tree)
    head_names = set(head_tree)

    dropped = dropped or set()
    changed: dict[str, dict] = {}
    unported: dict[str, list[str]] = {}
    adjudicated: dict[str, list[str]] = {}
    missing_pairs: set[tuple[str, str]] = set()
    for skill in sorted(local_names & head_names):
        diff = upstream_file_diff(pin_tree.get(skill, {}), head_tree[skill])
        if skill not in pin_names:
            diff['new_since_pin'] = True  # whole skill added upstream after the pin
        if any(diff[k] for k in ('added', 'removed', 'modified')):
            changed[skill] = diff
        missing = sorted(set(head_tree[skill]) - set(local[skill]))
        kept = [p for p in missing if (skill, p) not in dropped]
        dropped_here = [p for p in missing if (skill, p) in dropped]
        if kept:
            unported[skill] = kept
        if dropped_here:
            adjudicated[skill] = dropped_here
        missing_pairs |= {(skill, p) for p in missing}

    return {
        'new_skills': sorted(head_names - local_names),
        'removed_skills': sorted(pin_names & local_names - head_names),
        'changed_skills': changed,
        'unported_files': unported,
        'adjudicated_drops': adjudicated,
        'stale_drops': sorted(f'{s}/{p}' for s, p in dropped - missing_pairs),
        'local_only_skills': sorted(local_names - head_names - pin_names),
    }


def upstream_version(repo: str, base: str, sha: str, token: str | None) -> str | None:
    url = f'{RAW}/{repo}/{sha}/{base}/plugin.json'
    req = urllib.request.Request(url, headers={'User-Agent': 'devin-pstack-check-upstream'})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp).get('version')
    except (OSError, ValueError, AttributeError):
        return None


def build_report(repo_root: Path, token: str | None) -> dict:
    pin = parse_pin((repo_root / 'UPSTREAM').read_text(encoding='utf-8'))
    repo, base = pin['repo'], pin['path']

    commits = commits_touching(repo, base, token)
    if not commits:
        raise ApiError(f'no commits found for {repo}:{base}')
    head_sha = commits[0]['sha']
    drift_commits, pin_found = commits_since_pin(commits, pin['commit'])

    pin_tree = skill_blobs_at(repo, base, pin['commit'], token)
    head_tree = skill_blobs_at(repo, base, head_sha, token)
    local = local_skill_files(repo_root / 'skills')
    dropped = parse_dropped(pin)

    report = {
        'repo': repo,
        'path': base,
        'pin': {'commit': pin['commit'], 'version': pin['version']},
        'head': {
            'commit': head_sha,
            'date': commits[0]['commit']['committer']['date'],
            'version': upstream_version(repo, base, head_sha, token),
        },
        'commits_behind': len(drift_commits) if pin_found else None,
        'pin_found_in_history': pin_found,
        'commits': [
            {
                'sha': c['sha'],
                'date': c['commit']['committer']['date'],
                'message': c['commit']['message'].split('\n', 1)[0],
            }
            for c in drift_commits
        ],
    }
    report.update(classify(local, pin_tree, head_tree, dropped))
    report['drift'] = bool(
        report['commits_behind']
        or report['new_skills']
        or report['removed_skills']
        or report['changed_skills']
        or not pin_found
    )
    return report


def _file_lines(diff: dict[str, list[str]]) -> list[str]:
    lines = [f'  - `{p}` (added upstream)' for p in diff['added']]
    lines += [f'  - `{p}` (modified upstream)' for p in diff['modified']]
    lines += [f'  - `{p}` (removed upstream)' for p in diff['removed']]
    return lines


def render_markdown(report: dict) -> str:
    pin, head = report['pin'], report['head']
    repo = report['repo']
    head_ver = head['version'] or 'unknown'
    behind = report['commits_behind']
    behind_txt = str(behind) if behind is not None else 'unknown'

    lines = [
        '## Upstream drift report',
        '',
        f'Pin [`{pin["commit"][:7]}`](https://github.com/{repo}/commit/{pin["commit"]})'
        f' (pstack {pin["version"]}) → head'
        f' [`{head["commit"][:7]}`](https://github.com/{repo}/commit/{head["commit"]})'
        f' (pstack {head_ver}): **{behind_txt} pstack commits behind.**',
        '',
    ]
    if not report['pin_found_in_history']:
        lines += [
            f'> The pinned commit was not found in recent upstream history for'
            f' `{report["path"]}/` — the count above is capped; the pin may be stale.',
            '',
        ]

    lines.append('### Upstream commits since pin')
    if report['commits']:
        for c in report['commits']:
            lines.append(f'- [`{c["sha"][:7]}`](https://github.com/{repo}/commit/{c["sha"]})'
                         f' {c["date"][:10]} {c["message"]}')
    else:
        lines.append('- none')
    lines.append('')

    lines.append('### Skills added upstream since pin')
    new = report['new_skills']
    lines += [f'- `{s}` — not ported' for s in new] or ['- none']
    lines.append('')

    lines.append('### Skills removed upstream since pin')
    removed = report['removed_skills']
    lines += [f'- `{s}` — still carried locally' for s in removed] or ['- none']
    lines.append('')

    lines.append('### Upstream file changes since pin, in skills we carry')
    if report['changed_skills']:
        for skill, diff in report['changed_skills'].items():
            if diff.get('new_since_pin'):
                lines.append(f'- `{skill}` — skill added upstream since the pin, carried locally')
                continue
            lines.append(f'- `{skill}`')
            lines += _file_lines(diff)
    else:
        lines.append('- none')
    lines.append('')

    lines.append('### Upstream files not present locally')
    if report['unported_files']:
        for skill, paths in report['unported_files'].items():
            lines.append(f'- `{skill}`: ' + ', '.join(f'`{p}`' for p in paths))
        lines += [
            '',
            '> Either never ported or deliberately dropped during porting — check before acting.',
        ]
    else:
        lines.append('- none')
    lines.append('')

    lines.append('### Adjudicated drops (recorded in UPSTREAM)')
    if report['adjudicated_drops']:
        for skill, paths in report['adjudicated_drops'].items():
            lines.append(f'- `{skill}`: ' + ', '.join(f'`{p}`' for p in paths))
    else:
        lines.append('- none')
    for stale in report['stale_drops']:
        lines.append(f'- stale: `{stale}` — no longer matches an unported upstream file; remove it from UPSTREAM')
    lines.append('')

    if report['local_only_skills']:
        lines.append('### Local-only skills (port-native, no upstream source)')
        lines.append(', '.join(f'`{s}`' for s in report['local_only_skills']))
        lines.append('')

    lines += [
        '---',
        'Generated by `scripts/check_upstream.py`. Porting is a judgment call:'
        ' evaluate the commits above, open a selective sync PR, and bump the'
        ' `UPSTREAM` pin inside it.',
    ]
    return '\n'.join(lines) + '\n'


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--repo-root', type=Path,
                        default=Path(__file__).resolve().parents[1])
    parser.add_argument('--json-out', type=Path, metavar='FILE',
                        help='also write the report as JSON to FILE')
    args = parser.parse_args(argv)

    token = os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN')
    try:
        report = build_report(args.repo_root, token)
    except PinError as e:
        print(f'error: {e}', file=sys.stderr)
        return 2
    except ApiError as e:
        print(f'error: {e}', file=sys.stderr)
        return 2
    except OSError as e:
        print(f'error: cannot read repo files: {e}', file=sys.stderr)
        return 2

    if args.json_out:
        args.json_out.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(render_markdown(report), end='')
    return 0


if __name__ == '__main__':
    sys.exit(main())
