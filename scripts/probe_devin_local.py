#!/usr/bin/env python3
"""Probe the local Devin Desktop/CLI capability surface without reading secrets."""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = 1
APP_CLI = Path('/Applications/Devin.app/Contents/Resources/app/extensions/windsurf/devin/bin/devin')
HOME = Path.home()


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')


def run(cmd: list[str], timeout: int = 8) -> dict:
    try:
        proc = subprocess.run(cmd, text=True, capture_output=True, timeout=timeout)
        return {
            'ok': proc.returncode == 0,
            'returncode': proc.returncode,
            'stdout': proc.stdout.strip(),
            'stderr': proc.stderr.strip(),
        }
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {'ok': False, 'returncode': None, 'stdout': '', 'stderr': str(exc)}


def redact_path(path: Path) -> str:
    try:
        return str(path).replace(str(HOME), '~', 1)
    except Exception:
        return str(path)


def first_existing(paths: list[Path]) -> Path | None:
    return next((p for p in paths if p.exists()), None)


def find_devin_cli() -> dict:
    on_path = shutil.which('devin')
    candidates = [APP_CLI, HOME / 'Applications/Devin.app/Contents/Resources/app/extensions/windsurf/devin/bin/devin']
    bundled = first_existing(candidates)
    selected = Path(on_path) if on_path else bundled
    result = {
        'on_path': bool(on_path),
        'path_on_path': on_path,
        'bundled_path': redact_path(bundled) if bundled else None,
        'selected_path': redact_path(selected) if selected else None,
        'version': None,
        'auth': {'status': 'not-probed', 'detail': None},
        'models': {'status': 'not-probed', 'count': None},
    }
    if not selected:
        result['auth'] = {'status': 'unavailable', 'detail': 'devin CLI binary not found'}
        result['models'] = {'status': 'unavailable', 'count': None}
        return result

    version = run([str(selected), '--version'])
    result['version'] = version['stdout'].splitlines()[0] if version['ok'] and version['stdout'] else None
    result['version_probe'] = {'ok': version['ok'], 'error': version['stderr'] or None}

    auth = run([str(selected), 'auth', 'status'])
    auth_text = (auth['stdout'] + '\n' + auth['stderr']).strip()
    if auth['ok'] and 'not logged in' not in auth_text.lower():
        state = 'authenticated'
    elif 'not logged in' in auth_text.lower():
        state = 'not-logged-in'
    else:
        state = 'unknown'
    result['auth'] = {'status': state, 'detail': auth_text.splitlines()[0] if auth_text else None}

    models = run([str(selected), 'models', 'list', '--format', 'json'], timeout=12)
    if models['ok']:
        count = None
        try:
            parsed = json.loads(models['stdout'])
            if isinstance(parsed, list):
                count = len(parsed)
            elif isinstance(parsed, dict):
                for key in ('models', 'data', 'items'):
                    if isinstance(parsed.get(key), list):
                        count = len(parsed[key])
                        break
        except json.JSONDecodeError:
            pass
        result['models'] = {'status': 'available', 'count': count}
    elif 'not logged in' in (models['stderr'] + models['stdout']).lower():
        result['models'] = {'status': 'blocked-unauthenticated', 'count': None}
    else:
        result['models'] = {'status': 'unavailable', 'count': None, 'error': models['stderr'] or models['stdout'] or None}
    return result


def read_json_keys(path: Path) -> dict:
    if not path.exists():
        return {'present': False, 'path': redact_path(path)}
    try:
        data = json.loads(path.read_text())
    except Exception as exc:
        return {'present': True, 'path': redact_path(path), 'parse_error': str(exc)}
    keys = sorted(data.keys()) if isinstance(data, dict) else []
    return {'present': True, 'path': redact_path(path), 'top_level_keys': keys}


def probe_mcp_config() -> dict:
    config_path = HOME / '.config/devin/config.json'
    base = read_json_keys(config_path)
    servers = []
    devin_cloud_declared = False
    if base.get('present') and 'parse_error' not in base:
        try:
            data = json.loads(config_path.read_text())
            for key in ('mcpServers', 'mcp_servers', 'mcp'):
                value = data.get(key)
                if isinstance(value, dict):
                    servers.extend(sorted(value.keys()))
            devin_cloud_declared = any('devin' in name.lower() for name in servers)
        except Exception:
            pass
    return {
        'config_file': base,
        'server_names': sorted(set(servers)),
        'devin_cloud_declared': devin_cloud_declared,
        'secret_values_read': False,
    }


def table_columns(db: sqlite3.Connection, table: str) -> list[str]:
    try:
        return [row[1] for row in db.execute(f'PRAGMA table_info({table})')]
    except sqlite3.Error:
        return []


def probe_sessions_db() -> dict:
    path = HOME / '.local/share/devin/cli/sessions.db'
    result = {'path': redact_path(path), 'status': 'missing', 'tables': [], 'key_columns': {}, 'counts': {}}
    if not path.exists():
        return result
    try:
        uri = 'file:' + str(path).replace('?', '%3f') + '?mode=ro'
        db = sqlite3.connect(uri, uri=True)
        try:
            rows = db.execute("select name from sqlite_master where type='table' order by name").fetchall()
            tables = [r[0] for r in rows]
            result['tables'] = tables
            for table in ('sessions', 'message_nodes', 'message_search', 'tool_call_state', 'subagent_heads', 'live_row_times', 'session_window_tools'):
                if table in tables:
                    result['key_columns'][table] = table_columns(db, table)
                    try:
                        result['counts'][table] = db.execute(f'select count(*) from {table}').fetchone()[0]
                    except sqlite3.Error:
                        pass
            required = {'sessions', 'message_nodes'}
            result['status'] = 'schema-probed' if required.issubset(set(tables)) else 'schema-incomplete'
        finally:
            db.close()
    except sqlite3.Error as exc:
        result['status'] = 'unreadable'
        result['error'] = str(exc)
    return result


def probe_plugins() -> dict:
    base = HOME / '.local/share/devin/cli/plugins_cache'
    result = {'cache_present': base.exists(), 'path': redact_path(base), 'installed_manifest': read_json_keys(base / 'installed.json')}
    if not base.exists():
        return result
    matches = sorted(str(p.relative_to(base)) for p in base.glob('**/*devin-pstack*') if p.is_dir())
    result['devin_pstack_cache_dirs'] = matches[:20]
    result['devin_pstack_cache_count'] = len(matches)
    return result


def load_tool_surface(arg: str | None) -> dict:
    raw = arg or os.environ.get('PSTACK_TOOL_SURFACE', '')
    if not raw:
        return {'status': 'unknown', 'tools': [], 'source': 'not-provided'}
    if Path(raw).exists():
        try:
            data = json.loads(Path(raw).read_text())
            tools = data.get('tools', data) if isinstance(data, dict) else data
        except Exception as exc:
            return {'status': 'invalid', 'tools': [], 'source': raw, 'error': str(exc)}
    else:
        tools = [x.strip() for x in raw.split(',') if x.strip()]
    return {'status': 'provided', 'tools': sorted(set(tools)), 'source': 'argument-or-env'}


def derive_capabilities(tool_surface: dict, sessions_db: dict, cli: dict) -> dict:
    tools = set(tool_surface.get('tools') or [])
    cloud_tools = {
        'devin_session_create', 'devin_session_interact', 'devin_session_events', 'devin_session_search',
        'devin_automation_manage', 'devin_reminder_manage', 'devin_review_manage', 'run_workflow',
        'git_take_over_pr', 'git_pr_checks', 'git_stack', 'git_view_pr',
    }
    has_surface = tool_surface.get('status') == 'provided'
    generic_client_tools = {'mcp_call_tool', 'mcp_list_tools', 'mcp_list_servers', 'mcp_read_resource'}
    mcp_names = sorted(
        t for t in tools
        if t not in generic_client_tools and (
            t.startswith('mcp__devin') or 'devin-cloud' in t.lower()
        )
    )
    return {
        'surface': os.environ.get('PSTACK_SURFACE', 'unknown'),
        'control_plane': {
            'devin_mcp': 'unknown' if not has_surface else ('connected' if mcp_names else 'absent'),
            'mcp_tool_names_observed': mcp_names,
        },
        'local_execution': {
            'subagents': ('enabled' if 'run_subagent' in tools else 'absent') if has_surface else 'unknown',
            'write_permissions': 'unknown',
            'isolation': 'worktree-available' if shutil.which('git') else 'unavailable',
            'scheduler': 'available' if shutil.which('launchctl') or sys.platform.startswith('linux') else 'unavailable',
            'docker': 'present' if shutil.which('docker') else 'absent',
            'sandbox': 'available' if sys.platform == 'darwin' else 'unknown',
        },
        'memory': {
            'local_sessions_db': sessions_db.get('status', 'unknown'),
            'cloud_session_search': ('available' if 'devin_session_search' in tools else 'unavailable') if has_surface else 'unknown',
        },
        'durability': {
            'unattended_execution': 'unknown' if not has_surface else ('cloud-durable' if cloud_tools.intersection(tools) or mcp_names else 'open-session-only')
        },
        'models': {
            'cloud_modes': ['normal', 'fast', 'fusion', 'lite', 'ultra', 'fast-ultra', 'swe-2-medium', 'swe-2-high', 'swe-2-max'],
            'local_models_probe': cli.get('models', {}),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--json', action='store_true', help='print JSON (default)')
    parser.add_argument('--output', help='write JSON to this path')
    parser.add_argument('--tool-surface', help='comma-separated tool names or path to JSON tool list observed in-session')
    args = parser.parse_args()

    cli = find_devin_cli()
    sessions_db = probe_sessions_db()
    tool_surface = load_tool_surface(args.tool_surface)
    report = {
        'schema_version': SCHEMA_VERSION,
        'generated_at': utc_now(),
        'host': {
            'system': platform.system(),
            'release': platform.release(),
            'machine': platform.machine(),
            'python': platform.python_version(),
        },
        'devin_cli': cli,
        'desktop_app': {'present': Path('/Applications/Devin.app').exists()},
        'mcp_config': probe_mcp_config(),
        'plugins': probe_plugins(),
        'local_sessions_db': sessions_db,
        'tool_surface': tool_surface,
        'capabilities': derive_capabilities(tool_surface, sessions_db, cli),
    }
    text = json.dumps(report, indent=2, sort_keys=True) + '\n'
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text)
    sys.stdout.write(text)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
