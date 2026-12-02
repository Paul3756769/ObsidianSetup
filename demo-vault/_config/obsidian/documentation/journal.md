# Journal Feature

Timestamped journal entries stored as plain Markdown files in `notes/`, paired with a minimal frontmatter contract, creation/migration scripts, and Dataview presentation views.

## Note Format & Frontmatter

* **Location:** `notes/`
* **Filename:** `YYMMDD HHmmss.md` (with space-separated numeric suffix `YYMMDD HHmmss N.md` on same-second collisions).
* **Template:** `templates/journal.md`

```yaml
---
type: entry
tags: []
active: false
priority: false
sensible: false
---
```

| Field | Type | Purpose |
| :--- | :--- | :--- |
| `type` | string | Identifies the note as a journal entry (`entry`). |
| `tags` | list | Categorization tags (supports nested tags; top-level prefix is used as the core tag in views). |
| `active` | boolean | Marks currently active entries for quick filtering. |
| `priority` | boolean | Marks high-priority entries for quick filtering. |
| `sensible` | boolean | Marks entries with private/sensitive information; excluded by default in views (`Hide Sensible` starts enabled). |

## Scripts

* **`scripts/create_journal_note.py`** — Creates a new timestamped entry in `notes/` from `templates/journal.md`, optionally inserting command-line text as the first body line.
* **`scripts/rename_notes.py`** — Migrates legacy `YYMMDDHHmm[_N].md` filenames in `notes/` to `YYMMDD HHmmss[ N].md` (supports `--dry-run`).

## Dataview Views

Located in `obsidian/dataview/`:

* **`journal_view.md`** — Card grid grouped by day (newest to oldest) showing entry title, timestamp, and first-paragraph excerpt, with `Hide Sensible` enabled by default.
* **`journal_vertical_view.md`** — Single-column vertical timeline grouped by day, with `Hide Sensible` enabled by default.
* **`journal_tags_view.md`** — Vertical timeline with interactive first-level tag pills, clickable tag chips, and `Only Active`, `Only Priority`, and `Hide Sensible` (enabled by default) filter toggles.
