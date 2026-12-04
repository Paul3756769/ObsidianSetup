#!/usr/bin/env python3
"""Create a fleeting note from templates/note.md into notes/.

Naming format: YYMMDD HHmmss.md (with space-separated numeric suffix on same-second collisions).
Optionally sets the frontmatter title and places command line text in the first body line.
"""

from pathlib import Path
import argparse
import sys

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from common.frontmatter_utils import parse_document
from common.vault_utils import resolve_vault_root
from note_generation.create_journal_note import create_note_from_template


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a note in <vault_root>/notes/ from templates/note.md."
    )
    parser.add_argument(
        "--vault",
        help="Explicit path to the vault root (overrides OBSIDIAN_VAULT_PATH and relative fallback).",
    )
    parser.add_argument(
        "--title",
        default="",
        help="Title to set in the note frontmatter.",
    )
    parser.add_argument(
        "text",
        nargs="*",
        help="Text to place in the first line of the markdown body.",
    )
    return parser.parse_args()


def _apply_title(template_content: str, title: str) -> str:
    if not title:
        return template_content
    doc = parse_document(template_content)
    doc.set("title", title)
    return doc.render()


def create_note(vault_root: Path, title: str = "", text: str = "") -> Path:
    """Create a new fleeting note inside ``vault_root/notes``."""
    return create_note_from_template(
        vault_root,
        "note.md",
        text=text,
        transform_template=lambda tpl: _apply_title(tpl, title),
    )


def main() -> None:
    args = parse_args()
    vault_root = resolve_vault_root(args.vault, Path(__file__))
    body_text = " ".join(args.text).strip() if args.text else ""
    created_file = create_note(vault_root, title=args.title, text=body_text)
    print(created_file)


if __name__ == "__main__":
    main()
