"""Tests for the notes template, bulk script compatibility, and shared Dataview JS views."""

from __future__ import annotations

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
NOTE_TEMPLATE = ROOT_DIR / "templates" / "note.md"

sys.path.insert(0, str(SCRIPTS_DIR))
from common import frontmatter_utils  # noqa: E402


class NotesFeatureTests(unittest.TestCase):
    def test_note_template_frontmatter_contract(self) -> None:
        self.assertTrue(NOTE_TEMPLATE.is_file())
        content = NOTE_TEMPLATE.read_text(encoding="utf-8")
        doc = frontmatter_utils.parse_document(content)
        self.assertTrue(doc.had_frontmatter)
        self.assertEqual(
            doc.as_dict(),
            {
                "type": "note",
                "title": "",
                "tags": [],
                "active": False,
                "priority": False,
                "sensible": False,
            },
        )
        self.assertNotIn("<%", content)
        self.assertEqual(doc.body.strip(), "")

    def test_bulk_scripts_support_note_type_and_preserve_title(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / "vault"
            notes = vault / "notes"
            notes.mkdir(parents=True)

            note_path = notes / "261126 0830.md"
            note_path.write_text(
                "---\n"
                "type: note\n"
                'title: "Architecture Ideas"\n'
                "tags:\n"
                "  - planning\n"
                "active: false\n"
                "priority: false\n"
                "sensible: false\n"
                "---\n"
                "Body details stay intact.\n",
                encoding="utf-8",
            )
            entry_path = notes / "261126 0831.md"
            entry_path.write_text(
                "---\n"
                "type: entry\n"
                "tags: []\n"
                "active: false\n"
                "priority: false\n"
                "sensible: false\n"
                "---\n"
                "Journal body.\n",
                encoding="utf-8",
            )

            subprocess.run(
                [
                    "python3",
                    str(SCRIPTS_DIR / "frontmatter_editing" / "bulk_frontmatter.py"),
                    "--vault",
                    str(vault),
                    "--type",
                    "note",
                    "set",
                    "active",
                    "true",
                ],
                capture_output=True,
                text=True,
                check=True,
            )

            subprocess.run(
                [
                    "python3",
                    str(SCRIPTS_DIR / "frontmatter_editing" / "bulk_tags.py"),
                    "--vault",
                    str(vault),
                    "--type",
                    "note",
                    "add",
                    "architecture",
                ],
                capture_output=True,
                text=True,
                check=True,
            )

            updated_note = frontmatter_utils.parse_document(note_path.read_text(encoding="utf-8"))
            self.assertEqual(updated_note.get("title"), "Architecture Ideas")
            self.assertIs(updated_note.get("active"), True)
            self.assertEqual(updated_note.get("tags"), ["planning", "architecture"])

            untouched_entry = frontmatter_utils.parse_document(entry_path.read_text(encoding="utf-8"))
            self.assertIs(untouched_entry.get("active"), False)
            self.assertEqual(untouched_entry.get("tags"), [])

    def test_dataview_views_delegate_to_shared_js_scripts(self) -> None:
        view_script = DATAVIEW_SCRIPTS_DIR / "fleeting_view.js"
        utils_script = DATAVIEW_SCRIPTS_DIR / "fleeting_utils.js"
        self.assertTrue(view_script.is_file())
        self.assertTrue(utils_script.is_file())

        expected_views = {
            "journal_view.md": ['types: ["entry"]', 'layout: "grid"', "showTagBar: false"],
            "journal_vertical_view.md": ['types: ["entry"]', 'layout: "timeline"', "showTagBar: false"],
            "journal_tags_view.md": ['types: ["entry"]', 'layout: "timeline"', "showTagBar: true"],
            "note_view.md": ['types: ["note"]', 'note: "title"', "showTagBar: true"],
            "fleeting_notes_view.md": ['types: ["entry", "note"]', 'entry: "excerpt"', 'note: "title"'],
        }

        for filename, expected_snippets in expected_views.items():
            view_path = DATAVIEW_DIR / filename
            self.assertTrue(view_path.is_file(), f"Missing view {filename}")
            text = view_path.read_text(encoding="utf-8")

            self.assertIn("_config/obsidian/dataview/scripts/fleeting_view.js", text)
            for snippet in expected_snippets:
                self.assertIn(snippet, text, f"{filename} missing '{snippet}'")

            # Ensure duplicated helper logic is outsourced, not inlined in view markdown
            self.assertNotIn("function parseFilenameTime", text)
            self.assertNotIn("function extractFirstParagraph", text)
            self.assertNotIn("function getCoreTags", text)

        # Ensure view script references the utils, config, and css files via relative vault path
        view_js_text = view_script.read_text(encoding="utf-8")
        self.assertIn("fleeting_utils.js", view_js_text)
        self.assertIn("fleeting_config.json", view_js_text)
        self.assertIn("fleeting_view.css", view_js_text)
        self.assertTrue((DATAVIEW_SCRIPTS_DIR / "fleeting_view.css").is_file())

        import json
        config_path = DATAVIEW_SCRIPTS_DIR / "fleeting_config.json"
        self.assertTrue(config_path.is_file())
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
        self.assertIsInstance(cfg.get("maxChars"), int)
        self.assertIn("defaultHideSensible", cfg)

    def test_create_note_script_sets_title_and_body(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / "vault"
            (vault / "notes").mkdir(parents=True)
            tpl_dir = vault / "_config" / "templates"
            tpl_dir.mkdir(parents=True)
            tpl_dir.joinpath("note.md").write_text(
                NOTE_TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8"
            )

            proc = subprocess.run(
                [
                    "python3",
                    str(SCRIPTS_DIR / "note_generation" / "create_note.py"),
                    "--vault",
                    str(vault),
                    "--title",
                    "Refactor Check",
                    "First",
                    "body",
                    "line",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            created = Path(proc.stdout.strip())
            self.assertTrue(created.is_file())
            self.assertRegex(created.name, re.compile(r"^\d{6} \d{4}\.md$"))
            doc = frontmatter_utils.parse_document(created.read_text(encoding="utf-8"))
            self.assertEqual(doc.get("type"), "note")
            self.assertEqual(doc.get("title"), "Refactor Check")
            self.assertEqual(doc.body.strip(), "First body line")

            proc2 = subprocess.run(
                [
                    "python3",
                    str(SCRIPTS_DIR / "note_generation" / "create_note.py"),
                    "--vault",
                    str(vault),
                    "--title",
                    "Second Check",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            created2 = Path(proc2.stdout.strip())
            self.assertTrue(created2.is_file())
            if created2.name.startswith(created.stem):
                self.assertEqual(created2.name, f"{created.stem} 1.md")

    def test_home_dashboard_and_docs_reference_new_views(self) -> None:
        home_text = (ROOT_DIR / "obsidian" / "dashboards" / "Home.md").read_text(encoding="utf-8")
        self.assertIn("[[note_view]]", home_text)
        self.assertIn("[[fleeting_notes_view]]", home_text)

        doc_files = sorted(p.name for p in (ROOT_DIR / "obsidian" / "documentation").iterdir() if p.is_file())
        self.assertEqual(doc_files, ["whitepaper.md"])

        whitepaper_text = (ROOT_DIR / "obsidian" / "documentation" / "whitepaper.md").read_text(encoding="utf-8")
        self.assertIn("note_view.md", whitepaper_text)
        self.assertIn("fleeting_notes_view.md", whitepaper_text)
        self.assertIn("dataview/scripts/", whitepaper_text)
        self.assertRegex(whitepaper_text, re.compile(r"\*\*Version:\*\*\s*1\.4\.0"))


if __name__ == "__main__":
    unittest.main()
