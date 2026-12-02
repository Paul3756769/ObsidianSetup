# Notes & Fleeting Notes Feature

Timestamped fleeting notes stored as plain Markdown files in `notes/` (`type: note`) meant to be visited by title ("sticky notes"), alongside combined views pairing them with timestamped journal entries (`type: entry`).

## Note Format & Frontmatter

* **Location:** `notes/`
* **Filename:** `YYMMDD HHmmss.md` (with space-separated numeric suffix `YYMMDD HHmmss N.md` on same-second collisions).
* **Template:** `templates/note.md`

```yaml
---
type: note
title: ""
tags: []
active: false
priority: false
sensible: false
---
```

| Field | Type | Purpose |
| :--- | :--- | :--- |
| `type` | string | Identifies the note as a fleeting note (`note`). |
| `title` | string | Human-readable note title displayed as the clickable link in views (falls back to filename if empty). |
| `tags` | list | Categorization tags (supports nested tags; top-level prefix is used as the core tag in views). |
| `active` | boolean | Marks currently active notes for quick filtering. |
| `priority` | boolean | Marks high-priority notes for quick filtering. |
| `sensible` | boolean | Marks notes with private/sensitive information; excluded by default in views (`Hide Sensible` starts enabled). |

## Scripts

* **`scripts/create_note.py`** — Creates a new timestamped note in `notes/` from `templates/note.md`, supporting `--title` and optional first-line body text (reuses `create_note_from_template` from `create_journal_note.py`).

## Shared JavaScript View Scripts

Located in `obsidian/dataview/scripts/`:

* **`fleeting_config.json`** — Externalized view defaults (`maxChars`, `defaultHideSensible`, `defaultOnlyActive`, `defaultOnlyPriority`, `displayModeByType`).
* **`fleeting_utils.js`** — Pure helper module for parsing timestamp filenames (`YYMMDD HHmmss[ N]`), extracting first-paragraph excerpts, normalizing flags/tags/titles, sorting, grouping by day, collecting tag statistics, and filtering.
* **`fleeting_view.js`** — Shared DataviewJS renderer supporting both card grid and vertical timeline layouts, tag pills, clickable tag chips, flag toggles (`Only Active`, `Only Priority`, `Hide Sensible`), and per-type display modes (`excerpt` vs `title`).
* **`fleeting_view.css`** — Scoped styles loaded and injected by `fleeting_view.js`.

## Dataview Views

Located in `obsidian/dataview/`:

* **`note_view.md`** — Vertical timeline of all `type: note` notes grouped by day (newest to oldest), showing note `title` only (no excerpt), interactive first-level tag pills, clickable tag chips, and `Only Active`, `Only Priority`, and `Hide Sensible` (enabled by default) filter toggles.
* **`fleeting_notes_view.md`** — Combined vertical timeline of `type: note` (title only + `Note` badge) and `type: entry` (first-paragraph excerpt), sharing unified tag pills and `Only Active`, `Only Priority`, and `Hide Sensible` (enabled by default) filter toggles.
