"""Tests for scripts/check_devin_runtime.py — the local runtime drift probe.

The probe parses mdx docs bundled with the installed CLI and compares the
extracted contract against the repo's hook assumptions. Tests drive the pure
parsers and comparison logic with fixture docs and a fixture install tree;
no real Devin install is required.
"""
import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import check_devin_runtime as cr

NODE = shutil.which('node')

LIFECYCLE = """\
---
title: "Lifecycle Hooks"
---

Each hook event fires at a specific point.

## PreToolUse

Fires **before** a tool executes.

**Stdin data:**

| Field | Description | Example |
|-------|-------------|---------|
| `tool_name` | Name of the tool being called | `exec` |
| `tool_input` | Arguments passed to the tool | `{}` |

## UserPromptSubmit

Fires when the user submits a message.

**Stdin data:**

| Field | Description |
|-------|-------------|
| `prompt` | The user's message text |

## SessionEnd

Fires when a session ends. Not fired in cloud sessions.

**Stdin data:**

| Field | Description |
|-------|-------------|
| `reason` | Why the session ended |

## Using the Matcher

The `matcher` field is a **regex**.

```json
{ "## NotAnEvent": [] }
```
"""

OVERVIEW = """\
## Hook Events

| Event | When it fires |
|-------|--------------|
| `PreToolUse` | Before a tool executes |
| `UserPromptSubmit` | When the user submits a message |
| `SessionEnd` | When a session ends |

### Command Hooks

```json
{
  "hook_event_name": "PreToolUse",
  "session_id": "abc",
  "prompt_id": "def"
}
```

Every payload carries `session_id` and `prompt_id`.

### Output format

| Output field | Description |
|-------------|-------------|
| `decision` | `"approve"` or `"block"` |
| `reason` | Explanation shown to the agent |
| `hookSpecificOutput.hookEventName` | Event the output applies to |
| `hookSpecificOutput.additionalContext` | Text injected into the agent's context (for `UserPromptSubmit`, `SessionStart`) |

The `matcher` field is a regex matched against `tool_name`.
"""

PLUGINS = """\
- **Hooks** — a `hooks.json` at the plugin root registers
  lifecycle hooks wherever the plugin is installed. Cloud
  sessions run command hooks only (prompt hooks are skipped).
  Plugin hooks are currently **best effort and fail open** — if a
  hook fails, the session continues.
"""

CHANGELOG = """\
<Update label="v3000.5.20" description="August 21, 2026">

### Fixed
- `Stop` hooks now receive `last_assistant_message`. Hooks contributed
  by a plugin also get `DEVIN_PLUGIN_ROOT`.

</Update>

<Update label="v3000.11.92" description="October 14, 2026">

### Added
- Plugin hooks can use `PLUGIN_ROOT` for bundled files and `PLUGIN_DATA`
  for data that survives plugin updates.
"""

HOOK_MJS = """\
const HOOK_EVENTS = new Set(["UserPromptSubmit", "PostCompaction", "SessionStart"]);

export function decideRouting(input) {
  if (input.mode === "off") return { kind: "none" };
  return input.state?.status === "active" ? { kind: "x" } : { kind: "none" };
}

export async function handleRoutingHook(input, options = {}) {
  if (!HOOK_EVENTS.has(input.hook_event_name)) return undefined;
  if (typeof input.session_id !== "string") return undefined;
  const decision = decideRouting({ event: input.hook_event_name,
                                   prompt: input.prompt, mode, state });
  return {
    hookSpecificOutput: {
      hookEventName: input.hook_event_name,
      additionalContext: decision.additionalContext,
    },
  };
}
"""

HOOKS_JSON = {
    'UserPromptSubmit': [{'matcher': '', 'hooks': [
        {'type': 'command',
         'command': 'node "${DEVIN_PLUGIN_ROOT}/scripts/hooks/pstack-routing.mjs"',
         'timeout': 10}]}],
    'PostCompaction': [{'matcher': '', 'hooks': [
        {'type': 'command', 'command': 'node h.mjs'}]}],
    'SessionStart': [{'matcher': '', 'hooks': [
        {'type': 'command', 'command': 'node h.mjs'}]}],
}


class PartitionAdjudicatedTests(unittest.TestCase):
    def test_unadjudicated_pass_through(self):
        un, settled, stale = cr.partition_adjudicated(['A', 'B'], {'A': 'r'})
        self.assertEqual(un, ['B'])
        self.assertEqual(settled, [('A', 'r')])
        self.assertEqual(stale, [])

    def test_stale_entries_flagged(self):
        un, settled, stale = cr.partition_adjudicated(['A'], {'A': 'r', 'Z': 'x'})
        self.assertEqual(stale, ['Z'])

    def test_empty_table_is_open(self):
        un, settled, stale = cr.partition_adjudicated(['A'], {})
        self.assertEqual((un, settled, stale), (['A'], [], []))

    def test_adjudication_table_keys_are_known_checks(self):
        known = {'hooks.events.new', 'hook.stdout.new-fields',
                 'docs.events.diverge'}
        self.assertEqual(set(cr.ADJUDICATIONS), known)


class ParseLifecycleTests(unittest.TestCase):
    def test_events_fields_and_cloud_caveat(self):
        events = cr.parse_lifecycle(LIFECYCLE)
        self.assertEqual(sorted(events),
                         ['PreToolUse', 'SessionEnd', 'UserPromptSubmit'])
        self.assertEqual(events['PreToolUse']['fields'],
                         ['tool_name', 'tool_input'])
        self.assertEqual(events['UserPromptSubmit']['fields'], ['prompt'])
        self.assertIn('cloud', events['SessionEnd']['cloud_caveat'])
        self.assertGreater(events['PreToolUse']['line'], 0)

    def test_prose_headings_and_fences_are_not_events(self):
        events = cr.parse_lifecycle(LIFECYCLE)
        self.assertNotIn('NotAnEvent', events)   # inside a ```json fence
        self.assertNotIn('Using', events)        # `## Using the Matcher`
        self.assertNotIn('Matcher', events)


class ParseOverviewTests(unittest.TestCase):
    def test_contract_surface(self):
        ov = cr.parse_overview(OVERVIEW)
        self.assertEqual(ov['events'],
                         ['PreToolUse', 'UserPromptSubmit', 'SessionEnd'])
        self.assertIn('hookSpecificOutput.hookEventName', ov['output_fields'])
        self.assertIn('hookSpecificOutput.additionalContext', ov['output_fields'])
        self.assertTrue(all(ov['envelope'].values()))
        self.assertTrue(ov['matcher_is_regex'])
        self.assertEqual(ov['additional_context_events'],
                         {'UserPromptSubmit', 'SessionStart'})

    def test_h3_section_heading_is_found(self):
        # `### Output format` is one level deeper than `## Hook Events`.
        self.assertIn('decision', cr.parse_overview(OVERVIEW)['output_fields'])


class ParsePluginsTests(unittest.TestCase):
    def test_wraps_across_newlines(self):
        plugins = cr.parse_plugins(PLUGINS)
        self.assertTrue(plugins['hooks_json_root'])
        self.assertTrue(plugins['cloud_command_hooks_only'])
        self.assertTrue(plugins['fail_open'])

    def test_absent_phrases(self):
        plugins = cr.parse_plugins('Plugins install skills.')
        self.assertFalse(plugins['hooks_json_root'])
        self.assertFalse(plugins['cloud_command_hooks_only'])
        self.assertFalse(plugins['fail_open'])


class ChangelogTests(unittest.TestCase):
    def test_token_tied_to_hooks_returns_label_and_line(self):
        hit = cr.changelog_mention(CHANGELOG, 'DEVIN_PLUGIN_ROOT')
        self.assertEqual(hit[0], 'v3000.5.20')
        self.assertGreater(hit[1], 0)

    def test_unrelated_token_is_none(self):
        self.assertIsNone(cr.changelog_mention(CHANGELOG, 'PLUGIN_DATA_X'))
        # PLUGIN_DATA appears only on a hooks line — still found.
        self.assertEqual(cr.changelog_mention(CHANGELOG, 'PLUGIN_DATA')[0],
                         'v3000.11.92')


class ReadHookAssumptionsTests(unittest.TestCase):
    def test_events_and_boundary_fields(self):
        a = cr.read_hook_assumptions(HOOK_MJS)
        self.assertEqual(a['events'],
                         {'UserPromptSubmit', 'PostCompaction', 'SessionStart'})
        # decideRouting's `input.state`/`input.mode` are internal, not stdin.
        self.assertEqual(a['stdin_fields'],
                         {'hook_event_name', 'session_id', 'prompt'})
        self.assertTrue(a['emits_additional_context'])

    def test_hooks_json_extraction(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / 'hooks.json').write_text(json.dumps(HOOKS_JSON))
            h = cr.read_hooks_json(root)
        self.assertEqual(h['events'],
                         {'UserPromptSubmit', 'PostCompaction', 'SessionStart'})
        self.assertEqual(h['env_refs'], {'DEVIN_PLUGIN_ROOT'})
        self.assertEqual(h['types'], {'command'})


class FindActiveVersionTests(unittest.TestCase):
    def _versions(self, td, *names, current=None):
        vdir = Path(td) / '_versions'
        for name in names:
            (vdir / name).mkdir(parents=True)
        if current:
            (vdir / 'current').symlink_to(vdir / current)
        return vdir

    def test_current_symlink_wins(self):
        with tempfile.TemporaryDirectory() as td:
            vdir = self._versions(td, '3000.15.14', '3000.17.16',
                                  current='3000.15.14')
            active, why = cr.find_active_version(vdir)
            self.assertEqual(active.name, '3000.15.14')
            self.assertIn('current', why)

    def test_falls_back_to_highest_version(self):
        with tempfile.TemporaryDirectory() as td:
            vdir = self._versions(td, '3000.9.9', '3000.17.16')
            (vdir / '_update.lock').touch()  # non-version entries ignored
            active, why = cr.find_active_version(vdir)
            self.assertEqual(active.name, '3000.17.16')
            self.assertIn('highest', why)

    def test_no_versions_is_none(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertIsNone(cr.find_active_version(Path(td) / '_versions'))


def make_repo(root: Path, hooks_json=HOOKS_JSON, mjs=HOOK_MJS) -> None:
    (root / 'scripts' / 'hooks').mkdir(parents=True, exist_ok=True)
    (root / 'hooks.json').write_text(json.dumps(hooks_json))
    (root / 'scripts' / 'hooks' / 'pstack-routing.mjs').write_text(mjs)


def make_install(home: Path, lifecycle=LIFECYCLE, overview=OVERVIEW,
                 plugins=PLUGINS, changelog=CHANGELOG) -> Path:
    docs = home / '_versions' / '3000.1.1' / cr.DOCS
    (docs / 'extensibility' / 'hooks').mkdir(parents=True)
    (docs / 'extensibility' / 'plugins').mkdir(parents=True)
    (docs / 'changelog').mkdir(parents=True)
    (docs / 'extensibility' / 'hooks' / 'lifecycle-hooks.mdx').write_text(lifecycle)
    (docs / 'extensibility' / 'hooks' / 'overview.mdx').write_text(overview)
    (docs / 'extensibility' / 'plugins' / 'overview.mdx').write_text(plugins)
    (docs / 'changelog' / 'stable.mdx').write_text(changelog)
    return home / '_versions' / '3000.1.1'


def statuses(checks):
    return {c.name: c.status for c in checks}


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='probe-test-'))
        self.repo = self.tmp / 'repo'
        self.repo.mkdir()
        make_repo(self.repo)
        self.home = self.tmp / 'devin'
        self.version = make_install(self.home)
        self.cache = self.home / 'plugins_cache'
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_registered_events_all_documented(self):
        # Fixture docs lack PostCompaction/SessionStart, so register only the
        # documented events to get a clean positive case.
        doc_events = {'UserPromptSubmit', 'PreToolUse', 'SessionEnd'}
        hooks_json = {e: HOOKS_JSON['UserPromptSubmit'] for e in doc_events}
        mjs = HOOK_MJS.replace(
            '"UserPromptSubmit", "PostCompaction", "SessionStart"',
            '"UserPromptSubmit"')
        make_repo(self.repo, hooks_json=hooks_json, mjs=mjs)
        checks = cr.compare(self.repo, self.version, self.cache)
        s = statuses(checks)
        self.assertEqual(s['hooks.json.events'], 'VERIFIED')
        self.assertEqual(s['hook.events'], 'VERIFIED')

    def test_registering_undocumented_event_is_drift(self):
        checks = cr.compare(self.repo, self.version, self.cache)
        s = statuses(checks)
        # fixture lifecycle lacks PostCompaction and SessionStart
        self.assertEqual(s['hooks.json.events'], 'DRIFT')
        self.assertEqual(s['hook.events'], 'DRIFT')

    def test_new_documented_event_is_unknown_not_drift(self):
        lifecycle = LIFECYCLE + """\

## BrandNewEvent

Fires on something new.

**Stdin data:**

| Field | Description |
|-------|-------------|
| `payload` | The payload |
"""
        version = make_install(self.tmp / 'devin2', lifecycle=lifecycle)
        checks = cr.compare(self.repo, version, self.cache)
        s = statuses(checks)
        self.assertEqual(s['hooks.events.new'], 'UNKNOWN')
        self.assertNotIn('DRIFT', {c.status for c in checks
                                   if c.name == 'hooks.events.new'})

    def test_env_var_without_doc_provision_is_drift(self):
        changelog = CHANGELOG.replace('`DEVIN_PLUGIN_ROOT`', '`SOMETHING_ELSE`')
        version = make_install(self.tmp / 'devin3', changelog=changelog)
        checks = cr.compare(self.repo, version, self.cache)
        self.assertEqual(statuses(checks)['hooks.env.DEVIN_PLUGIN_ROOT'], 'DRIFT')

    def test_no_plugin_cache_skips_live_check_with_unknown(self):
        checks = cr.compare(self.repo, self.version, self.cache)
        self.assertEqual(statuses(checks)['live.hook'], 'UNKNOWN')


class SkipPathTests(unittest.TestCase):
    def test_no_runtime_prints_skip_and_exits_zero(self):
        with tempfile.TemporaryDirectory() as td:
            out = io.StringIO()
            with redirect_stdout(out):
                rc = cr.main(['--repo-root', td, '--devin-home',
                              str(Path(td) / 'absent')])
            self.assertEqual(rc, 0)
            self.assertTrue(out.getvalue().startswith('SKIP'))

    def test_drift_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td) / 'devin'
            version = make_install(home)
            repo = Path(td) / 'repo'
            repo.mkdir()
            make_repo(repo)  # registers PostCompaction/SessionStart, undocumented
            out = io.StringIO()
            with redirect_stdout(out):
                rc = cr.main(['--repo-root', str(repo), '--devin-home', str(home)])
            self.assertEqual(rc, 1)
            self.assertIn('DRIFT', out.getvalue())
            self.assertIn('3000.1.1', out.getvalue())


FAKE_HOOK = """\
const chunks = [];
for await (const c of process.stdin) chunks.push(c);
const input = JSON.parse(chunks.join(''));
if (input.hook_event_name !== 'UserPromptSubmit') process.exit(0);
import { mkdirSync, writeFileSync } from 'node:fs';
const dir = process.env.DEVIN_PSTACK_STATE_ROOT + '/';
mkdirSync(dir, { recursive: true });
writeFileSync(dir + 'state.json', '{}', { mode: 0o600 });
console.log(JSON.stringify({ hookSpecificOutput: {
  hookEventName: 'UserPromptSubmit', additionalContext: 'hi' } }));
"""


@unittest.skipUnless(NODE, 'node runtime not available on PATH')
class LiveHookCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix='probe-live-'))
        (self.tmp / 'scripts' / 'hooks').mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_valid_hook_verifies(self):
        (self.tmp / cr.HOOK_SCRIPT).write_text(FAKE_HOOK)
        checks = cr.live_hook_checks(self.tmp)
        self.assertEqual([c.status for c in checks], ['VERIFIED', 'VERIFIED'])

    def test_contract_breaking_hook_drifts(self):
        (self.tmp / cr.HOOK_SCRIPT).write_text(
            'process.stdout.write("not json\\n");')
        checks = cr.live_hook_checks(self.tmp)
        self.assertEqual(checks[0].status, 'DRIFT')

    def test_missing_hook_is_unknown(self):
        checks = cr.live_hook_checks(self.tmp / 'empty')
        self.assertEqual(checks[0].status, 'UNKNOWN')


if __name__ == '__main__':
    unittest.main()
