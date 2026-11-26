#!/usr/bin/env python3
"""
Create a journal note from the template in demo_vault/notes/.
Naming format: YYMMDD HHmmss.md (with space-separated numeric suffix on same-second collisions).
Places the command line argument text in the first line of the markdown body of the template.
"""

from datetime import datetime
from pathlib import Path
import argparse


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a journal note in demo_vault/notes/ from demo_vault/config/templates/journal.md"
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
            after = "".join(lines[closing_idx + 1:])
            if after.startswith("\n"):
                after = after[1:]
            return f"{before}{text}\n{after}"

    if template_content:
        return f"{text}\n{template_content}"
    return f"{text}\n"


def create_journal_note(text: str = "") -> Path:
    script_dir = Path(__file__).resolve().parent
    vault_dir = script_dir.parent / "demo_vault"
    template_path = vault_dir / "config" / "templates" / "journal.md"
    notes_dir = vault_dir / "notes"

    if not template_path.is_file():
        raise FileNotFoundError(f"Template not found at: {template_path}")

    notes_dir.mkdir(parents=True, exist_ok=True)

    template_content = template_path.read_text(encoding="utf-8")
    note_content = insert_into_template_body(template_content, text)

    # Note name format: YYMMDD HHmmss
    base_name = datetime.now().strftime("%y%m%d %H%M%S")
    target_path = notes_dir / f"{base_name}.md"

    # Space-separated numeric suffix if multiple notes are created in the same second
    if target_path.exists():
        counter = 1
        while (notes_dir / f"{base_name} {counter}.md").exists():
            counter += 1
        target_path = notes_dir / f"{base_name} {counter}.md"

    target_path.write_text(note_content, encoding="utf-8")
    return target_path


def main() -> None:
    args = parse_args()
    body_text = " ".join(args.text).strip() if args.text else ""
    created_file = create_journal_note(body_text)
    print(created_file)


if __name__ == "__main__":
    main()
