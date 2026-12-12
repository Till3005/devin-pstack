"""Tests for the harness-residual vocabulary scanner in validate_plugin.py."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import validate_plugin


def write(root: Path, relpath: str, text: str) -> Path:
    path = root / relpath
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    return path


def allowance(path, token, rationale='documented source-harness reference'):
    return {'path': path, 'token': token, 'rationale': rationale}


class CursorVocabularyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, allowances=()):
        return validate_plugin.check_cursor_vocabulary(self.root, list(allowances))

    def test_detects_residuals_in_markdown_and_scripts(self):
        write(self.root, 'skills/demo/SKILL.md',
              'Spawn with subagent_type: general.\nRead ~/.cursor/rules/style.mdc then hit api2.cursor.sh.\n')
        write(self.root, 'skills/demo/scripts/run.sh', 'echo cursor-team-kit claude-sonnet\n')
        errors = self.check()
        self.assertIn("skills/demo/SKILL.md:1: harness-residual token 'subagent_type'", errors)
        for token in ("'.cursor'", "'.mdc'", "'api2.cursor.sh'"):
            self.assertIn(f'skills/demo/SKILL.md:2: harness-residual token {token}', errors)
        for token in ("'cursor-team-kit'", "'claude-sonnet'"):
            self.assertIn(f'skills/demo/scripts/run.sh:1: harness-residual token {token}', errors)

    def test_ignores_caret_pagination_and_lean_vocabulary(self):
        write(self.root, 'skills/demo/SKILL.md',
              'Move the cursor to the caret. pageInfo.endCursor pages; isAuxRecursor and recursor are Lean.\n')
        write(self.root, 'skills/demo/scripts/pipeline.ts',
              'import { loopCheck } from "./passes/loop-check.ts";\n')
        self.assertEqual(self.check(), [])

    def test_scans_repo_root_scripts_and_ignores_other_dirs(self):
        write(self.root, 'docs/harness/mapping.md', 'subagent_type and .cursor/rules\n')
        write(self.root, 'scripts/helper.py', 'MARK = "cursor-team-kit"\n')
        self.assertEqual(self.check(),
                         ["scripts/helper.py:1: harness-residual token 'cursor-team-kit'"])

    def test_scans_symlink_target_once_at_canonical_path(self):
        target = write(self.root, 'scripts/helper.sh', 'echo cursor-team-kit\n')
        link = self.root / 'skills/demo/scripts/helper.sh'
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target)
        self.assertEqual(self.check(),
                         ["scripts/helper.sh:1: harness-residual token 'cursor-team-kit'"])

    def test_ignores_binary_files(self):
        path = self.root / 'skills/demo/blob.bin'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'\x89PNG\x00subagent_type')
        self.assertEqual(self.check(), [])

    def test_allowance_resolves_exactly_one_finding(self):
        write(self.root, 'skills/demo/SKILL.md', 'Migrate subagent_type to profiles.\n')
        errors = self.check([allowance('skills/demo/SKILL.md', 'subagent_type')])
        self.assertEqual(errors, [])

    def test_allowance_does_not_smuggle_sibling_tokens_on_same_line(self):
        # Regression: resolved was keyed on (path, line), so one allowance
        # silently suppressed every other token on that line.
        write(self.root, 'skills/demo/scripts/worktree-audit.sh',
              'open .cursor/ then claude-opus via subagent_type\n')
        errors = self.check([allowance('skills/demo/scripts/worktree-audit.sh', '.cursor')])
        self.assertEqual(errors, [
            "skills/demo/scripts/worktree-audit.sh:1: harness-residual token 'subagent_type'",
            "skills/demo/scripts/worktree-audit.sh:1: harness-residual token 'claude-opus'",
        ])

    def test_scanner_own_data_tables_are_exempt_but_prose_is_not(self):
        write(self.root, 'scripts/validate_plugin.py',
              'CURSOR_VOCABULARY_TOKENS = {\n'
              "    'subagent_type': 'x',\n"
              "    '.cursor': 'y',\n"
              '}\n'
              'VOCABULARY_ALLOWANCES = [\n'
              "    {'path': 'p', 'token': 'claude-opus', 'rationale': 'r'},\n"
              ']\n'
              'MARK = "cursor-team-kit"\n')
        self.assertEqual(self.check(),
                         ["scripts/validate_plugin.py:8: harness-residual token 'cursor-team-kit'"])

    def test_cursor_boundary_excludes_cursorless(self):
        write(self.root, 'skills/demo/SKILL.md',
              'Voice coding via .cursorless stays silent.\n'
              'Config in .cursor/rules flags.\n'
              'Legacy .cursorrules flags.\n'
              'Legacy .cursorignore flags.\n'
              'pageInfo.endCursor is pagination, not a path.\n')
        errors = self.check()
        self.assertEqual(errors, [
            "skills/demo/SKILL.md:2: harness-residual token '.cursor'",
            "skills/demo/SKILL.md:3: harness-residual token '.cursor'",
            "skills/demo/SKILL.md:4: harness-residual token '.cursor'",
        ])

    def test_case_folding_is_per_token(self):
        write(self.root, 'skills/demo/SKILL.md',
              'CLAUDE-OPUS and .CURSOR/rules and /LOOP and Foo.MDC flag.\n'
              'SUBAGENT_TYPE, DISABLE-MODEL-INVOCATION, RUN_IN_BACKGROUND and askquestion are different symbols.\n')
        errors = self.check()
        self.assertIn("skills/demo/SKILL.md:1: harness-residual token 'claude-opus'", errors)
        self.assertIn("skills/demo/SKILL.md:1: harness-residual token '.cursor'", errors)
        self.assertIn("skills/demo/SKILL.md:1: harness-residual token '/loop'", errors)
        self.assertIn("skills/demo/SKILL.md:1: harness-residual token '.mdc'", errors)
        self.assertEqual(len(errors), 4)

    def test_stale_allowance_fails(self):
        write(self.root, 'skills/demo/SKILL.md', 'clean text\n')
        errors = self.check([allowance('skills/demo/SKILL.md', 'subagent_type')])
        self.assertEqual(len(errors), 1)
        self.assertIn('stale vocabulary allowance', errors[0])

    def test_ambiguous_allowance_fails_and_findings_stay_unresolved(self):
        write(self.root, 'skills/demo/SKILL.md', 'subagent_type\nsubagent_type\n')
        errors = self.check([allowance('skills/demo/SKILL.md', 'subagent_type')])
        self.assertTrue(any('ambiguous vocabulary allowance' in e for e in errors))
        self.assertTrue(any("harness-residual token 'subagent_type'" in e for e in errors))

    def test_allowance_schema_is_strict(self):
        write(self.root, 'skills/demo/SKILL.md', 'subagent_type\n')
        bad = [
            {'path': 'skills/demo/SKILL.md', 'token': 'subagent_type'},
            allowance('skills/demo/SKILL.md', 'subagent_type', rationale=''),
            allowance('skills/demo/SKILL.md', 'subagent_type', rationale='  padded  '),
            allowance('skills/**/SKILL.md', 'subagent_type'),
            allowance('docs/x.md', 'subagent_type'),
            allowance('skills/demo/SKILL.md', 'not-a-token'),
        ]
        for entry in bad:
            with self.subTest(entry=entry):
                errors = self.check([entry])
                self.assertTrue(any('vocabulary allowance' in e for e in errors),
                                f'expected allowance error for {entry}')

    def test_duplicate_allowance_fails(self):
        write(self.root, 'skills/demo/SKILL.md', 'subagent_type\n')
        entry = allowance('skills/demo/SKILL.md', 'subagent_type')
        errors = self.check([entry, dict(entry)])
        self.assertTrue(any('duplicates' in e for e in errors))

    def test_disable_model_invocation_flagged_in_frontmatter(self):
        write(self.root, 'skills/demo/SKILL.md',
              '---\nname: demo\ndescription: d\ndisable-model-invocation: true\n---\nbody\n')
        errors = self.check()
        self.assertIn("skills/demo/SKILL.md:4: harness-residual token 'disable-model-invocation'", errors)

    def test_repo_allowances_resolve_on_real_tree(self):
        errors = validate_plugin.check_cursor_vocabulary(
            validate_plugin.ROOT, validate_plugin.VOCABULARY_ALLOWANCES)
        self.assertEqual(errors, [])


if __name__ == '__main__':
    unittest.main()
