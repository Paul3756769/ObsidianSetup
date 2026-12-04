"""Integration tests for bulk_frontmatter.py (run outside the vault)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
BULK_FM = SCRIPTS_DIR / "frontmatter_editing" / "bulk_frontmatter.py"


def run_cli(vault: Path, *args: str, env_override: dict[str, str] | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    if env_override:
        env.update(env_override)
    cmd = ["python3", str(BULK_FM), "--vault", str(vault), *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if check and proc.returncode != 0:
        raise AssertionError(f"CLI failed ({proc.returncode}): {cmd}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    return proc


class BulkFrontmatterIntegrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.vault = Path(self.tmp.name) / "test_vault"
        self.notes = self.vault / "notes"
        self.notes.mkdir(parents=True)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write_note(self, rel: str, content: str) -> Path:
        p = self.notes / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return p

    def read_note(self, rel: str) -> str:
        return (self.notes / rel).read_text(encoding="utf-8")

    def test_add_set_rename_delete_copy_and_rollback(self) -> None:
        n1_orig = "---\ntype: entry\nactive: false\n---\nHello world\n"
        n2_orig = "---\ntype: note\ntitle: \"Keep: Colon\"\n---\nBody\n"
        self.write_note("n1.md", n1_orig)
        self.write_note("n2.md", n2_orig)

        # Dry-run should not modify files or create backups
        res = run_cli(self.vault, "--type", "entry", "-n", "add", "priority", "false")
        self.assertIn("[dry-run] 1 file(s) would be updated.", res.stdout)
        self.assertEqual(self.read_note("n1.md"), n1_orig)
        self.assertFalse((self.vault / ".backups").exists())

        # Add priority to entry notes only
        run_cli(self.vault, "--type", "entry", "add", "priority", "false")
        self.assertIn("priority: false\n", self.read_note("n1.md"))
        self.assertEqual(self.read_note("n2.md"), n2_orig)

        # Copy and rename
        run_cli(self.vault, "--type", "entry", "copy", "active", "is_active")
        self.assertIn("is_active: false\n", self.read_note("n1.md"))
        run_cli(self.vault, "--type", "entry", "rename", "is_active", "enabled")
        n1_after_rename = self.read_note("n1.md")
        self.assertIn("enabled: false\n", n1_after_rename)
        self.assertNotIn("is_active:", n1_after_rename)

        # Set --if-exists and delete
        run_cli(self.vault, "set", "enabled", "true", "--if-exists")
        self.assertIn("enabled: true\n", self.read_note("n1.md"))
        self.assertNotIn("enabled:", self.read_note("n2.md"))
        run_cli(self.vault, "delete", "enabled")
        self.assertNotIn("enabled:", self.read_note("n1.md"))

        # Roll back all 5 mutating operations step-by-step in reverse order
        for _ in range(5):
            run_cli(self.vault, "rollback")

        self.assertEqual(self.read_note("n1.md"), n1_orig)
        self.assertEqual(self.read_note("n2.md"), n2_orig)

    def test_lossless_preservation_of_untouched_yaml_and_body(self) -> None:
        original = (
            "---\r\n"
            "# Header comment\r\n"
            "type: entry\r\n"
            "meta:\r\n"
            "  author: Alice\r\n"
            "  year: 2026\r\n"
            "summary: |\r\n"
            "  Line one\r\n"
            "  Line two\r\n"
            "legacy_field: drop_me\r\n"
            "---\r\n"
            "\r\n"
            "Paragraph with --- divider.\r\n"
            "\r\n"
            "---\r\n"
            "\r\n"
            "Second paragraph"
        )
        p = self.write_note("complex.md", original)
        run_cli(self.vault, "delete", "legacy_field")
        updated = p.read_bytes().decode("utf-8")

        # Exact CRLF, untouched nested dict, multiline block, comment, and body with --- preserved
        self.assertIn("# Header comment\r\n", updated)
        self.assertIn("meta:\r\n  author: Alice\r\n  year: 2026\r\n", updated)
        self.assertIn("summary: |\r\n  Line one\r\n  Line two\r\n", updated)
        self.assertNotIn("legacy_field", updated)
        self.assertTrue(updated.endswith("\r\n\r\nParagraph with --- divider.\r\n\r\n---\r\n\r\nSecond paragraph"))

        # Rollback restores exact original bytes
        run_cli(self.vault, "rollback")
        self.assertEqual(p.read_bytes(), original.encode("utf-8"))

    def test_journal_schema_migration_pipeline_at_scale(self) -> None:
        # Simulate 60 legacy journal notes + 10 non-journal notes
        for i in range(60):
            self.write_note(
                f"261101 10{i:04d}.md",
                (
                    "---\n"
                    "type: entry\n"
                    "journals:\n"
                    "  - work\n"
                    f"  - project_{i % 3}\n"
                    "active: False\n"
                    "priority: True\n"
                    "tags:\n"
                    "  - existing\n"
                    "journal: personal\n"
                    "---\n"
                    f"Entry body #{i}\n"
                ),
            )
        for j in range(10):
            self.write_note(
                f"sub/doc_{j}.md",
                f"---\ntype: reference\njournals:\n  - keep_me\n---\nRef {j}\n",
            )

        spec = {
            "steps": [
                {"op": "merge_fields", "dst_key": "tags", "src_keys": ["journals", "journal"], "delete_sources": True},
                {"op": "cast", "key": "active", "to_type": "bool"},
                {"op": "cast", "key": "priority", "to_type": "bool"},
                {"op": "add", "key": "active", "value": False},
                {"op": "add", "key": "priority", "value": False},
                {"op": "add", "key": "tags", "value": []},
            ]
        }
        spec_path = Path(self.tmp.name) / "migration.json"
        spec_path.write_text(json.dumps(spec), encoding="utf-8")

        run_cli(self.vault, "--type", "entry", "migrate", str(spec_path))

        for i in range(60):
            content = self.read_note(f"261101 10{i:04d}.md")
            self.assertNotIn("journals:", content)
            self.assertNotIn("journal:", content)
            self.assertIn("active: false\n", content)
            self.assertIn("priority: true\n", content)
            self.assertIn("  - existing\n", content)
            self.assertIn("  - work\n", content)
            self.assertIn(f"  - project_{i % 3}\n", content)
            self.assertIn("  - personal\n", content)
            self.assertIn(f"Entry body #{i}\n", content)

        # Reference notes must remain completely untouched
        for j in range(10):
            self.assertIn("  - keep_me\n", self.read_note(f"sub/doc_{j}.md"))

        # Rollback restores all 60 notes cleanly
        run_cli(self.vault, "rollback")
        for i in range(60):
            content = self.read_note(f"261101 10{i:04d}.md")
            self.assertIn("journals:\n", content)
            self.assertIn("journal: personal\n", content)
            self.assertIn("active: False\n", content)

    def test_map_values_and_no_frontmatter_note_and_conflict_guard(self) -> None:
        self.write_note("plain.md", "Just markdown without frontmatter.\n")
        self.write_note("status.md", "---\ntype: task\nstatus: WIP\n---\nTask body\n")

        # Add field to note without frontmatter
        run_cli(self.vault, "--files", "plain.md", "add", "type", "note")
        self.assertEqual(
            self.read_note("plain.md"),
            "---\ntype: note\n---\nJust markdown without frontmatter.\n",
        )

        # Map values
        run_cli(
            self.vault,
            "--type",
            "task",
            "map-values",
            "status",
            '{"WIP": "in_progress", "Done": "archived"}',
        )
        self.assertIn("status: in_progress\n", self.read_note("status.md"))

        # Simulate external manual edit after backup -> rollback should abort without --force
        self.write_note("status.md", "---\ntype: task\nstatus: manual_edit\n---\nTask body\n")
        fail_proc = run_cli(self.vault, "rollback", check=False)
        self.assertNotEqual(fail_proc.returncode, 0)
        self.assertIn("Rollback aborted", fail_proc.stderr)

        # With --force it restores
        run_cli(self.vault, "rollback", "--force")
        self.assertIn("status: WIP\n", self.read_note("status.md"))

    def test_env_var_and_safety_check_outside_vault(self) -> None:
        self.write_note("a.md", "---\ntype: entry\n---\nHi\n")
        cmd = ["python3", str(BULK_FM), "add", "checked", "true", "--json"]
        env = os.environ.copy()
        env["OBSIDIAN_VAULT_PATH"] = str(self.vault)
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("checked: true\n", self.read_note("a.md"))

        # Missing notes/ directory must fail safety check
        bad_vault = Path(self.tmp.name) / "not_a_vault"
        bad_vault.mkdir()
        bad_proc = run_cli(bad_vault, "list-backups", check=False)
        self.assertNotEqual(bad_proc.returncode, 0)
        self.assertIn("Safety check failed", bad_proc.stderr)


if __name__ == "__main__":
    unittest.main()
