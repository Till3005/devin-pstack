"""Behavioral tests for scripts/install_local.sh using an isolated HOME."""
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "install_local.sh"


def run_install(*args, home):
    return subprocess.run(
        ["bash", str(SCRIPT), *args],
        capture_output=True, text=True,
        env={"HOME": str(home), "PATH": "/usr/bin:/bin:/usr/local/bin"},
    )


class InstallLocalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def skills_dir(self):
        return self.home / ".config" / "devin" / "skills"

    def agents_dir(self):
        return self.home / ".config" / "devin" / "agents"

    def test_install_links_all_skills_and_agents(self):
        result = run_install(home=self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        skill_count = len([d for d in (ROOT / "skills").iterdir() if d.is_dir()])
        linked = [p for p in self.skills_dir().iterdir() if p.is_symlink()]
        self.assertEqual(len(linked), skill_count)
        for link in linked:
            self.assertTrue(link.resolve().exists(), f"dangling: {link.name}")
        agents = list(self.agents_dir().glob("*.md"))
        self.assertEqual(len(agents), len(list((ROOT / "agents").glob("*.md"))))

    def test_install_is_idempotent(self):
        run_install(home=self.home)
        first = sorted(p.name for p in self.skills_dir().iterdir())
        result = run_install(home=self.home)
        self.assertIn("installed 0 new skills", result.stdout)
        self.assertIn(f"{len(first)} already linked", result.stdout)
        second = sorted(p.name for p in self.skills_dir().iterdir())
        self.assertEqual(first, second)

    def test_status_reports_counts(self):
        run_install(home=self.home)
        result = run_install("--status", home=self.home)
        self.assertIn("missing=0", result.stdout)
        self.assertIn("stale=0", result.stdout)
        self.assertIn("agents_missing=0", result.stdout)

    def test_uninstall_removes_only_our_links(self):
        run_install(home=self.home)
        foreign = self.skills_dir() / "foreign-skill"
        foreign.mkdir(parents=True)  # a real dir, not our symlink
        result = run_install("--uninstall", home=self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(foreign.exists(), "foreign content must survive uninstall")
        remaining = [p for p in self.skills_dir().iterdir() if p.is_symlink()]
        self.assertEqual(remaining, [])
        self.assertFalse(self.agents_dir().exists() and any(self.agents_dir().iterdir()))

    def test_collision_is_skipped_not_clobbered(self):
        self.skills_dir().mkdir(parents=True)
        blocker = self.skills_dir() / "swarm"
        blocker.mkdir()  # user-created dir blocking our link
        result = run_install(home=self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("skip (exists, not ours): swarm", result.stdout)
        self.assertTrue(blocker.is_dir() and not blocker.is_symlink())


if __name__ == "__main__":
    unittest.main()
