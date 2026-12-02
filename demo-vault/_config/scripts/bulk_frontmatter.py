#!/usr/bin/env python3
"""Bulk frontmatter manipulation for Obsidian vault notes/.

Supports adding, setting, renaming, deleting, copying, casting, value-mapping,
merging fields, and running ordered JSON schema migrations across notes/ with
dry-run previews and SHA-256-verified reversible backups.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

from frontmatter_utils import (
    FrontmatterDocument,
    create_backup_session,
    iter_target_notes,
    list_backup_sessions,
    parse_document,
    parse_scalar,
    record_backup,
    rollback_session,
)
from vault_utils import resolve_vault_root

TOOL_NAME = "frontmatter"


def _parse_value_arg(raw: str, as_json: bool = False) -> Any:
    if as_json:
        return json.loads(raw)
    return parse_scalar(raw)


def _cast_value(val: Any, to_type: str) -> Any:
    if to_type == "list":
        if val is None:
            return []
        if isinstance(val, list):
            return val
        return [val]
    if to_type == "string":
        if val is None:
            return ""
        if isinstance(val, list):
            return ", ".join(str(x) for x in val)
        if isinstance(val, bool):
            return "true" if val else "false"
        return str(val)
    if to_type == "bool":
        if isinstance(val, bool):
            return val
        if isinstance(val, (int, float)):
            return bool(val)
        s = str(val).strip().lower()
        if s in ("true", "1", "yes", "on"):
            return True
        if s in ("false", "0", "no", "off", "", "null", "none"):
            return False
        raise ValueError(f"Cannot cast '{val}' to bool")
    if to_type == "int":
        return int(val)
    if to_type == "float":
        return float(val)
    raise ValueError(f"Unsupported cast type: {to_type}")


def _merge_into_list(
    doc: FrontmatterDocument,
    dst_key: str,
    src_keys: list[str],
    delete_sources: bool = True,
) -> bool:
    changed = False
    existing = doc.get(dst_key)
    if existing is None:
        merged: list[Any] = []
    elif isinstance(existing, list):
        merged = list(existing)
    else:
        merged = [existing]

    for src_k in src_keys:
        if not doc.has(src_k):
            continue
        raw_src = doc.get(src_k)
        items = (
            raw_src
            if isinstance(raw_src, list)
            else ([] if raw_src is None else [raw_src])
        )
        for item in items:
            if item not in merged:
                merged.append(item)
        if delete_sources:
            doc.delete(src_k)
        changed = True

    if changed:
        doc.set(dst_key, merged)
    return changed


def _map_values(
    doc: FrontmatterDocument,
    key: str,
    mapping: dict[str, Any],
    default: Any = None,
    use_default: bool = False,
) -> bool:
    if not doc.has(key):
        return False
    val = doc.get(key)
    if isinstance(val, list):
        new_list: list[Any] = []
        changed = False
        for item in val:
            lookup = str(item)
            if lookup in mapping:
                mapped = mapping[lookup]
                changed = True
            elif use_default:
                mapped = default
                changed = True
            else:
                mapped = item
            if mapped is not None and mapped not in new_list:
                new_list.append(mapped)
        if changed:
            doc.set(key, new_list)
        return changed

    lookup = "null" if val is None else str(val)
    if lookup in mapping:
        return doc.set(key, mapping[lookup])
    if use_default:
        return doc.set(key, default)
    return False


def apply_step(doc: FrontmatterDocument, step: dict[str, Any]) -> bool:
    """Apply a single structured migration step to a FrontmatterDocument."""
    op = step["op"]
    changed = False

    if op == "add":
        changed = doc.add(step["key"], step.get("value"), overwrite=bool(step.get("overwrite", False)))
    elif op == "set":
        if step.get("if_exists") and not doc.has(step["key"]):
            return False
        if step.get("only_empty") and doc.get(step["key"]) not in (None, "", []):
            return False
        changed = doc.set(step["key"], step.get("value"))
    elif op == "rename":
        changed = doc.rename(step["old_key"], step["new_key"], overwrite=bool(step.get("overwrite", False)))
    elif op == "delete":
        keys = step.get("keys") or ([step["key"]] if "key" in step else [])
        for k in keys:
            if doc.delete(k):
                changed = True
    elif op == "copy":
        changed = doc.copy(step["src_key"], step["dst_key"], overwrite=bool(step.get("overwrite", False)))
    elif op == "cast":
        key = step["key"]
        if doc.has(key):
            new_val = _cast_value(doc.get(key), step["to_type"])
            changed = doc.set(key, new_val, force_normalize=True)
    elif op == "map_values":
        changed = _map_values(
            doc,
            step["key"],
            step["mapping"],
            default=step.get("default"),
            use_default="default" in step,
        )
    elif op == "merge_fields":
        changed = _merge_into_list(
            doc,
            step["dst_key"],
            step["src_keys"],
            delete_sources=bool(step.get("delete_sources", True)),
        )
    else:
        raise ValueError(f"Unknown migration op: '{op}'")

    return changed


def expand_migration_spec(raw_spec: Any) -> list[dict[str, Any]]:
    """Normalize either an ordered list of step dicts or a shorthand dict spec."""
    if isinstance(raw_spec, list):
        return raw_spec

    if isinstance(raw_spec, dict):
        if "steps" in raw_spec and isinstance(raw_spec["steps"], list):
            return raw_spec["steps"]

        steps: list[dict[str, Any]] = []
        for old_k, new_k in raw_spec.get("rename", {}).items():
            steps.append({"op": "rename", "old_key": old_k, "new_key": new_k})
        for src_k, dst_k in raw_spec.get("copy", {}).items():
            steps.append({"op": "copy", "src_key": src_k, "dst_key": dst_k})
        for dst_k, src_list in raw_spec.get("merge_fields", {}).items():
            srcs = src_list if isinstance(src_list, list) else [src_list]
            steps.append({"op": "merge_fields", "dst_key": dst_k, "src_keys": srcs, "delete_sources": True})
        for k, mapping in raw_spec.get("map_values", {}).items():
            steps.append({"op": "map_values", "key": k, "mapping": mapping})
        for k, to_type in raw_spec.get("cast", {}).items():
            steps.append({"op": "cast", "key": k, "to_type": to_type})
        for k, val in raw_spec.get("add", {}).items():
            steps.append({"op": "add", "key": k, "value": val})
        for k, val in raw_spec.get("set", {}).items():
            steps.append({"op": "set", "key": k, "value": val})
        if raw_spec.get("delete"):
            steps.append({"op": "delete", "keys": list(raw_spec["delete"])})
        return steps

    raise ValueError("Migration spec must be a JSON object or list of step objects.")


def run_operation(args: argparse.Namespace) -> int:
    vault_root = resolve_vault_root(args.vault, Path(__file__))
    backup_dir = Path(args.backup_dir) if args.backup_dir else None

    if args.command == "list-backups":
        sessions = list_backup_sessions(vault_root, TOOL_NAME, backup_dir=backup_dir)
        if args.json:
            print(json.dumps(sessions, indent=2))
        elif not sessions:
            print("No frontmatter backup sessions found.")
        else:
            for s in sessions:
                status = "rolled_back" if s.get("rolled_back") else "active"
                print(
                    f"{s['session_id']}  op={s['command']}  files={len(s.get('files', []))}  status={status}"
                )
        return 0

    if args.command == "rollback":
        backup_arg = Path(args.backup) if args.backup else None
        session_dir, restored = rollback_session(
            vault_root,
            TOOL_NAME,
            backup_path=backup_arg,
            backup_dir=backup_dir,
            force=args.force,
        )
        print(f"Rolled back {len(restored)} file(s) from {session_dir}.")
        if args.verbose:
            for p in restored:
                print(f"  restored: {p.relative_to(vault_root)}")
        return 0

    targets = iter_target_notes(
        vault_root,
        glob_pattern=args.glob,
        note_type=args.type,
        where_clauses=args.where,
        has_keys=args.has_key,
        missing_keys=args.missing_key,
        has_tags=args.has_tag,
        explicit_files=args.files,
    )

    steps: list[dict[str, Any]] = []
    if args.command == "add":
        steps = [
            {
                "op": "add",
                "key": args.key,
                "value": _parse_value_arg(args.value, args.json),
                "overwrite": args.overwrite,
            }
        ]
    elif args.command == "set":
        steps = [
            {
                "op": "set",
                "key": args.key,
                "value": _parse_value_arg(args.value, args.json),
                "if_exists": args.if_exists,
                "only_empty": args.only_empty,
            }
        ]
    elif args.command == "rename":
        steps = [
            {
                "op": "rename",
                "old_key": args.old_key,
                "new_key": args.new_key,
                "overwrite": args.overwrite,
            }
        ]
    elif args.command == "delete":
        steps = [{"op": "delete", "keys": args.keys}]
    elif args.command == "copy":
        steps = [
            {
                "op": "copy",
                "src_key": args.src_key,
                "dst_key": args.dst_key,
                "overwrite": args.overwrite,
            }
        ]
    elif args.command == "cast":
        steps = [{"op": "cast", "key": args.key, "to_type": args.to_type}]
    elif args.command == "map-values":
        mapping = json.loads(args.mapping_json)
        step: dict[str, Any] = {"op": "map_values", "key": args.key, "mapping": mapping}
        if args.default is not None:
            step["default"] = _parse_value_arg(args.default, args.json)
        steps = [step]
    elif args.command == "merge-fields":
        steps = [
            {
                "op": "merge_fields",
                "dst_key": args.dst_key,
                "src_keys": args.src_keys,
                "delete_sources": not args.keep_sources,
            }
        ]
    elif args.command == "migrate":
        if args.spec_json:
            raw_spec = json.loads(args.spec_json)
        elif args.spec:
            raw_spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        else:
            raise ValueError("migrate requires either a spec file path or --spec-json")
        steps = expand_migration_spec(raw_spec)

    session_dir: Path | None = None
    modified_count = 0

    for path in targets:
        original_bytes = path.read_bytes()
        original_text = original_bytes.decode("utf-8")
        doc = parse_document(original_text)

        any_step_changed = False
        for step in steps:
            if apply_step(doc, step):
                any_step_changed = True

        new_text = doc.render()
        new_bytes = new_text.encode("utf-8")
        if not any_step_changed and new_bytes == original_bytes:
            continue
        if new_bytes == original_bytes:
            continue

        modified_count += 1
        rel = path.relative_to(vault_root)
        if args.dry_run:
            print(f"[dry-run] would update {rel}")
        else:
            if session_dir is None:
                session_dir = create_backup_session(
                    vault_root,
                    TOOL_NAME,
                    args.command,
                    argv=sys.argv[1:],
                    backup_dir=backup_dir,
                )
            record_backup(session_dir, vault_root, path, original_bytes, new_bytes)
            path.write_bytes(new_bytes)
            if args.verbose:
                print(f"updated {rel}")

    if args.dry_run:
        print(f"[dry-run] {modified_count} file(s) would be updated.")
    elif session_dir is not None:
        print(f"Updated {modified_count} file(s). Backup saved to: {session_dir}")
    else:
        print("No files needed updates.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Bulk frontmatter manipulation for Obsidian vault notes/."
    )
    parser.add_argument("--vault", help="Explicit path to vault root.")
    parser.add_argument("--backup-dir", help="Custom backup root directory (defaults to <vault>/.backups).")
    parser.add_argument("--type", help="Filter notes by frontmatter 'type'.")
    parser.add_argument("--glob", default="**/*.md", help="Glob pattern inside notes/ (default: **/*.md).")
    parser.add_argument("--where", action="append", help="Filter by key=value or key!=value (repeatable).")
    parser.add_argument("--has-key", action="append", help="Filter notes that have this key (repeatable).")
    parser.add_argument("--missing-key", action="append", help="Filter notes missing this key (repeatable).")
    parser.add_argument("--has-tag", action="append", help="Filter notes containing this tag (repeatable).")
    parser.add_argument("--files", action="append", help="Explicit note path inside notes/ (repeatable).")
    parser.add_argument("-n", "--dry-run", action="store_true", help="Preview changes without modifying files.")
    parser.add_argument("-v", "--verbose", action="store_true", help="Print each updated/restored file.")

    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Add a frontmatter key if missing.")
    p_add.add_argument("key")
    p_add.add_argument("value")
    p_add.add_argument("--json", action="store_true", help="Parse value as JSON.")
    p_add.add_argument("--overwrite", action="store_true", help="Overwrite if key already exists.")

    p_set = sub.add_parser("set", help="Set a frontmatter key to a value.")
    p_set.add_argument("key")
    p_set.add_argument("value")
    p_set.add_argument("--json", action="store_true", help="Parse value as JSON.")
    p_set.add_argument("--if-exists", action="store_true", help="Only update if key already exists.")
    p_set.add_argument("--only-empty", action="store_true", help="Only set if existing value is empty/null.")

    p_ren = sub.add_parser("rename", help="Rename a frontmatter key.")
    p_ren.add_argument("old_key")
    p_ren.add_argument("new_key")
    p_ren.add_argument("--overwrite", action="store_true", help="Overwrite new_key if it already exists.")

    p_del = sub.add_parser("delete", help="Delete one or more frontmatter keys.")
    p_del.add_argument("keys", nargs="+")

    p_cp = sub.add_parser("copy", help="Copy a frontmatter key to another key.")
    p_cp.add_argument("src_key")
    p_cp.add_argument("dst_key")
    p_cp.add_argument("--overwrite", action="store_true", help="Overwrite dst_key if it already exists.")

    p_cast = sub.add_parser("cast", help="Convert a key's value type.")
    p_cast.add_argument("key")
    p_cast.add_argument("to_type", choices=["list", "string", "bool", "int", "float"])

    p_map = sub.add_parser("map-values", help="Map values of a frontmatter key using a JSON dict.")
    p_map.add_argument("key")
    p_map.add_argument("mapping_json", help="JSON object mapping old values to new values.")
    p_map.add_argument("--default", help="Fallback value when current value is not in mapping.")
    p_map.add_argument("--json", action="store_true", help="Parse --default as JSON.")

    p_merge = sub.add_parser("merge-fields", help="Merge one or more fields into a deduplicated list field.")
    p_merge.add_argument("dst_key")
    p_merge.add_argument("src_keys", nargs="+")
    p_merge.add_argument("--keep-sources", action="store_true", help="Keep source keys instead of deleting them.")

    p_mig = sub.add_parser("migrate", help="Run an ordered JSON schema migration spec.")
    p_mig.add_argument("spec", nargs="?", help="Path to JSON migration spec file.")
    p_mig.add_argument("--spec-json", help="Inline JSON migration spec.")

    p_rb = sub.add_parser("rollback", help="Restore files from a backup session.")
    p_rb.add_argument("--backup", help="Backup session directory or ID (defaults to latest active).")
    p_rb.add_argument("--force", action="store_true", help="Restore even if files were modified post-backup.")

    p_lb = sub.add_parser("list-backups", help="List available frontmatter backup sessions.")
    p_lb.add_argument("--json", action="store_true", help="Output sessions as JSON.")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    sys.exit(run_operation(args))


if __name__ == "__main__":
    main()
