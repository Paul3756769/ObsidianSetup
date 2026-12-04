# Vault Configuration & Architecture Specification

**Version:** 1.4.0  
**Status:** Active Baseline  
**Scope:** Standalone Vault Configuration Package (`_config/`)

---

## 1. Vault & `_config/` Directory Structure

A vault using this configuration separates user content (`notes/`, `files/`), local application state (`.obsidian/`, `.backups/`), and the portable configuration package (`_config/`).

```text
<vault_root>/
├── .backups/                       # Untracked reversible backup sessions for bulk scripts
├── .obsidian/                      # Local Obsidian app state (untracked by _config/)
├── files/                          # Attachments & media
├── notes/                          # Plain Markdown notes (tool-agnostic content layer)
└── _config/                        # Standalone vault configuration package
    ├── templates/                  # Platform-agnostic Mustache templates
    │   ├── daily.md
    │   ├── journal.md
    │   ├── note.md
    │   └── thread.md
    ├── obsidian/                   # Visible Obsidian-specific artifacts (NOT .obsidian/)
    │   ├── bases/                  # .base YAML view definitions
    │   ├── css/                    # Custom CSS snippets (symlinked to .obsidian/snippets)
    │   │   └── 00-tokens.css
    │   ├── dashboards/             # Aggregated dashboard notes
    │   │   └── Home.md
    │   ├── dataview/               # DataviewJS view notes & shared JS modules
    │   │   ├── daily_view.md
    │   │   ├── fleeting_notes_view.md
    │   │   ├── journal_tags_view.md
    │   │   ├── journal_vertical_view.md
    │   │   ├── journal_view.md
    │   │   ├── note_view.md
    │   │   ├── thread_view.md
    │   │   └── scripts/
    │   │       ├── daily_view.js
    │   │       ├── fleeting_config.json
    │   │       ├── fleeting_utils.js
    │   │       ├── fleeting_view.css
    │   │       ├── fleeting_view.js
    │   │       ├── thread_view.js
    │   │       └── view_common.js
    │   └── documentation/          # Single-file _config specification
    │       └── whitepaper.md
    └── scripts/                    # Portable Python scripts & automated test suite
        ├── requirements.txt        # Pure Python stdlib (>= 3.10)
        ├── common/                 # Shared vault, frontmatter, backup & audit utilities
        │   ├── __init__.py
        │   ├── vault_utils.py
        │   ├── frontmatter_utils.py
        │   └── bulk_utils.py
        ├── frontmatter_editing/    # Bulk frontmatter, tag & schema migration scripts
        │   ├── __init__.py
        │   ├── bulk_frontmatter.py
        │   ├── bulk_tags.py
        │   ├── merge_property_values.py
        │   └── normalize_priority.py
        ├── note_generation/        # Template-driven note creation scripts
        │   ├── __init__.py
        │   ├── create_daily_note.py
        │   ├── create_journal_note.py
        │   ├── create_note.py
        │   └── create_thread_note.py
        ├── maintenance/            # Vault onboarding & filename maintenance scripts
        │   ├── __init__.py
        │   ├── onboard_demo_notes.py
        │   └── rename_notes.py
        └── tests/
            ├── test_bulk_frontmatter.py
            ├── test_bulk_tags.py
            ├── test_daily_and_thread_feature.py
            ├── test_existing_scripts.py
            ├── test_merge_property_values.py
            ├── test_normalize_priority.py
            ├── test_notes_feature.py
            └── test_onboarding_and_layout.py
```

---

## 2. Data & Portability Contracts

### `notes/` (Content Layer)
* **Format:** Standard Markdown with YAML frontmatter and `[[wikilinks]]`.
* **Restrictions:** Must remain 100% tool-agnostic. No Dataview queries, `.base` embeds, inline HTML/CSS, or proprietary plugin syntax inside content notes.

### `_config/templates/` (Template Layer)
* **Format:** Platform-agnostic Markdown + YAML frontmatter using standard Mustache/Core-compatible tokens (`{{title}}`, `{{date:YYYY-MM-DD}}`, `{{time:HH:mm}}`, or QuickAdd `{{VALUE:...}}` prompts).
* **Restrictions:** Never use Templater JavaScript (`<% ... %>`) or Obsidian-only execution tags inside templates.

### `_config/scripts/` (Automation & Test Layer)
* **Runtime:** Pure Python `>= 3.10` standard library (no third-party packages; documented in `requirements.txt`).
* **Format:** Portable Python scripts executable both from Obsidian (e.g., Shell Commands) and standalone CLI workflows.
* **Vault Path Resolution (`common/vault_utils.py` -> `resolve_vault_root`):** Scripts never rely on `os.getcwd()` or hardcoded paths. `<vault_root>` is resolved in priority order:
  1. `--vault` CLI argument
  2. `OBSIDIAN_VAULT_PATH` environment variable
  3. Relative fallback from script location: walks upward to the `_config` parent (supporting any subfolder depth inside `_config/scripts/`, or legacy `scripts/` parents)
* **Config Path Resolution (`common/vault_utils.py` -> `resolve_config_dir`):** Returns `<vault_root>/_config`.
* **Safety Check:** Verifies `(vault_root / "notes").is_dir()` before reading or writing files (except `--path` / `--all-vault` pre-merge workflows where `require_notes=False` checks that the vault/target directory exists).
* **Onboarding & Tests:** `maintenance/onboard_demo_notes.py` populates curated demo notes across all note types and can bootstrap `.obsidian/` (`--bootstrap-obsidian`); `tests/` houses the automated `unittest` suite.

### `_config/obsidian/` (Presentation & Documentation Layer)
* **Purpose:** Houses non-portable, Obsidian-specific views, styling, dashboards, and `_config/` documentation operating on `notes/` without mutating data contracts.
* **Subfolders:**
  * `bases/` — `.base` YAML view definitions.
  * `css/` — Modular custom CSS snippets prefixed with load-order numbers (e.g., `00-tokens.css` defining `--vault-accent`, `--vault-surface`, `--vault-border` from Obsidian CSS variables).
  * `dashboards/` — Aggregated dashboard notes (`Home.md` linking `[[whitepaper]]` and all Dataview views).
  * `dataview/` — Thin DataviewJS view notes delegating to shared modules in `dataview/scripts/` loaded via `dv.app.vault.adapter.read("_config/obsidian/dataview/scripts/...")`.
  * `documentation/` — Single-file specification (`whitepaper.md`).

---

## 3. Note Types, Schemas, Scripts & Views

### Daily Notes (`type: daily`)
Daily scratchpad notes stored in `notes/` with one file per calendar day.

* **Filename:** `YYMMDD.md` (e.g., `261130.md`)
* **Template:** `_config/templates/daily.md`
  ```yaml
  ---
  type: daily
  ---
  ```
* **Field:** `type` (string) — identifies the note as a daily scratchpad (`daily`). No other frontmatter keys are used.
* **Script:** `_config/scripts/note_generation/create_daily_note.py` — creates `notes/YYMMDD.md` from `_config/templates/daily.md` (or reuses an existing note for that day and appends CLI `text` when provided). Supports `--date YYMMDD|YYYY-MM-DD`.
  ```bash
  # Create or open today's daily note
  python3 _config/scripts/note_generation/create_daily_note.py

  # Create or append text to today's daily note
  python3 _config/scripts/note_generation/create_daily_note.py "Morning check-in"

  # Create or append to a specific date (YYMMDD or YYYY-MM-DD)
  python3 _config/scripts/note_generation/create_daily_note.py --date 2026-12-04 "Retrospective note"
  ```
* **View:** `_config/obsidian/dataview/daily_view.md` — delegates to `dataview/scripts/daily_view.js` to display `type: daily` notes grouped by month (newest to oldest) with formatted date links (`YYYY-MM-DD — Weekday`), `YYMMDD` badges, and scratchpad excerpts.

### Journal Entries (`type: entry`)
Timestamped journal entries stored in `notes/`.

* **Filename:** `YYMMDD HHmm.md` (with space-separated numeric suffix `YYMMDD HHmm N.md` on same-minute collisions).
* **Template:** `_config/templates/journal.md`
  ```yaml
  ---
  type: entry
  tags: []
  active: false
  priority: false
  sensible: false
  ---
  ```
* **Fields:**
  * `type` (`entry`) — identifies a journal entry.
  * `tags` (list) — categorization tags (supports nested tags; top-level prefix is used as the core tag in views).
  * `active` (boolean) — marks currently active entries for quick filtering.
  * `priority` (boolean) — marks high-priority entries for quick filtering.
  * `sensible` (boolean) — marks private/sensitive entries; hidden by default in views (`Hide Sensible` starts enabled).
* **Scripts:**
  * `_config/scripts/note_generation/create_journal_note.py` — creates a new timestamped entry in `notes/` from `_config/templates/journal.md`, optionally inserting CLI `text` as the first body line. Exports `insert_into_template_body`, `next_timestamp_note_path`, and `create_note_from_template` for reuse by other note-creation scripts.
    ```bash
    # Create an empty journal entry
    python3 _config/scripts/note_generation/create_journal_note.py

    # Create a journal entry with initial body text
    python3 _config/scripts/note_generation/create_journal_note.py "Quick thought from today's meeting"
    ```
  * `_config/scripts/maintenance/rename_notes.py` — migrates legacy `YYMMDDHHmm[_N].md` and `YYMMDD HHmmss[ N].md` filenames in `notes/` to `YYMMDD HHmm[ N].md` and updates `[[wikilinks]]` across `notes/` (supports `-n` / `--dry-run`).
    ```bash
    # Preview legacy filename renames
    python3 _config/scripts/maintenance/rename_notes.py --dry-run

    # Apply legacy filename renames
    python3 _config/scripts/maintenance/rename_notes.py
    ```
* **Views:**
  * `_config/obsidian/dataview/journal_view.md` — card grid grouped by day (newest to oldest) with `Hide Sensible` enabled by default.
  * `_config/obsidian/dataview/journal_vertical_view.md` — single-column vertical timeline grouped by day with `Hide Sensible` enabled by default.
  * `_config/obsidian/dataview/journal_tags_view.md` — vertical timeline with interactive first-level tag pills, clickable tag chips, and `Only Active`, `Only Priority`, and `Hide Sensible` filter toggles.

### Fleeting Notes (`type: note`) & Combined Views
Timestamped fleeting notes stored in `notes/` meant to be visited by title ("sticky notes"), plus combined views pairing them with `type: entry`.

* **Filename:** `YYMMDD HHmm.md` (with space-separated numeric suffix `YYMMDD HHmm N.md` on same-minute collisions).
* **Template:** `_config/templates/note.md`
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
* **Fields:** Same as `entry` (`tags`, `active`, `priority`, `sensible`), with `type: note` plus `title` (string; displayed as the clickable link in views, falling back to filename when empty).
* **Script:** `_config/scripts/note_generation/create_note.py` — creates a new timestamped note in `notes/` from `_config/templates/note.md`, supporting `--title` and optional first-line body `text`.
  ```bash
  # Create a fleeting note with a title and first body line
  python3 _config/scripts/note_generation/create_note.py --title "Vault Merge Plan" "Initial outline"
  ```
* **Views:**
  * `_config/obsidian/dataview/note_view.md` — vertical timeline of `type: note` notes grouped by day (newest to oldest), showing note `title` only (no excerpt), interactive first-level tag pills, clickable tag chips, and `Only Active`, `Only Priority`, and `Hide Sensible` toggles.
  * `_config/obsidian/dataview/fleeting_notes_view.md` — combined vertical timeline of `type: note` (`title` display mode + `Note` badge) and `type: entry` (`excerpt` display mode), sharing unified tag pills and flag toggles.

### Thread Notes (`type: thread`)
Custom-named topic notes stored in `notes/` representing active threads of thought and acting as entry points into linked fleeting notes.

* **Filename:** `<name>.md` (custom filename so notes can `[[link]]` directly to the thread).
* **Template:** `_config/templates/thread.md`
  ```yaml
  ---
  type: thread
  active: true
  priority: false
  ---
  ```
* **Fields:**
  * `type` (`thread`) — identifies the note as a thread.
  * `active` (boolean) — marks whether the thread is currently active (`true` by default).
  * `priority` (boolean) — marks high-priority threads to surface first in views.
* **Script:** `_config/scripts/note_generation/create_thread_note.py` — creates `notes/<name>.md` from `_config/templates/thread.md` with `--name` (or positional name), optional body `text` when `--name` is supplied, and optional `--inactive` / `--priority` overrides. Validates thread names and refuses to overwrite existing files.
  ```bash
  # Create an active thread note by positional name
  python3 _config/scripts/note_generation/create_thread_note.py "Project Alpha"

  # Create a prioritized thread note with initial body text
  python3 _config/scripts/note_generation/create_thread_note.py --name "Obsidian Automation" --priority "Tracking all vault scripts"

  # Create an inactive thread note
  python3 _config/scripts/note_generation/create_thread_note.py --name "Archive Topic" --inactive
  ```
* **View:** `_config/obsidian/dataview/thread_view.md` — delegates to `dataview/scripts/thread_view.js` to display `type: thread` cards sorted by priority, active status, and recent modification time, with `Only Active` and `Only Priority` filter toggles and clickable pills for linked notes in `notes/` (outlinks and inlinks).

### Shared DataviewJS Presentation Layer (`dataview/scripts/`)
* **`view_common.js`** — Shared DOM and module-loading helpers (`loadModule`, `readTextSafe`, `loadViewDeps`, `createInternalLink`, `createPillButton`, `renderExcerpt`).
* **`fleeting_config.json`** — Externalized view defaults (`maxChars: 200`, `defaultHideSensible: true`, `defaultOnlyActive: false`, `defaultOnlyPriority: false`, `displayModeByType: { entry: "excerpt", note: "title" }`).
* **`fleeting_utils.js`** — Pure helper module for parsing timestamp (`parseFilenameTime`) and daily (`parseDailyFilename`) filenames, extracting first-paragraph excerpts, normalizing flags/tags/titles, sorting/grouping (`sortFleetingItems`, `sortDailyItems`, `groupDailyItemsByMonth`, `sortThreadItems`), filtering (`filterThreadItems`), collecting tag stats, and resolving linked note labels (`resolveLinkedNoteLabel`).
* **`fleeting_view.js`** — Shared DataviewJS renderer powering `journal_view.md`, `journal_vertical_view.md`, `journal_tags_view.md`, `note_view.md`, and `fleeting_notes_view.md` (card grid or vertical timeline, tag pills, clickable tag chips, flag toggles, and per-type display modes).
* **`daily_view.js`** — DataviewJS renderer powering `daily_view.md`.
* **`thread_view.js`** — DataviewJS renderer powering `thread_view.md`.
* **`fleeting_view.css`** — Scoped view styles loaded and injected by the DataviewJS renderers.

---

## 4. Bulk Frontmatter & Tag Editing

Zero-dependency Python CLI scripts in `_config/scripts/frontmatter_editing/` built on `common/frontmatter_utils.py`, `common/vault_utils.py`, and `common/bulk_utils.py` for safe, reversible schema migrations, property auditing/merging, and tag refactoring.

### Shared Guarantees
* **Lossless preservation:** Untouched frontmatter keys, nested structures, YAML comments, line endings (`\n` / `\r\n`), and markdown bodies are preserved verbatim.
* **Vault path resolution:** Uses `common/vault_utils.py` (`--vault`, `OBSIDIAN_VAULT_PATH`, or script-relative fallback) and verifies `notes/` exists by default; `merge_property_values.py` and `normalize_priority.py` also support `--path <dir_or_file>` and `--all-vault` (excluding `_config/`, `.obsidian/`, `.backups/`, `.git/`, `.trash/`).
* **Dry-run previews:** Pass `-n` / `--dry-run` to preview changes without modifying notes or creating backups.
* **Reversibility:** Every mutating run creates a timestamped backup session in `<vault_root>/.backups/` (overridable via `--backup-dir`) containing original file copies and SHA-256 checksums (`manifest.json`). Roll back with `rollback`, which aborts if files were modified post-backup unless `--force` is passed.
* **Filtering:** Scope operations using `--type`, `--where key=value`, `--where key!=value`, `--has-key`, `--missing-key`, `--has-tag`, `--glob`, or `--files`.

### `frontmatter_editing/bulk_frontmatter.py`
Run from `<vault_root>` (pass `--vault /path/to/vault` if executing outside the vault, and `-n` / `--dry-run` before mutating):

* `add <key> <value>` (`--json`, `--overwrite`)
* `set <key> <value>` (`--json`, `--if-exists`, `--only-empty`)
* `rename <old_key> <new_key>` (`--overwrite`)
* `delete <key> [<key>...]`
* `copy <src_key> <dst_key>` (`--overwrite`)
* `cast <key> <list|string|bool|int|float>`
* `map-values <key> <mapping_json>` (`--default`, `--json`)
* `merge-fields <dst_key> <src_key>...` (`--keep-sources`)
* `migrate [<spec.json> | --spec-json <json>]` — executes ordered migration pipelines
* `list-backups [--json]` / `rollback [--backup <id_or_path>] [--force]`

```bash
# Preview adding a field if missing (only on type: entry notes)
python3 _config/scripts/frontmatter_editing/bulk_frontmatter.py --type entry -n -v add reviewed false

# Add a key if missing (pass --overwrite to replace existing values, --json for lists/booleans)
python3 _config/scripts/frontmatter_editing/bulk_frontmatter.py add tags '[]' --json

# Set an existing key's value (or only when empty/null)
python3 _config/scripts/frontmatter_editing/bulk_frontmatter.py set active true --if-exists
python3 _config/scripts/frontmatter_editing/bulk_frontmatter.py set title "Untitled" --only-empty

# Rename, copy, or delete frontmatter keys
python3 _config/scripts/frontmatter_editing/bulk_frontmatter.py rename tape type
python3 _config/scripts/frontmatter_editing/bulk_frontmatter.py copy summary excerpt
python3 _config/scripts/frontmatter_editing/bulk_frontmatter.py delete legacy_id old_field

# Cast a key's value type (list | string | bool | int | float)
python3 _config/scripts/frontmatter_editing/bulk_frontmatter.py cast priority bool

# Map values of a key using a JSON dict (with optional --default fallback)
python3 _config/scripts/frontmatter_editing/bulk_frontmatter.py map-values status '{"WIP": "in_progress", "Done": "archived"}'

# Merge multiple fields into a deduplicated list (use --keep-sources to preserve old keys)
python3 _config/scripts/frontmatter_editing/bulk_frontmatter.py merge-fields tags journals journal

# Run an ordered JSON schema migration spec (inline or from a file)
python3 _config/scripts/frontmatter_editing/bulk_frontmatter.py migrate --spec-json '{"steps": [{"op": "rename", "old_key": "tape", "new_key": "type"}, {"op": "cast", "key": "active", "to_type": "bool"}]}'
python3 _config/scripts/frontmatter_editing/bulk_frontmatter.py migrate migration.json

# Inspect backups and roll back the latest (or specific) session
python3 _config/scripts/frontmatter_editing/bulk_frontmatter.py list-backups
python3 _config/scripts/frontmatter_editing/bulk_frontmatter.py rollback
python3 _config/scripts/frontmatter_editing/bulk_frontmatter.py rollback --backup frontmatter_20261204_120000_000000 --force
```

### `frontmatter_editing/bulk_tags.py`
Operates across YAML `tags` frontmatter and inline `#tags` (masking fenced code blocks, inline code, Markdown link URLs, and raw URLs), with optional `--frontmatter-only` or `--inline-only` scope flags:

* `rename <old_tag> <new_tag>` (`--prefix` to also rename nested `old_tag/*` subtags)
* `merge <target_tag> <source_tag>...` (`--prefix`) — merges and deduplicates
* `add <tag>...` — adds tags to frontmatter `tags`
* `remove <tag>...` (`--prefix`)
* `normalize [--lowercase] [--sort]` — deduplicates and normalizes tags
* `list [--json]` — audits tag counts across matching notes
* `list-backups [--json]` / `rollback [--backup <id_or_path>] [--force]`

```bash
# Audit all tag counts across notes/ (or output as JSON)
python3 _config/scripts/frontmatter_editing/bulk_tags.py list
python3 _config/scripts/frontmatter_editing/bulk_tags.py list --json

# Preview & rename a tag (plus nested subtags with --prefix)
python3 _config/scripts/frontmatter_editing/bulk_tags.py -n -v rename work career --prefix
python3 _config/scripts/frontmatter_editing/bulk_tags.py rename work career --prefix

# Merge multiple source tags into one canonical tag (with deduplication)
python3 _config/scripts/frontmatter_editing/bulk_tags.py merge planning todo ideas roadmap

# Add or remove tags (filtered by --type or --where)
python3 _config/scripts/frontmatter_editing/bulk_tags.py --type entry --where active=true add reviewed
python3 _config/scripts/frontmatter_editing/bulk_tags.py remove deprecated --prefix

# Deduplicate, lowercase, and sort tags (optionally scoped to frontmatter or inline body)
python3 _config/scripts/frontmatter_editing/bulk_tags.py normalize --lowercase --sort
python3 _config/scripts/frontmatter_editing/bulk_tags.py --frontmatter-only normalize --sort

# Inspect tag backups and roll back
python3 _config/scripts/frontmatter_editing/bulk_tags.py list-backups
python3 _config/scripts/frontmatter_editing/bulk_tags.py rollback
```

### `frontmatter_editing/merge_property_values.py`
Audits and consolidates property values across merged vaults (`-p` / `--property <key>`, defaulting to `type`):

* `count` (alias `list`) `[--by-path] [--show-files] [--json]` — counts entries for each value of the property (including `(missing)` and `(empty)`)
* `merge <target> <source>... [--ignore-case] [--trim] [--flatten-single]` — merges 2+ source values into `<target>` across scalars and lists
* `map [<mapping_json> | --spec <file.json>] [--ignore-case] [--trim] [--flatten-single]` — applies multi-target value mappings in a single pass
* `list-backups [--json]` / `rollback [--backup <id_or_path>] [--force]`

```bash
# Count entries for each `type` value in notes/ (or across the whole vault / external folders)
python3 _config/scripts/frontmatter_editing/merge_property_values.py count
python3 _config/scripts/frontmatter_editing/merge_property_values.py --all-vault count --by-path --show-files
python3 _config/scripts/frontmatter_editing/merge_property_values.py --path /path/to/vault_a --path /path/to/vault_b count --by-path --json

# Count values for a custom property (e.g., `tape`)
python3 _config/scripts/frontmatter_editing/merge_property_values.py -p tape count

# Dry-run preview and merge 2+ conflicting values into one canonical value
python3 _config/scripts/frontmatter_editing/merge_property_values.py -n -v merge note fleeting zettel
python3 _config/scripts/frontmatter_editing/merge_property_values.py merge note fleeting zettel

# Case-insensitive, whitespace-trimmed merge that collapses 1-item lists to scalars
python3 _config/scripts/frontmatter_editing/merge_property_values.py -p tape merge note fleeting zettel --ignore-case --trim --flatten-single

# Merge across all vault folders outside notes/ (excluding _config/.obsidian/.backups/.git)
python3 _config/scripts/frontmatter_editing/merge_property_values.py --all-vault merge note fleeting zettel

# Map multiple value conventions in a single pass (inline JSON or --spec file)
python3 _config/scripts/frontmatter_editing/merge_property_values.py map '{"fleeting": "note", "zettel": "note", "daily_log": "daily"}'
python3 _config/scripts/frontmatter_editing/merge_property_values.py map --spec type_mapping.json

# Inspect backups and roll back
python3 _config/scripts/frontmatter_editing/merge_property_values.py list-backups
python3 _config/scripts/frontmatter_editing/merge_property_values.py rollback
```

### `frontmatter_editing/normalize_priority.py`
Audits and normalizes `priority` (`-p` / `--property <key>`, defaulting to `priority`) across merged vaults:

* `count` (alias `list`) `[--by-path] [--show-files] [--json]` — counts boolean, numeric, string, empty, and missing values
* `normalize [--empty-as-false] [--add-missing] [--on-invalid warn|error]` — converts numeric values (`> 0` -> `true`, `<= 0` -> `false`) and preserves existing booleans
* `list-backups [--json]` / `rollback [--backup <id_or_path>] [--force]`

```bash
# Count current `priority` values (distinguishing booleans, numbers, strings, empty, missing)
python3 _config/scripts/frontmatter_editing/normalize_priority.py count
python3 _config/scripts/frontmatter_editing/normalize_priority.py --all-vault count --by-path --show-files

# Dry-run preview and normalize (> 0 -> true, <= 0 -> false; booleans preserved)
python3 _config/scripts/frontmatter_editing/normalize_priority.py -n -v normalize
python3 _config/scripts/frontmatter_editing/normalize_priority.py normalize

# Also convert empty/null priority to false, add missing priority: false, or fail on invalid strings
python3 _config/scripts/frontmatter_editing/normalize_priority.py normalize --empty-as-false --add-missing --on-invalid error

# Normalize across an external pre-merge vault directory
python3 _config/scripts/frontmatter_editing/normalize_priority.py --path /path/to/other_vault normalize

# Inspect backups and roll back
python3 _config/scripts/frontmatter_editing/normalize_priority.py list-backups
python3 _config/scripts/frontmatter_editing/normalize_priority.py rollback
```

---

## 5. Vault Environment Bootstrap (One-Time per Vault)

Because `.obsidian/` is local to each vault and never overwritten by `_config/` updates, configure these pointers once per vault (or run `maintenance/onboard_demo_notes.py --bootstrap-obsidian` on a fresh vault):

```bash
# Preview demo note onboarding and .obsidian/ bootstrap
python3 _config/scripts/maintenance/onboard_demo_notes.py --bootstrap-obsidian --dry-run

# Create demo notes and wire .obsidian/templates.json + .obsidian/snippets
python3 _config/scripts/maintenance/onboard_demo_notes.py --bootstrap-obsidian
```

* **Templates:** Set Core Templates (or QuickAdd) template directory to `_config/templates` (`.obsidian/templates.json`).
* **CSS Snippets Symlink:** Link `.obsidian/snippets` directly to `_config/obsidian/css`:
  * **macOS / Linux:** `rm -rf .obsidian/snippets && ln -s ../_config/obsidian/css .obsidian/snippets`
  * **Windows (Admin PowerShell):** `Remove-Item -Recurse -Force .obsidian\snippets -ErrorAction SilentlyContinue; New-Item -ItemType SymbolicLink -Path .obsidian\snippets -Target ..\_config\obsidian\css`
* **Shell Commands:** Point Obsidian Shell Commands to `_config/scripts/<group>/<script>.py` (no `--vault` argument needed when executed inside `<vault_root>`).

---

## 6. Documentation Governance (`whitepaper.md`)

* **Single Documentation File:** `_config/obsidian/documentation/whitepaper.md` is the sole documentation file inside `_config/` and must always reflect the current structure, schemas, scripts, and views of `_config/`.
* **Major Changes:** Propose an updated `whitepaper.md` specification before implementation.
* **Spontaneous Changes:** Document any ad-hoc additions, folder changes, or convention shifts in `whitepaper.md` within the same commit.
