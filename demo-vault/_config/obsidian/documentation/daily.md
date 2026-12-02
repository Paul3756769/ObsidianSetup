# Daily Notes Feature

Daily scratchpad notes stored as plain Markdown files in `notes/` (`type: daily`), with one file per calendar day named `YYMMDD.md`.

## Note Format & Frontmatter

* **Location:** `notes/`
* **Filename:** `YYMMDD.md` (e.g., `261130.md`)
* **Template:** `templates/daily.md`

```yaml
---
type: daily
---
```

| Field | Type | Purpose |
| :--- | :--- | :--- |
| `type` | string | Identifies the note as a daily scratchpad (`daily`). No other frontmatter keys are used. |

## Scripts

* **`scripts/create_daily_note.py`** — Creates `notes/YYMMDD.md` from `templates/daily.md` (or reuses today's note if it already exists, appending CLI `text` when provided). Supports `--date YYMMDD|YYYY-MM-DD`.

## Dataview Views

Located in `obsidian/dataview/`:

* **`daily_view.md`** — Delegates to `obsidian/dataview/scripts/daily_view.js` to display all `type: daily` notes grouped by month (newest to oldest) with formatted date links (`YYYY-MM-DD — Weekday`), `YYMMDD` badges, and scratchpad excerpts.
