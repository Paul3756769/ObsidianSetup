#!/usr/bin/env python3
"""Audit and merge/map frontmatter property values across Obsidian vaults.

Designed for consolidating conflicting property conventions (e.g., `type` or
custom keys like `tape`) when merging vaults, with value counting, dry-run
previews, arbitrary directory scanning, and SHA-256-verified rollback.
"""

from __future__ import annotations

import argparse
import json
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
    handle_backup_command,
    handle_count_command,
    resolve_bulk_scope,
    run_bulk_note_transform,
)
from common.frontmatter_utils import FrontmatterDocument

TOOL_NAME = "property_merge"


def _normalize_lookup_key(raw: str, *, ignore_case: bool, trim: bool) -> str:
    key = raw.strip() if trim else raw
    return key.lower() if ignore_case else key


def _build_lookup(
    mapping: dict[str, Any],
    *,
    ignore_case: bool,
    trim: bool,
) -> dict[str, Any]:
    lookup: dict[str, Any] = {}
    for src, dst in mapping.items():
        norm = _normalize_lookup_key(str(src), ignore_case=ignore_case, trim=trim)
        if norm in lookup and (lookup[norm] != dst or type(lookup[norm]) is not type(dst)):
            raise ValueError(
                f"Ambiguous mapping after normalization for '{src}': "
                f"conflicts between {lookup[norm]!r} and {dst!r}."
            )
        lookup[norm] = dst
    return lookup


def merge_property_value(
    doc: FrontmatterDocument,
    prop_key: str,
    lookup: dict[str, Any],
    *,
    ignore_case: bool = False,
    trim: bool = False,
    flatten_single: bool = False,
) -> str | None:
    """Apply value mapping to `prop_key` on `doc`. Returns summary string if changed."""
    if not doc.has(prop_key):
        return None

    val = doc.get(prop_key)
    if isinstance(val, list):
        new_list: list[Any] = []
        changed = False
        for item in val:
            raw_str = "null" if item is None else str(item)
            norm = _normalize_lookup_key(raw_str, ignore_case=ignore_case, trim=trim)
            if norm in lookup:
                mapped = lookup[norm]
                if mapped != item or type(mapped) is not type(item):
                    changed = True
            else:
                mapped = item
            if mapped is not None and not any(
                existing == mapped and type(existing) is type(mapped)
                for existing in new_list
            ):
                new_list.append(mapped)
            elif mapped is not None and mapped in new_list:
                # Duplicate element removed during list deduplication
                changed = True

        if len(new_list) != len(val):
            changed = True

        if flatten_single and len(new_list) == 1:
            scalar_val = new_list[0]
            if doc.set(prop_key, scalar_val):
                return f"{prop_key}: {val!r} -> {scalar_val!r}"
            return None

        if changed and doc.set(prop_key, new_list):
            return f"{prop_key}: {val!r} -> {new_list!r}"
        return None

    raw_str = "null" if val is None else str(val)
    norm = _normalize_lookup_key(raw_str, ignore_case=ignore_case, trim=trim)
    if norm not in lookup:
        return None

    target_val = lookup[norm]
    if doc.set(prop_key, target_val):
        return f"{prop_key}: {val!r} -> {target_val!r}"
    return None


def _load_mapping(args: argparse.Namespace) -> dict[str, Any]:
    if args.command == "merge":
        return {src: args.target for src in args.sources}
    if args.command == "map":
        if args.spec:
            raw = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        elif args.mapping_json:
            raw = json.loads(args.mapping_json)
        else:
            raise ValueError("map requires either a JSON mapping argument or --spec <file.json>")
        if not isinstance(raw, dict):
            raise ValueError("Mapping must be a JSON object of {source: target} pairs.")
        return raw
    raise ValueError(f"Unsupported mapping command: {args.command}")


def run_operation(args: argparse.Namespace) -> int:
    base_root, search_roots, exclude_dirs = resolve_bulk_scope(args, Path(__file__))

    handled = handle_backup_command(
        args,
        TOOL_NAME,
        base_root,
        "No property-merge backup sessions found.",
    )
    if handled is not None:
        return handled

    targets = find_target_notes(args, base_root, search_roots, exclude_dirs)

    counted = handle_count_command(args, targets, args.property, base_root, search_roots)
    if counted is not None:
        return counted

    mapping = _load_mapping(args)
    lookup = _build_lookup(mapping, ignore_case=args.ignore_case, trim=args.trim)

    def _transform(doc: FrontmatterDocument, _path: Path) -> str | None:
        return merge_property_value(
            doc,
            args.property,
            lookup,
            ignore_case=args.ignore_case,
            trim=args.trim,
            flatten_single=args.flatten_single,
        )

    return run_bulk_note_transform(args, TOOL_NAME, base_root, targets, _transform)


def _add_match_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--ignore-case",
        action="store_true",
        help="Match source values case-insensitively.",
    )
    parser.add_argument(
        "--trim",
        action="store_true",
        help="Strip leading/trailing whitespace before matching source values.",
    )
    parser.add_argument(
        "--flatten-single",
        action="store_true",
        help="Collapse a 1-element list property into a scalar value after merging.",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Count and merge/map frontmatter property values across Obsidian vaults."
    )
    add_common_bulk_arguments(parser, allow_arbitrary_paths=True, include_missing_key=True)
    parser.add_argument(
        "-p",
        "--property",
        default="type",
        help="Frontmatter property name to inspect or merge (default: type).",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    add_count_subcommand(sub)

    p_merge = sub.add_parser(
        "merge",
        help="Merge one or more source property values into a single target value.",
    )
    p_merge.add_argument("target", help="Canonical target property value.")
    p_merge.add_argument("sources", nargs="+", help="One or more source values to replace.")
    _add_match_flags(p_merge)

    p_map = sub.add_parser(
        "map",
        help="Apply a JSON mapping of {old_value: new_value} in a single pass.",
    )
    p_map.add_argument("mapping_json", nargs="?", help="Inline JSON object mapping old -> new values.")
    p_map.add_argument("--spec", help="Path to JSON file containing {old_value: new_value} mapping.")
    _add_match_flags(p_map)

    add_backup_subcommands(sub, "property-merge")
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
