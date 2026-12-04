#!/usr/bin/env python3
"""Audit and normalize numeric/boolean `priority` frontmatter values across vaults.

Converts numeric values > 0 to `true` and <= 0 to `false`, preserves existing
booleans, and provides property counting, dry-run previews, arbitrary path
scanning, and SHA-256-verified rollback.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys
from typing import Any

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from common.bulk_utils import (
    add_backup_subcommands,
    add_common_bulk_arguments,
    add_count_subcommand,
    find_target_notes,
    format_display_path,
    handle_backup_command,
    handle_count_command,
    resolve_bulk_scope,
    run_bulk_note_transform,
)
from common.frontmatter_utils import FrontmatterDocument, parse_document

TOOL_NAME = "priority_normalize"

_TRUE_STRINGS = frozenset({"true", "yes", "on"})
_FALSE_STRINGS = frozenset({"false", "no", "off"})


def coerce_priority_to_bool(
    raw: Any,
    *,
    empty_as_false: bool = False,
) -> tuple[bool | None, str | None]:
    """Convert a priority value to bool (> 0 -> True, <= 0 -> False).

    Returns ``(converted_bool, reason_if_skipped)``.
    """
    if isinstance(raw, bool):
        return raw, None

    if isinstance(raw, (int, float)):
        num = float(raw)
        if not math.isfinite(num):
            return None, f"non-finite number {raw!r}"
        return (num > 0), None

    if raw is None or (isinstance(raw, str) and raw.strip() == ""):
        if empty_as_false:
            return False, None
        return None, "empty"

    if isinstance(raw, str):
        s = raw.strip().lower()
        if s in _TRUE_STRINGS:
            return True, None
        if s in _FALSE_STRINGS:
            return False, None
        try:
            num = float(s)
        except ValueError:
            return None, f"non-numeric value {raw!r}"
        if not math.isfinite(num):
            return None, f"non-finite number {raw!r}"
        return (num > 0), None

    return None, f"unsupported value type {type(raw).__name__} ({raw!r})"


def _validate_targets(
    targets: list[Path],
    prop_key: str,
    base_root: Path,
    *,
    empty_as_false: bool,
    on_invalid: str,
) -> None:
    if on_invalid != "error":
        return
    errors: list[str] = []
    for path in targets:
        doc = parse_document(path.read_text(encoding="utf-8"))
        if not doc.has(prop_key):
            continue
        raw = doc.get(prop_key)
        converted, reason = coerce_priority_to_bool(raw, empty_as_false=empty_as_false)
        if converted is None and reason != "empty":
            errors.append(f"{format_display_path(path, base_root)}: {reason}")
    if errors:
        raise ValueError(
            "Invalid priority value(s) encountered:\n  " + "\n  ".join(errors)
        )


def run_operation(args: argparse.Namespace) -> int:
    base_root, search_roots, exclude_dirs = resolve_bulk_scope(args, Path(__file__))

    handled = handle_backup_command(
        args,
        TOOL_NAME,
        base_root,
        "No priority-normalization backup sessions found.",
    )
    if handled is not None:
        return handled

    targets = find_target_notes(args, base_root, search_roots, exclude_dirs)

    counted = handle_count_command(args, targets, args.property, base_root, search_roots)
    if counted is not None:
        return counted

    _validate_targets(
        targets,
        args.property,
        base_root,
        empty_as_false=args.empty_as_false,
        on_invalid=args.on_invalid,
    )

    def _transform(doc: FrontmatterDocument, path: Path) -> str | None:
        if not doc.has(args.property):
            if args.add_missing:
                doc.add(args.property, False)
                return f"{args.property}: (missing) -> false"
            return None

        raw = doc.get(args.property)
        converted, reason = coerce_priority_to_bool(raw, empty_as_false=args.empty_as_false)
        if converted is None:
            if reason != "empty":
                rel = format_display_path(path, base_root)
                print(
                    f"Warning: skipping {rel} ({args.property}: {reason})",
                    file=sys.stderr,
                )
            return None

        if doc.set(args.property, converted):
            return f"{args.property}: {raw!r} -> {'true' if converted else 'false'}"
        return None

    return run_bulk_note_transform(args, TOOL_NAME, base_root, targets, _transform)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Audit and normalize numeric/boolean priority values across Obsidian vaults."
    )
    add_common_bulk_arguments(parser, allow_arbitrary_paths=True, include_missing_key=True)
    parser.add_argument(
        "-p",
        "--property",
        default="priority",
        help="Frontmatter property name to normalize (default: priority).",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    add_count_subcommand(sub)

    p_norm = sub.add_parser(
        "normalize",
        help="Set priority to true if > 0, else false, preserving existing booleans.",
    )
    p_norm.add_argument(
        "--empty-as-false",
        action="store_true",
        help="Convert empty/null priority values to false instead of skipping them.",
    )
    p_norm.add_argument(
        "--add-missing",
        action="store_true",
        help="Add priority: false to notes that do not currently have the property.",
    )
    p_norm.add_argument(
        "--on-invalid",
        choices=["warn", "error"],
        default="warn",
        help="How to handle non-numeric/non-boolean values (default: warn).",
    )

    add_backup_subcommands(sub, "priority-normalize")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        sys.exit(run_operation(args))
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
