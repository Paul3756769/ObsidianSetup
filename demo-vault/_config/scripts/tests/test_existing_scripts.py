"""Integration tests verifying existing vault scripts still work cleanly."""

from __future__ import annotations

from pathlib import Path
import subprocess
import tempfile
import unittest

CONFIG_DIR = Path(__file__).resolve().parents[2]
CREATE_SCRIPT = CONFIG_DIR / "scripts" / "note_generation" / "create_journal_note.py"
RENAME_SCRIPT = CONFIG_DIR / "scripts" / "maintenance" / "rename_notes.py"
JOURNAL_TEMPLATE = CONFIG_DIR / "templates" / "journal.md"


class ExistingScriptsIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.vault = Path(self.tmp.name) / "vault"
        (self.vault / "notes").mkdir(parents=True)
        tpl_dir = self.vault / "_config" / "templates"
        tpl_dir.mkdir(parents=True)
        tpl_dir.joinpath("journal.md").write_text(
            JOURNAL_TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8"
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_create_journal_note_uses_simplified_template(self) -> None:
        proc = subprocess.run(
            ["python3", str(CREATE_SCRIPT), "--vault", str(self.vault), "Integration", "test", "entry"],
            capture_output=True,
            text=True,
            check=True,
        )
        created = Path(proc.stdout.strip())
        self.assertTrue(created.is_file())
        content = created.read_text(encoding="utf-8")
        self.assertIn("type: entry\n", content)
        self.assertIn("tags: []\n", content)
        self.assertIn("active: false\n", content)
        self.assertIn("priority: false\n", content)
        self.assertIn("sensible: false\n", content)
        self.assertNotIn("journals:", content)
        self.assertNotIn("journal:", content)
        self.assertTrue(content.endswith("Integration test entry\n"))

    def test_rename_notes_dry_run_and_apply(self) -> None:
        legacy = self.vault / "notes" / "2611251200_2.md"
        legacy.write_text("---\ntype: entry\n---\nLegacy\n", encoding="utf-8")

        dry = subprocess.run(
            ["python3", str(RENAME_SCRIPT), "--vault", str(self.vault), "--dry-run"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("[dry-run] 2611251200_2.md -> 261125 120002.md", dry.stdout)
        self.assertTrue(legacy.exists())

        subprocess.run(
            ["python3", str(RENAME_SCRIPT), "--vault", str(self.vault)],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertFalse(legacy.exists())
        self.assertTrue((self.vault / "notes" / "261125 120002.md").is_file())


if __name__ == "__main__":
    unittest.main()
