"""Tests for single-root vault layout, path resolution, and demo-note onboarding."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

VAULT_ROOT = Path(__file__).resolve().parents[3]
CONFIG_DIR = VAULT_ROOT / "_config"
SCRIPTS_DIR = CONFIG_DIR / "scripts"
ONBOARD_SCRIPT = SCRIPTS_DIR / "maintenance" / "onboard_demo_notes.py"

sys.path.insert(0, str(SCRIPTS_DIR))
from common import frontmatter_utils  # noqa: E402
from common import vault_utils  # noqa: E402
from maintenance import onboard_demo_notes  # noqa: E402


class OnboardingAndLayoutTests(unittest.TestCase):
    def test_relative_fallback_resolves_to_single_root_vault(self) -> None:
        for anchor in (
            SCRIPTS_DIR / "note_generation" / "create_note.py",
            SCRIPTS_DIR / "frontmatter_editing" / "bulk_frontmatter.py",
            SCRIPTS_DIR / "maintenance" / "onboard_demo_notes.py",
            SCRIPTS_DIR / "common" / "vault_utils.py",
        ):
            resolved = vault_utils.resolve_vault_root(None, anchor)
            self.assertEqual(resolved, VAULT_ROOT)
        self.assertTrue((SCRIPTS_DIR / "requirements.txt").is_file())

    def test_onboard_demo_notes_creates_entries_notes_and_bootstraps_obsidian(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / "fresh_vault"
            (vault / "notes").mkdir(parents=True)
            (vault / "_config" / "obsidian" / "css").mkdir(parents=True)
            (vault / "_config" / "obsidian" / "css" / "00-tokens.css").write_text(":root {}\n", encoding="utf-8")

            # Dry-run creates nothing
            dry_proc = subprocess.run(
                [
                    "python3",
                    str(ONBOARD_SCRIPT),
                    "--vault",
                    str(vault),
                    "--bootstrap-obsidian",
                    "--dry-run",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("[dry-run] Done:", dry_proc.stdout)
            self.assertEqual(list((vault / "notes").glob("*.md")), [])
            self.assertFalse((vault / ".obsidian").exists())

            # Real run creates demo notes and bootstraps .obsidian/
            proc = subprocess.run(
                [
                    "python3",
                    str(ONBOARD_SCRIPT),
                    "--vault",
                    str(vault),
                    "--bootstrap-obsidian",
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn(f"{len(onboard_demo_notes.DEMO_SPECS)} created, 0 skipped", proc.stdout)

            created_files = sorted((vault / "notes").glob("*.md"))
            self.assertEqual(len(created_files), len(onboard_demo_notes.DEMO_SPECS))

            types_seen = set()
            for md_file in created_files:
                doc = frontmatter_utils.parse_document(md_file.read_text(encoding="utf-8"))
                self.assertTrue(doc.had_frontmatter)
                note_type = doc.get("type")
                types_seen.add(note_type)
                if note_type == "daily":
                    self.assertEqual(doc.keys(), ["type"])
                elif note_type == "thread":
                    self.assertEqual(set(doc.keys()), {"type", "active", "priority"})
                else:
                    self.assertRegex(md_file.name, re.compile(r"^\d{6} \d{4}\.md$"))
                    self.assertIn("active", doc.keys())
                    self.assertIn("priority", doc.keys())
                    self.assertIn("sensible", doc.keys())
                    self.assertIn("tags", doc.keys())
            self.assertEqual(types_seen, {"entry", "note", "daily", "thread"})

            # Re-running without --overwrite skips all existing demo notes
            second_proc = subprocess.run(
                ["python3", str(ONBOARD_SCRIPT), "--vault", str(vault)],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn(f"0 created, {len(onboard_demo_notes.DEMO_SPECS)} skipped", second_proc.stdout)

            # Verify .obsidian bootstrap
            templates_cfg = json.loads((vault / ".obsidian" / "templates.json").read_text(encoding="utf-8"))
            self.assertEqual(templates_cfg["folder"], "_config/templates")
            snippets_link = vault / ".obsidian" / "snippets"
            self.assertTrue(snippets_link.is_symlink())
            self.assertEqual(os.readlink(snippets_link), os.path.join("..", "_config", "obsidian", "css"))
            self.assertTrue((snippets_link / "00-tokens.css").is_file())


if __name__ == "__main__":
    unittest.main()
