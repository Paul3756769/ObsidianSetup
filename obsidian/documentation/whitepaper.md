# Vault Configuration & Architecture Specification

**Version:** 1.3.0  
**Status:** Active Baseline  
**Scope:** Single-Root Vault (`<vault_root>` = Git Repository & Dev/Prod Environment)

---

## 1. Repository & Directory Structure

The repository root **is** the Obsidian vault. Git tracks only `.gitignore`, `ReadMe.md`, `templates/`, `obsidian/`, `scripts/`, and `notes/.gitkeep`; all note content and dot-folders (`.obsidian/`, `.backups/`, `.trash/`) are untracked.

```text
<vault_root>/                  # Cloned Git repository & Obsidian vault root
├── .gitignore                 # Strict allowlist tracking config/scripts only
├── .backups/                  # Untracked reversible backup sessions for bulk scripts
├── .obsidian/                 # Untracked local app state (snippets/ symlinked)
├── ReadMe.md                  # Quickstart & onboarding guide
├── templates/                 # Platform-agnostic Mustache templates
│   ├── daily.md
│   ├── journal.md
│   ├── note.md
│   └── thread.md
├── obsidian/                  # Obsidian-specific artifacts
│   ├── bases/                 # .base YAML view definitions
│   ├── css/                   # Custom CSS snippets (symlinked to .obsidian/snippets)
│   ├── dashboards/            # Dashboard notes operating on notes/ (Home.md)
│   ├── dataview/              # Dataview query blocks and shared JS view scripts (scripts/)
│   └── documentation/         # Architecture & feature documentation (whitepaper.md, daily.md, threads.md, etc.)
├── scripts/                   # General-purpose Python scripts & dev test suite
│   ├── requirements.txt       # Python dependencies (pure stdlib >= 3.10)
│   ├── onboard_demo_notes.py  # Onboarding script for demo notes & .obsidian bootstrap
│   ├── tests/                 # Automated unit & integration tests
│   ├── vault_utils.py
│   ├── frontmatter_utils.py
│   ├── create_daily_note.py
│   ├── create_journal_note.py
│   ├── create_note.py
│   ├── create_thread_note.py
│   ├── rename_notes.py
│   ├── bulk_frontmatter.py
│   └── bulk_tags.py
└── notes/                     # Vault content (.gitkeep tracked; *.md ignored)
```

---

## 2. Data & Portability Contracts

### `notes/` (Content Layer)
* **Format:** Standard Markdown with YAML frontmatter and `[[wikilinks]]`.
* **Restrictions:** Must remain 100% tool-agnostic. No Dataview queries, `.base` embeds, inline HTML/CSS, or proprietary plugin syntax inside content notes.

### `templates/` (Template Layer)
* **Format:** Platform-agnostic Markdown + YAML frontmatter using standard Mustache/Core-compatible tokens (`{{title}}`, `{{date:YYYY-MM-DD}}`, `{{time:HH:mm}}`, or QuickAdd `{{VALUE:...}}` prompts).
* **Restrictions:** Never use Templater JavaScript (`<% ... %>`) or Obsidian-only execution tags inside templates.

### `scripts/` (Automation & Test Layer)
* **Format:** Portable Python scripts executable both from Obsidian (e.g., Shell Commands) and standalone CLI/external workflows.
* **Goal:** Migrate complex logic and transformations out of Obsidian plugins into standard Python modules here.
* **Vault Path Resolution:** Scripts must never rely on `os.getcwd()` or purely hardcoded paths. Resolve `<vault_root>` in priority order:
  1. `--vault` CLI argument (explicit override for tests/external runs)
  2. `OBSIDIAN_VAULT_PATH` environment variable
  3. Relative fallback from script location: `Path(__file__).resolve().parents[1]`
* **Safety Check:** Verify `(vault_root / "notes").is_dir()` before reading or writing files.
* **Tests & Onboarding:** `scripts/tests/` houses the automated `unittest` suite; `scripts/onboard_demo_notes.py` populates demo notes on fresh clones and optionally bootstraps `.obsidian/`.

### `obsidian/` (Presentation & Documentation Layer)
* **Purpose:** Houses non-portable, Obsidian-specific views, styling, and vault documentation operating on `notes/` without mutating data contracts.
* **Subfolders:**
  * `bases/` — `.base` YAML definitions.
  * `dataview/` — Reusable Dataview/DataviewJS view notes, with shared JavaScript utilities and renderers placed in `dataview/scripts/` (loaded via `dv.app.vault.adapter.read("obsidian/dataview/scripts/...")`).
  * `dashboards/` — Aggregated dashboard notes (use `cssclasses` in frontmatter for layout styling).
  * `css/` — Modular custom CSS snippets (prefix with load-order numbers, e.g., `00-tokens.css`, `10-dashboards.css`; use Obsidian CSS variables).
  * `documentation/` — Vault specification and feature docs (`whitepaper.md`, `journal.md`, `notes.md`, `bulk_editing.md`).

---

## 3. Environment Bootstrap (One-Time per Vault)

Because `.obsidian/` is untracked, configure these local pointers once after cloning (or run `python3 scripts/onboard_demo_notes.py --bootstrap-obsidian`):

* **Templates:** Set Core Templates (or QuickAdd) template directory to `templates`.
* **CSS Snippets Symlink:** Link `.obsidian/snippets` directly to `obsidian/css`:
  * **macOS / Linux:** `rm -rf .obsidian/snippets && ln -s ../obsidian/css .obsidian/snippets`
  * **Windows (Admin PowerShell):** `Remove-Item -Recurse -Force .obsidian\snippets -ErrorAction SilentlyContinue; New-Item -ItemType SymbolicLink -Path .obsidian\snippets -Target ..\obsidian\css`
* **Shell Commands:** Point commands to `scripts/<script>.py` (no path arguments needed for default vault execution).

---

## 4. Git Deployment & Change Management

### Deployment Flow (`dev` -> `prod`)
1. **Develop:** Edit `templates/`, `obsidian/`, or `scripts/` directly in the dev vault and validate against `notes/` and `python3 -m unittest discover -s scripts/tests -v`.
2. **Commit & Push:** Commit validated changes and push to remote (`.gitignore` guarantees `notes/` content and `.obsidian/` are never committed).
3. **Pull to Production:** Run `git pull` at the root of the production vault and reload Obsidian if CSS or views changed.

### Documentation Governance (`whitepaper.md`)
* **Single Source of Truth:** `whitepaper.md` must always reflect the current structure and conventions of the vault.
* **Major Changes:** Must begin by proposing an updated `whitepaper.md` specification before implementation.
* **Spontaneous Changes:** Any ad-hoc additions, folder changes, or convention shifts must be documented in `whitepaper.md` within the same commit.
