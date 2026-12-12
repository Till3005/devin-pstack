#!/usr/bin/env python3
"""Read-only adapter for Devin Desktop's local session database."""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
DEFAULT_DB = Path.home() / '.local/share/devin/cli/sessions.db'
REQUIRED = {
    'sessions': {'id', 'working_directory', 'created_at', 'last_activity_at', 'title', 'hidden'},
    'message_nodes': {'session_id', 'node_id', 'chat_message', 'created_at'},
}
OPTIONAL = {
    'tool_call_state': {'session_id', 'tool_call_id', 'tool_call_json', 'tool_call_update_json'},
    'subagent_heads': {'session_id', 'agent_id', 'chain_node_id', 'updated_at'},
    'live_row_times': {'session_id', 'row_key', 'started_at'},
}


def connect(path: Path) -> sqlite3.Connection:
    uri = 'file:' + str(path).replace('?', '%3f') + '?mode=ro'
    db = sqlite3.connect(uri, uri=True)
    db.row_factory = sqlite3.Row
    return db


def columns(db: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in db.execute(f'PRAGMA table_info({table})')}


def probe_schema(path: Path) -> dict[str, Any]:
    result: dict[str, Any] = {'path': str(path), 'schema_status': 'missing', 'tables': {}, 'source': 'local-sessions-db'}
    if not path.exists():
        return result
    try:
        db = connect(path)
        try:
            tables = {r[0] for r in db.execute("select name from sqlite_master where type='table'")}
            for table, required in {**REQUIRED, **OPTIONAL}.items():
                if table in tables:
                    cols = columns(db, table)
                    result['tables'][table] = {
                        'present': True,
                        'missing_columns': sorted(required - cols),
                    }
                else:
                    result['tables'][table] = {'present': False, 'missing_columns': sorted(required)}
            ok = all(
                result['tables'][t]['present'] and not result['tables'][t]['missing_columns']
                for t in REQUIRED
            )
            result['schema_status'] = 'schema-probed' if ok else 'schema-unknown'
        finally:
            db.close()
    except sqlite3.Error as exc:
        result['schema_status'] = 'unreadable'
        result['error'] = str(exc)
    return result


def parse_json(value: str | None) -> Any:
    if not value:
        return None
    try:
        return json.loads(value)
    except Exception:
        return None


def workspace_tokens(session: sqlite3.Row) -> list[str]:
    values = [session['working_directory'] or '']
    raw = session['workspace_dirs'] if 'workspace_dirs' in session.keys() else None
    parsed = parse_json(raw)
    if isinstance(parsed, list):
        values.extend(str(x) for x in parsed)
    elif isinstance(raw, str):
        values.append(raw)
    return [os.path.normpath(os.path.expanduser(v)) for v in values if v]


def workspace_matches(session: sqlite3.Row, workspace: str | None, all_workspaces: bool, include_parent: bool = False) -> bool:
    if all_workspaces or not workspace:
        return True
    wanted = os.path.normpath(os.path.abspath(os.path.expanduser(workspace)))
    for token in workspace_tokens(session):
        if token == wanted or token.startswith(wanted.rstrip(os.sep) + os.sep):
            return True
        if include_parent and wanted.startswith(token.rstrip(os.sep) + os.sep):
            return True
    return False


def message_content(raw: str | None) -> tuple[str, str | None]:
    data = parse_json(raw)
    if isinstance(data, dict):
        return str(data.get('content') or ''), data.get('role')
    return raw or '', None


def snippet(text: str, terms: list[str], width: int = 220) -> str:
    compact = ' '.join(text.split())
    if not compact:
        return ''
    lower = compact.lower()
    positions = [lower.find(t.lower()) for t in terms if t and lower.find(t.lower()) >= 0]
    pos = min(positions) if positions else 0
    start = max(0, pos - width // 3)
    end = min(len(compact), start + width)
    prefix = '…' if start else ''
    suffix = '…' if end < len(compact) else ''
    return prefix + compact[start:end] + suffix



def redact(value: Any) -> Any:
    if isinstance(value, dict):
        clean = {}
        for key, item in value.items():
            if any(word in str(key).lower() for word in ('secret', 'token', 'password', 'authorization', 'api_key', 'apikey')):
                clean[key] = '[redacted]'
            else:
                clean[key] = redact(item)
        return clean
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def compact_json(value: Any, limit: int = 600) -> str:
    text = json.dumps(redact(value), sort_keys=True, separators=(',', ':'))
    return text[:limit] + ('…' if len(text) > limit else '')


def tool_name(call: dict[str, Any], tool_call_id: str) -> str | None:
    """The discriminating tool name: _meta inference name first, then the
    `name:` prefix tool_call_ids carry (ACP-generated `call_<hex>`/`toolu_`
    ids are not names), then the acp kind."""
    meta = call.get('_meta') or {}
    name = meta.get('cognition.ai/inferenceToolName')
    if name:
        return str(name)
    prefix = tool_call_id.split(':', 1)[0] if ':' in tool_call_id else ''
    if prefix and not prefix.startswith(('call_', 'toolu_')):
        return prefix
    kind = call.get('kind')
    if kind:
        return str(kind)
    return prefix or None


def iso_to_seconds(value: Any) -> float | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp()
    except ValueError:
        return None


def seconds_to_iso(value: Any) -> str | None:
    if not isinstance(value, (int, float)):
        return None
    return datetime.fromtimestamp(value, tz=timezone.utc).isoformat()


def load_row_starts(db: sqlite3.Connection, session_id: str, tables: set[str]) -> dict[str, str]:
    """tool_call_id -> started_at from live_row_times (`tool:<id>` row keys)."""
    starts: dict[str, str] = {}
    if 'live_row_times' not in tables:
        return starts
    if not OPTIONAL['live_row_times'].issubset(columns(db, 'live_row_times')):
        return starts
    rows = db.execute(
        "select row_key, started_at from live_row_times where session_id=? and row_key like 'tool:%'",
        (session_id,),
    ).fetchall()
    for row in rows:
        starts[row['row_key'][len('tool:'):]] = row['started_at']
    return starts


def load_tool_result_meta(db: sqlite3.Connection, session_id: str) -> dict[str, dict[str, Any]]:
    """tool_call_id -> evidence the tool-result message node carries.

    role='tool' nodes join to tool_call_state on (session_id, tool_call_id)
    and add timing, cwd, exit code, success, and the raw output text under
    chat_message.metadata.extensions. More tool nodes exist than state rows
    (interrupted resolutions, subagent-side calls); the map is keyed by
    first-seen node per call."""
    out: dict[str, dict[str, Any]] = {}
    rows = db.execute(
        "select node_id, created_at, chat_message from message_nodes "
        "where session_id=? and json_extract(chat_message, '$.role')='tool' "
        "order by node_id asc",
        (session_id,),
    ).fetchall()
    for row in rows:
        msg = parse_json(row['chat_message'])
        if not isinstance(msg, dict):
            continue
        tool_call_id = msg.get('tool_call_id')
        if not tool_call_id or tool_call_id in out:
            continue
        ext = (msg.get('metadata') or {}).get('extensions') or {}
        timing = ext.get('chisel/tool_call_timing') or {}
        terminal = ext.get('chisel/terminal_output') or {}
        result = ext.get('chisel/tool_result_meta') or {}
        exit_info = terminal.get('exit') or {}
        out[str(tool_call_id)] = {
            'node_id': row['node_id'],
            'created_at': row['created_at'],
            'started_at': timing.get('started_at'),
            'finished_at': timing.get('finished_at'),
            'duration_ms': timing.get('duration_ms'),
            'cwd': terminal.get('cwd'),
            'exit_code': exit_info.get('exit_code'),
            'success': result.get('success'),
            'output_text': terminal.get('text'),
        }
    return out


def _update_output_text(update: dict[str, Any], result_meta: dict[str, Any]) -> str | None:
    texts: list[str] = []
    for item in update.get('content') or []:
        if not isinstance(item, dict):
            continue
        if item.get('type') != 'content':
            continue
        inner = item.get('content') or {}
        if isinstance(inner, dict) and inner.get('type') == 'text':
            texts.append(str(inner.get('text') or ''))
    if not texts and result_meta.get('output_text'):
        texts.append(str(result_meta['output_text']))
    merged = '\n'.join(t for t in texts if t)
    return merged or None


def _update_diffs(update: dict[str, Any]) -> list[dict[str, Any]]:
    diffs = []
    for item in update.get('content') or []:
        if not isinstance(item, dict) or item.get('type') != 'diff':
            continue
        meta = item.get('_meta') or {}
        diffs.append({
            'path': item.get('path'),
            'lines_added': meta.get('cognition.ai/linesAdded'),
            'lines_removed': meta.get('cognition.ai/linesRemoved'),
        })
    return diffs


def parse_tool_event(
    row: sqlite3.Row,
    result_meta: dict[str, Any],
    row_start: str | None,
    output_chars: int,
) -> dict[str, Any]:
    """One typed event from a tool_call_state row plus its joined metadata.

    JSON is parsed at this boundary; downstream consumers see typed fields,
    never serialized acp blobs."""
    call = parse_json(row['tool_call_json']) or {}
    update = parse_json(row['tool_call_update_json']) or {}
    meta = result_meta.get(row['tool_call_id']) or {}
    output = _update_output_text(update, meta)
    truncated = False
    if output is not None and output_chars >= 0 and len(output) > output_chars:
        output = output[:output_chars]
        truncated = True
    update_meta = update.get('_meta') or {}
    return {
        'tool_call_id': row['tool_call_id'],
        'tool': tool_name(call, row['tool_call_id']),
        'title': call.get('title'),
        'kind': call.get('kind'),
        'status': update.get('status'),
        'started_at': row_start or meta.get('started_at') or seconds_to_iso(meta.get('created_at')),
        'finished_at': meta.get('finished_at'),
        'duration_ms': meta.get('duration_ms'),
        'node_id': meta.get('node_id'),
        'node_created_at': meta.get('created_at'),
        'cwd': meta.get('cwd') or update_meta.get('cognition.ai/cwd'),
        'exit_code': meta.get('exit_code') or (update_meta.get('terminal_exit') or {}).get('exit_code'),
        'success': meta.get('success'),
        'raw_input': compact_json(call.get('rawInput') or {}),
        'input': redact(call.get('rawInput')),
        'output_text': output,
        'output_chars': len(output or ''),
        'output_truncated': truncated,
        'diffs': _update_diffs(update),
        'locations': [
            str(loc.get('path')) for loc in call.get('locations') or []
            if isinstance(loc, dict) and loc.get('path')
        ],
    }


def event_sort_key(event: dict[str, Any]) -> float:
    ts = iso_to_seconds(event.get('started_at')) or iso_to_seconds(event.get('finished_at'))
    if ts is not None:
        return ts
    # node created_at is epoch seconds and orders just like an ISO stamp
    created = event.get('node_created_at')
    if isinstance(created, (int, float)):
        return float(created)
    node_id = event.get('node_id')
    if isinstance(node_id, int):
        return float(node_id) / 1e9
    # untimed events keep insertion order by sorting after every timed one
    return float('inf')


def load_tool_events(db: sqlite3.Connection, session_id: str, output_chars: int = 400) -> tuple[str, list[dict[str, Any]]]:
    tables = {r[0] for r in db.execute("select name from sqlite_master where type='table'")}
    if 'tool_call_state' not in tables:
        return 'unavailable', []
    if not OPTIONAL['tool_call_state'].issubset(columns(db, 'tool_call_state')):
        return 'schema-unknown', []
    rows = db.execute(
        'select tool_call_id, tool_call_json, tool_call_update_json from tool_call_state where session_id=? order by rowid asc',
        (session_id,),
    ).fetchall()
    result_meta = load_tool_result_meta(db, session_id)
    row_starts = load_row_starts(db, session_id, tables)
    events = [
        parse_tool_event(row, result_meta, row_starts.get(row['tool_call_id']), output_chars)
        for row in rows
    ]
    events.sort(key=event_sort_key)
    return 'available', events


def load_subagent_heads(db: sqlite3.Connection, session_id: str) -> list[dict[str, Any]]:
    tables = {r[0] for r in db.execute("select name from sqlite_master where type='table'")}
    if 'subagent_heads' not in tables:
        return []
    if not OPTIONAL['subagent_heads'].issubset(columns(db, 'subagent_heads')):
        return []
    rows = db.execute(
        'select agent_id, chain_node_id, updated_at from subagent_heads where session_id=? order by updated_at asc',
        (session_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def resolve_session(db: sqlite3.Connection, args: argparse.Namespace) -> tuple[sqlite3.Row | None, dict[str, Any] | None]:
    """Shared gate for session-scoped reads: session exists and is inside the
    requested workspace scope."""
    session = db.execute('select * from sessions where id=?', (args.session_id,)).fetchone()
    if not session:
        return None, {'error': 'session not found'}
    if not workspace_matches(session, args.workspace, args.all_workspaces, getattr(args, 'include_parent_workspaces', False)):
        return None, {'error': 'session outside requested workspace'}
    return session, None


def event_failed(event: dict[str, Any]) -> bool:
    if event.get('success') is False:
        return True
    exit_code = event.get('exit_code')
    if isinstance(exit_code, int) and exit_code != 0:
        return True
    return event.get('status') in ('failed', 'error')


def filter_events(events: list[dict[str, Any]], args: argparse.Namespace) -> list[dict[str, Any]]:
    out = events
    tool = getattr(args, 'tool', None)
    kind = getattr(args, 'kind', None)
    if tool:
        out = [e for e in out if e.get('tool') == tool]
    if kind:
        out = [e for e in out if e.get('kind') == kind]
    if getattr(args, 'failed_only', False):
        out = [e for e in out if event_failed(e)]
    since = iso_to_seconds(getattr(args, 'since', None))
    until = iso_to_seconds(getattr(args, 'until', None))
    if since is not None:
        out = [e for e in out if event_sort_key(e) >= since]
    if until is not None:
        out = [e for e in out if event_sort_key(e) <= until]
    limit = getattr(args, 'limit', 0)
    if limit:
        out = out[:limit]
    return out


def session_header(session: sqlite3.Row) -> dict[str, Any]:
    return {
        'session_id': session['id'],
        'title': session['title'],
        'working_directory': session['working_directory'],
        'created_at': session['created_at'],
        'last_activity_at': session['last_activity_at'],
    }


def scoped_result(args: argparse.Namespace, extra: dict[str, Any]) -> dict[str, Any]:
    """Open the db, schema-probe, resolve the session, run `extra(db, session)`.

    Returns a result dict with schema/session errors already merged in."""
    path = Path(args.db).expanduser()
    probe = probe_schema(path)
    result: dict[str, Any] = {
        'schema_version': SCHEMA_VERSION,
        'source': 'local-sessions-db',
        'schema_status': probe['schema_status'],
        'session_id': args.session_id,
    }
    if probe['schema_status'] != 'schema-probed':
        result['error'] = 'local session database schema unavailable'
        return result
    db = connect(path)
    try:
        session, error = resolve_session(db, args)
        if error:
            result.update(error)
            return result
        result['session'] = session_header(session)
        result.update(extra(db, session))
        return result
    finally:
        db.close()


def events(args: argparse.Namespace) -> dict[str, Any]:
    def run(db: sqlite3.Connection, session: sqlite3.Row) -> dict[str, Any]:
        max_chars = getattr(args, 'max_chars', 600)
        status, loaded = load_tool_events(db, session['id'], output_chars=getattr(args, 'output_chars', 400))
        out: dict[str, Any] = {
            'tool_evidence_status': status,
            'events': filter_events(loaded, args),
        }
        if getattr(args, 'include_messages', False):
            merged: list[dict[str, Any]] = []
            for row in chain_messages(db, session):
                content, role = message_content(row['chat_message'])
                if role not in ('user', 'assistant'):
                    continue
                merged.append({
                    'type': 'message',
                    'role': role,
                    'node_id': row['node_id'],
                    'created_at': row['created_at'],
                    'created_at_iso': seconds_to_iso(row['created_at']),
                    'content': content[: max_chars],
                    'truncated': len(content) > max_chars,
                })
            timeline = [{'type': 'tool_call', **e} for e in out['events']] + merged
            timeline.sort(key=lambda item: (
                event_sort_key(item) if item['type'] == 'tool_call'
                else float(item.get('created_at') or 0)
            ))
            out['timeline'] = timeline
        return out

    return scoped_result(args, run)


def files(args: argparse.Namespace) -> dict[str, Any]:
    """Per-path evidence: which files the session read and edited, with
    diff sizes and first/last touch times."""
    def run(db: sqlite3.Connection, session: sqlite3.Row) -> dict[str, Any]:
        status, loaded = load_tool_events(db, session['id'], output_chars=0)
        found: dict[str, dict[str, Any]] = {}

        def record(path: str, op: str, event: dict[str, Any], diff: dict[str, Any] | None = None) -> None:
            entry = found.setdefault(path, {
                'path': path, 'reads': 0, 'edits': 0,
                'lines_added': 0, 'lines_removed': 0,
                'first_at': event.get('started_at'), 'last_at': event.get('started_at'),
                'tool_call_ids': [],
            })
            entry[op] += 1
            if diff:
                entry['lines_added'] += diff.get('lines_added') or 0
                entry['lines_removed'] += diff.get('lines_removed') or 0
            ts = event_sort_key(event)
            for key in ('first_at', 'last_at'):
                current = iso_to_seconds(entry[key])
                if current is None or (key == 'first_at' and ts < current) or (key == 'last_at' and ts > current):
                    entry[key] = event.get('started_at')
            entry['tool_call_ids'].append(event['tool_call_id'])

        for event in loaded:
            for diff in event.get('diffs') or []:
                if diff.get('path'):
                    record(str(diff['path']), 'edits', event, diff)
            for path in event.get('locations') or []:
                record(path, 'reads', event)
            # Edit calls whose update carried no diff (pending/interrupted)
            if event.get('kind') == 'edit' and not event.get('diffs'):
                raw = event.get('input') or {}
                path = raw.get('file_path') if isinstance(raw, dict) else None
                if path:
                    record(str(path), 'edits', event)

        ordered = sorted(found.values(), key=lambda e: (iso_to_seconds(e['first_at']) or 0.0))
        return {'tool_evidence_status': status, 'files': ordered}

    return scoped_result(args, run)


def commands(args: argparse.Namespace) -> dict[str, Any]:
    """Shell-level evidence: every execute call's command, cwd, exit code,
    and duration. --failed-only keeps just the failures."""
    def run(db: sqlite3.Connection, session: sqlite3.Row) -> dict[str, Any]:
        status, loaded = load_tool_events(db, session['id'], output_chars=0)
        exec_events = [
            e for e in loaded
            if e.get('kind') == 'execute' or e.get('tool') == 'exec'
        ]
        rows = []
        for e in exec_events:
            raw = e.get('input') or {}
            rows.append({
                'tool_call_id': e['tool_call_id'],
                'title': e.get('title'),
                'command': raw.get('command') if isinstance(raw, dict) else None,
                'cwd': e.get('cwd'),
                'exit_code': e.get('exit_code'),
                'started_at': e.get('started_at'),
                'duration_ms': e.get('duration_ms'),
                'status': e.get('status'),
                'success': e.get('success'),
            })
        if getattr(args, 'failed_only', False):
            rows = [r for r in rows if event_failed(r)]
        return {'tool_evidence_status': status, 'commands': rows, 'command_count': len(rows)}

    return scoped_result(args, run)


def subagents(args: argparse.Namespace) -> dict[str, Any]:
    """Subagent structure: each head resolved to the kickoff snippet at its
    chain node, so a reviewer sees which workers ran without reading chains."""
    def run(db: sqlite3.Connection, session: sqlite3.Row) -> dict[str, Any]:
        heads = load_subagent_heads(db, session['id'])
        out = []
        for head in heads:
            row = db.execute(
                'select chat_message from message_nodes where session_id=? and node_id=?',
                (session['id'], head['chain_node_id']),
            ).fetchone()
            content, role = message_content(row['chat_message']) if row else ('', None)
            out.append({
                'agent_id': head['agent_id'],
                'chain_node_id': head['chain_node_id'],
                'updated_at': head['updated_at'],
                'updated_at_iso': seconds_to_iso(head['updated_at']),
                'head_role': role,
                'head_snippet': content[:240],
            })
        return {'subagents': out, 'subagent_count': len(out)}

    return scoped_result(args, run)


def agent_log(args: argparse.Namespace) -> dict[str, Any]:
    """Parse an ATIF agent_logs export (`devin --export`) into the same
    evidence vocabulary. The file is opt-in output, so this never feeds
    the schema probe."""
    path = Path(args.path).expanduser()
    result: dict[str, Any] = {'source': 'agent-log', 'path': str(path)}
    if not path.exists():
        result['error'] = 'agent log not found'
        return result
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        result['error'] = f'agent log unreadable: {exc}'
        return result
    if not isinstance(data, dict):
        result['error'] = 'agent log is not an ATIF object'
        return result
    agent = data.get('agent') or {}
    steps = []
    for step in data.get('steps') or []:
        if not isinstance(step, dict):
            continue
        message = step.get('message') or ''
        tool_calls = []
        for call in step.get('tool_calls') or []:
            if not isinstance(call, dict):
                continue
            tool_calls.append({
                'tool_call_id': call.get('tool_call_id'),
                'function_name': call.get('function_name'),
                'arguments': compact_json(call.get('arguments'), limit=400),
            })
        steps.append({
            'step_id': step.get('step_id'),
            'timestamp': step.get('timestamp'),
            'source': step.get('source'),
            'message': message[: getattr(args, 'max_chars', 600)],
            'message_truncated': len(message) > getattr(args, 'max_chars', 600),
            'tool_calls': tool_calls,
        })
    result.update({
        'schema_version': data.get('schema_version'),
        'session_id': data.get('session_id'),
        'agent': {
            'name': agent.get('name'),
            'version': agent.get('version'),
            'model_name': agent.get('model_name'),
            'tool_count': len(agent.get('tool_definitions') or []),
        },
        'step_count': len(steps),
        'steps': steps,
        'final_metrics': data.get('final_metrics'),
    })
    return result


def load_sessions(db: sqlite3.Connection, since: int, workspace: str | None, all_workspaces: bool, include_parent: bool = False) -> list[sqlite3.Row]:
    rows = db.execute(
        'select * from sessions where coalesce(hidden,0)=0 and last_activity_at >= ? order by last_activity_at desc',
        (since,),
    ).fetchall()
    return [row for row in rows if workspace_matches(row, workspace, all_workspaces, include_parent)]


def chain_messages(db: sqlite3.Connection, session: sqlite3.Row) -> list[sqlite3.Row]:
    """Message rows on the session's main chain.

    message_nodes is a forest: the main agent chain plus subagent and
    context-branch chains that each re-record the shared prefix messages.
    Walking parent_node_id from sessions.main_chain_id yields the canonical
    transcript without those transcription duplicates. When the head is
    unknown we return every node rather than guessing.
    """
    head = session['main_chain_id'] if 'main_chain_id' in session.keys() else None
    if head is not None and str(head) != '':
        rows = db.execute(
            'with recursive chain(node_id) as ('
            '  select ? union'
            '  select m.parent_node_id from message_nodes m'
            '  join chain c on c.node_id = m.node_id'
            '  where m.session_id = ? and m.parent_node_id is not null)'
            ' select node_id, chat_message, created_at from message_nodes'
            ' where session_id = ? and node_id in (select node_id from chain)'
            ' order by created_at asc, node_id asc',
            (head, session['id'], session['id']),
        ).fetchall()
        if rows:
            return rows
    return db.execute(
        'select node_id, chat_message, created_at from message_nodes where session_id=? order by created_at asc',
        (session['id'],),
    ).fetchall()


def search(args: argparse.Namespace) -> dict[str, Any]:
    path = Path(args.db).expanduser()
    probe = probe_schema(path)
    result: dict[str, Any] = {
        'schema_version': SCHEMA_VERSION,
        'source': 'local-sessions-db',
        'schema_status': probe['schema_status'],
        'query': args.query,
        'workspace': args.workspace,
        'results': [],
    }
    if probe['schema_status'] != 'schema-probed':
        result['error'] = 'local session database schema unavailable'
        return result

    terms = [t for t in args.query.split() if t.strip()] or [args.query]
    since = int(time.time()) - args.days * 86400
    db = connect(path)
    try:
        sessions = load_sessions(db, since, args.workspace, args.all_workspaces, getattr(args, 'include_parent_workspaces', False))
        for session in sessions:
            sid = session['id']
            rows = chain_messages(db, session)
            matches = []
            for row in rows:
                content, role = message_content(row['chat_message'])
                haystack = content.lower()
                if any(t.lower() in haystack for t in terms):
                    matches.append({
                        'node_id': row['node_id'],
                        'created_at': row['created_at'],
                        'role': role,
                        'snippet': snippet(content, terms, args.snippet_chars),
                    })
            title = session['title'] or ''
            title_match = any(t.lower() in title.lower() for t in terms)
            if matches or title_match:
                result['results'].append({
                    'session_id': sid,
                    'title': title,
                    'working_directory': session['working_directory'],
                    'created_at': session['created_at'],
                    'last_activity_at': session['last_activity_at'],
                    'title_match': title_match,
                    'matches': matches[: args.matches_per_session],
                    'match_count': len(matches),
                })
            if len(result['results']) >= args.limit:
                break
    finally:
        db.close()
    if (
        not result['results']
        and args.workspace
        and not args.all_workspaces
        and not getattr(args, 'include_parent_workspaces', False)
    ):
        print(
            '0 results — if sessions may live in parent workspaces, retry with --include-parent-workspaces',
            file=sys.stderr,
        )
    return result


def list_sessions(args: argparse.Namespace) -> dict[str, Any]:
    path = Path(args.db).expanduser()
    probe = probe_schema(path)
    result: dict[str, Any] = {
        'schema_version': SCHEMA_VERSION,
        'source': 'local-sessions-db',
        'schema_status': probe['schema_status'],
        'workspace': args.workspace,
        'sessions': [],
    }
    if probe['schema_status'] != 'schema-probed':
        result['error'] = 'local session database schema unavailable'
        return result
    since = int(time.time()) - args.days * 86400 if args.days else 0
    db = connect(path)
    try:
        sessions = load_sessions(db, since, args.workspace, args.all_workspaces, getattr(args, 'include_parent_workspaces', False))
        for session in sessions[: args.limit]:
            result['sessions'].append({
                'session_id': session['id'],
                'title': session['title'],
                'working_directory': session['working_directory'],
                'created_at': session['created_at'],
                'last_activity_at': session['last_activity_at'],
                'message_count': len(chain_messages(db, session)),
            })
    finally:
        db.close()
    return result


def get_session(args: argparse.Namespace) -> dict[str, Any]:
    def run(db: sqlite3.Connection, session: sqlite3.Row) -> dict[str, Any]:
        rows = chain_messages(db, session)[: args.max_messages]
        messages = []
        for row in rows:
            content, role = message_content(row['chat_message'])
            messages.append({
                'node_id': row['node_id'],
                'created_at': row['created_at'],
                'role': role,
                'content': content[: args.max_chars],
                'truncated': len(content) > args.max_chars,
            })
        tool_status, tool_events = load_tool_events(db, session['id'], output_chars=getattr(args, 'output_chars', 400))
        return {
            'messages': messages,
            'tool_evidence_status': tool_status,
            'tool_calls': tool_events,
            'subagent_heads': load_subagent_heads(db, session['id']),
        }

    return scoped_result(args, run)


def emit(data: dict[str, Any]) -> None:
    print(json.dumps(data, indent=2, sort_keys=True))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--db', default=str(DEFAULT_DB))
    sub = parser.add_subparsers(dest='command', required=True)

    sub.add_parser('schema')

    search_p = sub.add_parser('search')
    search_p.add_argument('--query', required=True)
    search_p.add_argument('--days', type=int, default=7)
    search_p.add_argument('--workspace', default=os.getcwd())
    search_p.add_argument('--all-workspaces', action='store_true')
    search_p.add_argument('--include-parent-workspaces', action='store_true')
    search_p.add_argument('--limit', type=int, default=10)
    search_p.add_argument('--matches-per-session', type=int, default=3)
    search_p.add_argument('--snippet-chars', type=int, default=220)

    list_p = sub.add_parser('list')
    list_p.add_argument('--workspace', default=os.getcwd())
    list_p.add_argument('--all-workspaces', action='store_true')
    list_p.add_argument('--include-parent-workspaces', action='store_true')
    list_p.add_argument('--days', type=int, default=0)
    list_p.add_argument('--limit', type=int, default=10)

    def add_scope(p: argparse.ArgumentParser) -> None:
        p.add_argument('--workspace', default=os.getcwd())
        p.add_argument('--all-workspaces', action='store_true')
        p.add_argument('--include-parent-workspaces', action='store_true')

    get_p = sub.add_parser('get')
    get_p.add_argument('--session-id', required=True)
    add_scope(get_p)
    get_p.add_argument('--max-messages', type=int, default=80)
    get_p.add_argument('--max-chars', type=int, default=1200)
    get_p.add_argument('--output-chars', type=int, default=400)

    events_p = sub.add_parser('events')
    events_p.add_argument('--session-id', required=True)
    add_scope(events_p)
    events_p.add_argument('--tool', default=None)
    events_p.add_argument('--kind', default=None)
    events_p.add_argument('--failed-only', action='store_true')
    events_p.add_argument('--since', default=None, help='ISO8601 lower bound on event start')
    events_p.add_argument('--until', default=None, help='ISO8601 upper bound on event start')
    events_p.add_argument('--limit', type=int, default=0)
    events_p.add_argument('--output-chars', type=int, default=400,
                         help='chars of each tool output kept; -1 keeps all, 0 drops output')
    events_p.add_argument('--include-messages', action='store_true',
                         help='add a merged timeline of user/assistant messages and tool calls')
    events_p.add_argument('--max-chars', type=int, default=600,
                         help='per-message chars kept in the merged timeline')

    files_p = sub.add_parser('files')
    files_p.add_argument('--session-id', required=True)
    add_scope(files_p)

    commands_p = sub.add_parser('commands')
    commands_p.add_argument('--session-id', required=True)
    add_scope(commands_p)
    commands_p.add_argument('--failed-only', action='store_true')

    subagents_p = sub.add_parser('subagents')
    subagents_p.add_argument('--session-id', required=True)
    add_scope(subagents_p)

    agentlog_p = sub.add_parser('agentlog')
    agentlog_p.add_argument('--path', required=True,
                           help='path to an ATIF export (agent_logs/devin-<session>.json)')
    agentlog_p.add_argument('--max-chars', type=int, default=600)

    args = parser.parse_args()
    if args.command == 'schema':
        emit(probe_schema(Path(args.db).expanduser()))
        return 0
    handlers = {
        'search': search,
        'list': list_sessions,
        'get': get_session,
        'events': events,
        'files': files,
        'commands': commands,
        'subagents': subagents,
        'agentlog': agent_log,
    }
    data = handlers[args.command](args)
    emit(data)
    return 0 if 'error' not in data else 2


if __name__ == '__main__':
    sys.exit(main())
