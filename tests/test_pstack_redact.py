"""Behavioral tests for the devin-pstack PostToolUse secret-redaction hook.

Each test drives the real artifact: scripts/hooks/pstack-redact.mjs is run
under `node` with a hook payload on stdin, exactly as the plugin runtime
invokes it. Assertions cover the two observable outcomes — the JSON
hookSpecificOutput on stdout (or its absence) and the stderr stat line —
plus the precision corpus that pins the false-positive rate at zero.

Fake secrets below are syntactically valid shapes with invented bodies; none
is a real credential. Validator-safe: no api_key/access_token/bearer key
name is followed by a >=20-char literal in this file.
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / 'scripts' / 'hooks' / 'pstack-redact.mjs'
NODE = shutil.which('node')
MARKER = '[redacted by devin-pstack]'

PEM_BLOCK = (
    '-----BEGIN PRIVATE KEY-----\n'
    'MIIEvwIBADANBgkqhkiG9w0BAQEFAASCBKkwggSlAgEAAoIBAQC7\n'
    'VmVq8mb9x7KkF6k3h4K5l6m7n8o9p0q1r2s3t4u5v6w7x8y9z0\n'
    '-----END PRIVATE KEY-----'
)


def post(output, *, tool='read', tool_input=None, error=None, success=True):
    return {
        'hook_event_name': 'PostToolUse',
        'session_id': 'redact-test',
        'tool_name': tool,
        'tool_input': tool_input or {'file_path': '/repo/src/config.txt'},
        'tool_response': {'success': success, 'output': output, 'error': error},
    }


@unittest.skipUnless(NODE, 'node runtime not available on PATH')
class RedactHookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='pstack-redact-test-'))
        self.env = {
            **os.environ,
            'DEVIN_PSTACK_CONFIG_ROOT': str(self.tmp / 'config'),
        }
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

    def rewritten(self, proc):
        out = self.output(proc)
        return out['hookSpecificOutput']['updatedToolOutput'] if out else None

    # --- contract shape ------------------------------------------------------

    def test_output_contract_is_tool_response_with_replaced_output(self):
        payload = post(
            f'data {PEM_BLOCK} tail',
            tool_input={'file_path': '/repo/id_rsa'},
        )
        payload['tool_response']['overflow_path'] = '/tmp/overflow.txt'
        rewritten = self.rewritten(self.run_hook(payload))
        self.assertEqual(rewritten['success'], True)
        self.assertEqual(rewritten['overflow_path'], '/tmp/overflow.txt')
        self.assertEqual(rewritten['error'], None)
        self.assertIn(MARKER, rewritten['output'])
        self.assertNotIn('MIIEvwIBAD', rewritten['output'])
        self.assertTrue(rewritten['output'].startswith('data '))
        self.assertTrue(rewritten['output'].endswith(' tail'))

    def test_event_name_tagged_post_tool_use(self):
        out = self.output(self.run_hook(post(
            f'key {PEM_BLOCK}', tool_input={'file_path': '/x.pem'})))
        self.assertEqual(out['hookSpecificOutput']['hookEventName'], 'PostToolUse')

    # --- pattern family: named token shapes ----------------------------------

    def test_named_tokens_redacted(self):
        cases = {
            'aws-access-key-id': 'AKIA' + 'IOSFODNN7EXAMPLE',
            'aws-session-key': 'ASIA' + 'IOSFODNN7EXAMPLE',
            'github-pat': 'ghp_' + 'x' * 36,
            'github-fine-grained': 'github_pat_' + 'A' * 22 + '_B',
            'gitlab-pat': 'glpat-' + 'x' * 20,
            'slack-bot': 'xoxb-' + '1' * 10 + '-' + 'a' * 24,
            'google-api': 'AIza' + 'x' * 35,
            'stripe-live': 'sk_live_' + 'x' * 24,
            'stripe-webhook': 'whsec_' + 'x' * 20,
            'openai-project': 'sk-proj-' + 'x' * 20,
            'anthropic': 'sk-ant-' + 'x' * 20,
            'age-key': 'AGE-SECRET-KEY-' + '1' * 58,
            'npm': 'npm_' + 'x' * 36,
            'pypi': 'pypi-' + 'x' * 32,
            'jwt': 'eyJ' + 'a' * 20 + '.' + 'b' * 20 + '.' + 'c' * 20,
            'bearer': 'Authorization: Bearer ' + 'x7F' * 10,
        }
        for name, secret in cases.items():
            proc = self.run_hook(post(f'prefix {secret} suffix'))
            rewritten = self.rewritten(proc)
            self.assertIsNotNone(rewritten, f'{name} produced no output')
            self.assertIn(MARKER, rewritten['output'], name)
            self.assertNotIn(secret, rewritten['output'], name)

    def test_pem_block_redacted_whole(self):
        rewritten = self.rewritten(self.run_hook(post(
            f'before\n{PEM_BLOCK}\nafter', tool_input={'file_path': '/repo/x.pem'})))
        self.assertNotIn('PRIVATE KEY-----\nMIIE', rewritten['output'])
        self.assertIn(f'before\n{MARKER}\nafter', rewritten['output'])

    # --- pattern family: credential-named assignments -------------------------

    def test_env_style_assignments_redacted(self):
        payload = post(
            'DB_PASSWORD=hunter2x\n'
            'AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMIK7MDENGbPxRfiCYEXAMPLEKEY\n'
            'export GITHUB_TOKEN=abc123def456ghi\n'
            'DEBUG=true\n',
            tool_input={'file_path': '/repo/.env'},
        )
        rewritten = self.rewritten(self.run_hook(payload))
        self.assertIn('DB_PASSWORD=' + MARKER, rewritten['output'])
        self.assertIn('AWS_SECRET_ACCESS_KEY=' + MARKER, rewritten['output'])
        self.assertIn('GITHUB_TOKEN=' + MARKER, rewritten['output'])
        self.assertIn('DEBUG=true', rewritten['output'])

    def test_config_style_assignments_redacted(self):
        payload = post(
            'db:\n'
            '  password: "sup3r secret phrase"\n'
            '  username: admin\n'
            "client_secret => 'a1b2c3d4e5f6'\n"
            'api_token = "tok_9f8e7d6c5b"\n',
        )
        rewritten = self.rewritten(self.run_hook(payload))
        self.assertIn('password: "' + MARKER + '"', rewritten['output'])
        self.assertIn("client_secret => '" + MARKER + "'", rewritten['output'])
        self.assertIn('api_token = "' + MARKER + '"', rewritten['output'])
        self.assertIn('username: admin', rewritten['output'])

    def test_camel_case_and_compound_keys(self):
        payload = post(
            'const clientSecret = "s3cr3t-v4lu3"\n'
            'authToken: "tok-abc-123-xyz"\n'
            'this.apiKey = "key-99887"\n',
        )
        rewritten = self.rewritten(self.run_hook(payload))
        self.assertEqual(rewritten['output'].count(MARKER), 3)

    # --- precision guards -----------------------------------------------------

    def test_code_references_not_redacted(self):
        proc = self.run_hook(post(
            'SECRET = process.env.SECRET_KEY\n'
            'password = computeFallback()\n'
            'token = readFromVault()\n',
            tool_input={'file_path': '/repo/settings.py'},
        ))
        self.assertIsNone(self.output(proc))

    def test_identifiers_and_placeholders_not_redacted(self):
        proc = self.run_hook(post(
            'SECRET = process.env.SECRET_KEY\n'
            'password = hunter2x\n'  # unquoted identifier-shaped: maybe a ref
            'token = getToken\n'
            'api_secret = "your-secret-here"\n'
            'pass = "changeme999"\n',
            tool_input={'file_path': '/repo/app.py'},
        ))
        self.assertIsNone(self.output(proc))

    def test_public_keys_not_redacted(self):
        proc = self.run_hook(post(
            'PUBLIC_KEY=ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIDx\n'
            'public_key: "rsa-sha2-256-pubmat3r1al"\n',
            tool_input={'file_path': '/repo/deploy.yaml'},
        ))
        self.assertIsNone(self.output(proc))

    # --- pattern family: credential-file context ------------------------------

    def test_generic_long_values_only_in_credential_context(self):
        blob = 'Z' + 'x1' * 20
        redacted = self.rewritten(self.run_hook(post(
            f'UNKNOWN_VAR={blob}\n', tool_input={'file_path': '/repo/.env'})))
        self.assertIn('UNKNOWN_VAR=' + MARKER, redacted['output'])

        proc = self.run_hook(post(
            f'UNKNOWN_VAR={blob}\n', tool_input={'file_path': '/repo/notes.txt'}))
        self.assertIsNone(self.output(proc))

    def test_credential_context_from_exec_command(self):
        proc = self.run_hook(post(
            'INNOCENT_SETTING=' + 'q9' * 20 + '\n',
            tool='exec',
            tool_input={'command': 'cat ~/.aws/credentials'},
        ))
        self.assertIsNotNone(self.output(proc))
        same = self.run_hook(post(
            'INNOCENT_SETTING=' + 'q9' * 20 + '\n',
            tool='exec',
            tool_input={'command': 'cat /etc/motd'},
        ))
        self.assertIsNone(self.output(same))

    # --- observable behavior ---------------------------------------------------

    def test_error_field_redacted(self):
        payload = post('', error='auth failed for ' + 'AKIA' + 'IOSFODNN7EXAMPLE')
        rewritten = self.rewritten(self.run_hook(payload))
        self.assertIn(MARKER, rewritten['error'])

    def test_clean_output_produces_no_stdout(self):
        proc = self.run_hook(post('a perfectly normal file\nwith = signs: and : colons\n'))
        self.assertIsNone(self.output(proc))
        self.assertEqual(proc.stderr.strip(), '')

    def test_stderr_reports_redaction_counts(self):
        proc = self.run_hook(post(
            'token = "a1b2c3d4e5" and ' + 'AKIA' + 'IOSFODNN7EXAMPLE'))
        self.assertIn('devin-pstack redact: 2 redaction(s)', proc.stderr)
        self.assertIn('credential-assignment=1', proc.stderr)
        self.assertIn('aws-access-key-id=1', proc.stderr)

    # --- negative corpus: realistic non-secret content must pass through ------

    def test_negative_corpus(self):
        corpus = [
            # python source
            'import os\n\nSECRET_KEY = os.environ["SECRET_KEY"]\n'
            'def get_token(user):\n    return hashlib.sha256(user).hexdigest()\n',
            # javascript source
            'const timeout = 30000;\nexport function parseToken(t) {\n'
            '  return t.split(".").map(atob);\n}\nconst API_VERSION = "v2";\n',
            # yaml config with no secrets
            'database:\n  host: db.internal\n  port: 5432\n'
            'authentication: required\npassword_min_length: 12\n',
            # markdown prose
            '# Config\nSet `SECRET_KEY` in your environment. The key: value '
            'pairs below configure the app.\ntoken: use the issued value\n',
            # shell env dump (non-secret vars)
            'PATH=/usr/bin:/bin\nHOME=/Users/x\nSSH_AUTH_SOCK=/tmp/ssh-X/agent.1\n'
            'LANG=en_US.UTF-8\nEDITOR=vim\n',
            # json with key-ish field names
            '{"key": "a1b2c3", "timeout": 30, "tokenize": true, '
            '"secretariat": "staff"}\n',
            # urls and paths after credential-ish names
            'TOKEN_URL=https://auth.example.com/oauth2/token\n'
            'KEY_FILE=/etc/ssl/keys/app.pem\n',
            # dockerfile fragment with a public key fingerprint
            'ENV GPG_KEY=B42F6819007F00F88E364FD4036A9C25BF357DD4\n'
            'RUN gpg --verify pkg.sig\n',
            # lookalike names
            'MONKEY=see MONKEY=do\nTOKENIZER="bert-base-uncased"\n'
            'HOCKEY_SCORE=42\nAUTHENTICATION=optional\n',
            # header examples with short or placeholder tokens
            'Authorization: Bearer <token>\nbasic auth required\n',
        ]
        for i, text in enumerate(corpus):
            proc = self.run_hook(post(
                text, tool_input={'file_path': f'/repo/file{i}.txt'}))
            self.assertIsNone(self.output(proc), f'corpus[{i}] false-positive: '
                            f'{proc.stdout[:200]}')
            self.assertEqual(proc.stderr.strip(), '', f'corpus[{i}]')

    # --- opt-out config ---------------------------------------------------------

    def write_config(self, **fields):
        root = self.tmp / 'config'
        root.mkdir(parents=True, exist_ok=True)
        (root / 'devin-pstack.json').write_text(json.dumps({'version': 1, **fields}))

    def test_opt_out_disables_redaction(self):
        for setting in (False, 'off'):
            self.write_config(redaction=setting)
            proc = self.run_hook(post(f'x {PEM_BLOCK}'))
            self.assertIsNone(self.output(proc), setting)

    def test_malformed_config_keeps_redaction_on(self):
        root = self.tmp / 'config'
        root.mkdir(parents=True, exist_ok=True)
        (root / 'devin-pstack.json').write_text('{not json')
        rewritten = self.rewritten(self.run_hook(post(f'x {PEM_BLOCK}')))
        self.assertIsNotNone(rewritten)

    def test_default_is_on(self):
        rewritten = self.rewritten(self.run_hook(post(f'x {PEM_BLOCK}')))
        self.assertIn(MARKER, rewritten['output'])

    # --- fail-open boundary -----------------------------------------------------

    def test_missing_or_bad_input_fails_open(self):
        for raw in ('not json', '{}', '{"hook_event_name":"PreToolUse"}',
                    '{"hook_event_name":"PostToolUse","tool_name":"read"}',
                    '{"hook_event_name":"PostToolUse","tool_response":"x"}',
                    '{"hook_event_name":"PostToolUse","tool_response":{}}'):
            proc = subprocess.run(
                [NODE, str(HOOK)],
                input=raw, capture_output=True, text=True,
                env=self.env, timeout=20)
            self.assertEqual(proc.returncode, 0, raw)
            self.assertEqual(proc.stdout.strip(), '', raw)

    def test_non_string_fields_ignored(self):
        payload = post({'nested': 'output is an object'})
        proc = self.run_hook(payload)
        self.assertIsNone(self.output(proc))

    # --- performance ------------------------------------------------------------

    def test_non_secret_scan_stays_under_budget(self):
        # Scan budget: <50ms for 1MB of non-secret content (kickoff). Node
        # startup is measured separately and excluded.
        script = (
            'import { redactText } from ' + json.dumps(HOOK.as_uri()) + ';'
            'const line = "const result = computeHash(input); // record row\\n";'
            'const text = line.repeat(Math.ceil(1_000_000 / line.length));'
            'const t0 = performance.now(); redactText(text, {});'
            'console.log((performance.now() - t0).toFixed(1));'
        )
        proc = subprocess.run(
            [NODE, '--input-type=module', '-e', script],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        scan_ms = float(proc.stdout.strip())
        # CI slack: assert a generous bound, report the number in review.
        self.assertLess(scan_ms, 250)


if __name__ == '__main__':
    unittest.main()
