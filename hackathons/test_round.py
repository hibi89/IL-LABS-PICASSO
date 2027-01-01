"""Run from repository root with python hackathons/test_round.py."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


class RoundTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "test"

    def call(self, command, ok=True, name="test"):
        result = subprocess.run(
            [sys.executable, "-X", "utf8", HERE / "round.py", command, name],
            env=dict(os.environ, PICASSO_ROUNDS=str(self.root)),
            capture_output=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result.stdout + result.stderr

    def test_new(self):
        self.call("new", False, "../escape")
        self.call("new")
        self.assertEqual(len(list(self.folder.glob("*.md"))), 7)
        note = self.folder / "01-rules.md"
        note.write_text("keep", encoding="utf-8")
        self.call("new", False)
        self.assertEqual(note.read_text(encoding="utf-8"), "keep")
        self.assertIn("missing checklist", self.call("status"))

    def test_review(self):
        self.call("review")
        self.assertEqual(len(list(self.folder.glob("*.md"))), 1)
        self.assertIn("07-review", self.call("status"))
        self.call("freeze", False)

    def test_history(self):
        self.call("new")
        self.call("freeze", False)
        for note in sorted(self.folder.glob("*.md"))[:6]:
            note.write_text(note.read_text(encoding="utf-8").replace("[ ]", "[x]"), encoding="utf-8")
        self.call("freeze")
        self.assertIn("001 matches", self.call("status"))
        with (self.folder / "02-ideas.md").open("a", encoding="utf-8") as out:
            out.write("new")
        self.assertIn("changed: 02-ideas", self.call("status"))
        self.call("freeze")
        self.assertIn("002 matches", self.call("status"))
        self.assertTrue((self.folder / "snapshots/001/02-ideas.md").exists())
        (self.folder / "snapshots/002/02-ideas.md").write_bytes(b"changed")
        self.assertIn("damaged", self.call("status", False))


if __name__ == "__main__":
    unittest.main()
