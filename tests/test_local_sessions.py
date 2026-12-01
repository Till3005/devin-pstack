import json
import os
import sqlite3
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import local_sessions


class LocalSessionsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / 'sessions.db'
        db = sqlite3.connect(self.db_path)
        db.execute('create table sessions (id text, working_directory text, backend_type text, model text, agent_mode text, created_at integer, last_activity_at integer, title text, main_chain_id text, shell_last_seen_index integer, cogs_json text, workspace_dirs text, hidden integer, metadata text)')
        db.execute('create table message_nodes (row_id integer, session_id text, node_id text, parent_node_id text, chat_message text, created_at integer, metadata text)')
        db.execute('create table tool_call_state (session_id text, tool_call_id text, tool_call_json text, tool_call_update_json text, source_node_ids text)')
        db.execute('create table subagent_heads (session_id text, agent_id text, chain_node_id integer, updated_at integer)')
        now = 2000000000
        db.execute('insert into sessions values (?,?,?,?,?,?,?,?,?,?,?,?,?,?)', ('s1', '/repo', '', '', '', now, now, 'router work', '', 0, '', '["/repo"]', 0, ''))
        db.execute('insert into sessions values (?,?,?,?,?,?,?,?,?,?,?,?,?,?)', ('s2', '/other', '', '', '', now, now, 'other work', '', 0, '', '["/other"]', 0, ''))
        msg = {'role': 'user', 'content': 'please investigate the execution router', 'message_id': 'm1', 'metadata': {}}
        db.execute('insert into message_nodes values (?,?,?,?,?,?,?)', (1, 's1', 'n1', '', json.dumps(msg), now, ''))
        db.execute('insert into message_nodes values (?,?,?,?,?,?,?)', (2, 's2', 'n2', '', json.dumps(msg), now, ''))
        call = {'title': 'read file', 'kind': 'read', 'toolCallId': 't1', 'rawInput': {'path': '/repo/a.py', 'token': 'secret-value'}}
        update = {'toolCallId': 't1', 'status': 'completed', 'content': []}
        db.execute('insert into tool_call_state values (?,?,?,?,?)', ('s1', 't1', json.dumps(call), json.dumps(update), ''))
        db.execute('insert into subagent_heads values (?,?,?,?)', ('s1', 'agent1', 1, now))
        db.commit()
        db.close()

    def tearDown(self):
        self.tmp.cleanup()

    def args(self, **kw):
        base = dict(
            db=str(self.db_path), query='execution router', days=30, workspace='/repo',
            all_workspaces=False, include_parent_workspaces=False, limit=10, matches_per_session=3, snippet_chars=120,
            session_id='s1', max_messages=10, max_chars=200,
        )
        base.update(kw)
        return Namespace(**base)

    def test_schema_probe(self):
        probe = local_sessions.probe_schema(self.db_path)
        self.assertEqual(probe['schema_status'], 'schema-probed')

    def test_search_scopes_to_workspace(self):
        result = local_sessions.search(self.args())
        self.assertEqual(len(result['results']), 1)
        self.assertEqual(result['results'][0]['session_id'], 's1')
        self.assertIn('execution router', result['results'][0]['matches'][0]['snippet'])


    def test_parent_workspace_does_not_leak_into_child_scope(self):
        result = local_sessions.search(self.args(workspace='/repo/subproject'))
        self.assertEqual(result['results'], [])


    def test_parent_workspace_requires_explicit_inclusion(self):
        result = local_sessions.search(self.args(workspace='/repo/subproject', include_parent_workspaces=True))
        self.assertEqual(len(result['results']), 1)

    def test_all_workspaces_is_explicit(self):
        result = local_sessions.search(self.args(all_workspaces=True))
        self.assertEqual({r['session_id'] for r in result['results']}, {'s1', 's2'})

    def test_get_rejects_outside_workspace(self):
        result = local_sessions.get_session(self.args(session_id='s2'))
        self.assertEqual(result['error'], 'session outside requested workspace')

    def test_get_returns_messages(self):
        result = local_sessions.get_session(self.args())
        self.assertEqual(result['session']['session_id'], 's1')
        self.assertEqual(result['messages'][0]['role'], 'user')
        self.assertEqual(result['tool_evidence_status'], 'available')
        self.assertEqual(result['tool_calls'][0]['status'], 'completed')
        self.assertNotIn('secret-value', result['tool_calls'][0]['raw_input'])
        self.assertEqual(result['subagent_heads'][0]['agent_id'], 'agent1')


if __name__ == '__main__':
    unittest.main()
