"""Integration tests for frontmatter_editing/normalize_priority.py."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
NORM_SCRIPT = SCRIPTS_DIR / "frontmatter_editing" / "normalize_priority.py"


def run_cli(
    *args: str,
    vault: Path | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    cmd = ["python3", str(NORM_SCRIPT)]
    if vault is not None:
        cmd.extend(["--vault", str(vault)])
    cmd.extend(args)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise AssertionError(
            f"CLI failed ({proc.returncode}): {cmd}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


class NormalizePriorityTests(unittest.TestCase):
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
        p.write_text(content, encoding="utf-8")
        return p

    def read_note(self, rel: str, *, root: Path | None = None) -> str:
        base = root or self.notes
        return (base / rel).read_text(encoding="utf-8")

    def test_count_and_normalize_numbers_and_booleans_with_rollback(self) -> None:
        p_pos_int = "---\ntype: entry\npriority: 3\n---\nPos int\n"
        p_pos_flt = "---\ntype: entry\npriority: 0.5\n---\nPos float\n"
        p_zero = "---\ntype: entry\npriority: 0\n---\nZero\n"
        p_neg = "---\ntype: entry\npriority: -2\n---\nNegative\n"
        p_str_num = '---\ntype: note\npriority: "5"\n---\nStr num\n'
        p_bool_t = "---\ntype: note\npriority: true\n---\nBool true\n"
        p_bool_f = "---\ntype: note\npriority: false\n---\nBool false\n"
        p_missing = "---\ntype: daily\n---\nDaily\n"
        p_empty = "---\ntype: note\npriority:\n---\nEmpty\n"

        self.write_note("pos_int.md", p_pos_int)
        self.write_note("pos_flt.md", p_pos_flt)
        self.write_note("zero.md", p_zero)
        self.write_note("neg.md", p_neg)
        self.write_note("str_num.md", p_str_num)
        self.write_note("bool_t.md", p_bool_t)
        self.write_note("bool_f.md", p_bool_f)
        self.write_note("missing.md", p_missing)
        self.write_note("empty.md", p_empty)

        # Count distinguishes true vs 1 / false vs 0 / "5"
        report = json.loads(run_cli("count", "--json", vault=self.vault).stdout)
        self.assertEqual(report["total_notes"], 9)
        self.assertEqual(report["missing"], 1)
        self.assertEqual(report["empty"], 1)
        self.assertEqual(
            report["counts"],
            {
                '"5"': 1,
                "0": 1,
                "0.5": 1,
                "-2": 1,
                "3": 1,
                "false": 1,
                "true": 1,
            },
        )

        # Dry-run creates no edits or backups
        dry = run_cli("-n", "-v", "normalize", vault=self.vault)
        self.assertIn("[dry-run] 5 file(s) would be updated.", dry.stdout)
        self.assertEqual(self.read_note("pos_int.md"), p_pos_int)
        self.assertFalse((self.vault / ".backups").exists())

        # Normalize (> 0 -> true, <= 0 -> false)
        run_cli("normalize", vault=self.vault)
        self.assertIn("priority: true\n", self.read_note("pos_int.md"))
        self.assertIn("priority: true\n", self.read_note("pos_flt.md"))
        self.assertIn("priority: false\n", self.read_note("zero.md"))
        self.assertIn("priority: false\n", self.read_note("neg.md"))
        self.assertIn("priority: true\n", self.read_note("str_num.md"))
        # Existing booleans, missing, and empty remain untouched
        self.assertEqual(self.read_note("bool_t.md"), p_bool_t)
        self.assertEqual(self.read_note("bool_f.md"), p_bool_f)
        self.assertEqual(self.read_note("missing.md"), p_missing)
        self.assertEqual(self.read_note("empty.md"), p_empty)

        # Re-run is idempotent
        idem = run_cli("normalize", vault=self.vault)
        self.assertIn("No files needed updates.", idem.stdout)

        # Rollback restores exact originals
        run_cli("rollback", vault=self.vault)
        self.assertEqual(self.read_note("pos_int.md"), p_pos_int)
        self.assertEqual(self.read_note("zero.md"), p_zero)
        self.assertEqual(self.read_note("neg.md"), p_neg)
        self.assertEqual(self.read_note("str_num.md"), p_str_num)

    def test_empty_as_false_add_missing_and_on_invalid_modes(self) -> None:
        self.write_note("empty.md", "---\ntype: note\npriority:\n---\nE\n")
        self.write_note("missing.md", "---\ntype: note\n---\nM\n")
        self.write_note("invalid.md", "---\ntype: note\npriority: high\n---\nI\n")
        self.write_note("num.md", "---\ntype: note\npriority: 2\n---\nN\n")

        # --on-invalid error aborts atomically before writing any file
        err_proc = run_cli("normalize", "--on-invalid", "error", vault=self.vault, check=False)
        self.assertNotEqual(err_proc.returncode, 0)
        self.assertIn("Invalid priority value", err_proc.stderr)
        self.assertIn("priority: 2\n", self.read_note("num.md"))

        # Default warn mode skips invalid with warning and applies flags
        warn_proc = run_cli(
            "normalize",
            "--empty-as-false",
            "--add-missing",
            vault=self.vault,
        )
        self.assertIn("Warning: skipping notes/invalid.md", warn_proc.stderr)
        self.assertIn("priority: false\n", self.read_note("empty.md"))
        self.assertIn("priority: false\n", self.read_note("missing.md"))
        self.assertIn("priority: true\n", self.read_note("num.md"))
        self.assertIn("priority: high\n", self.read_note("invalid.md"))

        # Drift guard + force rollback
        self.write_note("num.md", "---\ntype: note\npriority: manual\n---\nN\n")
        fail = run_cli("rollback", vault=self.vault, check=False)
        self.assertNotEqual(fail.returncode, 0)
        self.assertIn("Rollback aborted", fail.stderr)

        run_cli("rollback", "--force", vault=self.vault)
        self.assertIn("priority: 2\n", self.read_note("num.md"))
        self.assertNotIn("priority:", self.read_note("missing.md"))

    def test_arbitrary_external_vault_path_and_rollback(self) -> None:
        ext = Path(self.tmp.name) / "vault_legacy"
        self.write_note("sub/n1.md", "---\npriority: 10\n---\nTen\n", root=ext)
        self.write_note("sub/n2.md", "---\npriority: 0\n---\nZero\n", root=ext)

        run_cli("--path", str(ext), "normalize")
        self.assertIn("priority: true\n", self.read_note("sub/n1.md", root=ext))
        self.assertIn("priority: false\n", self.read_note("sub/n2.md", root=ext))

        run_cli("--path", str(ext), "rollback")
        self.assertIn("priority: 10\n", self.read_note("sub/n1.md", root=ext))
        self.assertIn("priority: 0\n", self.read_note("sub/n2.md", root=ext))


if __name__ == "__main__":
    unittest.main()
