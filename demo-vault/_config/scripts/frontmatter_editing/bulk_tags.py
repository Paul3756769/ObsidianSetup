#!/usr/bin/env python3
"""Bulk tag editing for Obsidian vault notes/.

Supports renaming, merging, adding, removing, normalizing, and auditing tags
across YAML frontmatter (`tags`) and inline `#tags` in markdown bodies, with
dry-run previews and SHA-256-verified reversible backups.
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from common.bulk_utils import (
    add_backup_subcommands,
    add_common_bulk_arguments,
    find_target_notes,
    handle_backup_command,
    resolve_bulk_scope,
    run_bulk_note_transform,
)
from common.frontmatter_utils import FrontmatterDocument, parse_document

TOOL_NAME = "tags"

INLINE_TAG_RE = re.compile(r"(?<![\w/])#([A-Za-z][A-Za-z0-9_/-]*|[0-9]+[A-Za-z_/-][A-Za-z0-9_/-]*)")
FENCED_CODE_RE = re.compile(r"```[\s\S]*?```", re.MULTILINE)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
MARKDOWN_LINK_URL_RE = re.compile(r"\]\([^)\n]+\)")
RAW_URL_RE = re.compile(r"https?://[^\s)>]+")


def normalize_tag_name(tag: str) -> str:
    return tag.strip().lstrip("#")


def _extract_fm_tags(doc: FrontmatterDocument) -> list[str]:
    raw = doc.get("tags")
    if raw is None:
        return []
    if isinstance(raw, list):
        return [normalize_tag_name(str(t)) for t in raw if str(t).strip()]
    s = normalize_tag_name(str(raw))
    return [s] if s else []


def _extract_inline_tags(body: str) -> list[str]:
    masked, _ = _mask_non_tag_regions(body)
    return [m.group(1) for m in INLINE_TAG_RE.finditer(masked)]


def _mask_non_tag_regions(body: str) -> tuple[str, list[str]]:
    stashed: list[str] = []

    def _stash(match: re.Match[str]) -> str:
        idx = len(stashed)
        stashed.append(match.group(0))
        return f"\x00STASH_{idx}\x00"

    masked = FENCED_CODE_RE.sub(_stash, body)
    masked = INLINE_CODE_RE.sub(_stash, masked)
    masked = MARKDOWN_LINK_URL_RE.sub(_stash, masked)
    masked = RAW_URL_RE.sub(_stash, masked)
    return masked, stashed


def _restore_masked(text: str, stashed: list[str]) -> str:
    for idx, original in enumerate(stashed):
        text = text.replace(f"\x00STASH_{idx}\x00", original)
    return text


def _map_tag(
    tag: str,
    mapping: dict[str, str],
    prefix: bool = False,
    lowercase: bool = False,
) -> str:
    out = tag
    if out in mapping:
        out = mapping[out]
    elif prefix:
        for old_t, new_t in mapping.items():
            if out.startswith(old_t + "/"):
                out = new_t + out[len(old_t) :]
                break
    if lowercase:
        out = out.lower()
    return out


def _should_remove_tag(tag: str, remove_tags: set[str], prefix: bool = False) -> bool:
    if tag in remove_tags:
        return True
    if prefix:
        for rem in remove_tags:
            if tag.startswith(rem + "/"):
                return True
    return False


def transform_inline_tags(
    body: str,
    mapping: dict[str, str],
    prefix: bool = False,
    remove_tags: set[str] | None = None,
    lowercase: bool = False,
) -> str:
    """Rename, merge, normalize, or remove inline #tags outside code and URLs."""
    masked, stashed = _mask_non_tag_regions(body)

    def _sub(match: re.Match[str]) -> str:
        tag = match.group(1)
        if remove_tags and _should_remove_tag(tag, remove_tags, prefix=prefix):
            return ""
        new_tag = _map_tag(tag, mapping, prefix=prefix, lowercase=lowercase)
        return f"#{new_tag}"

    updated = INLINE_TAG_RE.sub(_sub, masked)
    if remove_tags:
        # Clean up duplicate spaces left by inline tag removal without collapsing newlines
        updated = re.sub(r"[ \t]{2,}", " ", updated)
        updated = re.sub(r"[ \t]+(\r?\n)", r"\1", updated)
    return _restore_masked(updated, stashed)


def transform_frontmatter_tags(
    doc: FrontmatterDocument,
    mapping: dict[str, str],
    prefix: bool = False,
    add_tags: list[str] | None = None,
    remove_tags: set[str] | None = None,
    lowercase: bool = False,
    dedupe: bool = True,
    sort_tags: bool = False,
) -> bool:
    """Update frontmatter tags list in-place. Returns True if modified."""
    has_key = doc.has("tags")
    raw = doc.get("tags")
    orig_list = _extract_fm_tags(doc)

    new_list: list[str] = []
    for tag in orig_list:
        if remove_tags and _should_remove_tag(tag, remove_tags, prefix=prefix):
            continue
        mapped = _map_tag(tag, mapping, prefix=prefix, lowercase=lowercase)
        if not dedupe or mapped not in new_list:
            new_list.append(mapped)

    if add_tags:
        for tag in add_tags:
            norm = normalize_tag_name(tag)
            if lowercase:
                norm = norm.lower()
            if norm and (not dedupe or norm not in new_list):
                new_list.append(norm)

    if sort_tags:
        new_list.sort(key=str.lower)

    if not has_key and not new_list:
        return False

    # Preserve unchanged list or scalar representation if nothing actually changed
    if isinstance(raw, list) and new_list == orig_list:
        return False
    if raw is None and not new_list and not add_tags and not remove_tags and not mapping:
        return False
    if isinstance(raw, str) and new_list == orig_list and not mapping and not add_tags and not remove_tags and not lowercase and not sort_tags:
        return False

    if new_list != orig_list or (add_tags and not has_key and len(new_list) > 0) or (has_key and not isinstance(raw, list) and new_list):
        doc.set("tags", new_list)
        return True
    return False


def run_tag_operation(args: argparse.Namespace) -> int:
    base_root, search_roots, exclude_dirs = resolve_bulk_scope(args, Path(__file__))

    handled = handle_backup_command(
        args,
        TOOL_NAME,
        base_root,
        "No tag backup sessions found.",
    )
    if handled is not None:
        return handled

    targets = find_target_notes(args, base_root, search_roots, exclude_dirs)

    if args.command == "list":
        counts: Counter[str] = Counter()
        for path in targets:
            doc = parse_document(path.read_text(encoding="utf-8"))
            file_tags = set(_extract_fm_tags(doc))
            if not args.frontmatter_only:
                file_tags.update(_extract_inline_tags(doc.body))
            for t in file_tags:
                counts[t] += 1
        ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0].lower()))
        if args.json:
            print(json.dumps(dict(ordered), indent=2))
        elif not ordered:
            print("No tags found.")
        else:
            for tag, count in ordered:
                print(f"{tag}\t{count}")
        return 0

    mapping: dict[str, str] = {}
    add_tags: list[str] = []
    remove_tags: set[str] = set()
    prefix = getattr(args, "prefix", False)
    lowercase = getattr(args, "lowercase", False)
    sort_tags = getattr(args, "sort", False)
    dedupe = True

    if args.command == "rename":
        mapping[normalize_tag_name(args.old_tag)] = normalize_tag_name(args.new_tag)
    elif args.command == "merge":
        target = normalize_tag_name(args.target)
        for src in args.sources:
            mapping[normalize_tag_name(src)] = target
    elif args.command == "add":
        add_tags = [normalize_tag_name(t) for t in args.tags]
    elif args.command == "remove":
        remove_tags = {normalize_tag_name(t) for t in args.tags}
    elif args.command == "normalize":
        dedupe = True

    def _transform(doc: FrontmatterDocument, _path: Path) -> bool:
        fm_changed = False
        if not args.inline_only:
            fm_changed = transform_frontmatter_tags(
                doc,
                mapping=mapping,
                prefix=prefix,
                add_tags=add_tags or None,
                remove_tags=remove_tags or None,
                lowercase=lowercase,
                dedupe=dedupe,
                sort_tags=sort_tags,
            )

        body_changed = False
        if not args.frontmatter_only and (mapping or remove_tags or lowercase):
            new_body = transform_inline_tags(
                doc.body,
                mapping=mapping,
                prefix=prefix,
                remove_tags=remove_tags or None,
                lowercase=lowercase,
            )
            if new_body != doc.body:
                doc.body = new_body
                body_changed = True

        return fm_changed or body_changed

    return run_bulk_note_transform(args, TOOL_NAME, base_root, targets, _transform)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Bulk tag editing for Obsidian vault notes/."
    )
    add_common_bulk_arguments(parser, allow_arbitrary_paths=False, include_missing_key=False)
    parser.add_argument("--frontmatter-only", action="store_true", help="Only inspect/edit YAML frontmatter tags.")
    parser.add_argument("--inline-only", action="store_true", help="Only edit inline #tags in markdown bodies.")

    sub = parser.add_subparsers(dest="command", required=True)

    p_ren = sub.add_parser("rename", help="Rename a tag across frontmatter and inline body.")
    p_ren.add_argument("old_tag")
    p_ren.add_argument("new_tag")
    p_ren.add_argument("--prefix", action="store_true", help="Also rename nested subtags (old_tag/*).")

    p_merge = sub.add_parser("merge", help="Merge one or more source tags into a target tag.")
    p_merge.add_argument("target", help="Target tag name.")
    p_merge.add_argument("sources", nargs="+", help="Source tag(s) to merge into target.")
    p_merge.add_argument("--prefix", action="store_true", help="Also merge nested subtags (source/*).")

    p_add = sub.add_parser("add", help="Add one or more tags to matching notes' frontmatter.")
    p_add.add_argument("tags", nargs="+")

    p_rem = sub.add_parser("remove", help="Remove one or more tags from notes.")
    p_rem.add_argument("tags", nargs="+")
    p_rem.add_argument("--prefix", action="store_true", help="Also remove nested subtags (tag/*).")

    p_norm = sub.add_parser("normalize", help="Deduplicate and optionally lowercase/sort tags.")
    p_norm.add_argument("--lowercase", action="store_true", help="Lowercase all tags.")
    p_norm.add_argument("--sort", action="store_true", help="Sort frontmatter tags alphabetically.")

    p_list = sub.add_parser("list", help="List all tags and note counts across matching notes.")
    p_list.add_argument("--json", action="store_true", help="Output tag counts as JSON.")

    add_backup_subcommands(sub, "tag")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    sys.exit(run_tag_operation(args))


if __name__ == "__main__":
    main()
