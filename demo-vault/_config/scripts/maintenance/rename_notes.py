#!/usr/bin/env python3
"""Rename notes in <vault_root>/notes/ from YYMMDDHHmm[_N].md to YYMMDD HHmmss[ N].md.

- Files without a suffix get seconds = 00.
- Files with _1, _2, ... suffix get seconds = 01, 02, ... (up to 59).
- Any remaining collisions use a space-separated numeric suffix (e.g. "YYMMDD HHmmss 1.md").
"""

from pathlib import Path
import argparse
import re
import sys

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from common.vault_utils import resolve_vault_root

OLD_NAME_RE = re.compile(r"^(\d{6})(\d{4})(?:_(\d+))?\.md$")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Rename notes from YYMMDDHHmm[_N].md to YYMMDD HHmmss[ N].md."
    )
    parser.add_argument(
        "--vault",
        help="Explicit path to the vault root (overrides OBSIDIAN_VAULT_PATH and relative fallback).",
    )
    parser.add_argument(
        "-n",
        "--dry-run",
        action="store_true",
        help="Show planned renames without modifying files.",
    )
    return parser.parse_args()


def target_path_for(notes_dir: Path, yymmdd: str, hhmm: str, suffix: str | None) -> Path:
    """Compute a collision-free destination path for a legacy note filename."""
    if suffix is None:
        sec_num = 0
        extra = None
    else:
        val = int(suffix)
        if val < 60:
            sec_num = val
            extra = None
        else:
            sec_num = 0
            extra = val

    base = f"{yymmdd} {hhmm}{sec_num:02d}"
    if extra is not None:
        candidate = notes_dir / f"{base} {extra}.md"
    else:
        candidate = notes_dir / f"{base}.md"

    if not candidate.exists():
        return candidate

    counter = 1
    while (notes_dir / f"{base} {counter}.md").exists():
        counter += 1
    return notes_dir / f"{base} {counter}.md"


def main() -> None:
    args = parse_args()
    vault_root = resolve_vault_root(args.vault, Path(__file__))
    notes_dir = vault_root / "notes"

    candidates = []
    for path in notes_dir.iterdir():
        if not path.is_file():
            continue
        match = OLD_NAME_RE.match(path.name)
        if match:
            yymmdd, hhmm, suffix = match.groups()
            sort_key = (yymmdd, hhmm, int(suffix) if suffix is not None else -1)
            candidates.append((sort_key, path, yymmdd, hhmm, suffix))

    candidates.sort(key=lambda item: item[0])

    if not candidates:
        print("No legacy YYMMDDHHmm[_N].md files found to rename.")
        return

    for _, src_path, yymmdd, hhmm, suffix in candidates:
        dst_path = target_path_for(notes_dir, yymmdd, hhmm, suffix)
        if args.dry_run:
            print(f"[dry-run] {src_path.name} -> {dst_path.name}")
        else:
            src_path.rename(dst_path)
            print(f"{src_path.name} -> {dst_path.name}")


if __name__ == "__main__":
    main()
