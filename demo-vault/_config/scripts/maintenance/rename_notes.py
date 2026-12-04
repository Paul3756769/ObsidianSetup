#!/usr/bin/env python3
"""Rename notes in <vault_root>/notes/ to YYMMDD HHmm[ N].md.

Migrates both legacy compact filenames (``YYMMDDHHmm[_N].md``) and
seconds-precision filenames (``YYMMDD HHmmss[ N].md``) to ``YYMMDD HHmm[ N].md``
and updates ``[[wikilinks]]`` across ``notes/`` to match the new filenames.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from common.vault_utils import resolve_vault_root

OLD_COMPACT_RE = re.compile(r"^(\d{6})(\d{4})(?:_(\d+))?\.md$")
OLD_HHMMSS_RE = re.compile(r"^(\d{6})\s+(\d{4})(\d{2})(?:\s+(\d+))?\.md$")
WIKILINK_RE = re.compile(r"\[\[([^\[\]|#]+)((?:#[^\[\]|]*)?(?:\|[^\[\]]*)?)\]\]")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Rename notes from YYMMDDHHmm[_N].md or YYMMDD HHmmss[ N].md "
            "to YYMMDD HHmm[ N].md."
        )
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


def target_path_for(
    notes_dir: Path,
    yymmdd: str,
    hhmm: str,
    *,
    preferred_suffix: int | None = None,
    reserved: set[Path] | None = None,
) -> Path:
    """Compute a collision-free ``YYMMDD HHmm[ N].md`` destination path."""
    taken = reserved if reserved is not None else set()
    base = f"{yymmdd} {hhmm}"

    def _is_available(candidate: Path) -> bool:
        return candidate not in taken and not candidate.exists()

    if preferred_suffix is not None and preferred_suffix > 0:
        candidate = notes_dir / f"{base} {preferred_suffix}.md"
        if _is_available(candidate):
            taken.add(candidate)
            return candidate
    else:
        candidate = notes_dir / f"{base}.md"
        if _is_available(candidate):
            taken.add(candidate)
            return candidate

    counter = 1
    while not _is_available(notes_dir / f"{base} {counter}.md"):
        counter += 1
    chosen = notes_dir / f"{base} {counter}.md"
    taken.add(chosen)
    return chosen


def plan_renames(notes_dir: Path) -> list[tuple[Path, Path]]:
    """Collect and plan collision-free renames in chronological order."""
    candidates: list[tuple[tuple[str, str, int, int, str], Path, str, str, int | None]] = []

    for path in notes_dir.iterdir():
        if not path.is_file():
            continue

        compact_match = OLD_COMPACT_RE.match(path.name)
        if compact_match:
            yymmdd, hhmm, suffix = compact_match.groups()
            suffix_num = int(suffix) if suffix is not None else -1
            preferred = suffix_num if suffix_num > 0 else None
            sort_key = (yymmdd, hhmm, -1, suffix_num, path.name)
            candidates.append((sort_key, path, yymmdd, hhmm, preferred))
            continue

        hhmmss_match = OLD_HHMMSS_RE.match(path.name)
        if hhmmss_match:
            yymmdd, hhmm, ss, suffix = hhmmss_match.groups()
            suffix_num = int(suffix) if suffix is not None else -1
            sort_key = (yymmdd, hhmm, int(ss), suffix_num, path.name)
            candidates.append((sort_key, path, yymmdd, hhmm, None))

    candidates.sort(key=lambda item: item[0])

    reserved: set[Path] = set()
    plan: list[tuple[Path, Path]] = []
    for _, src_path, yymmdd, hhmm, preferred in candidates:
        dst_path = target_path_for(
            notes_dir,
            yymmdd,
            hhmm,
            preferred_suffix=preferred,
            reserved=reserved,
        )
        plan.append((src_path, dst_path))
    return plan


def rewrite_wikilinks(text: str, stem_map: dict[str, str]) -> str:
    """Rewrite ``[[wikilinks]]`` targeting renamed note stems."""
    if not stem_map:
        return text

    def _replace(match: re.Match[str]) -> str:
        raw_target, rest = match.groups()
        stripped = raw_target.strip()
        leading = raw_target[: len(raw_target) - len(raw_target.lstrip())]
        trailing = raw_target[len(raw_target.rstrip()) :]

        prefix = ""
        core = stripped
        if core.startswith("notes/"):
            prefix = "notes/"
            core = core[len("notes/") :]

        ext = ""
        if core.lower().endswith(".md"):
            ext = core[-3:]
            core = core[:-3]

        new_stem = stem_map.get(core)
        if not new_stem:
            return match.group(0)

        return f"[[{leading}{prefix}{new_stem}{ext}{trailing}{rest}]]"

    return WIKILINK_RE.sub(_replace, text)


def main() -> None:
    args = parse_args()
    vault_root = resolve_vault_root(args.vault, Path(__file__))
    notes_dir = vault_root / "notes"

    plan = plan_renames(notes_dir)
    if not plan:
        print("No legacy YYMMDDHHmm[_N].md or YYMMDD HHmmss[ N].md files found to rename.")
        return

    stem_map = {src.stem: dst.stem for src, dst in plan if src.stem != dst.stem}

    for src_path, dst_path in plan:
        if args.dry_run:
            print(f"[dry-run] {src_path.name} -> {dst_path.name}")
        else:
            src_path.rename(dst_path)
            print(f"{src_path.name} -> {dst_path.name}")

    if stem_map:
        for md_path in sorted(notes_dir.rglob("*.md")):
            original = md_path.read_text(encoding="utf-8")
            updated = rewrite_wikilinks(original, stem_map)
            if updated != original:
                if args.dry_run:
                    print(f"[dry-run] update links in {md_path.relative_to(notes_dir)}")
                else:
                    md_path.write_text(updated, encoding="utf-8")
                    print(f"updated links in {md_path.relative_to(notes_dir)}")


if __name__ == "__main__":
    main()
