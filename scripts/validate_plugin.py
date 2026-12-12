#!/usr/bin/env python3
"""Validate the devin-pstack plugin contract for Devin Desktop local and cloud use."""
from __future__ import annotations

import argparse
import ast
import json
import re
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOUD_TOOLS = [
    'devin_session_create', 'devin_session_interact', 'devin_session_events', 'devin_session_search',
    'devin_automation_manage', 'devin_reminder_manage', 'devin_review_manage', 'devin_session_gather',
    'devin_schedule_manage', 'devin_playbook_manage', 'devin_knowledge_manage', 'run_workflow',
    'git_take_over_pr', 'git_pr_checks', 'git_stack', 'git_view_pr',
    'git_pr_events', 'git_comment_on_pr',
]
LANE_TOKENS = ['cloud-native', 'local-full', 'blocked']
AGENT_ALLOWED_FIELDS = {'name', 'description', 'model', 'allowed-tools', 'tools', 'max-nesting'}
SECRET_PATTERNS = [
    re.compile(r'cog_[A-Za-z0-9_\-]{12,}'),
    re.compile(r'(?i)(api[_-]?key|access[_-]?token|bearer)\s*[:=]\s*["\']?[A-Za-z0-9_\-]{20,}'),
]


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def read(path: Path) -> str:
    return path.read_text(encoding='utf-8')


def frontmatter(text: str) -> tuple[dict[str, str], list[str]]:
    if not text.startswith('---\n'):
        return {}, ['missing opening frontmatter delimiter']
    end = text.find('\n---\n', 4)
    if end == -1:
        return {}, ['missing closing frontmatter delimiter']
    data: dict[str, str] = {}
    errors: list[str] = []
    for line in text[4:end].splitlines():
        if not line.strip() or line.startswith(' ') or line.startswith('-'):
            continue
        if ':' not in line:
            errors.append(f'unparseable frontmatter line: {line[:80]}')
            continue
        key, value = line.split(':', 1)
        data[key.strip()] = value.strip().strip('"\'')
    return data, errors


def validate_json_file(path: Path, errors: list[str], required: bool = True) -> dict | None:
    if not path.exists():
        if required:
            errors.append(f'{rel(path)} is missing')
        return None
    try:
        data = json.loads(read(path))
    except json.JSONDecodeError as exc:
        errors.append(f'{rel(path)} is invalid JSON: {exc}')
        return None
    if not isinstance(data, dict):
        errors.append(f'{rel(path)} must contain a JSON object')
        return None
    return data


def validate_manifests(errors: list[str], warnings: list[str]) -> None:
    root = validate_json_file(ROOT / 'plugin.json', errors)
    devin = validate_json_file(ROOT / '.devin-plugin/plugin.json', errors)
    if root:
        for key in ('name', 'version', 'description'):
            if not root.get(key):
                errors.append(f'plugin.json missing {key}')
    if devin:
        for key in ('name', 'version', 'description'):
            if not devin.get(key):
                errors.append(f'.devin-plugin/plugin.json missing {key}')
    if root and devin:
        for key in ('name', 'version', 'description'):
            if root.get(key) != devin.get(key):
                errors.append(f'plugin manifests disagree on {key}: {root.get(key)!r} != {devin.get(key)!r}')

    if (ROOT / '.mcp.json').exists():
        errors.append('.mcp.json must not exist: local sessions have no cloud control-plane dependency')



def yaml_list(text: str, section: str) -> set[str]:
    lines = text.splitlines()
    try:
        start = lines.index(section + ':') + 1
    except ValueError:
        return set()
    result = set()
    for line in lines[start:]:
        if line and not line.startswith(' '):
            break
        stripped = line.strip()
        if stripped.startswith('- '):
            result.add(stripped[2:])
    return result


def validate_execution_router(errors: list[str]) -> None:
    md = ROOT / 'skills/poteto-mode/references/execution-router.md'
    yaml_path = ROOT / 'skills/poteto-mode/references/execution-router.yaml'
    if not md.exists():
        errors.append('skills/poteto-mode/references/execution-router.md is missing')
    if not yaml_path.exists():
        errors.append('skills/poteto-mode/references/execution-router.yaml is missing')
        return
    text = read(yaml_path)
    for lane in ('cloud-native', 'local-full', 'blocked'):
        if lane not in text:
            errors.append(f'execution-router.yaml missing lane {lane}')
    cloud_res = {'cloud-history', 'cloud-agent-modes'}
    physical = {'lid-closed-durability', 'windows-platform'}
    if yaml_list(text, 'cloud_resource_only_requirements') != cloud_res:
        errors.append('execution-router.yaml cloud_resource_only_requirements drifted')
    if yaml_list(text, 'physically_blocked_local_requirements') != physical:
        errors.append('execution-router.yaml physically_blocked_local_requirements drifted')

def validate_skills(errors: list[str], warnings: list[str]) -> None:
    skill_dirs = sorted((ROOT / 'skills').glob('*/SKILL.md'))
    if not skill_dirs:
        errors.append('no skills/*/SKILL.md files found')
        return
    for path in skill_dirs:
        data, fm_errors = frontmatter(read(path))
        for err in fm_errors:
            errors.append(f'{rel(path)}: {err}')
        name = data.get('name')
        if not name:
            errors.append(f'{rel(path)} missing frontmatter name')
        elif name != path.parent.name:
            errors.append(f'{rel(path)} frontmatter name {name!r} does not match folder {path.parent.name!r}')
        if not data.get('description'):
            errors.append(f'{rel(path)} missing frontmatter description')
        if len(data.get('description', '')) > 1024:
            warnings.append(f'{rel(path)} has a very long description')


def validate_agents(errors: list[str], warnings: list[str]) -> None:
    agent_files = sorted((ROOT / 'agents').glob('*.md'))
    if not agent_files:
        errors.append('no agents/*.md files found')
        return
    for path in agent_files:
        data, fm_errors = frontmatter(read(path))
        for err in fm_errors:
            errors.append(f'{rel(path)}: {err}')
        for key in ('name', 'description'):
            if not data.get(key):
                errors.append(f'{rel(path)} missing frontmatter {key}')
        if 'is_background' in data:
            errors.append(f'{rel(path)} uses unsupported is_background frontmatter')
        unknown = sorted(set(data) - AGENT_ALLOWED_FIELDS)
        if unknown:
            warnings.append(f'{rel(path)} has undocumented agent frontmatter fields: {", ".join(unknown)}')


# Harness-residual vocabulary: tokens that prove a shipped file still speaks a
# source-harness dialect (Cursor, Claude Code) instead of Devin. Patterns are
# compiled per token so false-positive shapes — endCursor pagination fields,
# the .cursorless voice extension, Lean recursors, caret cursors, loop-check
# paths — stay silent.
#
# Case config is per token, not global. IGNORECASE on tokens whose plausible
# residuals arrive in another case — paths, harness dirs, domains, model
# slugs. Exact case on env vars and identifiers, where a differently-cased
# spelling is a different symbol, not the same residual.
CURSOR_VOCABULARY_TOKENS = {
    'subagent_type': re.compile(r'subagent_type'),
    'disable-model-invocation': re.compile(r'disable-model-invocation'),
    '.cursor': re.compile(r'\.cursor(?!less)', re.IGNORECASE),
    '.claude/': re.compile(r'\.claude/', re.IGNORECASE),
    'cursor-team-kit': re.compile(r'cursor-team-kit', re.IGNORECASE),
    'claude-opus': re.compile(r'claude-opus', re.IGNORECASE),
    'claude-sonnet': re.compile(r'claude-sonnet', re.IGNORECASE),
    'claude-haiku': re.compile(r'claude-haiku', re.IGNORECASE),
    '.mdc': re.compile(r'\.mdc\b', re.IGNORECASE),
    '/loop': re.compile(r'/loop(?![\w-])', re.IGNORECASE),
    'api2.cursor.sh': re.compile(r'api2\.cursor\.sh', re.IGNORECASE),
    'CURSOR_AUTOMATION_ID': re.compile(r'CURSOR_AUTOMATION_ID'),
    'cursor_automation_id': re.compile(r'cursor_automation_id'),
    'AskQuestion': re.compile(r'\bAskQuestion\b'),
    'run_in_background': re.compile(r'\brun_in_background\b'),
}
VOCABULARY_SCAN_ROOTS = ('skills', 'agents', 'automations', 'scripts')
# Fail-closed both ways: every entry must resolve to exactly one finding. An
# entry matching nothing is stale and an entry matching several findings is
# ambiguous — both fail, so an allowance can never hide a new occurrence.
# The exactly-one cap is deliberate pressure, not a limitation: it keeps
# allowances narrow by construction, so approving one legitimately flagged
# line can never grow into a blanket waiver for a file or token.
VOCABULARY_ALLOWANCES = [
    {'path': 'skills/automate-me/SKILL.md', 'token': 'disable-model-invocation',
     'rationale': 'instructs authors never to set the flag; documents the ban itself'},
    {'path': 'skills/setup-pstack/SKILL.md', 'token': 'claude-opus',
     'rationale': 'migration guide names a real frontier slug a legacy config may carry'},
    {'path': 'skills/poteto-mode/scripts/worktree-audit.sh', 'token': '.cursor',
     'rationale': 'deliberate transcript fallback for worktrees also opened in Cursor'},
    {'path': 'skills/poteto-mode/scripts/watch-pr/github.ts', 'token': 'CURSOR_AUTOMATION_ID',
     'rationale': 'matches the marker Cursor bugbot embeds in PR review comments'},
    {'path': 'skills/poteto-mode/scripts/watch-pr/github.ts', 'token': 'cursor_automation_id',
     'rationale': 'same bugbot detection block; lowercase body token'},
    {'path': 'skills/poteto-mode/scripts/watch-pr/github.test.ts', 'token': 'CURSOR_AUTOMATION_ID',
     'rationale': 'fixture feeding a real bugbot marker through the detector'},
]


def vocabulary_scan_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for name in VOCABULARY_SCAN_ROOTS:
        base = root / name
        if not base.is_dir():
            continue
        # Skill-local scripts/ entries are committed symlinks into repo-root
        # scripts/; skip them so each file is scanned once, at its canonical
        # path under the scripts/ scan root.
        files.extend(p for p in base.rglob('*') if p.is_file() and not p.is_symlink())
    return sorted(files)


# The scanner's own file: its two data tables below quote every token as data,
# so their lines are exempted by structure (see scanner_data_table_lines), not
# by allowance — the exactly-one cardinality deliberately cannot express a
# table-sized exemption, and one allowance per table line would rot silently.
SCANNER_SELF = 'scripts/' + Path(__file__).name
SCANNER_DATA_TABLES = ('CURSOR_VOCABULARY_TOKENS', 'VOCABULARY_ALLOWANCES')


def scanner_data_table_lines(text: str) -> set[int]:
    """Line numbers covered by this file's vocabulary data tables.

    Every other line of the scanner file scans normally, so a token smuggled
    into its logic, comments, or strings outside the tables still flags.
    """
    lines: set[int] = set()
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return lines
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        if any(isinstance(t, ast.Name) and t.id in SCANNER_DATA_TABLES for t in node.targets):
            lines.update(range(node.lineno, node.end_lineno + 1))
    return lines


def scan_cursor_vocabulary(root: Path) -> list[tuple[str, int, str]]:
    findings: list[tuple[str, int, str]] = []
    for path in vocabulary_scan_files(root):
        try:
            text = read(path)
        except (OSError, UnicodeDecodeError):
            continue
        if '\0' in text:
            continue
        relpath = str(path.relative_to(root))
        exempt = scanner_data_table_lines(text) if relpath == SCANNER_SELF else set()
        for number, line in enumerate(text.splitlines(), start=1):
            if number in exempt:
                continue
            for token, pattern in CURSOR_VOCABULARY_TOKENS.items():
                if pattern.search(line):
                    findings.append((relpath, number, token))
    return findings


def is_vocabulary_scan_path(relpath: str) -> bool:
    if '\\' in relpath or re.search(r'[*?\[\]{}!]', relpath):
        return False
    parts = relpath.split('/')
    if any(part in ('', '.', '..') for part in parts):
        return False
    return parts[0] in VOCABULARY_SCAN_ROOTS


def check_cursor_vocabulary(root: Path, allowances: list) -> list[str]:
    """Return errors for residual vocabulary findings and malformed allowances."""
    errors: list[str] = []
    valid: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for index, allowance in enumerate(allowances):
        label = f'vocabulary allowance {index}'
        if not isinstance(allowance, dict) or set(allowance) != {'path', 'token', 'rationale'}:
            errors.append(f'{label} requires exactly path, token, and rationale')
            continue
        path, token, rationale = allowance['path'], allowance['token'], allowance['rationale']
        if not isinstance(path, str) or not is_vocabulary_scan_path(path):
            errors.append(f'{label} path {path!r} is not an exact scanned path')
            continue
        if token not in CURSOR_VOCABULARY_TOKENS:
            errors.append(f'{label} has unknown token {token!r}')
            continue
        if not isinstance(rationale, str) or rationale != rationale.strip() or not rationale:
            errors.append(f'{label} requires a non-empty trimmed rationale')
            continue
        key = (path, token)
        if key in seen:
            errors.append(f'{label} duplicates {path}:{token}')
            continue
        seen.add(key)
        valid.append(allowance)

    findings = scan_cursor_vocabulary(root)
    # Resolved is keyed on the full finding tuple: an allowance suppresses the
    # one (path, line, token) it names, never sibling tokens on the same line.
    resolved: set[tuple[str, int, str]] = set()
    for allowance in valid:
        matches = [finding for finding in findings
                   if finding[0] == allowance['path'] and finding[2] == allowance['token']]
        if not matches:
            errors.append(f"stale vocabulary allowance {allowance['path']}:{allowance['token']} matches no finding")
        elif len(matches) > 1:
            errors.append(f"ambiguous vocabulary allowance {allowance['path']}:{allowance['token']} matches {len(matches)} findings")
        else:
            resolved.add(matches[0])
    for path, number, token in findings:
        if (path, number, token) not in resolved:
            errors.append(f'{path}:{number}: harness-residual token {token!r}')
    return errors


def validate_cursor_vocabulary(errors: list[str]) -> None:
    errors.extend(check_cursor_vocabulary(ROOT, VOCABULARY_ALLOWANCES))


def validate_markdown_links(errors: list[str]) -> None:
    link_re = re.compile(r'\[[^\]]+\]\(([^)]+)\)')
    for path in sorted(ROOT.glob('**/*.md')):
        if '.git' in path.parts or 'node_modules' in path.parts:
            continue
        text = read(path)
        for match in link_re.finditer(text):
            target = match.group(1).split('#', 1)[0]
            if not target or re.match(r'^[a-z]+://', target) or target.startswith('mailto:'):
                continue
            if target.startswith('<') and target.endswith('>'):
                target = target[1:-1]
            resolved = (path.parent / target).resolve()
            try:
                resolved.relative_to(ROOT)
            except ValueError:
                continue
            if target.endswith('.md') and not resolved.exists():
                errors.append(f'{rel(path)} links to missing markdown file {target}')


def validate_cloud_reference_routing(errors: list[str], warnings: list[str]) -> None:
    scan_roots = [ROOT / 'skills', ROOT / 'automations', ROOT / 'agents']
    files: list[Path] = []
    for base in scan_roots:
        if base.exists():
            files.extend(sorted(base.glob('**/*.md')))
    files.extend(sorted((ROOT / 'skills/poteto-mode').glob('playbooks/*.md')))
    seen = set()
    for path in files:
        if path in seen:
            continue
        seen.add(path)
        text = read(path)
        hits = [tool for tool in CLOUD_TOOLS if tool in text]
        if not hits:
            continue
        has_lane_language = any(token in text for token in LANE_TOKENS)
        router_file = path.name in {'execution-router.md', 'local-cloud-capability-matrix.md'}
        if not has_lane_language and not router_file:
            errors.append(f'{rel(path)} references cloud tools without lane routing language: {", ".join(hits)}')


RETIRED_LANES = ('cloud-via-mcp', 'local-subagent')
# Docs that legitimately name retired lanes as history.
LANE_HISTORY_ALLOWLIST = {
    'CHANGELOG.md',
}


def validate_lane_names(errors: list[str]) -> None:
    scan_roots = [ROOT / 'skills', ROOT / 'automations', ROOT / 'docs' / 'guide', ROOT / 'docs' / 'harness', ROOT / 'README.md']
    files: list[Path] = []
    for root in scan_roots:
        if root.is_file():
            files.append(root)
        elif root.is_dir():
            files.extend(sorted(root.rglob('*.md')))
    for path in files:
        relpath = rel(path)
        if relpath in LANE_HISTORY_ALLOWLIST:
            continue
        if relpath.endswith('execution-router.md'):
            continue  # negations of retired lanes are intentional there
        try:
            text = read(path)
        except UnicodeDecodeError:
            continue
        for lane in RETIRED_LANES:
            if lane in text:
                errors.append(f'{relpath} references retired lane {lane}; canonical lanes are cloud-native/local-full/blocked')


def validate_cross_skill_links(errors: list[str]) -> None:
    bad = re.compile(r'`skills/[a-z0-9-]+/')
    for skill_md in sorted((ROOT / 'skills').rglob('*.md')):
        try:
            text = read(skill_md)
        except UnicodeDecodeError:
            continue
        for match in bad.findall(text):
            errors.append(f'{rel(skill_md)} uses repo-root-relative {match}…; use sibling-relative ../<skill>/ form so links resolve in every install layout')


def validate_script_references(errors: list[str]) -> None:
    pattern = re.compile(r'scripts/([a-z0-9_]+\.(?:py|sh))\b')
    fence = re.compile(r'```.*?```', re.DOTALL)
    for skill_md in sorted((ROOT / 'skills').rglob('*.md')):
        try:
            text = fence.sub('', read(skill_md))
        except UnicodeDecodeError:
            continue
        skill_root = skill_md.parent
        # walk up to the skill directory (the one containing SKILL.md or the playbooks/references parent)
        while skill_root.name in ('playbooks', 'references') and skill_root.parent != ROOT:
            skill_root = skill_root.parent
        for match in sorted(set(pattern.findall(text))):
            candidates = [
                skill_root / 'scripts' / match,
                ROOT / 'scripts' / match,
            ]
            if not any(c.exists() for c in candidates):
                errors.append(f'{rel(skill_md)} references scripts/{match} which resolves nowhere (skill-local or repo-root)')


def validate_router_md_consistency(errors: list[str]) -> None:
    md_path = ROOT / 'skills' / 'poteto-mode' / 'references' / 'execution-router.md'
    yaml_path = ROOT / 'skills' / 'poteto-mode' / 'references' / 'execution-router.yaml'
    if not md_path.exists() or not yaml_path.exists():
        return
    md_text = read(md_path)
    lanes = {'cloud-native', 'local-full', 'blocked'}
    table_rows = set(re.findall(r'^\| `([a-z-]+)` \|', md_text, re.MULTILINE))
    missing = lanes - table_rows
    extra = table_rows - lanes - {'Lane'} if table_rows else set()
    if missing:
        errors.append(f'execution-router.md lane table missing lanes: {sorted(missing)}')
    if extra:
        errors.append(f'execution-router.md lane table has non-canonical lanes: {sorted(extra)}')
    # the yaml lane keys must match the canonical set exactly
    yaml_lanes = set(re.findall(r'^  ([a-z-]+):\s*$', read(yaml_path), re.MULTILINE))
    if yaml_lanes != lanes:
        errors.append(f'execution-router.yaml lane keys drifted: {sorted(yaml_lanes)} vs {sorted(lanes)}')


def validate_context_pressure(errors: list[str]) -> None:
    """Keep the context-pressure protocol present in every worker-facing path."""
    required = (
        ROOT / 'skills/poteto-mode/worker.md',
        ROOT / 'skills/poteto-mode/SKILL.md',
    )
    for path in required:
        if not path.exists():
            errors.append(f'{rel(path)} is missing')
            continue
        text = read(path).lower()
        if 'context-limit warning' not in text or 'never reduce gates' not in text:
            errors.append(f'{rel(path)} must state that a context-limit warning never reduces gates or evidence')


NEVER_LOADING = ('~/.devin/skills',)


def validate_never_loading_paths(errors: list[str]) -> None:
    for base in (ROOT / 'skills', ROOT / 'docs', ROOT / 'automations', ROOT / 'agents', ROOT / 'README.md'):
        files = [base] if base.is_file() else sorted(base.rglob('*.md')) if base.is_dir() else []
        for path in files:
            relpath = rel(path)
            if relpath in LANE_HISTORY_ALLOWLIST:
                continue
            try:
                text = read(path)
            except UnicodeDecodeError:
                continue
            for bad in NEVER_LOADING:
                if bad in text:
                    errors.append(f'{relpath} references {bad}, which is not a Devin skill search path; skills placed there never load (use ~/.config/devin/skills)')


def validate_secrets(errors: list[str]) -> None:
    skip_parts = {'.git', 'node_modules'}
    candidates = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in skip_parts]
        for filename in filenames:
            candidates.append(Path(dirpath) / filename)
    for path in sorted(candidates):
        if not path.is_file() or any(part in skip_parts for part in path.parts):
            continue
        if path.suffix.lower() not in {'.md', '.json', '.py', '.sh', '.txt', '.tsv', '.yaml', '.yml'}:
            continue
        try:
            text = read(path)
        except UnicodeDecodeError:
            continue
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                errors.append(f'{rel(path)} may contain a secret')
                break


def validate_devin_runtime(errors: list[str], warnings: list[str]) -> None:
    """Run the runtime drift probe when a Devin runtime exists locally.

    The probe self-skips (exit 0, prints SKIP) where no CLI is installed —
    CI runners never have one — so this adds nothing but a note there and a
    real drift check on developer machines.
    """
    script = ROOT / 'scripts' / 'check_devin_runtime.py'
    try:
        proc = subprocess.run(
            [sys.executable, str(script), '--repo-root', str(ROOT)],
            capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as exc:
        warnings.append(f'check_devin_runtime.py could not run: {exc}')
        return
    if proc.returncode != 0:
        detail = proc.stdout.strip() or proc.stderr.strip()
        errors.append(f'check_devin_runtime.py reported drift:\n{detail}')
    else:
        for line in proc.stdout.splitlines():
            if line.startswith(('SKIP', 'UNKNOWN')):
                warnings.append(f'check_devin_runtime: {line.strip()}')


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    errors: list[str] = []
    warnings: list[str] = []
    validate_manifests(errors, warnings)
    validate_skills(errors, warnings)
    validate_agents(errors, warnings)
    validate_execution_router(errors)
    validate_router_md_consistency(errors)
    validate_lane_names(errors)
    validate_script_references(errors)
    validate_cross_skill_links(errors)
    validate_markdown_links(errors)
    validate_cloud_reference_routing(errors, warnings)
    validate_context_pressure(errors)
    validate_never_loading_paths(errors)
    validate_cursor_vocabulary(errors)
    validate_secrets(errors)
    validate_devin_runtime(errors, warnings)
    result = {
        'ok': not errors,
        'errors': errors,
        'warnings': warnings,
        'root': str(ROOT),
    }
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f'validate_plugin: {"PASS" if not errors else "FAIL"}')
        for item in errors:
            print('ERROR', item)
        for item in warnings:
            print('WARN ', item)
    return 0 if not errors else 1


if __name__ == '__main__':
    raise SystemExit(main())
