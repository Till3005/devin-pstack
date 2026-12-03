#!/usr/bin/env python3
"""Read-only adapter for Devin Desktop's local session database."""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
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


def load_tool_events(db: sqlite3.Connection, session_id: str) -> tuple[str, list[dict[str, Any]]]:
    tables = {r[0] for r in db.execute("select name from sqlite_master where type='table'")}
    if 'tool_call_state' not in tables:
        return 'unavailable', []
    if not OPTIONAL['tool_call_state'].issubset(columns(db, 'tool_call_state')):
        return 'schema-unknown', []
    rows = db.execute(
        'select tool_call_id, tool_call_json, tool_call_update_json from tool_call_state where session_id=? order by rowid asc',
        (session_id,),
    ).fetchall()
    events = []
    for row in rows:
        call = parse_json(row['tool_call_json']) or {}
        update = parse_json(row['tool_call_update_json']) or {}
        events.append({
            'tool_call_id': row['tool_call_id'],
            'title': call.get('title'),
            'kind': call.get('kind'),
            'status': update.get('status'),
            'raw_input': compact_json(call.get('rawInput') or {}),
        })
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
        session = db.execute('select * from sessions where id=?', (args.session_id,)).fetchone()
        if not session:
            result['error'] = 'session not found'
            return result
        if not workspace_matches(session, args.workspace, args.all_workspaces, getattr(args, 'include_parent_workspaces', False)):
            result['error'] = 'session outside requested workspace'
            return result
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
        result['session'] = {
            'session_id': session['id'],
            'title': session['title'],
            'working_directory': session['working_directory'],
            'created_at': session['created_at'],
            'last_activity_at': session['last_activity_at'],
        }
        tool_status, tool_events = load_tool_events(db, args.session_id)
        result['messages'] = messages
        result['tool_evidence_status'] = tool_status
        result['tool_calls'] = tool_events
        result['subagent_heads'] = load_subagent_heads(db, args.session_id)
        return result
    finally:
        db.close()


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

    get_p = sub.add_parser('get')
    get_p.add_argument('--session-id', required=True)
    get_p.add_argument('--workspace', default=os.getcwd())
    get_p.add_argument('--all-workspaces', action='store_true')
    get_p.add_argument('--include-parent-workspaces', action='store_true')
    get_p.add_argument('--max-messages', type=int, default=80)
    get_p.add_argument('--max-chars', type=int, default=1200)

    args = parser.parse_args()
    if args.command == 'schema':
        emit(probe_schema(Path(args.db).expanduser()))
        return 0
    if args.command == 'search':
        data = search(args)
    elif args.command == 'list':
        data = list_sessions(args)
    else:
        data = get_session(args)
    emit(data)
    return 0 if 'error' not in data else 2


if __name__ == '__main__':
    sys.exit(main())
