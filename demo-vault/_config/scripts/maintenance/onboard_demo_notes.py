#!/usr/bin/env python3
"""Onboard a vault with curated demo notes and optional local Obsidian bootstrap.

Populates ``notes/`` with realistic journal entries (``type: entry``) and
fleeting notes (``type: note``) across multiple recent days so all views,
tag pills, and flag toggles work out of the box on a fresh clone.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import shutil
import sys

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from common.frontmatter_utils import format_scalar
from common.vault_utils import resolve_vault_root


@dataclass(frozen=True)
class DemoNoteSpec:
    days_ago: int
    hhmmss: str
    note_type: str
    title: str
    tags: tuple[str, ...]
    active: bool
    priority: bool
    sensible: bool
    body: str


DEMO_SPECS: tuple[DemoNoteSpec, ...] = (
    DemoNoteSpec(
        days_ago=2,
        hhmmss="091500",
        note_type="entry",
        title="",
        tags=("work/planning", "workflow"),
        active=True,
        priority=False,
        sensible=False,
        body="Sketched out the single-root vault structure so git deployment is a single pull.",
    ),
    DemoNoteSpec(
        days_ago=2,
        hhmmss="164000",
        note_type="note",
        title="Vault Architecture Overview",
        tags=("obsidian", "architecture"),
        active=True,
        priority=True,
        sensible=False,
        body="Templates, Obsidian views, and scripts live at the vault root; notes stay untracked.",
    ),
    DemoNoteSpec(
        days_ago=1,
        hhmmss="100500",
        note_type="entry",
        title="",
        tags=("learning", "python"),
        active=False,
        priority=False,
        sensible=False,
        body="Tested lossless frontmatter editing with SHA-256 verified backup sessions.",
    ),
    DemoNoteSpec(
        days_ago=1,
        hhmmss="142000",
        note_type="note",
        title="Quick Capture Ideas",
        tags=("workflow/capture", "ideas"),
        active=True,
        priority=False,
        sensible=False,
        body="Mobile capture -> fleeting note -> review queue -> permanent note.",
    ),
    DemoNoteSpec(
        days_ago=1,
        hhmmss="191000",
        note_type="entry",
        title="",
        tags=("personal",),
        active=False,
        priority=False,
        sensible=True,
        body="Private reflection flagged as sensible so Hide Sensible filters it by default.",
    ),
    DemoNoteSpec(
        days_ago=0,
        hhmmss="083000",
        note_type="note",
        title="Bike Maintenance Log",
        tags=("personal",),
        active=False,
        priority=False,
        sensible=False,
        body="Chain lube and tire pressure check.",
    ),
    DemoNoteSpec(
        days_ago=0,
        hhmmss="094500",
        note_type="note",
        title="",
        tags=("inbox",),
        active=True,
        priority=False,
        sensible=False,
        body="Untitled fleeting note to exercise filename fallback rendering in views.",
    ),
    DemoNoteSpec(
        days_ago=0,
        hhmmss="110000",
        note_type="note",
        title="Private Credentials Checklist",
        tags=("security",),
        active=False,
        priority=True,
        sensible=True,
        body="Sensitive checklist hidden by default when Hide Sensible is enabled.",
    ),
    DemoNoteSpec(
        days_ago=0,
        hhmmss="131500",
        note_type="entry",
        title="",
        tags=("work", "ideas"),
        active=True,
        priority=True,
        sensible=False,
        body="Onboarding script populated demo entries and fleeting notes across multiple days.",
    ),
    DemoNoteSpec(
        days_ago=1,
        hhmmss="",
        note_type="daily",
        title="",
        tags=(),
        active=False,
        priority=False,
        sensible=False,
        body="Morning scratchpad: check vault scripts and organize active threads.",
    ),
    DemoNoteSpec(
        days_ago=0,
        hhmmss="",
        note_type="daily",
        title="",
        tags=(),
        active=False,
        priority=False,
        sensible=False,
        body="- Review [[Vault Architecture]]\n- Capture quick thoughts for [[Capture Workflow]]",
    ),
    DemoNoteSpec(
        days_ago=0,
        hhmmss="",
        note_type="thread",
        title="Vault Architecture",
        tags=(),
        active=True,
        priority=True,
        sensible=False,
        body="Entry point for single-root vault structure and automation ideas.\n\n- [[{day_2} 164000]]\n- [[{day_0} 131500]]",
    ),
    DemoNoteSpec(
        days_ago=0,
        hhmmss="",
        note_type="thread",
        title="Capture Workflow",
        tags=(),
        active=True,
        priority=False,
        sensible=False,
        body="Entry point for quick capture and review loops.\n\n- [[{day_1} 142000]]",
    ),
    DemoNoteSpec(
        days_ago=0,
        hhmmss="",
        note_type="thread",
        title="Archived Experiments",
        tags=(),
        active=False,
        priority=False,
        sensible=False,
        body="Inactive thread kept for historical context.",
    ),
)


def render_demo_note(spec: DemoNoteSpec, *, ref_time: datetime | None = None) -> str:
    """Render a demo note adhering to its template frontmatter contract."""
    if spec.note_type == "daily":
        lines = ["---", "type: daily", "---"]
    elif spec.note_type == "thread":
        lines = [
            "---",
            "type: thread",
            f"active: {'true' if spec.active else 'false'}",
            f"priority: {'true' if spec.priority else 'false'}",
            "---",
        ]
    else:
        lines = ["---", f"type: {spec.note_type}"]
        if spec.note_type == "note":
            lines.append(f"title: {format_scalar(spec.title)}")

        if spec.tags:
            lines.append("tags:")
            for tag in spec.tags:
                lines.append(f"  - {format_scalar(tag)}")
        else:
            lines.append("tags: []")

        lines.extend(
            [
                f"active: {'true' if spec.active else 'false'}",
                f"priority: {'true' if spec.priority else 'false'}",
                f"sensible: {'true' if spec.sensible else 'false'}",
                "---",
            ]
        )

    body = spec.body
    if ref_time is not None and "{day_" in body:
        body = body.format(
            day_0=ref_time.strftime("%y%m%d"),
            day_1=(ref_time - timedelta(days=1)).strftime("%y%m%d"),
            day_2=(ref_time - timedelta(days=2)).strftime("%y%m%d"),
        )
    if body:
        lines.append(body)
    return "\n".join(lines) + "\n"


def target_demo_path(notes_dir: Path, spec: DemoNoteSpec, ref_time: datetime) -> Path:
    """Compute the destination path in ``notes_dir`` for a DemoNoteSpec."""
    if spec.note_type == "thread":
        return notes_dir / f"{spec.title}.md"
    day = (ref_time - timedelta(days=spec.days_ago)).strftime("%y%m%d")
    if spec.note_type == "daily":
        return notes_dir / f"{day}.md"
    return notes_dir / f"{day} {spec.hhmmss}.md"


def create_demo_notes(
    vault_root: Path,
    *,
    now: datetime | None = None,
    overwrite: bool = False,
    dry_run: bool = False,
) -> tuple[list[Path], list[Path]]:
    """Create curated demo notes in ``vault_root/notes``.

    Returns ``(created_paths, skipped_paths)``.
    """
    notes_dir = vault_root / "notes"
    ref_time = now or datetime.now()
    created: list[Path] = []
    skipped: list[Path] = []

    for spec in DEMO_SPECS:
        target = target_demo_path(notes_dir, spec, ref_time)
        if target.exists() and not overwrite:
            skipped.append(target)
            continue

        if not dry_run:
            target.write_text(render_demo_note(spec, ref_time=ref_time), encoding="utf-8")
        created.append(target)

    return created, skipped


def bootstrap_obsidian(vault_root: Path, dry_run: bool = False) -> list[str]:
    """Configure local untracked .obsidian/ templates folder and CSS snippets symlink."""
    actions: list[str] = []
    obsidian_dir = vault_root / ".obsidian"
    templates_cfg = obsidian_dir / "templates.json"
    snippets_link = obsidian_dir / "snippets"
    css_rel_target = Path("..") / "_config" / "obsidian" / "css"

    if not dry_run:
        obsidian_dir.mkdir(parents=True, exist_ok=True)

    # 1. Configure templates.json
    cfg_data: dict[str, object] = {}
    if templates_cfg.is_file():
        try:
            cfg_data = json.loads(templates_cfg.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            cfg_data = {}
    if cfg_data.get("folder") != "_config/templates":
        cfg_data["folder"] = "_config/templates"
        if not dry_run:
            templates_cfg.write_text(json.dumps(cfg_data, indent=2) + "\n", encoding="utf-8")
        actions.append("Configured .obsidian/templates.json -> '_config/templates'")

    # 2. Symlink .obsidian/snippets -> ../_config/obsidian/css
    needs_symlink = True
    if snippets_link.is_symlink():
        if os.readlink(snippets_link) == str(css_rel_target):
            needs_symlink = False

    if needs_symlink:
        if not dry_run:
            if snippets_link.is_symlink() or snippets_link.is_file():
                snippets_link.unlink()
            elif snippets_link.is_dir():
                shutil.rmtree(snippets_link)
            os.symlink(css_rel_target, snippets_link)
        actions.append(f"Linked .obsidian/snippets -> {css_rel_target}")

    return actions


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Populate notes/ with demo entries & fleeting notes, and optionally bootstrap .obsidian/."
    )
    parser.add_argument(
        "--vault",
        help="Explicit path to vault root (overrides OBSIDIAN_VAULT_PATH and relative fallback).",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing demo notes if files with the same names already exist.",
    )
    parser.add_argument(
        "--bootstrap-obsidian",
        action="store_true",
        help="Also configure .obsidian/templates.json and symlink .obsidian/snippets -> ../_config/obsidian/css.",
    )
    parser.add_argument(
        "-n",
        "--dry-run",
        action="store_true",
        help="Preview files and bootstrap actions without writing to disk.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    vault_root = resolve_vault_root(args.vault, Path(__file__))

    created, skipped = create_demo_notes(
        vault_root,
        overwrite=args.overwrite,
        dry_run=args.dry_run,
    )
    prefix = "[dry-run] " if args.dry_run else ""
    for path in created:
        print(f"{prefix}created: {path.relative_to(vault_root)}")
    for path in skipped:
        print(f"{prefix}skipped (exists): {path.relative_to(vault_root)}")

    if args.bootstrap_obsidian:
        for msg in bootstrap_obsidian(vault_root, dry_run=args.dry_run):
            print(f"{prefix}{msg}")

    print(f"{prefix}Done: {len(created)} created, {len(skipped)} skipped.")


if __name__ == "__main__":
    main()
