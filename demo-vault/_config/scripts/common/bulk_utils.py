"""Shared CLI, scope resolution, property auditing, and safe bulk-execution helpers."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from typing import Any, Callable

from common.frontmatter_utils import (
    FrontmatterDocument,
    create_backup_session,
    format_scalar,
    iter_target_notes,
    list_backup_sessions,
    parse_document,
    record_backup,
    rollback_session,
)
from common.vault_utils import resolve_vault_root

DEFAULT_EXCLUDE_DIRS: frozenset[str] = frozenset(
    {"_config", ".obsidian", ".backups", ".git", ".trash"}
)


def add_common_bulk_arguments(
    parser: argparse.ArgumentParser,
    *,
    allow_arbitrary_paths: bool = True,
    include_missing_key: bool = True,
) -> None:
    """Register standard vault, filtering, preview, and path-scope flags."""
    parser.add_argument("--vault", help="Explicit path to vault root.")
    parser.add_argument(
        "--backup-dir",
        help="Custom backup root directory (defaults to <vault>/.backups).",
    )
    if allow_arbitrary_paths:
        parser.add_argument(
            "--path",
            action="append",
            help="Explicit directory or note file to scan (repeatable; works outside notes/).",
        )
        parser.add_argument(
            "--all-vault",
            action="store_true",
            help="Scan all markdown files in vault root, excluding _config/.obsidian/.backups/.git.",
        )
    parser.add_argument("--type", help="Filter notes by frontmatter 'type'.")
    parser.add_argument(
        "--glob",
        default="**/*.md",
        help="Glob pattern inside target directory (default: **/*.md).",
    )
    parser.add_argument(
        "--where",
        action="append",
        help="Filter by key=value or key!=value (repeatable).",
    )
    parser.add_argument(
        "--has-key",
        action="append",
        help="Filter notes that have this key (repeatable).",
    )
    if include_missing_key:
        parser.add_argument(
            "--missing-key",
            action="append",
            help="Filter notes missing this key (repeatable).",
        )
    parser.add_argument(
        "--has-tag",
        action="append",
        help="Filter notes containing this tag (repeatable).",
    )
    parser.add_argument(
        "--files",
        action="append",
        help="Explicit note path inside target directory (repeatable).",
    )
    parser.add_argument(
        "-n",
        "--dry-run",
        action="store_true",
        help="Preview changes without modifying files.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print each updated/restored file.",
    )


def add_backup_subcommands(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
    tool_label: str,
) -> None:
    """Register standardized rollback and list-backups subcommands."""
    p_rb = subparsers.add_parser(
        "rollback",
        help=f"Restore files from a {tool_label} backup session.",
    )
    p_rb.add_argument(
        "--backup",
        help="Backup session directory or ID (defaults to latest active).",
    )
    p_rb.add_argument(
        "--force",
        action="store_true",
        help="Restore even if files were modified post-backup.",
    )

    p_lb = subparsers.add_parser(
        "list-backups",
        help=f"List available {tool_label} backup sessions.",
    )
    p_lb.add_argument(
        "--json",
        action="store_true",
        help="Output sessions as JSON.",
    )


def add_count_subcommand(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    """Register standardized count (alias: list) property-auditing subcommand."""
    p_count = subparsers.add_parser(
        "count",
        aliases=["list"],
        help="Count entries for each value of the target property.",
    )
    p_count.add_argument(
        "--by-path",
        action="store_true",
        help="Break down counts by source folder / --path root.",
    )
    p_count.add_argument(
        "--show-files",
        action="store_true",
        help="List matching note paths under each property value.",
    )
    p_count.add_argument(
        "--json",
        action="store_true",
        help="Output audit report as JSON.",
    )


def handle_count_command(
    args: argparse.Namespace,
    targets: list[Path],
    prop_key: str,
    base_root: Path,
    search_roots: list[Path] | None = None,
) -> int | None:
    """Execute count/list if requested; otherwise return None."""
    if args.command not in ("count", "list"):
        return None
    report = collect_property_counts(
        targets,
        prop_key,
        base_root,
        search_roots=search_roots,
        include_files=args.show_files,
        by_path=args.by_path,
    )
    print_property_counts(report, as_json=args.json, show_files=args.show_files)
    return 0


def _resolve_explicit_vault_if_set(
    vault_arg: str | None,
    script_path: Path,
) -> Path | None:
    if vault_arg:
        return resolve_vault_root(vault_arg, script_path, require_notes=False)
    import os

    if os.environ.get("OBSIDIAN_VAULT_PATH"):
        return resolve_vault_root(None, script_path, require_notes=False)
    return None


def resolve_bulk_scope(
    args: argparse.Namespace,
    script_path: Path,
) -> tuple[Path, list[Path] | None, set[str] | None]:
    """Resolve (backup_base_root, search_roots, exclude_dirs) from CLI arguments."""
    raw_paths: list[str] | None = getattr(args, "path", None)
    all_vault: bool = bool(getattr(args, "all_vault", False))

    if raw_paths and all_vault:
        raise ValueError("Cannot combine --path and --all-vault.")

    if raw_paths:
        explicit_vault = _resolve_explicit_vault_if_set(args.vault, script_path)
        search_roots: list[Path] = []
        for raw_p in raw_paths:
            p = Path(raw_p).expanduser()
            if not p.is_absolute() and explicit_vault is not None:
                cand = (explicit_vault / p).resolve()
                resolved = cand if cand.exists() else p.resolve()
            else:
                resolved = p.resolve()
            if not resolved.exists():
                raise FileNotFoundError(f"Search path not found: {resolved}")
            search_roots.append(resolved)

        if explicit_vault is not None:
            base_root = explicit_vault
        else:
            first = search_roots[0]
            base_root = first if first.is_dir() else first.parent
        return base_root, search_roots, set(DEFAULT_EXCLUDE_DIRS)

    if all_vault:
        base_root = resolve_vault_root(args.vault, script_path, require_notes=False)
        return base_root, [base_root], set(DEFAULT_EXCLUDE_DIRS)

    base_root = resolve_vault_root(args.vault, script_path, require_notes=True)
    return base_root, None, None


def find_target_notes(
    args: argparse.Namespace,
    base_root: Path,
    search_roots: list[Path] | None = None,
    exclude_dirs: set[str] | None = None,
) -> list[Path]:
    """Collect matching markdown notes using standard frontmatter/path filters."""
    return iter_target_notes(
        base_root,
        glob_pattern=args.glob,
        note_type=args.type,
        where_clauses=args.where,
        has_keys=getattr(args, "has_key", None),
        missing_keys=getattr(args, "missing_key", None),
        has_tags=args.has_tag,
        explicit_files=args.files,
        search_roots=search_roots,
        exclude_dirs=exclude_dirs,
    )


def format_display_path(path: Path, base_root: Path) -> str:
    """Format a path relative to base_root when inside it, else full path."""
    path_res = path.resolve()
    base_res = base_root.resolve()
    if path_res.is_relative_to(base_res):
        return str(path_res.relative_to(base_res))
    return str(path_res)


def handle_backup_command(
    args: argparse.Namespace,
    tool_name: str,
    base_root: Path,
    empty_message: str,
) -> int | None:
    """Execute list-backups or rollback if requested; otherwise return None."""
    backup_dir = Path(args.backup_dir) if args.backup_dir else None

    if args.command == "list-backups":
        sessions = list_backup_sessions(base_root, tool_name, backup_dir=backup_dir)
        if args.json:
            print(json.dumps(sessions, indent=2))
        elif not sessions:
            print(empty_message)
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
            base_root,
            tool_name,
            backup_path=backup_arg,
            backup_dir=backup_dir,
            force=args.force,
        )
        print(f"Rolled back {len(restored)} file(s) from {session_dir}.")
        if args.verbose:
            for p in restored:
                print(f"  restored: {format_display_path(p, base_root)}")
        return 0

    return None


def run_bulk_note_transform(
    args: argparse.Namespace,
    tool_name: str,
    base_root: Path,
    targets: list[Path],
    transform_fn: Callable[[FrontmatterDocument, Path], str | bool | None],
) -> int:
    """Apply transform_fn across targets with dry-run previews and SHA-256 backups."""
    backup_dir = Path(args.backup_dir) if args.backup_dir else None
    session_dir: Path | None = None
    modified_count = 0

    for path in targets:
        original_bytes = path.read_bytes()
        original_text = original_bytes.decode("utf-8")
        doc = parse_document(original_text)

        result = transform_fn(doc, path)
        changed = bool(result)
        detail = result if isinstance(result, str) else ""

        new_bytes = doc.render().encode("utf-8")
        if not changed and new_bytes == original_bytes:
            continue
        if new_bytes == original_bytes:
            continue

        modified_count += 1
        rel_display = format_display_path(path, base_root)
        suffix = f" ({detail})" if detail else ""
        if args.dry_run:
            print(f"[dry-run] would update {rel_display}{suffix}")
        else:
            if session_dir is None:
                session_dir = create_backup_session(
                    base_root,
                    tool_name,
                    args.command,
                    argv=sys.argv[1:],
                    backup_dir=backup_dir,
                )
            record_backup(session_dir, base_root, path, original_bytes, new_bytes)
            path.write_bytes(new_bytes)
            if args.verbose:
                print(f"updated {rel_display}{suffix}")

    if args.dry_run:
        print(f"[dry-run] {modified_count} file(s) would be updated.")
    elif session_dir is not None:
        print(f"Updated {modified_count} file(s). Backup saved to: {session_dir}")
    else:
        print("No files needed updates.")
    return 0


def _bucket_label(
    path: Path,
    base_root: Path,
    search_roots: list[Path] | None,
) -> str:
    path_res = path.resolve()
    if search_roots and len(search_roots) > 1:
        for root in search_roots:
            root_res = root.resolve()
            if path_res == root_res or path_res.is_relative_to(root_res):
                return str(root_res)
    elif search_roots and len(search_roots) == 1:
        root_res = search_roots[0].resolve()
        if root_res.is_dir() and path_res.is_relative_to(root_res):
            parts = path_res.relative_to(root_res).parts
            return parts[0] if len(parts) > 1 else "(root)"
    else:
        notes_dir = (base_root / "notes").resolve()
        if path_res.is_relative_to(notes_dir):
            parts = path_res.relative_to(notes_dir).parts
            return parts[0] if len(parts) > 1 else "(root)"
    return format_display_path(path_res.parent, base_root)


def _format_audit_label(value: Any) -> str:
    """Format a scalar property value while keeping bool/number/string distinct."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        # Distinguish numeric/bool strings from native YAML scalars using quotes
        low = value.strip().lower()
        if low in ("true", "false", "null", "~"):
            return f'"{value}"'
        try:
            float(value.strip())
            return f'"{value}"'
        except ValueError:
            pass
        return value
    return format_scalar(value)


def collect_property_counts(
    targets: list[Path],
    prop_key: str,
    base_root: Path,
    *,
    search_roots: list[Path] | None = None,
    include_files: bool = False,
    by_path: bool = False,
) -> dict[str, Any]:
    """Audit and count occurrences of each value for `prop_key` across targets."""
    counts: Counter[str] = Counter()
    missing_count = 0
    empty_count = 0
    files_by_value: dict[str, list[str]] = defaultdict(list)
    by_path_counts: dict[str, Counter[str]] = defaultdict(Counter)

    for path in targets:
        doc = parse_document(path.read_text(encoding="utf-8"))
        display_path = format_display_path(path, base_root)
        bucket = _bucket_label(path, base_root, search_roots) if by_path else ""

        if not doc.has(prop_key):
            missing_count += 1
            if include_files:
                files_by_value["(missing)"].append(display_path)
            if by_path:
                by_path_counts[bucket]["(missing)"] += 1
            continue

        raw = doc.get(prop_key)
        if raw is None or raw == "" or raw == []:
            empty_count += 1
            if include_files:
                files_by_value["(empty)"].append(display_path)
            if by_path:
                by_path_counts[bucket]["(empty)"] += 1
            continue

        if isinstance(raw, list):
            seen_labels: list[str] = []
            for item in raw:
                if item is None or item == "":
                    continue
                lbl = _format_audit_label(item)
                if lbl not in seen_labels:
                    seen_labels.append(lbl)
            if not seen_labels:
                empty_count += 1
                if include_files:
                    files_by_value["(empty)"].append(display_path)
                if by_path:
                    by_path_counts[bucket]["(empty)"] += 1
                continue
            for lbl in seen_labels:
                counts[lbl] += 1
                if include_files:
                    files_by_value[lbl].append(display_path)
                if by_path:
                    by_path_counts[bucket][lbl] += 1
        else:
            lbl = _format_audit_label(raw)
            counts[lbl] += 1
            if include_files:
                files_by_value[lbl].append(display_path)
            if by_path:
                by_path_counts[bucket][lbl] += 1

    ordered = dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0].lower())))
    report: dict[str, Any] = {
        "property": prop_key,
        "total_notes": len(targets),
        "notes_with_property": len(targets) - missing_count,
        "missing": missing_count,
        "empty": empty_count,
        "counts": ordered,
    }
    if include_files:
        report["files"] = {k: files_by_value[k] for k in ordered}
        if missing_count:
            report["files"]["(missing)"] = files_by_value["(missing)"]
        if empty_count:
            report["files"]["(empty)"] = files_by_value["(empty)"]
    if by_path:
        report["by_path"] = {
            b: dict(sorted(c.items(), key=lambda kv: (-kv[1], kv[0].lower())))
            for b, c in sorted(by_path_counts.items())
        }
    return report


def print_property_counts(
    report: dict[str, Any],
    *,
    as_json: bool = False,
    show_files: bool = False,
) -> None:
    """Render a property count audit report as JSON or human-readable table."""
    if as_json:
        print(json.dumps(report, indent=2))
        return

    total = report["total_notes"]
    prop = report["property"]
    counts: dict[str, int] = report["counts"]
    missing = report["missing"]
    empty = report["empty"]
    files_map: dict[str, list[str]] = report.get("files", {})

    print(f"Property '{prop}' across {total} note(s):")
    if not counts and not missing and not empty:
        print("  (no notes matched)")
        return

    for label, count in counts.items():
        pct = (count / total * 100.0) if total else 0.0
        print(f"  {label}\t{count} ({pct:.1f}%)")
        if show_files:
            for fp in files_map.get(label, []):
                print(f"    - {fp}")

    if empty:
        pct = (empty / total * 100.0) if total else 0.0
        print(f"  (empty)\t{empty} ({pct:.1f}%)")
        if show_files:
            for fp in files_map.get("(empty)", []):
                print(f"    - {fp}")

    if missing:
        pct = (missing / total * 100.0) if total else 0.0
        print(f"  (missing)\t{missing} ({pct:.1f}%)")
        if show_files:
            for fp in files_map.get("(missing)", []):
                print(f"    - {fp}")

    if "by_path" in report:
        print("\nBreakdown by path:")
        for bucket, bucket_counts in report["by_path"].items():
            print(f"  [{bucket}]")
            for label, count in bucket_counts.items():
                print(f"    {label}\t{count}")
