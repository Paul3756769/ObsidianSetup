"""Tests for daily notes and thread notes templates, creation scripts, bulk compatibility, and views."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT_DIR = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = ROOT_DIR / "scripts"
DATAVIEW_DIR = ROOT_DIR / "obsidian" / "dataview"
DATAVIEW_SCRIPTS_DIR = DATAVIEW_DIR / "scripts"
DAILY_TEMPLATE = ROOT_DIR / "templates" / "daily.md"
THREAD_TEMPLATE = ROOT_DIR / "templates" / "thread.md"

sys.path.insert(0, str(SCRIPTS_DIR))
from common import frontmatter_utils  # noqa: E402


class DailyAndThreadFeatureTests(unittest.TestCase):
    def _make_vault(self, tmp: str) -> Path:
        vault = Path(tmp) / "vault"
        (vault / "notes").mkdir(parents=True)
        tpl_dir = vault / "_config" / "templates"
        tpl_dir.mkdir(parents=True)
        tpl_dir.joinpath("daily.md").write_text(
            DAILY_TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8"
        )
        tpl_dir.joinpath("thread.md").write_text(
            THREAD_TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8"
        )
        return vault

    def test_templates_match_contracts(self) -> None:
        self.assertTrue(DAILY_TEMPLATE.is_file())
        daily_raw = DAILY_TEMPLATE.read_text(encoding="utf-8")
        daily_doc = frontmatter_utils.parse_document(daily_raw)
        self.assertTrue(daily_doc.had_frontmatter)
        self.assertEqual(daily_doc.as_dict(), {"type": "daily"})
        self.assertNotIn("<%", daily_raw)

        self.assertTrue(THREAD_TEMPLATE.is_file())
        thread_raw = THREAD_TEMPLATE.read_text(encoding="utf-8")
        thread_doc = frontmatter_utils.parse_document(thread_raw)
        self.assertTrue(thread_doc.had_frontmatter)
        self.assertEqual(
            thread_doc.as_dict(),
            {"type": "thread", "active": True, "priority": False},
        )
        self.assertNotIn("<%", thread_raw)

    def test_create_daily_note_creates_reuses_and_appends(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = self._make_vault(tmp)
            today_code = datetime.now().strftime("%y%m%d")

            proc1 = subprocess.run(
                [
                    "python3",
                    str(SCRIPTS_DIR / "note_generation" / "create_daily_note.py"),
                    "--vault",
                    str(vault),
                    "First",
                    "scratchpad",
                    "thought",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            created = Path(proc1.stdout.strip())
            self.assertEqual(created.name, f"{today_code}.md")
            self.assertTrue(created.is_file())
            doc1 = frontmatter_utils.parse_document(created.read_text(encoding="utf-8"))
            self.assertEqual(doc1.as_dict(), {"type": "daily"})
            self.assertEqual(doc1.body.strip(), "First scratchpad thought")

            # Second run with no text reuses existing file without overwriting
            proc2 = subprocess.run(
                [
                    "python3",
                    str(SCRIPTS_DIR / "note_generation" / "create_daily_note.py"),
                    "--vault",
                    str(vault),
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(Path(proc2.stdout.strip()), created)
            self.assertEqual(len(list((vault / "notes").glob("*.md"))), 1)

            # Third run with text appends to today's scratchpad
            subprocess.run(
                [
                    "python3",
                    str(SCRIPTS_DIR / "note_generation" / "create_daily_note.py"),
                    "--vault",
                    str(vault),
                    "Second",
                    "line",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            doc3 = frontmatter_utils.parse_document(created.read_text(encoding="utf-8"))
            self.assertEqual(doc3.as_dict(), {"type": "daily"})
            self.assertEqual(doc3.body, "First scratchpad thought\nSecond line\n")

    def test_create_daily_note_explicit_date_formats_and_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = self._make_vault(tmp)

            proc = subprocess.run(
                [
                    "python3",
                    str(SCRIPTS_DIR / "note_generation" / "create_daily_note.py"),
                    "--vault",
                    str(vault),
                    "--date",
                    "2026-11-15",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            created = Path(proc.stdout.strip())
            self.assertEqual(created.name, "261115.md")
            doc = frontmatter_utils.parse_document(created.read_text(encoding="utf-8"))
            self.assertEqual(doc.as_dict(), {"type": "daily"})

            bad = subprocess.run(
                [
                    "python3",
                    str(SCRIPTS_DIR / "note_generation" / "create_daily_note.py"),
                    "--vault",
                    str(vault),
                    "--date",
                    "261399",
                ],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(bad.returncode, 0)

    def test_create_thread_note_custom_name_flags_and_guards(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = self._make_vault(tmp)

            # Using --name with body text and --priority
            proc1 = subprocess.run(
                [
                    "python3",
                    str(SCRIPTS_DIR / "note_generation" / "create_thread_note.py"),
                    "--vault",
                    str(vault),
                    "--name",
                    "Vault Architecture",
                    "--priority",
                    "Entry",
                    "point",
                    "note",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            created1 = Path(proc1.stdout.strip())
            self.assertEqual(created1.name, "Vault Architecture.md")
            doc1 = frontmatter_utils.parse_document(created1.read_text(encoding="utf-8"))
            self.assertEqual(
                doc1.as_dict(),
                {"type": "thread", "active": True, "priority": True},
            )
            self.assertEqual(doc1.body.strip(), "Entry point note")

            # Using positional name and --inactive
            proc2 = subprocess.run(
                [
                    "python3",
                    str(SCRIPTS_DIR / "note_generation" / "create_thread_note.py"),
                    "--vault",
                    str(vault),
                    "--inactive",
                    "Old",
                    "Topic.md",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            created2 = Path(proc2.stdout.strip())
            self.assertEqual(created2.name, "Old Topic.md")
            doc2 = frontmatter_utils.parse_document(created2.read_text(encoding="utf-8"))
            self.assertEqual(
                doc2.as_dict(),
                {"type": "thread", "active": False, "priority": False},
            )

            # Duplicate thread name is rejected rather than overwriting
            dup = subprocess.run(
                [
                    "python3",
                    str(SCRIPTS_DIR / "note_generation" / "create_thread_note.py"),
                    "--vault",
                    str(vault),
                    "--name",
                    "Vault Architecture",
                ],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(dup.returncode, 0)

            # Path traversal is rejected
            bad_name = subprocess.run(
                [
                    "python3",
                    str(SCRIPTS_DIR / "note_generation" / "create_thread_note.py"),
                    "--vault",
                    str(vault),
                    "--name",
                    "../escape",
                ],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(bad_name.returncode, 0)

    def test_bulk_frontmatter_works_on_thread_notes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = self._make_vault(tmp)
            subprocess.run(
                [
                    "python3",
                    str(SCRIPTS_DIR / "note_generation" / "create_thread_note.py"),
                    "--vault",
                    str(vault),
                    "--name",
                    "Focus Thread",
                    "- [[261126 084147]]",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            subprocess.run(
                [
                    "python3",
                    str(SCRIPTS_DIR / "frontmatter_editing" / "bulk_frontmatter.py"),
                    "--vault",
                    str(vault),
                    "--type",
                    "thread",
                    "set",
                    "priority",
                    "true",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            thread_path = vault / "notes" / "Focus Thread.md"
            doc = frontmatter_utils.parse_document(thread_path.read_text(encoding="utf-8"))
            self.assertIs(doc.get("priority"), True)
            self.assertIs(doc.get("active"), True)
            self.assertEqual(doc.body.strip(), "- [[261126 084147]]")

    def test_daily_and_thread_views_and_docs_wired(self) -> None:
        daily_view = DATAVIEW_DIR / "daily_view.md"
        thread_view = DATAVIEW_DIR / "thread_view.md"
        self.assertTrue(daily_view.is_file())
        self.assertTrue(thread_view.is_file())
        self.assertIn("_config/obsidian/dataview/scripts/daily_view.js", daily_view.read_text(encoding="utf-8"))
        self.assertIn("_config/obsidian/dataview/scripts/thread_view.js", thread_view.read_text(encoding="utf-8"))

        for script_name in ("view_common.js", "daily_view.js", "thread_view.js", "fleeting_utils.js"):
            self.assertTrue((DATAVIEW_SCRIPTS_DIR / script_name).is_file(), f"Missing {script_name}")

        utils_text = (DATAVIEW_SCRIPTS_DIR / "fleeting_utils.js").read_text(encoding="utf-8")
        for fn_name in (
            "parseDailyFilename",
            "sortDailyItems",
            "groupDailyItemsByMonth",
            "sortThreadItems",
            "filterThreadItems",
            "resolveLinkedNoteLabel",
        ):
            self.assertIn(fn_name, utils_text)

        home_text = (ROOT_DIR / "obsidian" / "dashboards" / "Home.md").read_text(encoding="utf-8")
        self.assertIn("[[daily_view]]", home_text)
        self.assertIn("[[thread_view]]", home_text)

        doc_files = sorted(p.name for p in (ROOT_DIR / "obsidian" / "documentation").iterdir() if p.is_file())
        self.assertEqual(doc_files, ["whitepaper.md"])

        whitepaper_text = (ROOT_DIR / "obsidian" / "documentation" / "whitepaper.md").read_text(encoding="utf-8")
        self.assertIn("create_daily_note.py", whitepaper_text)
        self.assertIn("create_thread_note.py", whitepaper_text)
        self.assertIn("daily_view.md", whitepaper_text)
        self.assertIn("thread_view.md", whitepaper_text)
        self.assertRegex(whitepaper_text, re.compile(r"\*\*Version:\*\*\s*1\.4\.0"))


if __name__ == "__main__":
    unittest.main()
