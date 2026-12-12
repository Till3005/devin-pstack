"""Behavioral tests for the devin-pstack opt-in repo guard hook.

Each test drives the real artifact: scripts/hooks/pstack-guard.mjs is run
under `node` with a hook payload on stdin, exactly as the plugin runtime
invokes it. Assertions cover the two observable outcomes — exit code and
the JSON object on stdout (or its absence) — plus the repo files the hook
decides from. Temp directories stand in for repos; DEVIN_PROJECT_DIR is set
explicitly because the hook otherwise consults its own cwd.
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / 'scripts' / 'hooks' / 'pstack-guard.mjs'
NODE = shutil.which('node')
GIT = shutil.which('git')

CONFIG = '.devin/pstack-guard.json'


def write_config(repo: Path, **overrides):
    config = {
        'version': 1,
        'verify': 'exit 0',
        'guardCommit': True,
        'stopReminder': True,
        'verifyTimeoutSeconds': 5,
    }
    config.update(overrides)
    target = repo / CONFIG
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(config) + '\n')
    return target


def init_repo(path: Path):
    subprocess.run([GIT, 'init', '-q'], cwd=path, check=True)


@unittest.skipUnless(NODE, 'node runtime not available on PATH')
class GuardHookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='pstack-guard-test-'))
        self.repo = self.tmp / 'repo'
        (self.repo / '.git').mkdir(parents=True)
        self.env = {**os.environ, 'DEVIN_PROJECT_DIR': str(self.repo)}
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def run_hook(self, payload, env=None):
        proc = subprocess.run(
            [NODE, str(HOOK)],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            env=env or self.env,
            cwd=self.tmp,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc

    def output(self, proc):
        text = proc.stdout.strip()
        return json.loads(text) if text else None

    def pre_tool(self, command, tool='exec'):
        return {
            'hook_event_name': 'PreToolUse',
            'session_id': 'guard-test',
            'tool_name': tool,
            'tool_input': {'command': command},
        }

    def stop(self, **fields):
        return {'hook_event_name': 'Stop', 'session_id': 'guard-test', **fields}

    # --- opt-in discovery ---------------------------------------------------

    def test_no_config_passes_through_silently(self):
        proc = self.run_hook(self.pre_tool('git commit -m x'))
        self.assertIsNone(self.output(proc))

    def test_config_at_repo_root_activates(self):
        write_config(self.repo, verify='exit 1')
        out = self.output(self.run_hook(self.pre_tool('git commit -m x')))
        self.assertEqual(out['decision'], 'block')

    def test_config_found_walking_up_from_subdir(self):
        nested = self.repo / 'a' / 'b'
        nested.mkdir(parents=True)
        write_config(self.repo, verify='exit 1')
        env = {**os.environ, 'DEVIN_PROJECT_DIR': str(nested)}
        out = self.output(self.run_hook(self.pre_tool('git commit -m x'), env=env))
        self.assertEqual(out['decision'], 'block')

    def test_nested_repo_does_not_inherit_parent_config(self):
        write_config(self.tmp, verify='exit 1')  # parent repo (self.tmp has .git)
        (self.tmp / '.git').mkdir(exist_ok=True)
        nested = self.tmp / 'child'
        (nested / '.git').mkdir(parents=True)
        env = {**os.environ, 'DEVIN_PROJECT_DIR': str(nested)}
        proc = self.run_hook(self.pre_tool('git commit -m x'), env=env)
        self.assertIsNone(self.output(proc))

    def test_malformed_config_is_not_opted_in(self):
        target = self.repo / CONFIG
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('{not json')
        proc = self.run_hook(self.pre_tool('git commit -m x'))
        self.assertIsNone(self.output(proc))

    def test_wrong_version_is_not_opted_in(self):
        write_config(self.repo, version=2, verify='exit 1')
        proc = self.run_hook(self.pre_tool('git commit -m x'))
        self.assertIsNone(self.output(proc))

    # --- commit-command matching precision ----------------------------------

    def test_commit_variants_match(self):
        write_config(self.repo, verify='exit 1')
        for command in (
            'git commit',
            'git commit -m "message with ; separator"',
            'git commit --amend --no-edit',
            'git -C ../other commit -m x',
            'git -c user.email=a@b commit -m x',
            'git --git-dir=/tmp/x --work-tree=/tmp/y commit',
            'git --no-pager commit -m x',
            'cd .. && git commit -m x',
            'git add . && git commit -m x && git push',
            'sleep 1 & git commit -m x',
            'FOO=bar git commit -m x',
            'sudo git commit -m x',
            'if true; then git commit -m x; fi',
            'sh -c "git commit -m x"',
            'eval "git commit -m x"',
            'git commit-tree\nwait\ngit commit -m x',
            'echo `git commit -m x`',
            'echo "result: $(git commit -m x)"',
            'GIT_DIR=/x GIT_WORK_TREE=/y git commit -m x',
        ):
            out = self.output(self.run_hook(self.pre_tool(command)))
            self.assertIsNotNone(out, command)
            self.assertEqual(out['decision'], 'block', command)
            self.assertIn('verify failed', out['reason'], command)

    def test_non_commit_commands_do_not_match(self):
        write_config(self.repo, verify='exit 1')
        for command in (
            'echo "git commit"',
            "echo 'git commit'",
            'echo git commit',
            'printf "%s" "run git commit -m x"',
            'git status',
            'git push origin main',
            'git clone https://x',
            'git commit-tree HEAD -m x',   # plumbing: creates an object, no ref
            'git stash',
            'git checkout -b commit',
            'git -C commit',               # -C consumes `commit` as its arg
            'git log --grep commit',
            'true && echo done',
            'ls -la',
        ):
            out = self.output(self.run_hook(self.pre_tool(command)))
            self.assertIsNone(out, command)

    def test_write_to_process_text_is_scanned(self):
        write_config(self.repo, verify='exit 1')
        proc = self.run_hook({
            'hook_event_name': 'PreToolUse',
            'session_id': 's',
            'tool_name': 'write_to_process',
            'tool_input': {'text_input': 'git commit -m x'},
        })
        self.assertEqual(self.output(proc)['decision'], 'block')

    def test_unrelated_tool_names_pass_through(self):
        write_config(self.repo, verify='exit 1')
        for tool in ('edit', 'write', 'read', 'mcp__github__create_issue'):
            proc = self.run_hook(self.pre_tool('git commit -m x', tool=tool))
            self.assertIsNone(self.output(proc), tool)

    # --- verify gating --------------------------------------------------------

    def test_passing_verify_allows_commit(self):
        write_config(self.repo, verify='exit 0')
        proc = self.run_hook(self.pre_tool('git commit -m x'))
        self.assertIsNone(self.output(proc))

    def test_failing_verify_blocks_with_output_tail(self):
        write_config(self.repo, verify='echo marker-from-verify; exit 3')
        out = self.output(self.run_hook(self.pre_tool('git commit -m x')))
        self.assertEqual(out['decision'], 'block')
        self.assertIn('marker-from-verify', out['reason'])
        self.assertIn('exit 3', out['reason'])

    def test_verify_runs_at_repo_root(self):
        # The marker lands in the directory verify ran from, proving cwd.
        write_config(self.repo, verify='pwd > "$PWD/guard-pwd-marker"; exit 1')
        out = self.output(self.run_hook(self.pre_tool('git commit -m x')))
        self.assertEqual(out['decision'], 'block')
        self.assertTrue((self.repo / 'guard-pwd-marker').exists())

    def test_verify_timeout_blocks(self):
        write_config(self.repo, verify='sleep 30', verifyTimeoutSeconds=1)
        out = self.output(self.run_hook(self.pre_tool('git commit -m x')))
        self.assertEqual(out['decision'], 'block')
        self.assertIn('timed out', out['reason'])

    def test_guard_commit_disabled_passes_through(self):
        write_config(self.repo, verify='exit 1', guardCommit=False)
        proc = self.run_hook(self.pre_tool('git commit -m x'))
        self.assertIsNone(self.output(proc))

    def test_missing_verify_means_no_gate(self):
        write_config(self.repo, verify=None)
        proc = self.run_hook(self.pre_tool('git commit -m x'))
        self.assertIsNone(self.output(proc))

    # --- Stop reminder --------------------------------------------------------

    @unittest.skipUnless(GIT, 'git not available on PATH')
    def test_stop_reminds_when_tree_dirty(self):
        init_repo(self.repo)
        write_config(self.repo, verify='exit 0')
        (self.repo / 'dirty.txt').write_text('x')
        out = self.output(self.run_hook(self.stop()))
        self.assertIsNotNone(out)
        ctx = out['hookSpecificOutput']
        self.assertEqual(ctx['hookEventName'], 'Stop')
        self.assertIn('uncommitted changes', ctx['additionalContext'])
        self.assertIn('exit 0', ctx['additionalContext'])

    @unittest.skipUnless(GIT, 'git not available on PATH')
    def test_stop_silent_when_tree_clean(self):
        init_repo(self.repo)
        write_config(self.repo, verify='exit 0')
        subprocess.run([GIT, 'add', CONFIG], cwd=self.repo, check=True)
        subprocess.run(
            [GIT, '-c', 'user.email=t@t', '-c', 'user.name=t',
             'commit', '-qm', 'x'], cwd=self.repo, check=True)
        proc = self.run_hook(self.stop())
        self.assertIsNone(self.output(proc))

    @unittest.skipUnless(GIT, 'git not available on PATH')
    def test_stop_hook_active_suppresses_repeat_reminder(self):
        init_repo(self.repo)
        write_config(self.repo, verify='exit 0')
        (self.repo / 'dirty.txt').write_text('x')
        proc = self.run_hook(self.stop(stop_hook_active=True))
        self.assertIsNone(self.output(proc))

    def test_stop_silent_without_config(self):
        self.assertIsNone(self.output(self.run_hook(self.stop())))

    def test_stop_reminder_disabled(self):
        write_config(self.repo, verify='exit 0', stopReminder=False)
        self.assertIsNone(self.output(self.run_hook(self.stop())))

    # --- fail-open boundary ---------------------------------------------------

    def test_missing_or_bad_input_fails_open(self):
        for raw in ('not json', '{}', '{"hook_event_name":"PreToolUse"}',
                    '{"hook_event_name":"Bogus","session_id":"s"}',
                    '{"hook_event_name":"PreToolUse","tool_name":"exec",'
                    '"tool_input":{"command":"git commit"}}'):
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
