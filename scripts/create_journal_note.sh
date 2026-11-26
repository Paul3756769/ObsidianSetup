#!/usr/bin/env bash
set -euo pipefail

# If python3 or python is installed, delegate to create_journal_note.py
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPT="$SCRIPT_DIR/create_journal_note.py"

if command -v python3 >/dev/null 2>&1; then
    exec python3 "$PYTHON_SCRIPT" "$@"
elif command -v python >/dev/null 2>&1; then
    exec python "$PYTHON_SCRIPT" "$@"
fi

# Fallback: Bash implementation when Python is not installed in the environment
VAULT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)/demo_vault"
TEMPLATE_FILE="$VAULT_DIR/config/templates/journal.md"
NOTES_DIR="$VAULT_DIR/notes"

if [[ ! -f "$TEMPLATE_FILE" ]]; then
    echo "Error: Template not found at $TEMPLATE_FILE" >&2
    exit 1
fi

mkdir -p "$NOTES_DIR"

TEXT="$*"

BASENAME="$(date +"%y%m%d %H%M%S")"
TARGET_FILE="$NOTES_DIR/${BASENAME}.md"

if [[ -e "$TARGET_FILE" ]]; then
    COUNTER=1
    while [[ -e "$NOTES_DIR/${BASENAME} ${COUNTER}.md" ]]; do
        ((COUNTER++))
    done
    TARGET_FILE="$NOTES_DIR/${BASENAME} ${COUNTER}.md"
fi

awk -v text="$TEXT" '
BEGIN {
    dash_count = 0
    inserted = 0
}
{
    print $0
    if ($0 ~ /^---[ \t]*$/) {
        dash_count++
        if (dash_count == 2 && inserted == 0 && text != "") {
            print text
            inserted = 1
        }
    }
}
END {
    if (inserted == 0 && text != "" && dash_count < 2) {
        print text
    }
}
' "$TEMPLATE_FILE" > "$TARGET_FILE"

printf '%s\n' "$TARGET_FILE"
