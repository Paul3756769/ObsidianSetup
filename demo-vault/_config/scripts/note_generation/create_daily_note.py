#!/usr/bin/env python3
"""Create or open today's daily scratchpad note from templates/daily.md into notes/.

Naming format: YYMMDD.md (one note per day).
If today's daily note does not exist, creates it from templates/daily.md and
optionally inserts command-line text on the first body line.
If it already exists and text is provided, appends the text to the daily note.
"""

from datetime import datetime
from pathlib import Path
import argparse
import sys

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from common.vault_utils import resolve_config_dir, resolve_vault_root
from note_generation.create_journal_note import insert_into_template_body


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create or append to a daily note (<vault_root>/notes/YYMMDD.md) from templates/daily.md."
    )
    parser.add_argument(
        "--vault",
        help="Explicit path to the vault root (overrides OBSIDIAN_VAULT_PATH and relative fallback).",
    )
    parser.add_argument(
        "--date",
        default="",
        help="Optional target date in YYMMDD or YYYY-MM-DD format (defaults to today).",
    )
    parser.add_argument(
        "text",
        nargs="*",
        help="Optional scratchpad text to insert (or append if today's note already exists).",
    )
    return parser.parse_args()


def resolve_daily_code(date_arg: str = "", *, now: datetime | None = None) -> str:
    """Resolve a target date string (YYMMDD or YYYY-MM-DD) into YYMMDD."""
    raw = date_arg.strip()
    if not raw:
        return (now or datetime.now()).strftime("%y%m%d")

    for fmt in ("%y%m%d", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt).strftime("%y%m%d")
        except ValueError:
            continue

    raise ValueError(f"Invalid --date '{date_arg}': expected YYMMDD or YYYY-MM-DD.")


def create_daily_note(
    vault_root: Path,
    text: str = "",
    *,
    date_str: str = "",
    now: datetime | None = None,
) -> Path:
    """Create notes/YYMMDD.md from _config/templates/daily.md, or reuse/append if it exists."""
    template_path = resolve_config_dir(vault_root) / "templates" / "daily.md"
    notes_dir = vault_root / "notes"

    if not template_path.is_file():
        raise FileNotFoundError(f"Template not found at: {template_path}")

    code = resolve_daily_code(date_str, now=now)
    target_path = notes_dir / f"{code}.md"

    if target_path.exists():
        if text:
            existing = target_path.read_text(encoding="utf-8")
            sep = "" if not existing or existing.endswith("\n") else "\n"
            target_path.write_text(f"{existing}{sep}{text}\n", encoding="utf-8")
        return target_path

    template_content = template_path.read_text(encoding="utf-8")
    note_content = insert_into_template_body(template_content, text)
    if not note_content.endswith("\n"):
        note_content += "\n"
    target_path.write_text(note_content, encoding="utf-8")
    return target_path


def main() -> None:
    args = parse_args()
    vault_root = resolve_vault_root(args.vault, Path(__file__))
    body_text = " ".join(args.text).strip() if args.text else ""
    created_file = create_daily_note(vault_root, text=body_text, date_str=args.date)
    print(created_file)


if __name__ == "__main__":
    main()
