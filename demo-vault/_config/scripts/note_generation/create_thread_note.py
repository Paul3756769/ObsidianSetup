#!/usr/bin/env python3
"""Create a custom-named thread note from templates/thread.md into notes/.

Naming format: <name>.md (custom filename so notes can [[link]] to it directly).
Frontmatter uses templates/thread.md (type: thread, active, priority).
"""

from pathlib import Path
import argparse
import sys

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from common.frontmatter_utils import parse_document
from common.vault_utils import resolve_config_dir, resolve_vault_root
from note_generation.create_journal_note import insert_into_template_body


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a thread note in <vault_root>/notes/<name>.md from templates/thread.md."
    )
    parser.add_argument(
        "--vault",
        help="Explicit path to the vault root (overrides OBSIDIAN_VAULT_PATH and relative fallback).",
    )
    parser.add_argument(
        "--name",
        default="",
        help="Custom filename for the thread note (without .md).",
    )
    parser.add_argument(
        "--inactive",
        action="store_true",
        help="Set active: false in frontmatter (default keeps template active: true).",
    )
    parser.add_argument(
        "--priority",
        action="store_true",
        help="Set priority: true in frontmatter (default keeps template priority: false).",
    )
    parser.add_argument(
        "text",
        nargs="*",
        help="Body text when --name is given, or the thread name if --name is omitted.",
    )
    args = parser.parse_args()

    if not args.name and not args.text:
        parser.error("Provide a thread name via --name or positional arguments.")

    return args


def sanitize_thread_name(raw_name: str) -> str:
    """Validate and normalize a custom thread filename (without .md)."""
    name = raw_name.strip()
    if name.lower().endswith(".md"):
        name = name[:-3].strip()

    if not name or name in (".", ".."):
        raise ValueError("Thread name must not be empty or '.' / '..'.")
    if "/" in name or "\\" in name or "\0" in name:
        raise ValueError(f"Thread name '{raw_name}' must not contain path separators.")
    return name


def _apply_thread_flags(template_content: str, *, active: bool | None, priority: bool | None) -> str:
    if active is None and priority is None:
        return template_content
    doc = parse_document(template_content)
    if active is not None:
        doc.set("active", active)
    if priority is not None:
        doc.set("priority", priority)
    return doc.render()


def create_thread_note(
    vault_root: Path,
    name: str,
    text: str = "",
    *,
    active: bool | None = None,
    priority: bool | None = None,
) -> Path:
    """Create a custom-named thread note inside ``vault_root/notes``."""
    template_path = resolve_config_dir(vault_root) / "templates" / "thread.md"
    notes_dir = vault_root / "notes"

    if not template_path.is_file():
        raise FileNotFoundError(f"Template not found at: {template_path}")

    clean_name = sanitize_thread_name(name)
    target_path = notes_dir / f"{clean_name}.md"
    if target_path.exists():
        raise FileExistsError(f"Thread note already exists: {target_path}")

    template_content = template_path.read_text(encoding="utf-8")
    template_content = _apply_thread_flags(template_content, active=active, priority=priority)
    note_content = insert_into_template_body(template_content, text)
    if not note_content.endswith("\n"):
        note_content += "\n"
    target_path.write_text(note_content, encoding="utf-8")
    return target_path


def main() -> None:
    args = parse_args()
    vault_root = resolve_vault_root(args.vault, Path(__file__))

    if args.name:
        thread_name = args.name
        body_text = " ".join(args.text).strip() if args.text else ""
    else:
        thread_name = " ".join(args.text).strip()
        body_text = ""

    active_override = False if args.inactive else None
    priority_override = True if args.priority else None

    try:
        created_file = create_thread_note(
            vault_root,
            thread_name,
            text=body_text,
            active=active_override,
            priority=priority_override,
        )
    except (ValueError, FileExistsError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(created_file)


if __name__ == "__main__":
    main()
