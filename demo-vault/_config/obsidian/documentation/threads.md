# Thread Notes Feature

Custom-named topic notes stored as plain Markdown files in `notes/` (`type: thread`) that represent active threads of thought and act as entry points into linked fleeting notes.

## Note Format & Frontmatter

* **Location:** `notes/`
* **Filename:** `<name>.md` (custom filename so notes can `[[link]]` directly to the thread)
* **Template:** `templates/thread.md`

```yaml
---
type: thread
active: true
priority: false
---
```

| Field | Type | Purpose |
| :--- | :--- | :--- |
| `type` | string | Identifies the note as a thread (`thread`). |
| `active` | boolean | Marks whether the thread is currently active (`true` by default). |
| `priority` | boolean | Marks high-priority threads to surface first in views. |

## Scripts

* **`scripts/create_thread_note.py`** — Creates `notes/<name>.md` from `templates/thread.md` with `--name` (or positional name), optional body text, and optional `--inactive` / `--priority` flag overrides. Refuses to overwrite an existing thread note.

## Dataview Views

Located in `obsidian/dataview/`:

* **`thread_view.md`** — Delegates to `obsidian/dataview/scripts/thread_view.js` to display `type: thread` notes sorted by priority, active status, and recent modification time, with `Only Active` and `Only Priority` filter toggles and clickable pills for linked fleeting notes (outlinks and backlinks).
