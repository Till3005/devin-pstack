"""Tests for scripts/check_upstream.py — drift classification and pin parsing.

The GitHub boundary is not exercised; tests feed the pure functions the
shapes the API returns (recursive trees, commit lists) and a real temp
skills/ tree for the local inventory.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import check_upstream as cu


PIN_TEXT = """\
# comment line
repo: cursor/plugins
path: pstack
commit: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
version: 0.15.44
selective: reframe skill; statechart Lean-4 toolchain
note: free text with a colon: still fine
"""


class ParsePinTests(unittest.TestCase):
    def test_parses_keys_and_ignores_comments(self):
        pin = cu.parse_pin(PIN_TEXT)
        self.assertEqual(pin['repo'], 'cursor/plugins')
        self.assertEqual(pin['path'], 'pstack')
        self.assertEqual(pin['commit'], 'a' * 40)
        self.assertEqual(pin['version'], '0.15.44')
        self.assertIn('reframe', pin['selective'])

    def test_missing_required_key_fails(self):
        with self.assertRaises(cu.PinError):
            cu.parse_pin('repo: x/y\npath: pstack\nversion: 1\n')

    def test_malformed_line_fails_with_lineno(self):
        with self.assertRaises(cu.PinError) as ctx:
            cu.parse_pin('repo: x/y\npath: pstack\ncommit: c\nversion: 1\nBADLINE\n')
        self.assertIn(':5:', str(ctx.exception))


def make_commit(sha):
    return {
        'sha': sha,
        'commit': {'committer': {'date': '2026-12-01T00:00:00Z'}, 'message': f'msg {sha}'},
    }


class CommitsSincePinTests(unittest.TestCase):
    def test_splits_at_pin(self):
        commits = [make_commit('h3'), make_commit('h2'), make_commit('h1'),
                   make_commit('pin'), make_commit('old')]
        drift, found = cu.commits_since_pin(commits, 'pin')
        self.assertTrue(found)
        self.assertEqual([c['sha'] for c in drift], ['h3', 'h2', 'h1'])

    def test_pin_at_head_means_no_drift_commits(self):
        drift, found = cu.commits_since_pin([make_commit('pin'), make_commit('old')], 'pin')
        self.assertTrue(found)
        self.assertEqual(drift, [])

    def test_pin_missing_returns_everything_and_flags(self):
        commits = [make_commit('h2'), make_commit('h1')]
        drift, found = cu.commits_since_pin(commits, 'pin')
        self.assertFalse(found)
        self.assertEqual(len(drift), 2)


def tree(*paths):
    return {
        'tree': [
            {'type': 'blob', 'path': p, 'sha': 'sha-' + p.rsplit('/', 1)[-1]}
            for p in paths
        ]
    }


class TreeSkillMapTests(unittest.TestCase):
    def test_groups_blobs_by_skill_and_ignores_other_paths(self):
        t = tree(
            'pstack/skills/swarm/SKILL.md',
            'pstack/skills/swarm/scripts/x.sh',
            'pstack/skills/recall/SKILL.md',
            'pstack/README.md',
            'otherplugin/skills/ghost/SKILL.md',
        )
        m = cu.tree_skill_map(t, 'pstack/skills/')
        self.assertEqual(sorted(m), ['recall', 'swarm'])
        self.assertEqual(m['swarm']['scripts/x.sh'], 'sha-x.sh')
        self.assertNotIn('ghost', m)

    def test_skill_dirs_and_non_blobs_do_not_make_empty_skills(self):
        t = {'tree': [{'type': 'tree', 'path': 'pstack/skills/swarm'}]}
        self.assertEqual(cu.tree_skill_map(t, 'pstack/skills/'), {})


class LocalSkillFilesTests(unittest.TestCase):
    def test_hashes_files_and_follows_symlinks(self):
        with tempfile.TemporaryDirectory() as td:
            skills = Path(td) / 'skills'
            (skills / 'swarm' / 'scripts').mkdir(parents=True)
            (skills / 'swarm' / 'SKILL.md').write_text('hello')
            (skills / 'swarm' / 'scripts' / 'x.py').write_text('print(1)')
            # A file symlink compares by target content, like upstream's real file.
            (skills / 'shared').mkdir()
            (skills / 'shared' / 'x.py').write_text('print(1)')
            (skills / 'swarm' / 'scripts' / 'link.py').symlink_to(
                skills / 'shared' / 'x.py')
            m = cu.local_skill_files(skills)
            self.assertEqual(m['swarm']['SKILL.md'], cu.blob_sha(b'hello'))
            self.assertEqual(m['swarm']['scripts/link.py'],
                             m['swarm']['scripts/x.py'])

    def test_missing_skills_dir_is_empty(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(cu.local_skill_files(Path(td) / 'skills'), {})


class ClassifyTests(unittest.TestCase):
    def test_clean_port_reports_no_buckets(self):
        local = {'swarm': {'SKILL.md': 's1'}, 'recall': {'SKILL.md': 's2'}}
        tree_ = {'swarm': {'SKILL.md': 's1'}, 'recall': {'SKILL.md': 's2'}}
        out = cu.classify(local, tree_, tree_)
        self.assertEqual(out['new_skills'], [])
        self.assertEqual(out['removed_skills'], [])
        self.assertEqual(out['changed_skills'], {})
        self.assertEqual(out['unported_files'], {})
        self.assertEqual(out['local_only_skills'], [])

    def test_new_removed_and_local_only(self):
        pin = {'swarm': {'SKILL.md': 's1'}, 'gone': {'SKILL.md': 's0'}}
        head = {'swarm': {'SKILL.md': 's1'}, 'fresh': {'SKILL.md': 's9'}}
        local = {'swarm': {'SKILL.md': 's1'}, 'gone': {'SKILL.md': 'x'},
                 'control-ui': {'SKILL.md': 'c'}}
        out = cu.classify(local, pin, head)
        self.assertEqual(out['new_skills'], ['fresh'])
        self.assertEqual(out['removed_skills'], ['gone'])
        self.assertEqual(out['local_only_skills'], ['control-ui'])

    def test_skill_removed_upstream_only_counts_when_carried(self):
        pin = {'gone': {'SKILL.md': 's0'}}
        head = {}
        out = cu.classify({}, pin, head)  # we never carried it
        self.assertEqual(out['removed_skills'], [])

    def test_changed_skills_uses_upstream_pin_to_head_diff(self):
        pin = {'swarm': {'SKILL.md': 'a', 'scripts/x.sh': 'x1',
                         'old.md': 'o'}}
        head = {'swarm': {'SKILL.md': 'b', 'scripts/x.sh': 'x1',
                          'new.md': 'n'}}
        # Local content deliberately differs (it's a port) — classification
        # must still reflect the upstream change, not local divergence.
        local = {'swarm': {'SKILL.md': 'PORTED', 'scripts/x.sh': 'PORTED'}}
        out = cu.classify(local, pin, head)
        diff = out['changed_skills']['swarm']
        self.assertEqual(diff['added'], ['new.md'])
        self.assertEqual(diff['modified'], ['SKILL.md'])
        self.assertEqual(diff['removed'], ['old.md'])
        # scripts/x.sh identical upstream -> not listed
        self.assertNotIn('scripts/x.sh', diff['added'] + diff['modified'])

    def test_skill_added_since_pin_and_carried_is_not_new(self):
        pin = {}
        head = {'reframe': {'SKILL.md': 'r'}}
        local = {'reframe': {'SKILL.md': 'PORTED'}}
        out = cu.classify(local, pin, head)
        self.assertEqual(out['new_skills'], [])

    def test_unported_files_lists_head_files_missing_locally(self):
        head = {'swarm': {'SKILL.md': 'a', 'references/extra.md': 'e'}}
        local = {'swarm': {'SKILL.md': 'PORTED'}}
        out = cu.classify(local, head, head)
        self.assertEqual(out['unported_files'],
                         {'swarm': ['references/extra.md']})


class RenderMarkdownTests(unittest.TestCase):
    def test_report_contains_counts_and_commit_links(self):
        report = {
            'repo': 'cursor/plugins', 'path': 'pstack',
            'pin': {'commit': 'p' * 40, 'version': '0.15.44'},
            'head': {'commit': 'h' * 40, 'date': '2026-12-04T02:00:21Z',
                     'version': '0.15.51'},
            'commits_behind': 2, 'pin_found_in_history': True,
            'commits': [{'sha': 'h' * 40, 'date': '2026-12-04T02:00:21Z',
                         'message': 'feat(pstack): thing'}],
            'new_skills': ['fresh'], 'removed_skills': [],
            'changed_skills': {'swarm': {'added': ['n.md'], 'removed': [],
                                         'modified': ['SKILL.md'],
                                         'carried_locally': True}},
            'unported_files': {}, 'local_only_skills': ['deslop'],
            'drift': True,
        }
        md = cu.render_markdown(report)
        self.assertIn('2 pstack commits behind', md)
        self.assertIn('0.15.44', md)
        self.assertIn('0.15.51', md)
        self.assertIn('`fresh`', md)
        self.assertIn('`deslop`', md)
        self.assertIn('cursor/plugins/commit/' + 'h' * 40, md)


if __name__ == '__main__':
    unittest.main()
