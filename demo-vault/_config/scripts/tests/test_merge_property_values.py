"""Integration tests for frontmatter_editing/merge_property_values.py."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
MERGE_SCRIPT = SCRIPTS_DIR / "frontmatter_editing" / "merge_property_values.py"


def run_cli(
    *args: str,
    vault: Path | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    cmd = ["python3", str(MERGE_SCRIPT)]
    if vault is not None:
        cmd.extend(["--vault", str(vault)])
    cmd.extend(args)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise AssertionError(
            f"CLI failed ({proc.returncode}): {cmd}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


class MergePropertyValuesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.vault = Path(self.tmp.name) / "vault"
        self.notes = self.vault / "notes"
        self.notes.mkdir(parents=True)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write_note(self, rel: str, content: str, *, root: Path | None = None) -> Path:
        base = root or self.notes
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content.encode("utf-8"))
        return p

    def read_note(self, rel: str, *, root: Path | None = None) -> str:
        base = root or self.notes
        return (base / rel).read_bytes().decode("utf-8")

    def test_count_and_merge_type_values_lossless_and_rollback(self) -> None:
        n1_orig = (
            "---\r\n"
            "# Keep comment\r\n"
            "type: fleeting\r\n"
            "meta:\r\n"
            "  source: vault_a\r\n"
            "---\r\n"
            "Body 1 --- divider\r\n"
        )
        n2_orig = "---\ntype: zettel\ntags: [a, b]\n---\nBody 2\n"
        n3_orig = "---\ntype: note\n---\nAlready canonical\n"
        n4_orig = "---\ntype:\n---\nEmpty type\n"
        n5_orig = "---\ntitle: No Type\n---\nMissing type\n"

        self.write_note("vault_a/a1.md", n1_orig)
        self.write_note("vault_b/b1.md", n2_orig)
        self.write_note("vault_a/a2.md", n3_orig)
        self.write_note("empty.md", n4_orig)
        self.write_note("missing.md", n5_orig)

        # Count with JSON, --by-path, and --show-files
        res = run_cli(
            "count",
            "--json",
            "--by-path",
            "--show-files",
            vault=self.vault,
        )
        report = json.loads(res.stdout)
        self.assertEqual(report["property"], "type")
        self.assertEqual(report["total_notes"], 5)
        self.assertEqual(report["missing"], 1)
        self.assertEqual(report["empty"], 1)
        self.assertEqual(
            report["counts"],
            {"fleeting": 1, "note": 1, "zettel": 1},
        )
        self.assertEqual(report["by_path"]["vault_a"], {"fleeting": 1, "note": 1})
        self.assertEqual(report["by_path"]["vault_b"], {"zettel": 1})
        self.assertEqual(report["files"]["fleeting"], ["notes/vault_a/a1.md"])

        # list alias works identically in text mode
        list_res = run_cli("list", vault=self.vault)
        self.assertIn("fleeting\t1", list_res.stdout)
        self.assertIn("(missing)\t1", list_res.stdout)

        # Dry-run modifies nothing and creates no backups
        dry = run_cli("-n", "-v", "merge", "note", "fleeting", "zettel", vault=self.vault)
        self.assertIn("[dry-run] 2 file(s) would be updated.", dry.stdout)
        self.assertEqual(self.read_note("vault_a/a1.md"), n1_orig)
        self.assertFalse((self.vault / ".backups").exists())

        # Merge fleeting & zettel -> note
        run_cli("merge", "note", "fleeting", "zettel", vault=self.vault)
        a1_after = (self.notes / "vault_a/a1.md").read_bytes().decode("utf-8")
        self.assertIn("# Keep comment\r\n", a1_after)
        self.assertIn("type: note\r\n", a1_after)
        self.assertIn("meta:\r\n  source: vault_a\r\n", a1_after)
        self.assertTrue(a1_after.endswith("Body 1 --- divider\r\n"))
        self.assertIn("type: note\n", self.read_note("vault_b/b1.md"))
        self.assertEqual(self.read_note("vault_a/a2.md"), n3_orig)
        self.assertEqual(self.read_note("empty.md"), n4_orig)
        self.assertEqual(self.read_note("missing.md"), n5_orig)

        # Updated count shows 3 notes with type: note
        post_count = json.loads(run_cli("count", "--json", vault=self.vault).stdout)
        self.assertEqual(post_count["counts"], {"note": 3})

        # Second run is idempotent
        idem = run_cli("merge", "note", "fleeting", "zettel", vault=self.vault)
        self.assertIn("No files needed updates.", idem.stdout)

        # Rollback restores exact bytes including CRLF
        run_cli("rollback", vault=self.vault)
        self.assertEqual((self.notes / "vault_a/a1.md").read_bytes(), n1_orig.encode("utf-8"))
        self.assertEqual(self.read_note("vault_b/b1.md"), n2_orig)

    def test_custom_property_tape_ignore_case_trim_and_list_flatten(self) -> None:
        self.write_note("t1.md", '---\ntape: " TapeA "\n---\nOne\n')
        self.write_note("t2.md", "---\ntape: [tapea, tape_b]\n---\nTwo\n")
        self.write_note("t3.md", "---\ntape: keep_me\n---\nThree\n")

        run_cli(
            "-p",
            "tape",
            "merge",
            "canonical",
            "tapea",
            "tape_b",
            "--ignore-case",
            "--trim",
            "--flatten-single",
            vault=self.vault,
        )
        self.assertIn("tape: canonical\n", self.read_note("t1.md"))
        self.assertIn("tape: canonical\n", self.read_note("t2.md"))
        self.assertIn("tape: keep_me\n", self.read_note("t3.md"))

    def test_map_multi_values_spec_and_conflict_guard_rollback(self) -> None:
        self.write_note("m1.md", "---\ntype: daily_log\n---\nOne\n")
        self.write_note("m2.md", "---\ntype: fleeting\n---\nTwo\n")

        spec_path = Path(self.tmp.name) / "map.json"
        spec_path.write_text(
            json.dumps({"daily_log": "daily", "fleeting": "note"}),
            encoding="utf-8",
        )
        run_cli("map", "--spec", str(spec_path), vault=self.vault)
        self.assertIn("type: daily\n", self.read_note("m1.md"))
        self.assertIn("type: note\n", self.read_note("m2.md"))

        backups = json.loads(run_cli("list-backups", "--json", vault=self.vault).stdout)
        self.assertEqual(len(backups), 1)
        self.assertFalse(backups[0]["rolled_back"])

        # External manual edit triggers drift conflict guard
        self.write_note("m1.md", "---\ntype: manual\n---\nOne\n")
        fail = run_cli("rollback", vault=self.vault, check=False)
        self.assertNotEqual(fail.returncode, 0)
        self.assertIn("Rollback aborted", fail.stderr)

        run_cli("rollback", "--force", vault=self.vault)
        self.assertIn("type: daily_log\n", self.read_note("m1.md"))
        self.assertIn("type: fleeting\n", self.read_note("m2.md"))

    def test_arbitrary_paths_and_all_vault_exclusions(self) -> None:
        # Two external vaults without notes/ subdirectories
        vault_a = Path(self.tmp.name) / "ext_vault_a"
        vault_b = Path(self.tmp.name) / "ext_vault_b"
        self.write_note("a.md", "---\ntype: journal_v1\n---\nA\n", root=vault_a)
        self.write_note("b.md", "---\ntype: journal_v2\n---\nB\n", root=vault_b)
        # Excluded directories inside ext_vault_a must be skipped
        self.write_note("_config/templates/t.md", "---\ntype: journal_v1\n---\nT\n", root=vault_a)
        self.write_note(".obsidian/state.md", "---\ntype: journal_v1\n---\nS\n", root=vault_a)

        count_res = json.loads(
            run_cli(
                "--path",
                str(vault_a),
                "--path",
                str(vault_b),
                "count",
                "--by-path",
                "--json",
            ).stdout
        )
        self.assertEqual(count_res["total_notes"], 2)
        self.assertEqual(count_res["counts"], {"journal_v1": 1, "journal_v2": 1})

        run_cli(
            "--path",
            str(vault_a),
            "--path",
            str(vault_b),
            "merge",
            "entry",
            "journal_v1",
            "journal_v2",
        )
        self.assertIn("type: entry\n", self.read_note("a.md", root=vault_a))
        self.assertIn("type: entry\n", self.read_note("b.md", root=vault_b))
        self.assertIn("type: journal_v1\n", self.read_note("_config/templates/t.md", root=vault_a))
        self.assertIn("type: journal_v1\n", self.read_note(".obsidian/state.md", root=vault_a))

        # Rollback restores both external directories
        run_cli("--path", str(vault_a), "--path", str(vault_b), "rollback")
        self.assertIn("type: journal_v1\n", self.read_note("a.md", root=vault_a))
        self.assertIn("type: journal_v2\n", self.read_note("b.md", root=vault_b))

        # --all-vault scans root outside notes/ while excluding _config/.obsidian/.backups
        self.write_note("root_note.md", "---\ntype: legacy\n---\nRoot\n", root=self.vault)
        self.write_note("_config/templates/tpl.md", "---\ntype: legacy\n---\nTpl\n", root=self.vault)
        run_cli("--all-vault", "merge", "note", "legacy", vault=self.vault)
        self.assertIn("type: note\n", self.read_note("root_note.md", root=self.vault))
        self.assertIn("type: legacy\n", self.read_note("_config/templates/tpl.md", root=self.vault))


if __name__ == "__main__":
    unittest.main()
