"""Integration tests verifying existing vault scripts still work cleanly."""

from __future__ import annotations

from pathlib import Path
import re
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
        proc1 = subprocess.run(
            ["python3", str(CREATE_SCRIPT), "--vault", str(self.vault), "Integration", "test", "entry"],
            capture_output=True,
            text=True,
            check=True,
        )
        created1 = Path(proc1.stdout.strip())
        self.assertTrue(created1.is_file())
        self.assertRegex(created1.name, re.compile(r"^\d{6} \d{4}\.md$"))
        content = created1.read_text(encoding="utf-8")
        self.assertIn("type: entry\n", content)
        self.assertIn("tags: []\n", content)
        self.assertIn("active: false\n", content)
        self.assertIn("priority: false\n", content)
        self.assertIn("sensible: false\n", content)
        self.assertNotIn("journals:", content)
        self.assertNotIn("journal:", content)
        self.assertTrue(content.endswith("Integration test entry\n"))

        # Second note in the same minute gets space-separated increment suffix " 1"
        proc2 = subprocess.run(
            ["python3", str(CREATE_SCRIPT), "--vault", str(self.vault), "Second", "entry"],
            capture_output=True,
            text=True,
            check=True,
        )
        created2 = Path(proc2.stdout.strip())
        self.assertTrue(created2.is_file())
        if created2.name.startswith(created1.stem):
            self.assertEqual(created2.name, f"{created1.stem} 1.md")

    def test_rename_notes_dry_run_and_apply(self) -> None:
        legacy = self.vault / "notes" / "2611251200_2.md"
        legacy.write_text("---\ntype: entry\n---\nLegacy\n", encoding="utf-8")
        sec_a = self.vault / "notes" / "261126 084147.md"
        sec_a.write_text("---\ntype: note\n---\nFirst\n", encoding="utf-8")
        sec_b = self.vault / "notes" / "261126 084147 1.md"
        sec_b.write_text("---\ntype: note\n---\nLink to [[261126 084147]] and [[2611251200_2]]\n", encoding="utf-8")
        sec_c = self.vault / "notes" / "261126 084148.md"
        sec_c.write_text("---\ntype: note\n---\nThird\n", encoding="utf-8")

        dry = subprocess.run(
            ["python3", str(RENAME_SCRIPT), "--vault", str(self.vault), "--dry-run"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("[dry-run] 2611251200_2.md -> 261125 1200 2.md", dry.stdout)
        self.assertIn("[dry-run] 261126 084147.md -> 261126 0841.md", dry.stdout)
        self.assertIn("[dry-run] 261126 084147 1.md -> 261126 0841 1.md", dry.stdout)
        self.assertIn("[dry-run] 261126 084148.md -> 261126 0841 2.md", dry.stdout)
        self.assertTrue(legacy.exists())
        self.assertTrue(sec_a.exists())

        subprocess.run(
            ["python3", str(RENAME_SCRIPT), "--vault", str(self.vault)],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertFalse(legacy.exists())
        self.assertFalse(sec_a.exists())
        self.assertTrue((self.vault / "notes" / "261125 1200 2.md").is_file())
        self.assertTrue((self.vault / "notes" / "261126 0841.md").is_file())
        renamed_b = self.vault / "notes" / "261126 0841 1.md"
        self.assertTrue(renamed_b.is_file())
        self.assertTrue((self.vault / "notes" / "261126 0841 2.md").is_file())
        self.assertIn("[[261126 0841]]", renamed_b.read_text(encoding="utf-8"))
        self.assertIn("[[261125 1200 2]]", renamed_b.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
