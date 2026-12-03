import io
import json
import ssl
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import cloud_session

TOKEN = 'TEST-SECRET-TOKEN'
ORG = 'org-test123'


def write_auth(tmp: str) -> tuple[str, str]:
    credentials = Path(tmp) / 'credentials.toml'
    credentials.write_text(f'windsurf_api_key = "{TOKEN}"\ndevin_api_url = "https://api.devin.ai"\n')
    config = Path(tmp) / 'config.json'
    config.write_text(json.dumps({'devin': {'org_id': ORG}}))
    return str(credentials), str(config)


def fake_response(payload) -> mock.MagicMock:
    response = mock.MagicMock()
    response.read.return_value = json.dumps(payload).encode()
    response.__enter__.return_value = response
    return response


def run(argv: list[str]) -> tuple[int, str]:
    out = io.StringIO()
    with redirect_stdout(out):
        code = cloud_session.main(argv)
    return code, out.getvalue()


class ArgParsingTest(unittest.TestCase):
    def parse(self, argv):
        return cloud_session.build_parser().parse_args(argv)

    def test_create_requires_prompt(self):
        with self.assertRaises(SystemExit):
            self.parse(['create'])

    def test_create_prompt_and_file_are_exclusive(self):
        with self.assertRaises(SystemExit):
            self.parse(['create', '--prompt', 'x', '--prompt-file', 'f'])

    def test_create_requires_mode(self):
        with self.assertRaises(SystemExit):
            self.parse(['create', '--prompt', 'do a thing', '--confirm-paid'])

    def test_create_parses_mode_and_confirm(self):
        args = self.parse(['create', '--prompt', 'do a thing', '--mode', 'lite',
                           '--confirm-paid'])
        self.assertEqual(args.mode, 'lite')
        self.assertTrue(args.confirm_paid)
        self.assertEqual(args.command, 'create')

    def test_status_takes_session_id(self):
        args = self.parse(['status', 'abc123'])
        self.assertEqual(args.session_id, 'abc123')

    def test_list_limit_default(self):
        self.assertEqual(self.parse(['list']).limit, 10)


class AuthParsingTest(unittest.TestCase):
    def test_load_credentials_reads_token(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'credentials.toml'
            path.write_text(f'windsurf_api_key = "{TOKEN}"\n')
            self.assertEqual(cloud_session.load_credentials(path)['windsurf_api_key'], TOKEN)

    def test_load_credentials_missing_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'credentials.toml'
            path.write_text('api_server_url = "https://server.codeium.com"\n')
            with self.assertRaises(cloud_session.ConfigError):
                cloud_session.load_credentials(path)

    def test_load_credentials_missing_file(self):
        with self.assertRaises(cloud_session.ConfigError):
            cloud_session.load_credentials(Path('/nonexistent/credentials.toml'))

    def test_load_org_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'config.json'
            path.write_text(json.dumps({'devin': {'org_id': ORG}}))
            self.assertEqual(cloud_session.load_org_id(path), ORG)

    def test_load_org_id_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'config.json'
            path.write_text(json.dumps({'devin': {}}))
            with self.assertRaises(cloud_session.ConfigError):
                cloud_session.load_org_id(path)


class RequestConstructionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.credentials, self.config = write_auth(self.tmp.name)
        self.urlopen = mock.patch('urllib.request.urlopen').start()
        self.addCleanup(mock.patch.stopall)
        self.addCleanup(self.tmp.cleanup)

    def argv(self, *rest):
        return ['--credentials', self.credentials, '--config', self.config, *rest]

    def request(self) -> urllib.request.Request:
        return self.urlopen.call_args[0][0]

    def test_create_posts_mode_and_prompt(self):
        self.urlopen.return_value = fake_response({
            'session_id': 's1', 'url': 'https://app.devin.ai/sessions/s1',
            'devin_mode': 'lite', 'status': 'running', 'acus_consumed': 0.0,
        })
        code, out = run(self.argv('create', '--prompt', 'ship it', '--mode', 'lite',
                                  '--confirm-paid'))
        self.assertEqual(code, 0)
        request = self.request()
        self.assertTrue(request.full_url.endswith(f'/v3/organizations/{ORG}/sessions'))
        self.assertEqual(request.method, 'POST')
        self.assertEqual(request.get_header('Authorization'), f'Bearer {TOKEN}')
        self.assertEqual(json.loads(request.data), {'prompt': 'ship it', 'devin_mode': 'lite'})
        result = json.loads(out)
        self.assertEqual(result['session_id'], 's1')
        self.assertEqual(result['url'], 'https://app.devin.ai/sessions/s1')
        self.assertNotIn(TOKEN, out)

    def test_create_reads_prompt_file(self):
        prompt_file = Path(self.tmp.name) / 'prompt.md'
        prompt_file.write_text('from a file')
        self.urlopen.return_value = fake_response({'session_id': 's2'})
        code, _ = run(self.argv('create', '--prompt-file', str(prompt_file),
                                '--mode', 'ultra', '--confirm-paid'))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(self.request().data), {'prompt': 'from a file', 'devin_mode': 'ultra'})

    def test_create_rejects_empty_prompt(self):
        code, out = run(self.argv('create', '--prompt', '   ', '--mode', 'lite',
                                  '--confirm-paid'))
        self.assertEqual(code, 2)
        self.assertIn('error', json.loads(out))

    def test_create_without_confirm_paid_refuses_before_any_request(self):
        code, out = run(self.argv('create', '--prompt', 'ship it', '--mode', 'lite'))
        self.assertEqual(code, 2)
        result = json.loads(out)
        self.assertIn('plan quota', result['error'])
        self.assertIn("'lite'", result['error'])
        self.assertIn('--confirm-paid', result['error'])
        self.urlopen.assert_not_called()

    def test_status_gets_session(self):
        self.urlopen.return_value = fake_response({
            'session_id': 's9', 'devin_mode': 'lite', 'status': 'running',
            'acus_consumed': 0.0, 'unrelated_blob': 'kept out',
        })
        code, out = run(self.argv('status', 's9'))
        self.assertEqual(code, 0)
        request = self.request()
        self.assertEqual(request.method, 'GET')
        self.assertTrue(request.full_url.endswith(f'/v3/organizations/{ORG}/sessions/s9'))
        result = json.loads(out)
        self.assertEqual(result['devin_mode'], 'lite')
        self.assertEqual(result['acus_consumed'], 0.0)
        self.assertNotIn('unrelated_blob', result)

    def test_messages_summarizes_items(self):
        self.urlopen.return_value = fake_response({
            'items': [{'event_id': 'e1', 'created_at': 1, 'source': 'user', 'message': 'x' * 500}],
            'has_next_page': True,
        })
        code, out = run(self.argv('messages', 's9', '--limit', '5', '--max-chars', '10'))
        self.assertEqual(code, 0)
        request = self.request()
        self.assertTrue(request.full_url.endswith('/sessions/s9/messages?first=5'))
        result = json.loads(out)
        self.assertEqual(result['messages'][0]['event_id'], 'e1')
        self.assertTrue(result['messages'][0]['truncated'])
        self.assertTrue(result['has_next_page'])

    def test_messages_follows_end_cursor_until_limit(self):
        pages = [
            {'items': [{'event_id': 'e1', 'message': 'one'}],
             'has_next_page': True, 'end_cursor': 'cursor+one='},
            {'items': [{'event_id': 'e2', 'message': 'two'}],
             'has_next_page': True, 'end_cursor': 'cursor+two='},
            {'items': [{'event_id': 'e3', 'message': 'three'}],
             'has_next_page': False, 'end_cursor': None},
        ]
        self.urlopen.side_effect = [fake_response(p) for p in pages]
        code, out = run(self.argv('messages', 's9', '--limit', '3'))
        self.assertEqual(code, 0)
        urls = [call[0][0].full_url for call in self.urlopen.call_args_list]
        self.assertEqual(len(urls), 3)
        self.assertIn('after=cursor%2Bone%3D', urls[1])
        self.assertIn('after=cursor%2Btwo%3D', urls[2])
        result = json.loads(out)
        self.assertEqual([m['event_id'] for m in result['messages']], ['e1', 'e2', 'e3'])
        self.assertFalse(result['has_next_page'])

    def test_messages_stops_paging_once_limit_reached(self):
        pages = [
            {'items': [{'event_id': 'e1', 'message': 'one'},
                       {'event_id': 'e2', 'message': 'two'}],
             'has_next_page': True, 'end_cursor': 'c1'},
        ]
        self.urlopen.side_effect = [fake_response(p) for p in pages]
        code, out = run(self.argv('messages', 's9', '--limit', '2'))
        self.assertEqual(code, 0)
        self.assertEqual(self.urlopen.call_count, 1)
        self.assertIn('first=2', self.request().full_url)
        self.assertTrue(json.loads(out)['has_next_page'])

    def tail_pages(self):
        # Oldest-first transcript of five events across three pages.
        return [
            {'items': [{'event_id': 'e1', 'message': 'one'},
                       {'event_id': 'e2', 'message': 'two'}],
             'has_next_page': True, 'end_cursor': 'c1'},
            {'items': [{'event_id': 'e3', 'message': 'three'},
                       {'event_id': 'e4', 'message': 'four'}],
             'has_next_page': True, 'end_cursor': 'c2'},
            {'items': [{'event_id': 'e5', 'message': 'five'}],
             'has_next_page': False, 'end_cursor': None},
        ]

    def test_messages_tail_returns_newest_messages(self):
        self.urlopen.side_effect = [fake_response(p) for p in self.tail_pages()]
        code, out = run(self.argv('messages', 's9', '--limit', '2', '--tail'))
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertEqual([m['event_id'] for m in result['messages']], ['e4', 'e5'])
        # Older messages exist beyond the printed tail page.
        self.assertTrue(result['has_next_page'])
        # The tail walk must reach the final page, not stop at the head.
        self.assertEqual(self.urlopen.call_count, 3)

    def test_messages_tail_walks_every_page_before_cutting(self):
        self.urlopen.side_effect = [fake_response(p) for p in self.tail_pages()]
        code, out = run(self.argv('messages', 's9', '--limit', '4', '--tail'))
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertEqual([m['event_id'] for m in result['messages']],
                         ['e2', 'e3', 'e4', 'e5'])
        self.assertTrue(result['has_next_page'])

    def test_messages_tail_fewer_items_than_limit(self):
        self.urlopen.return_value = fake_response({
            'items': [{'event_id': 'e1', 'message': 'one'}],
            'has_next_page': False, 'end_cursor': None,
        })
        code, out = run(self.argv('messages', 's9', '--limit', '5', '--tail'))
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertEqual([m['event_id'] for m in result['messages']], ['e1'])
        self.assertFalse(result['has_next_page'])

    def test_messages_default_stays_head_page(self):
        # Same transcript, no --tail: the printed page is the oldest-first
        # head of the transcript and paging stops once the limit is filled.
        self.urlopen.side_effect = [fake_response(p) for p in self.tail_pages()]
        code, out = run(self.argv('messages', 's9', '--limit', '2'))
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertEqual([m['event_id'] for m in result['messages']], ['e1', 'e2'])
        self.assertTrue(result['has_next_page'])
        self.assertEqual(self.urlopen.call_count, 1)

    def test_messages_tail_zero_limit_prints_nothing(self):
        code, out = run(self.argv('messages', 's9', '--limit', '0', '--tail'))
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertEqual(result['messages'], [])
        self.assertFalse(result['has_next_page'])
        self.assertEqual(self.urlopen.call_count, 0)

    def test_messages_tail_negative_limit_prints_nothing_without_requests(self):
        code, out = run(self.argv('messages', 's9', '--limit', '-1', '--tail'))
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertEqual(result['messages'], [])
        self.assertFalse(result['has_next_page'])
        self.assertEqual(self.urlopen.call_count, 0)

    def test_messages_tail_defaults_to_false(self):
        args = cloud_session.build_parser().parse_args(['messages', 's9'])
        self.assertFalse(args.tail)

    def test_messages_errors_on_unexpected_envelope(self):
        self.urlopen.return_value = fake_response({'session': {'nested': True}})
        code, out = run(self.argv('messages', 's9'))
        self.assertEqual(code, 2)
        result = json.loads(out)
        self.assertIn('unexpected response shape', result['error'])

    def test_list_reads_items(self):
        self.urlopen.return_value = fake_response({
            'items': [{'session_id': 'a', 'devin_mode': 'lite', 'acus_consumed': 0.0}],
            'total': 1,
        })
        code, out = run(self.argv('list', '--limit', '3'))
        self.assertEqual(code, 0)
        self.assertTrue(self.request().full_url.endswith('/sessions?first=3'))
        result = json.loads(out)
        self.assertEqual(result['sessions'][0]['session_id'], 'a')
        self.assertEqual(result['total'], 1)

    def test_http_error_returns_2_and_never_leaks_token(self):
        self.urlopen.side_effect = urllib.error.HTTPError(
            'https://api.devin.ai', 429, 'Too Many Requests', {},
            io.BytesIO(f'server saw {TOKEN}'.encode()),
        )
        code, out = run(self.argv('status', 's9'))
        self.assertEqual(code, 2)
        self.assertIn('HTTP 429', out)
        self.assertNotIn(TOKEN, out)

    def test_missing_credentials_returns_2(self):
        code, out = run(['--credentials', '/nonexistent/creds.toml', '--config', self.config,
                         'status', 's9'])
        self.assertEqual(code, 2)
        self.assertIn('error', json.loads(out))


class SessionActiveTest(unittest.TestCase):
    def test_running_and_working_are_active(self):
        self.assertTrue(cloud_session.session_active(
            {'status': 'running', 'status_detail': 'working'}))

    def test_working_detail_overrides_an_odd_status(self):
        self.assertTrue(cloud_session.session_active(
            {'status': 'unknown-future', 'status_detail': 'working'}))

    def test_suspended_is_settled(self):
        self.assertFalse(cloud_session.session_active(
            {'status': 'suspended', 'status_detail': 'inactivity'}))

    def test_unlisted_status_settles_and_reports_verbatim(self):
        self.assertFalse(cloud_session.session_active(
            {'status': 'mystery', 'status_detail': 'mystery'}))


class SessionWaitingForUserTest(unittest.TestCase):
    def test_waiting_detail_under_running(self):
        self.assertTrue(cloud_session.session_waiting_for_user(
            {'status': 'running', 'status_detail': 'waiting_for_user'}))

    def test_waiting_as_top_level_status(self):
        self.assertTrue(cloud_session.session_waiting_for_user(
            {'status': 'waiting_for_user', 'status_detail': ''}))

    def test_working_and_suspended_are_not_waiting(self):
        self.assertFalse(cloud_session.session_waiting_for_user(
            {'status': 'running', 'status_detail': 'working'}))
        self.assertFalse(cloud_session.session_waiting_for_user(
            {'status': 'suspended', 'status_detail': 'inactivity'}))


class FinalAssistantMessagesTest(unittest.TestCase):
    def items(self, *sources):
        return [{'source': source, 'event_id': f'e{i}'} for i, source in enumerate(sources)]

    def test_trailing_devin_run_is_the_result(self):
        items = self.items('user', 'devin', 'devin')
        self.assertEqual([i['event_id'] for i in
                          cloud_session.final_assistant_messages(items)],
                         ['e1', 'e2'])

    def test_last_devin_block_wins_over_a_trailing_user_message(self):
        items = self.items('user', 'devin', 'user')
        self.assertEqual([i['event_id'] for i in
                          cloud_session.final_assistant_messages(items)], ['e1'])

    def test_interleaved_runs_keep_only_the_last(self):
        items = self.items('user', 'devin', 'user', 'devin')
        self.assertEqual([i['event_id'] for i in
                          cloud_session.final_assistant_messages(items)], ['e3'])

    def test_no_assistant_output_is_empty(self):
        self.assertEqual(cloud_session.final_assistant_messages(
            self.items('user', 'user')), [])


class DrainTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.credentials, self.config = write_auth(self.tmp.name)
        self.urlopen = mock.patch('urllib.request.urlopen').start()
        self.sleep = mock.patch('time.sleep').start()
        self.addCleanup(mock.patch.stopall)
        self.addCleanup(self.tmp.cleanup)

    def argv(self, *rest):
        return ['--credentials', self.credentials, '--config', self.config, *rest]

    def status_page(self, status, detail):
        return fake_response({'session_id': 's9', 'status': status,
                              'status_detail': detail})

    def messages_page(self, *sources):
        return fake_response({
            'items': [{'event_id': f'e{i}', 'source': s, 'message': f'msg {i}'}
                      for i, s in enumerate(sources)],
            'has_next_page': False,
        })

    def test_drain_reads_final_assistant_block_once_settled(self):
        self.urlopen.side_effect = [
            self.status_page('suspended', 'inactivity'),
            self.messages_page('user', 'devin'),
        ]
        code, out = run(self.argv('drain', 's9'))
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertFalse(result['timed_out'])
        self.assertEqual(result['polls'], 1)
        self.assertEqual(result['status'], 'suspended')
        self.assertEqual([m['message'] for m in result['final_messages']], ['msg 1'])
        self.sleep.assert_not_called()

    def test_drain_polls_until_the_session_settles(self):
        self.urlopen.side_effect = [
            self.status_page('running', 'working'),
            self.status_page('running', 'working'),
            self.status_page('suspended', 'inactivity'),
            self.messages_page('user', 'devin'),
        ]
        code, out = run(self.argv('drain', 's9', '--interval', '5'))
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertEqual(result['polls'], 3)
        self.assertEqual(self.sleep.call_count, 2)
        self.sleep.assert_called_with(5)

    def test_drain_times_out_and_still_reads_the_transcript(self):
        self.urlopen.side_effect = [
            self.status_page('running', 'working'),
            self.messages_page('user', 'devin'),
        ]
        code, out = run(self.argv('drain', 's9', '--timeout', '0'))
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertTrue(result['timed_out'])
        self.assertEqual(result['status'], 'running')
        self.assertEqual(result['polls'], 1)
        self.assertEqual([m['message'] for m in result['final_messages']], ['msg 1'])

    def test_drain_timeout_zero_reads_immediately(self):
        self.urlopen.side_effect = [
            self.status_page('suspended', 'inactivity'),
            self.messages_page('user'),
        ]
        code, out = run(self.argv('drain', 's9', '--timeout', '0'))
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertFalse(result['timed_out'])
        self.assertEqual(result['final_messages'], [])

    def test_drain_settles_when_waiting_for_user_after_devin_has_spoken(self):
        self.urlopen.side_effect = [
            self.status_page('running', 'waiting_for_user'),
            self.messages_page('user', 'devin'),
            self.messages_page('user', 'devin'),
        ]
        code, out = run(self.argv('drain', 's9'))
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertFalse(result['timed_out'])
        self.assertEqual(result['polls'], 1)
        self.assertEqual(result['status'], 'running')
        self.assertEqual([m['message'] for m in result['final_messages']], ['msg 1'])
        self.sleep.assert_not_called()

    def test_drain_settles_when_status_field_is_waiting_for_user(self):
        self.urlopen.side_effect = [
            self.status_page('waiting_for_user', ''),
            self.messages_page('user', 'devin'),
            self.messages_page('user', 'devin'),
        ]
        code, out = run(self.argv('drain', 's9'))
        result = json.loads(out)
        self.assertFalse(result['timed_out'])
        self.assertEqual(result['polls'], 1)

    def test_drain_keeps_polling_when_waiting_for_user_before_devin_speaks(self):
        self.urlopen.side_effect = [
            self.status_page('running', 'waiting_for_user'),
            self.messages_page('user'),
            self.status_page('running', 'working'),
            self.status_page('suspended', 'inactivity'),
            self.messages_page('user', 'devin'),
        ]
        code, out = run(self.argv('drain', 's9', '--interval', '5'))
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertFalse(result['timed_out'])
        self.assertEqual(result['polls'], 3)
        self.assertEqual(self.sleep.call_count, 2)

    def test_drain_still_waits_while_working_with_devin_messages(self):
        self.urlopen.side_effect = [
            self.status_page('running', 'working'),
            self.status_page('suspended', 'inactivity'),
            self.messages_page('user', 'devin'),
        ]
        code, out = run(self.argv('drain', 's9', '--interval', '5'))
        result = json.loads(out)
        self.assertEqual(result['polls'], 2)
        self.assertEqual([m['message'] for m in result['final_messages']], ['msg 1'])

    def test_drain_pages_the_transcript_to_its_tail(self):
        self.urlopen.side_effect = [
            self.status_page('suspended', 'inactivity'),
            fake_response({'items': [{'event_id': 'e0', 'source': 'user', 'message': 'old'}],
                           'has_next_page': True, 'end_cursor': 'c1'}),
            self.messages_page('user', 'devin'),
        ]
        code, out = run(self.argv('drain', 's9'))
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertEqual([m['message'] for m in result['final_messages']], ['msg 1'])


class DrainTransientTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.credentials, self.config = write_auth(self.tmp.name)
        self.api = mock.patch.object(cloud_session, 'api_request').start()
        self.sleep = mock.patch('time.sleep').start()
        self.addCleanup(mock.patch.stopall)
        self.addCleanup(self.tmp.cleanup)

    def argv(self, *rest):
        return ['--credentials', self.credentials, '--config', self.config, *rest]

    def working(self):
        return {'session_id': 's9', 'status': 'running', 'status_detail': 'working'}

    def settled(self):
        return {'session_id': 's9', 'status': 'suspended', 'status_detail': 'inactivity'}

    def transcript(self):
        return {'items': [{'event_id': 'e0', 'source': 'devin', 'message': 'done'}],
                'has_next_page': False}

    def test_drain_retries_a_transient_ssl_error_then_completes(self):
        self.api.side_effect = [
            ssl.SSLError('UNEXPECTED_EOF_WHILE_READING'),
            self.settled(),
            self.transcript(),
        ]
        code, out = run(self.argv('drain', 's9', '--interval', '5'))
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertFalse(result['timed_out'])
        self.assertEqual(result['transient_failures'], 1)
        self.assertEqual(result['polls'], 1)
        self.sleep.assert_called_once_with(5)

    def test_drain_gives_up_after_ten_consecutive_transient_failures(self):
        self.api.side_effect = ssl.SSLError('UNEXPECTED_EOF_WHILE_READING')
        code, out = run(self.argv('drain', 's9', '--interval', '5'))
        self.assertEqual(code, 2)
        result = json.loads(out)
        self.assertIn('transient', result['error'])
        cap = cloud_session.MAX_CONSECUTIVE_TRANSIENT_FAILURES
        self.assertEqual(self.api.call_count, cap)
        self.assertEqual(self.sleep.call_count, cap - 1)

    def test_drain_api_error_still_fails_fast(self):
        self.api.side_effect = cloud_session.ApiError(
            'GET /v3/organizations/org-test123/sessions/s9 failed: HTTP 403 forbidden')
        code, out = run(self.argv('drain', 's9'))
        self.assertEqual(code, 2)
        self.assertIn('403', out)
        self.assertEqual(self.api.call_count, 1)
        self.sleep.assert_not_called()

    def test_drain_resets_consecutive_count_on_a_successful_poll(self):
        fail = ssl.SSLError('UNEXPECTED_EOF_WHILE_READING')
        self.api.side_effect = (
            [fail] * 9 + [self.working()] + [fail] * 9
            + [self.settled(), self.transcript()]
        )
        code, out = run(self.argv('drain', 's9', '--interval', '5'))
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertEqual(result['transient_failures'], 18)
        self.assertEqual(result['polls'], 2)

    def test_drain_reuses_transcript_checkpoint_across_waiting_polls(self):
        status_resource = '/v3/organizations/org-test123/sessions/s9'
        message_resource = status_resource + '/messages'
        statuses = iter([
            {'session_id': 's9', 'status': 'running', 'status_detail': 'waiting_for_user'},
            {'session_id': 's9', 'status': 'running', 'status_detail': 'waiting_for_user'},
            {'session_id': 's9', 'status': 'running', 'status_detail': 'waiting_for_user'},
        ])
        afters = []
        incremental_calls = 0

        def user_items(first, count):
            return [{'event_id': f'e{i}', 'source': 'user', 'message': f'old {i}'}
                    for i in range(first, first + count)]

        def page(after):
            if after is None:
                return {'items': user_items(0, 200), 'has_next_page': True, 'end_cursor': 'c1'}
            if after == 'c1':
                return {'items': user_items(200, 200), 'has_next_page': True, 'end_cursor': 'c2'}
            if after == 'c2':
                return {'items': user_items(400, 50), 'has_next_page': False, 'end_cursor': 'c3'}
            if after == 'c3':
                nonlocal incremental_calls
                incremental_calls += 1
                if incremental_calls == 1:
                    return {'items': [], 'has_next_page': False, 'end_cursor': 'c3'}
                return {'items': [{'event_id': 'e450', 'source': 'devin', 'message': 'done'}],
                        'has_next_page': False, 'end_cursor': 'c4'}
            return {'items': [], 'has_next_page': False, 'end_cursor': 'c4'}

        def api(auth, method, resource):
            if resource == status_resource:
                return next(statuses)
            self.assertTrue(resource.startswith(message_resource + '?'))
            after = None
            if 'after=' in resource:
                after = resource.split('after=', 1)[1]
            afters.append(after)
            return page(after)

        self.api.side_effect = api
        code, out = run(self.argv('drain', 's9', '--interval', '5'))
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertFalse(result['timed_out'])
        self.assertEqual([m['message'] for m in result['final_messages']], ['done'])
        # Three pages are one initial catch-up; every later poll/final
        # refresh costs one incremental page regardless of the 450-event history.
        self.assertEqual(afters, [None, 'c1', 'c2', 'c3', 'c3', 'c4'])

    def test_drain_keeps_final_assistant_when_followups_fill_the_retained_tail(self):
        self.api.side_effect = [
            self.settled(),
            {'items': [
                {'event_id': 'e0', 'source': 'devin', 'message': 'result'},
                {'event_id': 'e1', 'source': 'user', 'message': 'follow-up one'},
                {'event_id': 'e2', 'source': 'user', 'message': 'follow-up two'},
            ], 'has_next_page': False, 'end_cursor': 'c1'},
        ]
        code, out = run(self.argv('drain', 's9', '--max-messages', '2'))
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertEqual([m['message'] for m in result['final_messages']], ['result'])
        self.assertTrue(result['transcript_truncated'])

    def test_drain_retries_urlerror_with_a_socket_reason(self):
        self.api.side_effect = [
            urllib.error.URLError(TimeoutError('timed out')),
            self.settled(),
            self.transcript(),
        ]
        code, out = run(self.argv('drain', 's9'))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)['transient_failures'], 1)

    def test_drain_fails_fast_on_urlerror_with_a_non_socket_reason(self):
        self.api.side_effect = urllib.error.URLError('request blocked by proxy')
        code, out = run(self.argv('drain', 's9'))
        self.assertEqual(code, 2)
        self.assertEqual(self.api.call_count, 1)


class DiscoverTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.credentials, self.config = write_auth(self.tmp.name)
        self.api = mock.patch.object(cloud_session, 'api_request').start()
        self.addCleanup(mock.patch.stopall)
        self.addCleanup(self.tmp.cleanup)

    def argv(self, *rest):
        return ['--credentials', self.credentials, '--config', self.config, *rest]

    def sessions_page(self, sessions):
        return {'items': sessions, 'has_next_page': False}

    def messages_page(self, *messages):
        return {
            'items': [{'event_id': f'e{i}', 'source': source, 'message': message}
                      for i, (source, message) in enumerate(messages)],
            'has_next_page': False,
        }

    def worker(self, session_id='s1'):
        return {
            'session_id': session_id,
            'title': 'worker title',
            'status': 'running',
            'created_at': '2026-12-03T07:00:00Z',
        }

    def test_discover_matches_nonce_in_first_user_message(self):
        self.api.side_effect = [
            self.sessions_page([self.worker()]),
            self.messages_page(('user', 'WORKER nonce-1 do the task')),
        ]
        code, out = run(self.argv('discover', 'nonce-1', '--scan', '2'))
        self.assertEqual(code, 0)
        self.assertTrue(self.api.call_args_list[0][0][2].endswith('/sessions?first=2'))
        self.assertEqual(json.loads(out), [{
            'session_id': 's1',
            'title': 'worker title',
            'status': 'running',
            'created_at': '2026-12-03T07:00:00Z',
            'matched': True,
        }])

    def test_discover_matches_unicode_nonce_in_dict_message(self):
        self.api.side_effect = [
            self.sessions_page([self.worker()]),
            self.messages_page(('user', {'text': 'WORKER café do the task'})),
        ]
        code, out = run(self.argv('discover', 'café'))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)[0]['session_id'], 's1')

    def test_discover_returns_empty_when_nonce_absent(self):
        self.api.side_effect = [
            self.sessions_page([self.worker()]),
            self.messages_page(('user', 'WORKER other do the task')),
        ]
        code, out = run(self.argv('discover', 'nonce-1'))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [])

    def test_discover_null_message_does_not_match_null_nonce(self):
        self.api.side_effect = [
            self.sessions_page([self.worker()]),
            self.messages_page(('user', None)),
        ]
        code, out = run(self.argv('discover', 'null'))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [])

    def test_discover_ignores_nonce_in_later_user_message(self):
        self.api.side_effect = [
            self.sessions_page([self.worker()]),
            self.messages_page(('user', 'initial instructions'),
                               ('devin', 'working'),
                               ('user', 'nonce-1 appears later')),
        ]
        code, out = run(self.argv('discover', 'nonce-1'))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [])

    def test_discover_rejects_empty_nonce_before_any_request(self):
        code, out = run(self.argv('discover', ''))
        self.assertEqual(code, 2)
        self.assertIn('nonce is empty', json.loads(out)['error'])
        self.api.assert_not_called()

    def test_discover_rejects_whitespace_only_nonce_before_any_request(self):
        code, out = run(self.argv('discover', ' \t\n'))
        self.assertEqual(code, 2)
        self.assertIn('nonce is empty', json.loads(out)['error'])
        self.api.assert_not_called()

    def test_discover_preserves_nonce_whitespace_when_matching(self):
        self.api.side_effect = [
            self.sessions_page([self.worker()]),
            self.messages_page(('user', 'WORKER zabc do the task')),
        ]
        code, out = run(self.argv('discover', ' abc'))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [])

    def test_discover_empty_session_list(self):
        self.api.return_value = self.sessions_page([])
        code, out = run(self.argv('discover', 'nonce-1'))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [])
        self.assertEqual(self.api.call_count, 1)


class SendTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.credentials, self.config = write_auth(self.tmp.name)
        self.api = mock.patch.object(cloud_session, 'api_request').start()
        self.addCleanup(mock.patch.stopall)
        self.addCleanup(self.tmp.cleanup)

    def argv(self, *rest):
        return ['--credentials', self.credentials, '--config', self.config, *rest]

    def session(self, mode_marker):
        return {'session_id': 's9', 'selected_devin_mode': mode_marker,
                'status': 'running'}

    def test_send_free_for_teams_needs_no_flag(self):
        self.api.side_effect = [
            self.session('free-for-teams'),
            {'session_id': 's9', 'status': 'running'},
        ]
        code, out = run(self.argv('send', 's9', 'hello worker'))
        self.assertEqual(code, 0)
        get_call, post_call = self.api.call_args_list
        self.assertEqual(get_call[0][1], 'GET')
        self.assertTrue(get_call[0][2].endswith('/sessions/s9'))
        self.assertEqual(post_call[0][1], 'POST')
        self.assertTrue(post_call[0][2].endswith('/sessions/s9/messages'))
        self.assertEqual(post_call[0][3], {'message': 'hello worker'})
        result = json.loads(out)
        self.assertEqual(result['session_id'], 's9')
        self.assertEqual(result['status'], 'running')
        self.assertEqual(result['injected_chars'], len('hello worker'))

    def test_send_fusion_blocked_without_flag(self):
        self.api.return_value = self.session('fusion')
        code, out = run(self.argv('send', 's9', 'hello'))
        self.assertEqual(code, 2)
        result = json.loads(out)
        self.assertIn('fusion', result['error'])
        self.assertIn('--confirm-paid', result['error'])
        # Only the status GET ran; the waking POST never went out.
        self.assertEqual(self.api.call_count, 1)

    def test_send_fusion_passes_with_confirm_paid(self):
        self.api.side_effect = [
            self.session('fusion'),
            {'session_id': 's9', 'status': 'running'},
        ]
        code, out = run(self.argv('send', 's9', 'hello', '--confirm-paid'))
        self.assertEqual(code, 0)
        self.assertEqual(self.api.call_count, 2)
        self.assertEqual(json.loads(out)['injected_chars'], 5)

    def test_send_null_or_absent_mode_blocked_without_flag(self):
        sessions = [
            {'session_id': 's9', 'selected_devin_mode': None},
            {'session_id': 's9'},
        ]
        for session in sessions:
            with self.subTest(session=session):
                self.api.reset_mock()
                self.api.return_value = session
                code, out = run(self.argv('send', 's9', 'hello'))
                self.assertEqual(code, 2)
                result = json.loads(out)
                self.assertIn('unknown', result['error'])
                self.assertIn('--confirm-paid', result['error'])
                self.assertEqual(self.api.call_count, 1)

    def test_send_reads_message_file_utf8(self):
        message = 'brief — snowman ☃'
        path = Path(self.tmp.name) / 'message.txt'
        path.write_text(message, encoding='utf-8')
        self.api.side_effect = [
            self.session('free-for-teams'),
            {'session_id': 's9', 'status': 'running'},
        ]
        code, out = run(self.argv('send', 's9', '--file', str(path)))
        self.assertEqual(code, 0)
        self.assertEqual(self.api.call_args_list[1][0][3], {'message': message})
        self.assertEqual(json.loads(out)['injected_chars'], len(message))

    def test_send_rejects_text_and_file_together(self):
        code, out = run(self.argv('send', 's9', 'hi', '--file', 'x'))
        self.assertEqual(code, 2)
        self.assertIn('error', json.loads(out))
        self.api.assert_not_called()

    def test_send_requires_text_or_file(self):
        code, out = run(self.argv('send', 's9'))
        self.assertEqual(code, 2)
        self.assertIn('error', json.loads(out))
        self.api.assert_not_called()

    def test_send_rejects_empty_message(self):
        code, out = run(self.argv('send', 's9', '   '))
        self.assertEqual(code, 2)
        self.assertIn('error', json.loads(out))
        self.api.assert_not_called()


if __name__ == '__main__':
    unittest.main()
