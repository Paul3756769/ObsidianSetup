"""Integration tests for bulk_tags.py (run outside the vault)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
BULK_TAGS = SCRIPTS_DIR / "frontmatter_editing" / "bulk_tags.py"


def run_cli(vault: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    cmd = ["python3", str(BULK_TAGS), "--vault", str(vault), *args]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise AssertionError(f"CLI failed ({proc.returncode}): {cmd}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    return proc


class BulkTagsIntegrationTests(unittest.TestCase):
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

    def test_rename_prefix_and_merge_with_inline_protection_and_rollback(self) -> None:
        orig_1 = (
            "---\n"
            "type: entry\n"
            "tags:\n"
            "  - work\n"
            "  - work/meeting\n"
            "  - old_tag\n"
            "---\n"
            "# Heading Not A Tag\n\n"
            "Worked on #work/meeting and #old_tag today.\n"
            "Check https://example.com/page#work and `[link](https://x.test#old_tag)`.\n"
            "Inline code `#old_tag` stays untouched.\n\n"
            "```python\n"
            "#old_tag in fenced code stays untouched\n"
            "```\n"
        )
        orig_2 = (
            "---\n"
            "type: entry\n"
            "tags: [legacy, archive, target]\n"
            "---\n"
            "Body with #legacy and #archive.\n"
        )
        self.write_note("n1.md", orig_1)
        self.write_note("n2.md", orig_2)

        # Audit tags via list --json
        list_res = run_cli(self.vault, "list", "--json")
        counts = json.loads(list_res.stdout)
        self.assertEqual(counts["work"], 1)
        self.assertEqual(counts["old_tag"], 1)
        self.assertEqual(counts["legacy"], 1)

        # Rename work -> career with --prefix
        run_cli(self.vault, "rename", "work", "career", "--prefix")
        n1_after = self.read_note("n1.md")
        self.assertIn("  - career\n", n1_after)
        self.assertIn("  - career/meeting\n", n1_after)
        self.assertIn("#career/meeting", n1_after)
        # Protected regions must not be altered
        self.assertIn("# Heading Not A Tag", n1_after)
        self.assertIn("https://example.com/page#work", n1_after)

        # Merge old_tag, legacy, archive -> target (should deduplicate cleanly)
        run_cli(self.vault, "merge", "target", "old_tag", "legacy", "archive")
        n1_merged = self.read_note("n1.md")
        n2_merged = self.read_note("n2.md")
        self.assertIn("  - target\n", n1_merged)
        self.assertIn("Worked on #career/meeting and #target today.", n1_merged)
        self.assertIn("Inline code `#old_tag` stays untouched.", n1_merged)
        self.assertIn("#old_tag in fenced code stays untouched", n1_merged)
        self.assertIn("[link](https://x.test#old_tag)", n1_merged)

        # n2 originally had [legacy, archive, target] -> merged to single [target]
        self.assertEqual(n2_merged.count("target"), 3)  # 1 in fm + 2 inline #target

        # Rollback both operations
        run_cli(self.vault, "rollback")
        run_cli(self.vault, "rollback")
        self.assertEqual(self.read_note("n1.md"), orig_1)
        self.assertEqual(self.read_note("n2.md"), orig_2)

    def test_add_remove_normalize_and_filtering(self) -> None:
        self.write_note("a.md", "---\ntype: entry\ntags: [Zebra, alpha, zebra, Beta]\nactive: true\n---\nText #Alpha\n")
        self.write_note("b.md", "---\ntype: note\ntags: [keep]\n---\nText #keep\n")

        # Add tag only to active entries
        run_cli(self.vault, "--type", "entry", "--where", "active=true", "add", "reviewed")
        self.assertIn("  - reviewed\n", self.read_note("a.md"))
        self.assertNotIn("reviewed", self.read_note("b.md"))

        # Normalize --lowercase --sort on entry notes
        run_cli(self.vault, "--type", "entry", "normalize", "--lowercase", "--sort")
        a_norm = self.read_note("a.md")
        self.assertIn("tags:\n  - alpha\n  - beta\n  - reviewed\n  - zebra\n", a_norm)
        self.assertIn("Text #alpha\n", a_norm)

        # Remove tag across frontmatter and inline
        run_cli(self.vault, "--type", "entry", "remove", "alpha")
        a_rem = self.read_note("a.md")
        self.assertNotIn("alpha", a_rem)
        self.assertIn("Text\n", a_rem)

        # Rollback all 3 steps
        for _ in range(3):
            run_cli(self.vault, "rollback")

        self.assertIn("tags: [Zebra, alpha, zebra, Beta]", self.read_note("a.md"))
        self.assertIn("Text #Alpha", self.read_note("a.md"))


if __name__ == "__main__":
    unittest.main()
