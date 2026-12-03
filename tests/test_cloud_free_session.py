import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import cloud_free_session as cfs


class StripAnsiTest(unittest.TestCase):
    def test_strips_csi_and_keeps_text(self):
        self.assertEqual(cfs.strip_ansi(b'\x1b[1;32mhello\x1b[0m world'), 'hello world')

    def test_strips_osc_bel_and_st(self):
        self.assertEqual(cfs.strip_ansi(b'a\x1b]0;title\x07b'), 'ab')
        self.assertEqual(cfs.strip_ansi(b'a\x1b]7501;state=idle:app=devin\x1b\\b'), 'ab')

    def test_strips_dcs_and_charset(self):
        self.assertEqual(cfs.strip_ansi(b'x\x1bPq;somedata\x1b\\y\x1b(Bz'), 'xyz')

    def test_tui_chrome_gone_but_content_stays(self):
        raw = b'\x1b[>1u\r\nfoo \x1b[?25l bar\x1b[?2026h\r\n'
        self.assertEqual(cfs.strip_ansi(raw), '\r\nfoo  bar\r\n')


class ExtractStatesTest(unittest.TestCase):
    def test_collects_7501_states(self):
        raw = (b'\x1b]7501;state=idle:app=devin\x1b\\noise'
               b'\x1b]7501;state=working:app=devin:msg=VGhpbmtpbmc=\x1b\\')
        self.assertEqual(cfs.extract_states(raw), ['idle', 'working'])

    def test_empty_when_absent(self):
        self.assertEqual(cfs.extract_states(b'plain text'), [])


class ResolveCapabilityTest(unittest.TestCase):
    def test_bare_names_map_to_picker_default_effort(self):
        self.assertEqual(cfs.resolve_capability('SWE-2 Flash'), 'SWE-2 Flash Medium (Preview)')
        self.assertEqual(cfs.resolve_capability('SWE-2.1'), 'SWE-2.1 Low (Preview)')
        self.assertEqual(cfs.resolve_capability('swe-2 flash'), 'SWE-2 Flash Medium (Preview)')

    def test_full_names_pass_through(self):
        self.assertEqual(cfs.resolve_capability('SWE-2.1 High (Preview)'),
                         'SWE-2.1 High (Preview)')
        self.assertEqual(cfs.resolve_capability('SWE-2 Flash Max (Ultrafast)'),
                         'SWE-2 Flash Max (Ultrafast)')

    def test_paid_and_unknown_names_rejected(self):
        for bad in ('fusion', 'Ultra', 'lite', 'swe-2-1', 'swe-2-medium', 'Gemini',
                    'Gemini 4 Neon', 'Gemini 4 Neon (Preview)', 'gemini 4 neon'):
            with self.assertRaises(cfs.UsageError, msg=bad):
                cfs.resolve_capability(bad)

    def test_rejection_names_why(self):
        with self.assertRaises(cfs.UsageError) as ctx:
            cfs.resolve_capability('Gemini 4 Neon (Preview)')
        self.assertIn('SWE-2.x', str(ctx.exception))


class PickerTest(unittest.TestCase):
    def test_down_counts_follow_documented_order(self):
        self.assertEqual(cfs.picker_down_count('SWE-2.1 Low (Preview)'), 4)
        self.assertEqual(cfs.picker_down_count('SWE-2 Flash Medium (Preview)'), 5)
        self.assertEqual(cfs.picker_down_count('Gemini 4 Neon (Preview)'), 6)

    def test_picker_base_strips_effort_suffix(self):
        self.assertEqual(cfs.picker_base('SWE-2 Flash High (Ultrafast)'), 'SWE-2 Flash')
        self.assertEqual(cfs.picker_base('SWE-2.1 Max (Preview)'), 'SWE-2.1')

    def test_picker_base_rejects_paid(self):
        with self.assertRaises(cfs.UsageError):
            cfs.picker_base('Fusion')


class ConfirmParsingTest(unittest.TestCase):
    FLASH = 'SWE-2 Flash Medium (Preview)'

    def test_confirm_line_matches_requested_model(self):
        text = ' ❭ /model x\n\n ✓ Capability set to SWE-2 Flash Medium (Preview)\n'
        self.assertTrue(cfs.confirmed_for(text, self.FLASH))

    def test_confirm_for_other_model_does_not_match(self):
        text = ' ✓ Capability set to SWE-2.1 Low (Preview)\n'
        self.assertFalse(cfs.confirmed_for(text, self.FLASH))

    def test_footer_mention_without_confirm_is_not_enough(self):
        text = 'Cloud · SWE-2 Flash Medium (Preview)   Max · 9% remaining\n'
        self.assertFalse(cfs.confirmed_for(text, self.FLASH))

    def test_wrong_confirm_plus_later_footer_mention_still_fails(self):
        # The one-way door: a Fusion confirm followed by stray SWE-2 text must
        # not pass — the greedy-tail version of this regex would.
        text = (' ✓ Capability set to Fusion\n'
                'Cloud · SWE-2 Flash Medium (Preview)\n')
        self.assertFalse(cfs.confirmed_for(text, self.FLASH))


def tui(text):
    return SimpleNamespace(text=text)


class CapabilitySetOkTest(unittest.TestCase):
    FLASH = 'SWE-2 Flash Medium (Preview)'

    def test_clean_confirm_passes(self):
        t = tui(' ✓ Capability set to SWE-2 Flash Medium (Preview)\n')
        cfs.capability_set_ok(t, self.FLASH)

    def test_set_config_failure_after_confirm_fails(self):
        t = tui(' ✓ Capability set to SWE-2 Flash Medium (Preview)\n'
                ' ▲ Could not change the devin_version: connection lost\n')
        with self.assertRaises(cfs.ModelFailed):
            cfs.capability_set_ok(t, self.FLASH)

    def test_missing_confirm_fails(self):
        with self.assertRaises(cfs.ModelFailed):
            cfs.capability_set_ok(tui(' ❭ /model x\n'), self.FLASH)

    def test_set_config_failure_before_confirm_is_ignored(self):
        t = tui('Could not change the devin_version: old attempt\n'
                ' ✓ Capability set to SWE-2 Flash Medium (Preview)\n')
        cfs.capability_set_ok(t, self.FLASH)


class IdleAfterWorkingTest(unittest.TestCase):
    def test_idle_after_working_is_done(self):
        self.assertTrue(cfs._idle_after_working(['idle', 'working', 'idle']))

    def test_startup_idle_alone_is_not_done(self):
        self.assertFalse(cfs._idle_after_working(['idle']))

    def test_working_without_idle_is_not_done(self):
        self.assertFalse(cfs._idle_after_working(['idle', 'working']))


class FlattenPromptTest(unittest.TestCase):
    def test_newlines_become_spaces(self):
        self.assertEqual(cfs.flatten_prompt('line one\n\nline two\n'), 'line one line two')


class TerminalQueryTest(unittest.TestCase):
    def driver(self):
        read_fd, write_fd = os.pipe()
        self.addCleanup(os.close, read_fd)
        self.addCleanup(os.close, write_fd)
        return cfs.TuiDriver(write_fd), read_fd

    def test_answers_known_queries(self):
        driver, read_fd = self.driver()
        driver._answer_queries(b'\x1b[6n \x1b[?u \x1b[c')
        self.assertEqual(os.read(read_fd, 64), b'\x1b[1;1R\x1b[?0u\x1b[?1;0c')

    def test_split_query_answered_once(self):
        driver, read_fd = self.driver()
        driver._answer_queries(b'\x1b[6')
        driver._answer_queries(b'n')
        self.assertEqual(os.read(read_fd, 64), b'\x1b[1;1R')

    def test_incremental_strip_holds_partial_escape(self):
        driver, _ = self.driver()
        driver._pending += b'ok \x1b[?202'
        driver._strip_incremental()
        self.assertEqual(driver.text, 'ok ')
        driver._pending += b'6h tail'
        driver._strip_incremental()
        self.assertEqual(driver.text, 'ok  tail')

    def test_incremental_strip_holds_partial_osc(self):
        driver, _ = self.driver()
        driver._pending += b'a\x1b]7501;state=idle'
        driver._strip_incremental()
        self.assertEqual(driver.text, 'a')
        driver._pending += b':app=devin\x1b\\b'
        driver._strip_incremental()
        self.assertEqual(driver.text, 'ab')


class ArgParsingTest(unittest.TestCase):
    def parse(self, argv):
        return cfs.build_parser().parse_args(argv)

    def test_model_is_required(self):
        with self.assertRaises(SystemExit):
            self.parse(['run', '--prompt', 'hi'])
        with self.assertRaises(SystemExit):
            self.parse(['run', '--dry-run'])

    def test_explicit_model_parses(self):
        args = self.parse(['run', '--prompt', 'hi', '--model', 'SWE-2 Flash'])
        self.assertEqual(args.model, 'SWE-2 Flash')
        self.assertFalse(args.dry_run)
        self.assertEqual(args.timeout, cfs.DEFAULT_TIMEOUT)

    def test_prompt_and_file_exclusive(self):
        with self.assertRaises(SystemExit):
            self.parse(['run', '--prompt', 'x', '--prompt-file', 'f'])

    def test_dry_run_needs_no_prompt(self):
        args = self.parse(['run', '--dry-run', '--model', 'SWE-2.1'])
        self.assertTrue(args.dry_run)


class MainGuardTest(unittest.TestCase):
    """These must return before spawn_repl, or the test would hang on a pty."""

    def test_missing_model_fails_fast(self):
        with self.assertRaises(SystemExit):
            cfs.main(['run', '--prompt', 'x'])

    def test_missing_prompt_fails_fast(self):
        self.assertEqual(cfs.main(['run', '--model', 'SWE-2 Flash']), cfs.EXIT_USAGE)

    def test_blank_prompt_fails_fast(self):
        self.assertEqual(cfs.main(['run', '--model', 'SWE-2 Flash', '--prompt', '   ']),
                         cfs.EXIT_USAGE)

    def test_slash_prompt_fails_fast(self):
        self.assertEqual(cfs.main(['run', '--model', 'SWE-2 Flash', '--prompt', '/help']),
                         cfs.EXIT_USAGE)

    def test_unknown_model_fails_fast(self):
        self.assertEqual(cfs.main(['run', '--prompt', 'x', '--model', 'fusion']),
                         cfs.EXIT_USAGE)

    def test_missing_prompt_file_fails_fast(self):
        self.assertEqual(cfs.main(['run', '--model', 'SWE-2 Flash',
                                   '--prompt-file', '/nonexistent/p']),
                         cfs.EXIT_USAGE)


if __name__ == '__main__':
    unittest.main()
