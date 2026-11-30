#!/usr/bin/env python3
"""Validate the devin-pstack plugin contract for Devin Desktop local and cloud use."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOUD_TOOLS = [
    'devin_session_create', 'devin_session_interact', 'devin_session_events', 'devin_session_search',
    'devin_automation_manage', 'devin_reminder_manage', 'devin_review_manage', 'devin_session_gather',
    'devin_schedule_manage', 'devin_playbook_manage', 'devin_knowledge_manage', 'run_workflow',
    'git_take_over_pr', 'git_pr_checks', 'git_stack', 'git_view_pr',
]
LANE_TOKENS = ['cloud-native', 'cloud-via-mcp', 'local-subagent', 'cloud lane', 'blocked lane']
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

    mcp = validate_json_file(ROOT / '.mcp.json', errors, required=True)
    if mcp is not None:
        servers = mcp.get('mcpServers')
        if not isinstance(servers, dict) or not servers:
            errors.append('.mcp.json must contain a non-empty mcpServers object')
        else:
            devin_cloud = servers.get('devin-cloud')
            if not isinstance(devin_cloud, dict):
                errors.append('.mcp.json missing mcpServers.devin-cloud')
            elif devin_cloud.get('url') != 'https://mcp.devin.ai/mcp':
                errors.append('mcpServers.devin-cloud.url must be https://mcp.devin.ai/mcp')
        serialized = json.dumps(mcp)
        if re.search(r'cog_[A-Za-z0-9_\-]{8,}', serialized):
            errors.append('.mcp.json appears to contain a real Devin API key')
    else:
        warnings.append('.mcp.json missing; optional Devin Cloud lane cannot be predeclared')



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
    for lane in ('cloud-native', 'cloud-via-mcp', 'local-subagent', 'blocked'):
        if lane not in text:
            errors.append(f'execution-router.yaml missing lane {lane}')
    cloud_expected = {'vm-isolation', 'cross-platform', 'cloud-agent-modes', 'durable', 'automations', 'review', 'live-pr-takeover', 'cloud-history'}
    local_expected = {'same-machine', 'local-ui', 'local-history'}
    if yaml_list(text, 'cloud_only_requirements') != cloud_expected:
        errors.append('execution-router.yaml cloud_only_requirements drifted from the router contract')
    if yaml_list(text, 'local_only_requirements') != local_expected:
        errors.append('execution-router.yaml local_only_requirements drifted from the router contract')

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
        if 'disable-model-invocation' in data:
            errors.append(f'{rel(path)} uses disable-model-invocation, which makes Devin skills unreachable')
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


def validate_markdown_links(errors: list[str]) -> None:
    link_re = re.compile(r'\[[^\]]+\]\(([^)]+)\)')
    for path in sorted(ROOT.glob('**/*.md')):
        if '.git' in path.parts:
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


def validate_secrets(errors: list[str]) -> None:
    skip_parts = {'.git', 'node_modules'}
    for path in sorted(ROOT.glob('**/*')):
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
    validate_markdown_links(errors)
    validate_cloud_reference_routing(errors, warnings)
    validate_secrets(errors)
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
