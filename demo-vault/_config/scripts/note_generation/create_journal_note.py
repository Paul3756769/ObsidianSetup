#!/usr/bin/env python3
"""Create a journal note from templates/journal.md into notes/.

Naming format: YYMMDD HHmmss.md (with space-separated numeric suffix on same-second collisions).
Places the command line argument text in the first line of the markdown body.
"""

from datetime import datetime
from pathlib import Path
import argparse
import sys

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from common.vault_utils import resolve_config_dir, resolve_vault_root


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a journal note in <vault_root>/notes/ from templates/journal.md."
    )
    parser.add_argument(
        "--vault",
        help="Explicit path to the vault root (overrides OBSIDIAN_VAULT_PATH and relative fallback).",
    )
    parser.add_argument(
        "text",
        nargs="*",
        help="Text to place in the first line of the markdown body.",
    )
    return parser.parse_args()


def insert_into_template_body(template_content: str, text: str) -> str:
    """Insert text at the first line of the markdown body after frontmatter."""
    if not text:
        return template_content

    lines = template_content.splitlines(keepends=True)
    if lines and lines[0].strip() == "---":
        closing_idx = -1
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                closing_idx = i
                break
        if closing_idx != -1:
            before = "".join(lines[: closing_idx + 1])
            if not before.endswith("\n"):
                before += "\n"
            after = "".join(lines[closing_idx + 1 :])
            if after.startswith("\n"):
                after = after[1:]
            return f"{before}{text}\n{after}"

    if template_content:
        return f"{text}\n{template_content}"
    return f"{text}\n"


def next_timestamp_note_path(notes_dir: Path) -> Path:
    """Return a collision-free YYMMDD HHmmss[ N].md path inside ``notes_dir``."""
    base_name = datetime.now().strftime("%y%m%d %H%M%S")
    target_path = notes_dir / f"{base_name}.md"

    if target_path.exists():
        counter = 1
        while (notes_dir / f"{base_name} {counter}.md").exists():
            counter += 1
        target_path = notes_dir / f"{base_name} {counter}.md"

    return target_path


def create_note_from_template(
    vault_root: Path,
    template_name: str,
    text: str = "",
    transform_template=None,
) -> Path:
    """Create a timestamped note in ``vault_root/notes`` from ``_config/templates/<template_name>``."""
    template_path = resolve_config_dir(vault_root) / "templates" / template_name
    notes_dir = vault_root / "notes"

    if not template_path.is_file():
        raise FileNotFoundError(f"Template not found at: {template_path}")

    template_content = template_path.read_text(encoding="utf-8")
    if transform_template is not None:
        template_content = transform_template(template_content)

    note_content = insert_into_template_body(template_content, text)
    target_path = next_timestamp_note_path(notes_dir)
    target_path.write_text(note_content, encoding="utf-8")
    return target_path


def create_journal_note(vault_root: Path, text: str = "") -> Path:
    """Create a new journal note inside ``vault_root/notes``."""
    return create_note_from_template(vault_root, "journal.md", text=text)


def main() -> None:
    args = parse_args()
    vault_root = resolve_vault_root(args.vault, Path(__file__))
    body_text = " ".join(args.text).strip() if args.text else ""
    created_file = create_journal_note(vault_root, body_text)
    print(created_file)


if __name__ == "__main__":
    main()
