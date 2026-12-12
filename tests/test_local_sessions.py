import contextlib
import io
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
        db.execute('create table sessions (id text, working_directory text, backend_type text, model text, agent_mode text, created_at integer, last_activity_at integer, title text, main_chain_id integer, shell_last_seen_index integer, cogs_json text, workspace_dirs text, hidden integer, metadata text)')
        db.execute('create table message_nodes (row_id integer, session_id text, node_id integer, parent_node_id integer, chat_message text, created_at integer, metadata text)')
        db.execute('create table tool_call_state (session_id text, tool_call_id text, tool_call_json text, tool_call_update_json text, source_node_ids text)')
        db.execute('create table subagent_heads (session_id text, agent_id text, chain_node_id integer, updated_at integer)')
        db.execute('create table live_row_times (session_id text, row_key text, started_at text)')
        now = 2000000000
        db.execute('insert into sessions values (?,?,?,?,?,?,?,?,?,?,?,?,?,?)', ('s1', '/repo', '', '', '', now, now + 10, 'router work', 2, 0, '', '["/repo"]', 0, ''))
        db.execute('insert into sessions values (?,?,?,?,?,?,?,?,?,?,?,?,?,?)', ('s2', '/other', '', '', '', now, now, 'other work', None, 0, '', '["/other"]', 0, ''))
        msg = {'role': 'user', 'content': 'please investigate the execution router', 'message_id': 'm1', 'metadata': {'is_user_input': 1}}
        reply = {'role': 'assistant', 'content': 'checking the router now', 'message_id': 'm2', 'metadata': {}}
        # s1 main chain is nodes 1 -> 2; a subagent chain rooted at node 10
        # re-records the same kickoff message.
        db.execute('insert into message_nodes values (?,?,?,?,?,?,?)', (1, 's1', 1, None, json.dumps(msg), now, ''))
        db.execute('insert into message_nodes values (?,?,?,?,?,?,?)', (2, 's1', 2, 1, json.dumps(reply), now + 1, ''))
        db.execute('insert into message_nodes values (?,?,?,?,?,?,?)', (3, 's1', 10, None, json.dumps({'role': 'system', 'content': 'subagent context'}), now, ''))
        db.execute('insert into message_nodes values (?,?,?,?,?,?,?)', (4, 's1', 11, 10, json.dumps(msg), now, ''))
        db.execute('insert into message_nodes values (?,?,?,?,?,?,?)', (5, 's2', 20, None, json.dumps(msg), now, ''))
        call = {'title': 'read file', 'kind': 'read', 'toolCallId': 't1', 'rawInput': {'path': '/repo/a.py', 'token': 'secret-value'}, 'locations': [{'path': '/repo/a.py'}]}
        update = {'toolCallId': 't1', 'status': 'completed', 'content': []}
        db.execute('insert into tool_call_state values (?,?,?,?,?)', ('s1', 't1', json.dumps(call), json.dumps(update), ''))
        # an exec call: command in, output + exit code + cwd out
        exec_call = {'title': 'Ran pytest', 'kind': 'execute', 'toolCallId': 'exec:0#aa', 'rawInput': {'command': 'pytest -x'}, '_meta': {'cognition.ai/inferenceToolName': 'exec'}}
        exec_update = {'toolCallId': 'exec:0#aa', 'status': 'completed', 'content': [{'type': 'content', 'content': {'type': 'text', 'text': '3 passed'}}], '_meta': {'cognition.ai/cwd': '/repo', 'terminal_exit': {'exit_code': 0}}}
        db.execute('insert into tool_call_state values (?,?,?,?,?)', ('s1', 'exec:0#aa', json.dumps(exec_call), json.dumps(exec_update), ''))
        # a failing exec call
        fail_call = {'title': 'Ran lint', 'kind': 'execute', 'toolCallId': 'exec:1#bb', 'rawInput': {'command': 'make lint'}}
        fail_update = {'toolCallId': 'exec:1#bb', 'status': 'completed', 'content': [{'type': 'content', 'content': {'type': 'text', 'text': 'error: bad'}}], '_meta': {'terminal_exit': {'exit_code': 2}}}
        db.execute('insert into tool_call_state values (?,?,?,?,?)', ('s1', 'exec:1#bb', json.dumps(fail_call), json.dumps(fail_update), ''))
        # an edit call carrying a diff in its update
        edit_call = {'title': 'Edited /repo/a.py', 'kind': 'edit', 'toolCallId': 'edit:0#cc', 'rawInput': {'file_path': '/repo/a.py'}}
        edit_update = {'toolCallId': 'edit:0#cc', 'status': 'completed', 'content': [{'type': 'diff', 'path': '/repo/a.py', 'oldText': 'x=1', 'newText': 'x=2', '_meta': {'cognition.ai/linesAdded': 1, 'cognition.ai/linesRemoved': 1}}]}
        db.execute('insert into tool_call_state values (?,?,?,?,?)', ('s1', 'edit:0#cc', json.dumps(edit_call), json.dumps(edit_update), ''))
        # a non-ACP tool with no kind, named only by _meta
        todo_call = {'title': 'Updated todo list', 'toolCallId': 'todo_write:0#dd', 'rawInput': {'todos': [{'content': 'ship', 'status': 'pending'}]}, '_meta': {'cognition.ai/inferenceToolName': 'todo_write'}}
        db.execute('insert into tool_call_state values (?,?,?,?,?)', ('s1', 'todo_write:0#dd', json.dumps(todo_call), None, ''))
        # tool-result message nodes carry timing/output metadata extensions
        ext = {'chisel/tool_call_timing': {'started_at': '2026-01-01T00:00:05Z', 'finished_at': '2026-01-01T00:00:06Z', 'duration_ms': 900}, 'chisel/terminal_output': {'text': '3 passed', 'cwd': '/repo', 'exit': {'exit_code': 0}}, 'chisel/tool_result_meta': {'success': True, 'kind': 'execute'}}
        tool_msg = {'role': 'tool', 'content': '3 passed', 'tool_call_id': 'exec:0#aa', 'metadata': {'extensions': ext}}
        db.execute('insert into message_nodes values (?,?,?,?,?,?,?)', (6, 's1', 3, 2, json.dumps(tool_msg), now + 2, ''))
        db.execute('insert into live_row_times values (?,?,?)', ('s1', 'tool:exec:0#aa', '2026-01-01T00:00:05Z'))
        db.execute('insert into live_row_times values (?,?,?)', ('s1', 'tool:exec:1#bb', '2026-01-01T00:00:07Z'))
        db.execute('insert into live_row_times values (?,?,?)', ('s1', 'tool:edit:0#cc', '2026-01-01T00:00:08Z'))
        db.execute('insert into live_row_times values (?,?,?)', ('s1', 'tool:t1', '2026-01-01T00:00:04Z'))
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

    def test_get_reads_main_chain_only(self):
        result = local_sessions.get_session(self.args())
        self.assertEqual([m['node_id'] for m in result['messages']], [1, 2])

    def test_get_falls_back_when_main_chain_unknown(self):
        result = local_sessions.get_session(self.args(session_id='s2', workspace='/other'))
        self.assertEqual(len(result['messages']), 1)

    def test_search_ignores_subagent_chain_duplicates(self):
        # 'investigate' appears in the kickoff on the main chain and in the
        # identical copy on the subagent chain; only the main chain counts.
        result = local_sessions.search(self.args(query='investigate'))
        self.assertEqual(result['results'][0]['match_count'], 1)

    def test_zero_results_hints_parent_workspaces(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            result = local_sessions.search(self.args(workspace='/repo/subproject'))
        self.assertEqual(result['results'], [])
        self.assertIn('--include-parent-workspaces', err.getvalue())

    def test_no_hint_when_parent_flag_passed(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            local_sessions.search(self.args(workspace='/nonexistent', include_parent_workspaces=True))
        self.assertEqual(err.getvalue(), '')

    def test_no_hint_without_workspace_scope(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            local_sessions.search(self.args(all_workspaces=True, query='no-such-term'))
        self.assertEqual(err.getvalue(), '')

    def test_list_scopes_to_workspace(self):
        result = local_sessions.list_sessions(self.args(days=0))
        self.assertEqual([s['session_id'] for s in result['sessions']], ['s1'])
        self.assertEqual(result['sessions'][0]['message_count'], 2)

    def test_list_orders_by_recent_activity(self):
        result = local_sessions.list_sessions(self.args(days=0, all_workspaces=True))
        self.assertEqual([s['session_id'] for s in result['sessions']], ['s1', 's2'])
        self.assertEqual(result['sessions'][1]['message_count'], 1)

    def test_events_are_typed_and_ordered(self):
        result = local_sessions.events(self.args())
        self.assertEqual(result['tool_evidence_status'], 'available')
        events = result['events']
        # ordered by live_row_times / tool-node start, not insert order
        self.assertEqual([e['tool_call_id'] for e in events],
                         ['t1', 'exec:0#aa', 'exec:1#bb', 'edit:0#cc', 'todo_write:0#dd'])
        exec_event = events[1]
        self.assertEqual(exec_event['tool'], 'exec')
        self.assertEqual(exec_event['input'], {'command': 'pytest -x'})
        self.assertEqual(exec_event['exit_code'], 0)
        self.assertEqual(exec_event['cwd'], '/repo')
        self.assertEqual(exec_event['duration_ms'], 900)
        self.assertEqual(exec_event['node_id'], 3)
        self.assertEqual(exec_event['output_text'], '3 passed')
        self.assertEqual(exec_event['started_at'], '2026-01-01T00:00:05Z')

    def test_events_fallback_name_and_null_update(self):
        result = local_sessions.events(self.args())
        todo = next(e for e in result['events'] if e['tool_call_id'] == 'todo_write:0#dd')
        self.assertEqual(todo['tool'], 'todo_write')
        self.assertIsNone(todo['status'])

    def test_events_failed_only(self):
        result = local_sessions.events(self.args(failed_only=True))
        self.assertEqual([e['tool_call_id'] for e in result['events']], ['exec:1#bb'])

    def test_events_tool_and_window_filters(self):
        result = local_sessions.events(self.args(tool='exec', since='2026-01-01T00:00:06Z'))
        self.assertEqual([e['tool_call_id'] for e in result['events']], ['exec:1#bb'])
        result = local_sessions.events(self.args(kind='edit'))
        self.assertEqual([e['tool_call_id'] for e in result['events']], ['edit:0#cc'])

    def test_events_include_messages_timeline(self):
        result = local_sessions.events(self.args(include_messages=True))
        kinds = [t['type'] for t in result['timeline']]
        self.assertIn('message', kinds)
        self.assertIn('tool_call', kinds)
        message_items = [t for t in result['timeline'] if t['type'] == 'message']
        # only main-chain messages interleave, no tool or system nodes
        self.assertEqual({m['node_id'] for m in message_items}, {1, 2})

    def test_events_respect_workspace_scope(self):
        result = local_sessions.events(self.args(session_id='s2'))
        self.assertEqual(result['error'], 'session outside requested workspace')

    def test_files_aggregates_reads_and_edits(self):
        result = local_sessions.files(self.args())
        paths = {f['path']: f for f in result['files']}
        entry = paths['/repo/a.py']
        self.assertEqual(entry['reads'], 1)
        self.assertEqual(entry['edits'], 1)
        self.assertEqual(entry['lines_added'], 1)
        self.assertEqual(entry['lines_removed'], 1)
        self.assertEqual(entry['first_at'], '2026-01-01T00:00:04Z')

    def test_commands_returns_exec_evidence(self):
        result = local_sessions.commands(self.args())
        rows = {c['tool_call_id']: c for c in result['commands']}
        self.assertEqual(set(rows), {'exec:0#aa', 'exec:1#bb'})
        self.assertEqual(rows['exec:0#aa']['command'], 'pytest -x')
        self.assertEqual(rows['exec:0#aa']['exit_code'], 0)
        self.assertEqual(rows['exec:1#bb']['exit_code'], 2)

    def test_commands_failed_only(self):
        result = local_sessions.commands(self.args(failed_only=True))
        self.assertEqual([c['command'] for c in result['commands']], ['make lint'])

    def test_subagents_resolves_head_snippet(self):
        result = local_sessions.subagents(self.args())
        self.assertEqual(result['subagent_count'], 1)
        sub = result['subagents'][0]
        self.assertEqual(sub['agent_id'], 'agent1')
        self.assertEqual(sub['head_role'], 'user')
        self.assertIn('investigate', sub['head_snippet'])

    def test_agentlog_parses_atif_export(self):
        log_path = Path(self.tmp.name) / 'devin-s1.json'
        log_path.write_text(json.dumps({
            'schema_version': 'ATIF-v1.7',
            'session_id': 's1',
            'agent': {'name': 'devin', 'version': '1.0', 'model_name': 'SWE-2 High', 'tool_definitions': [{'type': 'function'}]},
            'steps': [
                {'step_id': 1, 'timestamp': '2026-01-01T00:00:00Z', 'source': 'system', 'message': 'prompt'},
                {'step_id': 2, 'timestamp': '2026-01-01T00:00:01Z', 'source': 'agent', 'message': 'ok',
                 'tool_calls': [{'tool_call_id': 't1', 'function_name': 'exec', 'arguments': {'command': 'ls'}}]},
            ],
            'final_metrics': {'total_steps': 2},
        }))
        result = local_sessions.agent_log(Namespace(path=str(log_path), max_chars=100))
        self.assertEqual(result['schema_version'], 'ATIF-v1.7')
        self.assertEqual(result['agent']['model_name'], 'SWE-2 High')
        self.assertEqual(result['step_count'], 2)
        self.assertEqual(result['steps'][1]['tool_calls'][0]['function_name'], 'exec')

    def test_agentlog_missing_file(self):
        result = local_sessions.agent_log(Namespace(path=str(Path(self.tmp.name) / 'nope.json')))
        self.assertEqual(result['error'], 'agent log not found')


if __name__ == '__main__':
    unittest.main()
