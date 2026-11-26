#!/usr/bin/env bash
set -euo pipefail

# If python3 or python is installed, delegate to rename_notes.py
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_SCRIPT="$SCRIPT_DIR/rename_notes.py"

if command -v python3 >/dev/null 2>&1; then
    exec python3 "$PYTHON_SCRIPT" "$@"
elif command -v python >/dev/null 2>&1; then
    exec python "$PYTHON_SCRIPT" "$@"
fi

# Fallback: Bash implementation when Python is not installed in the environment
DRY_RUN=0
if [[ "${1:-}" == "-n" || "${1:-}" == "--dry-run" ]]; then
    DRY_RUN=1
fi

VAULT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)/demo_vault"
NOTES_DIR="$VAULT_DIR/notes"

if [[ ! -d "$NOTES_DIR" ]]; then
    echo "Error: Notes directory not found at $NOTES_DIR" >&2
    exit 1
fi

shopt -s nullglob
FILES=("$NOTES_DIR"/*.md)
shopt -u nullglob

# Collect matching legacy files with sort key (yymmddhhmm, numeric suffix)
ENTRIES=()
for file in "${FILES[@]}"; do
    name="$(basename "$file")"
    if [[ "$name" =~ ^([0-9]{6})([0-9]{4})(_([0-9]+))?\.md$ ]]; then
        yymmdd="${BASH_REMATCH[1]}"
        hhmm="${BASH_REMATCH[2]}"
        if [[ -n "${BASH_REMATCH[4]:-}" ]]; then
            sort_num=$((10#${BASH_REMATCH[4]} + 1))
        else
            sort_num=0
        fi
        ENTRIES+=("$(printf '%s|%s|%06d|%s' "$yymmdd" "$hhmm" "$sort_num" "$file")")
    fi
done

if [[ ${#ENTRIES[@]} -eq 0 ]]; then
    echo "No legacy YYMMDDHHmm[_N].md files found to rename."
    exit 0
fi

IFS=$'\n' SORTED=($(printf '%s\n' "${ENTRIES[@]}" | sort))
unset IFS

for entry in "${SORTED[@]}"; do
    IFS='|' read -r yymmdd hhmm padded_sort src_path <<< "$entry"
    suffix_num=$((10#$padded_sort - 1))
    if [[ $suffix_num -lt 0 ]]; then
        sec="00"
        extra=""
    elif [[ $suffix_num -lt 60 ]]; then
        sec="$(printf '%02d' "$suffix_num")"
        extra=""
    else
        sec="00"
        extra="$suffix_num"
    fi

    base="${yymmdd} ${hhmm}${sec}"
    if [[ -n "$extra" ]]; then
        dst_path="$NOTES_DIR/${base} ${extra}.md"
    else
        dst_path="$NOTES_DIR/${base}.md"
    fi

    if [[ -e "$dst_path" ]]; then
        counter=1
        while [[ -e "$NOTES_DIR/${base} ${counter}.md" ]]; do
            ((counter++))
        done
        dst_path="$NOTES_DIR/${base} ${counter}.md"
    fi

    if [[ $DRY_RUN -eq 1 ]]; then
        echo "[dry-run] $(basename "$src_path") -> $(basename "$dst_path")"
    else
        mv "$src_path" "$dst_path"
        echo "$(basename "$src_path") -> $(basename "$dst_path")"
    fi
done
