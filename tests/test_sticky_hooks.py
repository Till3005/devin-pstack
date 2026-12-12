"""Behavioral tests for the devin-pstack sticky-routing hook.

Each test drives the real artifact: scripts/hooks/pstack-routing.mjs is run
under `node` with a hook payload on stdin, exactly as the plugin runtime
invokes it. Assertions cover stdout output and the session-state files the
hook leaves behind — the only two things the runtime and user can observe.
"""
import hashlib
import json
import os
import shutil
import stat
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / 'scripts' / 'hooks' / 'pstack-routing.mjs'
HOOKS_JSON = ROOT / 'hooks.json'
NODE = shutil.which('node')


def hashed_state_path(state_root: Path, session_id: str) -> Path:
    key = hashlib.sha256(session_id.encode()).hexdigest()
    return state_root / f'{key}.json'


ROUTING_COMMAND = 'node "${DEVIN_PLUGIN_ROOT}/scripts/hooks/pstack-routing.mjs"'
GUARD_COMMAND = 'node "${DEVIN_PLUGIN_ROOT}/scripts/hooks/pstack-guard.mjs"'
REDACT_COMMAND = 'node "${DEVIN_PLUGIN_ROOT}/scripts/hooks/pstack-redact.mjs"'
GUARD_HOOK = ROOT / 'scripts' / 'hooks' / 'pstack-guard.mjs'
REDACT_HOOK = ROOT / 'scripts' / 'hooks' / 'pstack-redact.mjs'


class HookManifestTest(unittest.TestCase):
    def test_hooks_json_shape(self):
        manifest = json.loads(HOOKS_JSON.read_text())
        routing_events = {'UserPromptSubmit', 'PostCompaction', 'SessionStart'}
        guard_events = {'PreToolUse', 'Stop'}
        redact_events = {'PostToolUse'}
        self.assertEqual(set(manifest), routing_events | guard_events | redact_events)
        for event, entries in manifest.items():
            self.assertEqual(len(entries), 1, event)
            hooks = entries[0]['hooks']
            self.assertEqual(len(hooks), 1, event)
            hook = hooks[0]
            if event in routing_events:
                self.assertEqual(entries[0]['matcher'], '', event)
                self.assertEqual(
                    hook,
                    {'type': 'command', 'command': ROUTING_COMMAND, 'timeout': 10},
                    event,
                )
            elif event in redact_events:
                self.assertEqual(hook['type'], 'command', event)
                self.assertEqual(hook['command'], REDACT_COMMAND, event)
                self.assertIsInstance(hook['timeout'], int, event)
            else:
                self.assertEqual(hook['type'], 'command', event)
                self.assertEqual(hook['command'], GUARD_COMMAND, event)
                self.assertIsInstance(hook['timeout'], int, event)
        # PostToolUse needs a matcher; the redactor only understands
        # content-returning tools.
        self.assertEqual(
            manifest['PostToolUse'][0]['matcher'],
            '^(read|notebook_read|exec|get_output|write_to_process|grep|webfetch'
            '|mcp_read_resource|mcp_call_tool|mcp__.*)$',
        )
        # PreToolUse needs a matcher; the guard only understands shell tools.
        self.assertEqual(manifest['PreToolUse'][0]['matcher'], '^(exec|write_to_process)$')
        # The PreToolUse hook timeout must outlast the default verify timeout
        # (120s) or a passing-but-slow verify would die unblocked.
        self.assertGreater(manifest['PreToolUse'][0]['hooks'][0]['timeout'], 120)
        for target in (HOOK, GUARD_HOOK, REDACT_HOOK):
            self.assertTrue(target.exists(), f'hooks.json command target must exist: {target}')


@unittest.skipUnless(NODE, 'node runtime not available on PATH')
class StickyRoutingHookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='pstack-hook-test-'))
        self.state_root = self.tmp / 'state'
        self.config_root = self.tmp / 'config'
        self.env = {
            **os.environ,
            'DEVIN_PSTACK_STATE_ROOT': str(self.state_root),
            'DEVIN_PSTACK_CONFIG_ROOT': str(self.config_root),
        }
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def run_hook(self, payload, session='session-alpha'):
        payload = {'session_id': session, **payload}
        proc = subprocess.run(
            [NODE, str(HOOK)],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            env=self.env,
            timeout=20,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc

    def output(self, proc):
        self.assertEqual(proc.stderr.strip(), '', 'clean runs must not log errors')
        text = proc.stdout.strip()
        if not text:
            return None
        return json.loads(text)['hookSpecificOutput']

    def read_state(self, session='session-alpha'):
        path = hashed_state_path(self.state_root, session)
        if not path.exists():
            return None
        return json.loads(path.read_text())

    def write_state(self, status, session='session-alpha', updated_at=None):
        self.state_root.mkdir(parents=True, exist_ok=True)
        state = {
            'version': 1,
            'status': status,
            'updatedAt': updated_at if updated_at is not None else int(time.time() * 1000),
        }
        hashed_state_path(self.state_root, session).write_text(json.dumps(state) + '\n')

    def write_config(self, routing_mode):
        self.config_root.mkdir(parents=True, exist_ok=True)
        (self.config_root / 'devin-pstack.json').write_text(
            json.dumps({'version': 1, 'routingMode': routing_mode}) + '\n'
        )

    # --- activation tokens -------------------------------------------------

    def test_bare_poteto_mode_activates(self):
        proc = self.run_hook({
            'hook_event_name': 'UserPromptSubmit',
            'prompt': '/poteto-mode investigate the failure',
        })
        out = self.output(proc)
        self.assertEqual(out['hookEventName'], 'UserPromptSubmit')
        self.assertIn('poteto-mode is active', out['additionalContext'])
        self.assertIn('worker.md', out['additionalContext'])
        self.assertEqual(self.read_state()['status'], 'active')

    def test_namespaced_poteto_mode_activates(self):
        proc = self.run_hook({
            'hook_event_name': 'UserPromptSubmit',
            'prompt': '/devin-pstack:poteto-mode investigate the failure',
        })
        self.assertIsNotNone(self.output(proc))
        self.assertEqual(self.read_state()['status'], 'active')

    def test_lookalike_tokens_do_not_activate(self):
        for prompt in (
            '/poteto-mode-extra must not activate',
            '/other-plugin:poteto-mode must not activate',
            'talk about poteto-mode without a slash',
        ):
            proc = self.run_hook({'hook_event_name': 'UserPromptSubmit', 'prompt': prompt},
                                 session=f'lookalike-{prompt[:8]}')
            self.assertIsNone(self.output(proc), prompt)
            self.assertIsNone(self.read_state(f'lookalike-{prompt[:8]}'), prompt)

    def test_plain_prompt_does_not_activate_in_manual_mode(self):
        proc = self.run_hook({
            'hook_event_name': 'UserPromptSubmit',
            'prompt': 'investigate why the checkout test fails',
        })
        self.assertIsNone(self.output(proc))
        self.assertIsNone(self.read_state())

    # --- sticky reinjection -------------------------------------------------

    def test_active_session_reinforces_on_later_substantive_turns(self):
        self.write_state('active')
        proc = self.run_hook({
            'hook_event_name': 'UserPromptSubmit',
            'prompt': 'continue with the next failing test',
        })
        out = self.output(proc)
        self.assertIn('poteto-mode is active', out['additionalContext'])
        self.assertEqual(self.read_state()['status'], 'active')

    def test_reinforce_refreshes_state_timestamp(self):
        old = int(time.time() * 1000) - 60_000
        self.write_state('active', updated_at=old)
        proc = self.run_hook({
            'hook_event_name': 'UserPromptSubmit',
            'prompt': 'next step please',
        })
        self.assertIsNotNone(self.output(proc))
        self.assertGreater(self.read_state()['updatedAt'], old)

    def test_active_session_suppresses_trivial_turns(self):
        for prompt in ('thanks', 'ok', 'got it.'):
            self.write_state('active', session=f'trivial-{prompt}')
            proc = self.run_hook({'hook_event_name': 'UserPromptSubmit', 'prompt': prompt},
                                 session=f'trivial-{prompt}')
            self.assertIsNone(self.output(proc), prompt)
            self.assertEqual(self.read_state(f'trivial-{prompt}')['status'], 'active', prompt)

    def test_post_compaction_reinforces_only_when_active(self):
        proc = self.run_hook({'hook_event_name': 'PostCompaction', 'summary': 's'})
        self.assertIsNone(self.output(proc))

        self.write_state('active')
        proc = self.run_hook({'hook_event_name': 'PostCompaction', 'summary': 's'})
        out = self.output(proc)
        self.assertEqual(out['hookEventName'], 'PostCompaction')
        self.assertIn('compaction', out['additionalContext'])

    def test_opted_out_session_does_not_reinforce_on_compaction(self):
        self.write_state('opted-out')
        proc = self.run_hook({'hook_event_name': 'PostCompaction', 'summary': 's'})
        self.assertIsNone(self.output(proc))

    # --- opt-out ------------------------------------------------------------

    def test_opt_out_disables_and_explicit_reinvocation_reenables(self):
        self.write_state('active')
        proc = self.run_hook({
            'hook_event_name': 'UserPromptSubmit',
            'prompt': '/poteto-mode off',
        })
        out = self.output(proc)
        self.assertIn('off for this session', out['additionalContext'])
        self.assertEqual(self.read_state()['status'], 'opted-out')

        proc = self.run_hook({
            'hook_event_name': 'UserPromptSubmit',
            'prompt': 'keep going on the fix',
        })
        self.assertIsNone(self.output(proc))
        self.assertEqual(self.read_state()['status'], 'opted-out')

        proc = self.run_hook({
            'hook_event_name': 'UserPromptSubmit',
            'prompt': '/devin-pstack:poteto-mode resume the work',
        })
        self.assertIsNotNone(self.output(proc))
        self.assertEqual(self.read_state()['status'], 'active')

    def test_natural_language_opt_out(self):
        for prompt in ('stop poteto-mode', 'opt out of poteto mode', 'disable devin-pstack'):
            self.write_state('active', session=f'opt-{prompt[:6]}')
            proc = self.run_hook({'hook_event_name': 'UserPromptSubmit', 'prompt': prompt},
                                 session=f'opt-{prompt[:6]}')
            self.assertIsNotNone(self.output(proc), prompt)
            self.assertEqual(self.read_state(f'opt-{prompt[:6]}')['status'], 'opted-out', prompt)

    def test_opt_out_precedes_activation_in_same_prompt(self):
        proc = self.run_hook({
            'hook_event_name': 'UserPromptSubmit',
            'prompt': '/poteto-mode off please',
        })
        self.assertIn('off for this session', self.output(proc)['additionalContext'])
        self.assertEqual(self.read_state()['status'], 'opted-out')

    # --- routing modes ------------------------------------------------------

    def test_off_mode_disables_all_output_and_state(self):
        self.write_config('off')
        proc = self.run_hook({
            'hook_event_name': 'UserPromptSubmit',
            'prompt': '/poteto-mode do the thing',
        })
        self.assertIsNone(self.output(proc))
        self.assertIsNone(self.read_state())

        proc = self.run_hook({'hook_event_name': 'SessionStart', 'source': 'startup'})
        self.assertIsNone(self.output(proc))

    def test_auto_mode_guides_at_session_start_and_activates_substantive(self):
        self.write_config('auto')
        proc = self.run_hook({'hook_event_name': 'SessionStart', 'source': 'startup'})
        out = self.output(proc)
        self.assertEqual(out['hookEventName'], 'SessionStart')
        self.assertIn('auto-routing', out['additionalContext'])
        self.assertIsNone(self.read_state(), 'SessionStart guidance must not write state')

        proc = self.run_hook({'hook_event_name': 'UserPromptSubmit', 'prompt': 'hi'})
        self.assertIsNone(self.output(proc))

        proc = self.run_hook({
            'hook_event_name': 'UserPromptSubmit',
            'prompt': 'Investigate why the checkout test fails and propose a fix.',
        })
        self.assertIn('poteto-mode is active', self.output(proc)['additionalContext'])
        self.assertEqual(self.read_state()['status'], 'active')

    def test_manual_mode_session_start_is_silent(self):
        proc = self.run_hook({'hook_event_name': 'SessionStart', 'source': 'startup'})
        self.assertIsNone(self.output(proc))

    def test_malformed_config_falls_back_to_manual(self):
        self.config_root.mkdir(parents=True, exist_ok=True)
        (self.config_root / 'devin-pstack.json').write_text('{not json')
        proc = self.run_hook({'hook_event_name': 'SessionStart', 'source': 'startup'})
        self.assertIsNone(self.output(proc))

    # --- state storage hygiene ----------------------------------------------

    def test_state_files_are_hashed_and_mode_0600(self):
        self.run_hook({
            'hook_event_name': 'UserPromptSubmit',
            'prompt': '/poteto-mode go',
        })
        files = list(self.state_root.iterdir())
        self.assertEqual(len(files), 1)
        self.assertNotIn('session-alpha', files[0].name)
        self.assertTrue(files[0].name.endswith('.json'))
        self.assertEqual(stat.S_IMODE(files[0].stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.state_root.stat().st_mode), 0o700)

    def test_sessions_are_isolated(self):
        self.run_hook({'hook_event_name': 'UserPromptSubmit', 'prompt': '/poteto-mode go'},
                      session='one')
        proc = self.run_hook({'hook_event_name': 'UserPromptSubmit', 'prompt': 'continue'},
                             session='two')
        self.assertIsNone(self.output(proc))
        self.assertIsNone(self.read_state('two'))

    def test_expired_state_is_cleaned_and_ignored(self):
        expired = int(time.time() * 1000) - 31 * 24 * 60 * 60 * 1000
        self.write_state('active', updated_at=expired)
        proc = self.run_hook({'hook_event_name': 'PostCompaction', 'summary': 's'})
        self.assertIsNone(self.output(proc))
        self.assertIsNone(self.read_state(), 'expired state file must be deleted')

    def test_corrupted_state_file_is_ignored(self):
        self.state_root.mkdir(parents=True, exist_ok=True)
        hashed_state_path(self.state_root, 'session-alpha').write_text('{corrupt')
        proc = self.run_hook({
            'hook_event_name': 'UserPromptSubmit',
            'prompt': 'continue the work',
        })
        self.assertIsNone(self.output(proc))

    # --- fail-open boundary ---------------------------------------------------

    def test_missing_or_bad_input_fails_open(self):
        for raw in ('not json', '{}', '{"hook_event_name":"UserPromptSubmit"}',
                    '{"hook_event_name":"Bogus","session_id":"s"}'):
            proc = subprocess.run(
                [NODE, str(HOOK)],
                input=raw,
                capture_output=True,
                text=True,
                env=self.env,
                timeout=20,
            )
            self.assertEqual(proc.returncode, 0, raw)
            self.assertEqual(proc.stdout.strip(), '', raw)


if __name__ == '__main__':
    unittest.main()
