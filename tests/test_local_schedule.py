import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / 'scripts'))
import local_schedule


class TestJobPaths(unittest.TestCase):
    def test_sanitizes_unsafe_characters(self):
        job_dir, runner, plist = local_schedule.job_paths('my job/evil:name')
        self.assertNotIn(' ', job_dir.name)
        self.assertNotIn('/', job_dir.name)
        self.assertNotIn(':', job_dir.name)

    def test_keeps_alphanumeric_dash_underscore(self):
        job_dir, _, _ = local_schedule.job_paths('nightly-run_01')
        self.assertEqual(job_dir.name, 'nightly-run_01')

    def test_plist_uses_label_prefix(self):
        _, _, plist = local_schedule.job_paths('x')
        self.assertIn('com.devin-pstack.x.plist', str(plist))


class TestBuildRunner(unittest.TestCase):
    def build(self, **kw):
        defaults = dict(cli='/usr/local/bin/devin', workspace='/tmp/ws',
                        prompt='do the thing', resume=None,
                        permission_mode='accept-edits', cron_log=Path('/tmp/log'))
        defaults.update(kw)
        return local_schedule.build_runner(**defaults)

    def test_uses_caffeinate(self):
        self.assertIn('caffeinate', self.build())

    def test_resume_flag_when_given(self):
        self.assertIn('-r ', self.build(resume='sess-123'))

    def test_no_resume_flag_when_absent(self):
        self.assertNotIn(' -r ', self.build())

    def test_export_flag_present(self):
        self.assertIn('--export', self.build())

    def test_permission_mode_embedded(self):
        self.assertIn('accept-edits', self.build(permission_mode='accept-edits'))

    def test_autonomous_adds_sandbox_flag(self):
        out = self.build(permission_mode='autonomous')
        self.assertIn('--sandbox', out)
        self.assertIn('--permission-mode autonomous', out)

    def test_non_autonomous_modes_have_no_sandbox_flag(self):
        for mode in ('accept-edits', 'smart', 'auto'):
            self.assertNotIn('--sandbox', self.build(permission_mode=mode))

    def test_quotes_paths_with_spaces(self):
        out = self.build(workspace='/tmp/my workspace')
        self.assertIn("'/tmp/my workspace'", out)

    def test_prompt_shell_escaped(self):
        out = self.build(prompt="it's a test")
        self.assertIn("'\\''", out)


class TestShQuote(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(local_schedule.sh_quote('abc'), "'abc'")

    def test_single_quote_escape(self):
        self.assertEqual(local_schedule.sh_quote("a'b"), "'a'\\''b'")


if __name__ == '__main__':
    unittest.main()
