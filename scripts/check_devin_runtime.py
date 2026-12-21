#!/usr/bin/env python3
"""Probe the installed Devin runtime for drift against this port's assumptions.

devin-pstack's hooks were written against the hook contract Devin documents.
That contract ships inside the install itself, so this script reads the
bundled docs of the ACTIVE CLI version, extracts the contract, and compares
it against what ``scripts/hooks/pstack-routing.mjs`` and ``hooks.json``
assume. It also dry-runs the *cached* plugin copy of the hook — the file the
runtime actually invokes — with canonical stdin payloads.

Active-version determination (measured on macOS, 3000.17.16):
``~/.local/share/devin/cli/_versions/current`` is a symlink to the active
version dir, and ``~/.local/bin/devin`` resolves through it
(``current/bin/devin``). ``app_state.json`` holds no version (only UI flags
like ``welcome_box_shown``). Several versions can coexist; ``current`` is
authoritative. With no ``current`` symlink the probe falls back to the
highest version-named dir and says so.

This probe is inherently local: CI runners have no Devin install. When no
runtime is found it prints SKIP with the reason and exits 0. Everything is
local files — no network. macOS and Linux paths are handled (XDG_DATA_HOME
honored); Windows is out of scope.

Report lines are ``VERIFIED`` / ``DRIFT`` / ``UNKNOWN`` with evidence (doc
file + line, or probe output). Exit is nonzero on any DRIFT.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

DOCS = 'share/devin/docs'
LIFECYCLE = f'{DOCS}/extensibility/hooks/lifecycle-hooks.mdx'
HOOKS_OVERVIEW = f'{DOCS}/extensibility/hooks/overview.mdx'
PLUGINS_OVERVIEW = f'{DOCS}/extensibility/plugins/overview.mdx'
CHANGELOG = f'{DOCS}/changelog/stable.mdx'
HOOK_SCRIPT = 'scripts/hooks/pstack-routing.mjs'
CACHE_GLOB = 'github.com_*_devin-pstack-*'

# A lifecycle `##` heading names an event iff it is a single CamelCase word
# whose section carries a stdin-fields table (rules out prose sections like
# `## Using the Matcher`).
EVENT_HEADING = re.compile(r'^## ([A-Z][A-Za-z]*)\s*$', re.MULTILINE)
FIELD_ROW = re.compile(r'^\|\s*`([^`]+)`', re.MULTILINE)


class Check:
    def __init__(self, status: str, name: str, detail: str):
        self.status = status
        self.name = name
        self.detail = detail

    def line(self) -> str:
        return f'{self.status:<8} {self.name:<34} {self.detail}'


# Adjudicated runtime surface. Each entry records why the port deliberately
# does not consume a documented item, so the probe stops asking the same
# settled question on every run. An entry whose item no longer appears in
# the findings — upstream removed it, or the port started consuming it —
# is stale and gets flagged as UNKNOWN so the table cannot rot. Standing
# risks are never adjudicated: the PostCompaction additionalContext gap
# stays UNKNOWN because it is a live reliance, not a settled reject.
ADJUDICATIONS: dict[str, dict[str, str]] = {
    'hooks.events.new': {
        'PermissionRequest': 'rejected: auto-approving permissions moves the '
                             'trust boundary; that gate stays human',
        'SessionEnd': 'rejected: routing state files are session-keyed and '
                      'harmless, nothing to clean up; cloud sessions never fire it',
        'SessionTitle': 'rejected: titles are user-workflow-specific (ticket ids); '
                        'pstack rewriting them is vanity, not discipline',
    },
    'hook.stdout.new-fields': {
        'hookSpecificOutput.sessionTitle': 'rejected: output side of the '
                                           'SessionTitle event, same verdict',
        'hookSpecificOutput.updatedInput': 'rejected: transparent tool-input '
                                           'rewriting violates least-surprise for '
                                           'a guardrail layer; block semantics '
                                           'are already correct',
    },
    'docs.events.diverge': {
        'PreCompact': 'docs gap acknowledged: the section carries no stdin table '
                      'although its payload fields are changelog-documented; '
                      'thin upstream docs, nothing consumable for the port',
    },
}


def partition_adjudicated(items, table):
    """Split findings into (unadjudicated, adjudicated, stale).

    items: list of finding names. table: item -> reason.
    Returns (unadjudicated items, [(item, reason)], [stale items]).
    """
    items = list(items)
    unadjudicated = [i for i in items if i not in table]
    adjudicated = [(i, table[i]) for i in items if i in table]
    stale = [k for k in table if k not in items]
    return unadjudicated, adjudicated, stale


def strip_fences(text: str) -> str:
    return re.sub(r'```.*?```', '', text, flags=re.DOTALL)


def parse_lifecycle(text: str) -> dict[str, dict]:
    """Event -> {line, fields, cloud_caveat} from lifecycle-hooks.mdx."""
    text = strip_fences(text)
    headings = list(EVENT_HEADING.finditer(text))
    events: dict[str, dict] = {}
    for i, match in enumerate(headings):
        end = headings[i + 1].start() if i + 1 < len(headings) else len(text)
        section = text[match.start():end]
        if 'Stdin data' not in section:
            continue
        fields = FIELD_ROW.findall(section)
        cloud = [ln.strip() for ln in section.splitlines()
                 if 'cloud' in ln.lower()]
        events[match.group(1)] = {
            'line': text[:match.start()].count('\n') + 1,
            'fields': fields,
            'cloud_caveat': cloud[0] if cloud else '',
        }
    return events


def _section(text: str, heading: str) -> str:
    """Body under a `#{1,6} heading` line, up to the next heading."""
    text = strip_fences(text)
    match = re.search(rf'^#{{1,6}}\s+{re.escape(heading)}\s*$', text, re.MULTILINE)
    if not match:
        return ''
    nxt = re.search(r'^#{1,6} ', text[match.end():], re.MULTILINE)
    end = match.end() + nxt.start() if nxt else len(text)
    return text[match.start():end]


def _table_rows(text: str, section_heading: str) -> list[str]:
    """First-column backticked cells of the tables under `section_heading`."""
    return FIELD_ROW.findall(_section(text, section_heading))


def parse_overview(text: str) -> dict:
    """Contract facts from hooks/overview.mdx."""
    clean = strip_fences(text)
    out_rows = _table_rows(text, 'Output format')
    # additionalContext's doc row carries "(for `Event`, `Event`)".
    ac_events: set[str] = set()
    for ln in clean.splitlines():
        if 'additionalContext' in ln:
            for part in re.findall(r'`([A-Z][A-Za-z]*)`', ln):
                if part != 'hookSpecificOutput':
                    ac_events.add(part)
    return {
        'events': _table_rows(text, 'Hook Events'),
        'output_fields': out_rows,
        'envelope': parse_overview_envelope(text),
        'matcher_is_regex': 'regex' in clean.lower() and '`matcher`' in clean,
        'additional_context_events': ac_events,
    }


def parse_overview_envelope(text: str) -> dict[str, bool]:
    """Presence of the stdin envelope fields (the JSON example is fenced, so
    this scans the raw text)."""
    return {f: f in text for f in ('hook_event_name', 'session_id', 'prompt_id')}


def parse_plugins(text: str) -> dict:
    """Plugin-hook facts from plugins/overview.mdx."""
    # Flatten so phrases wrapping a newline still match.
    flat = re.sub(r'\s+', ' ', strip_fences(text))
    return {
        'hooks_json_root': '`hooks.json`' in flat,
        'cloud_command_hooks_only':
            'command hooks only' in flat.lower(),
        'fail_open': 'fail open' in flat and 'best effort' in flat,
    }


def changelog_mention(text: str, token: str) -> tuple[str, int] | None:
    """(release label, lineno) of the first changelog bullet tying `token` to
    hooks. Bullets wrap, so continuation lines join their bullet."""
    label = '?'
    logical = ''  # current bullet, unwrapped
    start = 1
    for i, ln in enumerate(text.splitlines(), 1):
        m = re.search(r'<Update label="(v[^"]+)"', ln)
        if m:
            label = m.group(1)
        if ln.startswith((' ', '\t')) and logical:
            logical += ' ' + ln.strip()
        else:
            logical = ln
            start = i
        if token in logical and re.search(r'(?i)\bhook', logical):
            return label, start
    return None


def _function_body(text: str, name: str) -> str:
    """Source of `function name(...)` up to the next top-level statement."""
    m = re.search(rf'^(?:export\s+)?(?:async\s+)?function {name}\b.*$',
                  text, re.MULTILINE)
    if not m:
        return ''
    nxt = re.search(r'^\S', text[m.end():], re.MULTILINE)
    end = m.end() + nxt.start() if nxt else len(text)
    return text[m.start():end]


def read_hook_assumptions(mjs: str) -> dict:
    """What pstack-routing.mjs assumes about the runtime contract."""
    events: set[str] = set()
    m = re.search(r'HOOK_EVENTS\s*=\s*new Set\(\s*\[([^\]]*)\]', mjs)
    if m:
        events = set(re.findall(r'"([A-Za-z]+)"', m.group(1)))
    # stdin fields are read in the boundary function handleRoutingHook; the
    # inner decideRouting() also names its parameter `input`, so scope the
    # extraction to the function that receives the runtime's JSON.
    body = _function_body(mjs, 'handleRoutingHook') or mjs
    stdin_fields = set(re.findall(r'\binput\.([a-z_]+)', body))
    return {
        'events': events,
        'stdin_fields': stdin_fields,
        'emits_additional_context': 'additionalContext' in mjs,
    }


def read_hooks_json(repo_root: Path) -> dict | None:
    path = repo_root / 'hooks.json'
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return None
    env_refs: set[str] = set()
    types: set[str] = set()
    for entries in data.values():
        for entry in entries if isinstance(entries, list) else []:
            for hook in entry.get('hooks', []) if isinstance(entry, dict) else []:
                types.add(str(hook.get('type')))
                env_refs.update(re.findall(r'\$\{(\w+)\}', str(hook.get('command', ''))))
    return {'events': set(data), 'env_refs': env_refs, 'types': types}


def find_active_version(versions_dir: Path) -> tuple[Path, str] | None:
    """The active install dir and how we know, or None."""
    if not versions_dir.is_dir():
        return None
    current = versions_dir / 'current'
    if current.is_symlink():
        return current.resolve(), f'`current` symlink -> {current.resolve().name}'
    if current.is_dir():
        return current, '`current` dir (not a symlink)'
    candidates = [d for d in versions_dir.iterdir()
                  if d.is_dir() and re.match(r'^\d+\.\d+\.\d+$', d.name)]
    if candidates:
        newest = sorted(candidates, key=lambda d: [int(p) for p in d.name.split('.')])[-1]
        return newest, f'no `current` symlink; picked highest version dir {newest.name}'
    return None


def find_cached_plugin(plugins_cache: Path) -> tuple[Path, str] | None:
    """The plugin checkout the runtime would load, and why it's the one."""
    resolved = plugins_cache / 'resolved.json'
    roots = sorted((plugins_cache / 'cache').glob(CACHE_GLOB)) \
        if (plugins_cache / 'cache').is_dir() else []
    sha = None
    try:
        data = json.loads(resolved.read_text(encoding='utf-8'))
        for item in data.get('resolutions', []):
            spec = item.get('spec', {})
            if spec.get('source') == 'github' and 'devin-pstack' in str(spec.get('repo', '')):
                sha = item.get('resolved', {}).get('sha')
    except (OSError, json.JSONDecodeError):
        pass
    for root in roots:
        if sha and (root / sha).is_dir():
            return root / sha, f'resolved.json pins sha {sha[:7]}'
        dirs = sorted((d for d in root.iterdir() if d.is_dir()),
                      key=lambda d: d.stat().st_mtime)
        if dirs:
            return dirs[-1], f'no resolved.json pin; newest cached checkout {dirs[-1].name[:7]}'
    return None


def live_hook_checks(plugin_dir: Path) -> list[Check]:
    """Dry-run the cached hook with canonical payloads; assert the contract."""
    hook = plugin_dir / HOOK_SCRIPT
    name = f'live.hook.{plugin_dir.name[:7]}'
    if not hook.exists():
        return [Check('UNKNOWN', name, f'{hook} missing in cached plugin copy')]
    node = shutil.which('node')
    if not node:
        return [Check('UNKNOWN', name, 'node not on PATH; cannot dry-run cached hook')]
    checks: list[Check] = []
    with tempfile.TemporaryDirectory(prefix='devin-runtime-probe-') as td:
        env = {
            **os.environ,
            'DEVIN_PSTACK_STATE_ROOT': str(Path(td) / 'state'),
            'DEVIN_PSTACK_CONFIG_ROOT': str(Path(td) / 'config'),
        }
        payload = {
            'session_id': 'devin-runtime-probe',
            'hook_event_name': 'UserPromptSubmit',
            'prompt': '/poteto-mode runtime drift probe',
        }
        try:
            proc = subprocess.run(
                [node, str(hook)], input=json.dumps(payload),
                capture_output=True, text=True, env=env, timeout=15)
        except (OSError, subprocess.SubprocessError) as e:
            return [Check('DRIFT', name, f'cached hook run failed: {e}')]
        if proc.returncode != 0:
            checks.append(Check('DRIFT', name,
                                f'exit {proc.returncode} (expected 0); stderr: {proc.stderr.strip()[:120]}'))
            return checks
        out = proc.stdout.strip()
        try:
            emitted = json.loads(out) if out else {}
        except json.JSONDecodeError:
            checks.append(Check('DRIFT', name, f'stdout is not JSON: {out[:120]!r}'))
            return checks
        specific = emitted.get('hookSpecificOutput', {})
        if specific.get('hookEventName') == 'UserPromptSubmit' \
                and isinstance(specific.get('additionalContext'), str):
            checks.append(Check('VERIFIED', name,
                                f'exit 0, stdout matches hookSpecificOutput contract '
                                f'(hookEventName={specific["hookEventName"]})'))
        else:
            checks.append(Check('DRIFT', name,
                                f'unexpected stdout shape: {out[:160]!r}'))
            return checks
        state_dir = Path(td) / 'state'
        files = list(state_dir.glob('*.json')) if state_dir.is_dir() else []
        if files and all(stat.S_IMODE(f.stat().st_mode) == 0o600 for f in files):
            checks.append(Check('VERIFIED', name + '.state',
                                'session state file written mode 0600'))
        else:
            checks.append(Check('DRIFT', name + '.state',
                                f'expected one mode-0600 state file, found '
                                f'{[f.name for f in files] or "none"}'))
    return checks


def compare(repo_root: Path, version_dir: Path, plugins_cache: Path) -> list[Check]:
    checks: list[Check] = []
    rel = lambda p: str(p.relative_to(version_dir))

    lifecycle_path = version_dir / LIFECYCLE
    overview_path = version_dir / HOOKS_OVERVIEW
    plugins_path = version_dir / PLUGINS_OVERVIEW
    changelog_path = version_dir / CHANGELOG
    for p in (lifecycle_path, overview_path, plugins_path, changelog_path):
        if not p.exists():
            checks.append(Check('UNKNOWN', 'runtime.docs', f'{rel(p)} missing from install'))
    if any(not p.exists() for p in (lifecycle_path, overview_path)):
        return checks

    events = parse_lifecycle(lifecycle_path.read_text(encoding='utf-8'))
    overview = parse_overview(overview_path.read_text(encoding='utf-8'))
    if set(overview['events']) and set(overview['events']) != set(events):
        divergent = sorted(set(overview['events']) ^ set(events))
        table = ADJUDICATIONS.get('docs.events.diverge', {})
        open_items, settled, stale = partition_adjudicated(divergent, table)
        if open_items:
            checks.append(Check('UNKNOWN', 'docs.events.diverge',
                                f'overview table {overview["events"]} != lifecycle '
                                f'headings {sorted(events)}'))
        for item, reason in settled:
            checks.append(Check('ADJUDICATED', 'docs.events.diverge.settled',
                                f'{item}: {reason}'))
        for item in stale:
            checks.append(Check('UNKNOWN', 'docs.events.diverge.stale',
                                f'adjudication for {item!r} no longer matches a '
                                'divergent item — remove or re-judge it'))
    plugins = parse_plugins(plugins_path.read_text(encoding='utf-8')) \
        if plugins_path.exists() else {}
    changelog = changelog_path.read_text(encoding='utf-8') \
        if changelog_path.exists() else ''

    # --- hooks.json registrations vs documented events ----------------------
    hooks = read_hooks_json(repo_root)
    documented = set(events)
    if hooks is None:
        checks.append(Check('DRIFT', 'hooks.json', 'hooks.json missing or unparseable'))
        hooks = {'events': set(), 'env_refs': set(), 'types': set()}
    undeclared = sorted(hooks['events'] - documented)
    if undeclared:
        checks.append(Check('DRIFT', 'hooks.json.events',
                            f'registers events the runtime does not document: {undeclared}'))
    else:
        checks.append(Check('VERIFIED', 'hooks.json.events',
                            f'{sorted(hooks["events"])} all documented '
                            f'({rel(lifecycle_path)})'))
    new_events = sorted(documented - hooks['events'])
    table = ADJUDICATIONS.get('hooks.events.new', {})
    open_events, settled, stale = partition_adjudicated(new_events, table)
    if open_events:
        checks.append(Check('UNKNOWN', 'hooks.events.new',
                            f'runtime documents events we do not consume: {open_events} '
                            f'({rel(lifecycle_path)}) — decide if the port should care'))
    for item, reason in settled:
        checks.append(Check('ADJUDICATED', 'hooks.events.new.settled',
                            f'{item}: {reason}'))
    for item in stale:
        checks.append(Check('UNKNOWN', 'hooks.events.new.stale',
                            f'adjudication for {item!r} no longer matches an '
                            'unconsumed event — remove or re-judge it'))

    # --- routing hook's event set vs documented events ----------------------
    mjs_path = repo_root / HOOK_SCRIPT
    if not mjs_path.exists():
        checks.append(Check('DRIFT', 'hook.script', f'{HOOK_SCRIPT} missing'))
        return checks
    assumed = read_hook_assumptions(mjs_path.read_text(encoding='utf-8'))
    bad = sorted(assumed['events'] - documented)
    if bad:
        checks.append(Check('DRIFT', 'hook.events',
                            f'HOOK_EVENTS has undocumented events: {bad}'))
    elif assumed['events']:
        checks.append(Check('VERIFIED', 'hook.events',
                            f'HOOK_EVENTS {sorted(assumed["events"])} ⊆ documented'))
    else:
        checks.append(Check('UNKNOWN', 'hook.events',
                            'could not extract HOOK_EVENTS from hook script'))

    # --- stdin fields the hook reads ----------------------------------------
    documented_fields = {'hook_event_name', 'session_id', 'prompt_id'}
    documented_fields.update(
        f for e in events.values() for f in e['fields'])
    for field in sorted(assumed['stdin_fields']):
        if field in documented_fields:
            checks.append(Check('VERIFIED', f'hook.stdin.{field}', 'documented stdin field'))
        else:
            checks.append(Check('DRIFT', f'hook.stdin.{field}',
                                'hook reads a stdin field the docs do not list'))
    # `prompt` specifically must live on UserPromptSubmit's own table, not just
    # anywhere in the doc.
    ups = events.get('UserPromptSubmit', {})
    if 'UserPromptSubmit' in assumed['events'] and ups \
            and 'prompt' not in ups['fields']:
        checks.append(Check('DRIFT', 'hook.stdin.prompt.scope',
                            'UserPromptSubmit no longer documents `prompt` '
                            f"(fields now {ups['fields']})"))

    # --- stdout contract -----------------------------------------------------
    if not assumed['emits_additional_context']:
        checks.append(Check('UNKNOWN', 'hook.emits',
                            'hook no longer emits hookSpecificOutput.'
                            'additionalContext — routing injection is dead'))
    out_fields = set(overview.get('output_fields', []))
    for needed in ('hookSpecificOutput.hookEventName',
                   'hookSpecificOutput.additionalContext'):
        if needed in out_fields:
            checks.append(Check('VERIFIED', f'hook.stdout.{needed.split(".")[-1]}',
                                'in documented output contract'))
        else:
            checks.append(Check('DRIFT', f'hook.stdout.{needed.split(".")[-1]}',
                                f'not in documented output fields {sorted(out_fields)}'))
    ac_events = overview.get('additional_context_events', set())
    if ac_events:
        missing = sorted(e for e in assumed['events'] if e not in ac_events)
        if missing:
            checks.append(Check('UNKNOWN', 'hook.stdout.additionalContext.events',
                                f'docs list additionalContext for {sorted(ac_events)}; '
                                f'we rely on it for {missing} — unverified by docs'))
    new_out = sorted(out_fields - {'decision', 'reason',
                                   'hookSpecificOutput.hookEventName',
                                   'hookSpecificOutput.additionalContext'})
    table = ADJUDICATIONS.get('hook.stdout.new-fields', {})
    open_out, settled, stale = partition_adjudicated(new_out, table)
    if open_out:
        checks.append(Check('UNKNOWN', 'hook.stdout.new-fields',
                            f'documented output fields we do not use: {open_out}'))
    for item, reason in settled:
        checks.append(Check('ADJUDICATED', 'hook.stdout.new-fields.settled',
                            f'{item}: {reason}'))
    for item in stale:
        checks.append(Check('UNKNOWN', 'hook.stdout.new-fields.stale',
                            f'adjudication for {item!r} no longer matches an '
                            'unused field — remove or re-judge it'))

    # --- matcher semantics ----------------------------------------------------
    if overview.get('matcher_is_regex'):
        checks.append(Check('VERIFIED', 'hooks.matcher',
                            'matcher is a regex on tool_name; our "" matches all'))

    # --- env provisioning for plugin hooks ----------------------------------
    for var in sorted(hooks['env_refs']):
        hit = changelog_mention(changelog, var)
        if hit:
            checks.append(Check('VERIFIED', f'hooks.env.{var}',
                                f'plugin hooks receive it (changelog {hit[0]}, '
                                f'{rel(changelog_path)}:{hit[1]})'))
        else:
            checks.append(Check('DRIFT', f'hooks.env.{var}',
                                f'hooks.json uses ${{{var}}} but no hook-scoped '
                                'provision is documented'))

    # --- cloud caveats -------------------------------------------------------
    if events.get('SessionEnd', {}).get('cloud_caveat'):
        checks.append(Check('VERIFIED', 'cloud.session_end',
                            'docs: cloud sessions do not fire SessionEnd '
                            '(we register none)'))
    if plugins.get('cloud_command_hooks_only'):
        checks.append(Check('VERIFIED', 'plugin.cloud_hooks',
                            'cloud sessions run command hooks only '
                            f'(ours are {sorted(hooks["types"])})'))
    if plugins.get('hooks_json_root'):
        checks.append(Check('VERIFIED', 'plugin.hooks_json',
                            'hooks.json at plugin root is the registration file'))
    if plugins.get('fail_open'):
        checks.append(Check('VERIFIED', 'plugin.fail_open',
                            'plugin hooks are best-effort/fail-open (hook exits 0, '
                            'silent on error — matches)'))

    # --- live registration path ----------------------------------------------
    cached = find_cached_plugin(plugins_cache)
    if cached is None:
        checks.append(Check('UNKNOWN', 'live.hook',
                            f'no managed plugin cache under {plugins_cache}/cache; '
                            'dry-run skipped'))
    else:
        live = live_hook_checks(cached[0])
        if live:
            live[0].detail += f' [{cached[1]}]'
        checks.extend(live)
    return checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--repo-root', type=Path,
                        default=Path(__file__).resolve().parents[1])
    parser.add_argument('--devin-home', type=Path,
                        default=Path(os.environ.get(
                            'XDG_DATA_HOME', Path.home() / '.local' / 'share'))
                        / 'devin' / 'cli',
                        help='Devin CLI data dir (holds _versions/, plugins_cache/)')
    args = parser.parse_args(argv)

    versions_dir = args.devin_home / '_versions'
    if not versions_dir.is_dir():
        print(f'SKIP no Devin runtime: {versions_dir} does not exist '
              '(probe is local-only; CI has no Devin install)')
        return 0
    active = find_active_version(versions_dir)
    if active is None:
        print(f'SKIP no active Devin version under {versions_dir}')
        return 0
    version_dir, evidence = active

    checks = [Check('VERIFIED', 'runtime.active-version',
                    f'{version_dir.name} ({evidence})')]
    checks += compare(args.repo_root, version_dir, args.devin_home / 'plugins_cache')

    print(f'devin runtime probe — repo {args.repo_root} vs {version_dir}')
    for c in checks:
        print(c.line())
    drift = [c for c in checks if c.status == 'DRIFT']
    unknown = [c for c in checks if c.status == 'UNKNOWN']
    adjudicated = [c for c in checks if c.status == 'ADJUDICATED']
    verified = len(checks) - len(drift) - len(unknown) - len(adjudicated)
    print(f'{verified} VERIFIED, {len(unknown)} UNKNOWN, {len(drift)} DRIFT, '
          f'{len(adjudicated)} ADJUDICATED')
    return 1 if drift else 0


if __name__ == '__main__':
    sys.exit(main())
