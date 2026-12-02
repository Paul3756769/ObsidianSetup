# Vault Configuration & Architecture Specification

**Version:** 1.4.0  
**Status:** Active Baseline  
**Scope:** Standalone Config Package (`demo-vault/_config/`) + GitHub Releases CI/CD Deployment

---

## 1. Repository & Directory Structure

The repository separates development/testing (`demo-vault/`) from deployment tooling (`vault_config_scripts/` and `.github/workflows/`). Only `demo-vault/_config/` is packaged into `vault-config.zip` (with `_config/` as the archive root).

```text
<repo_root>/
├── .github/workflows/release.yml   # Packages demo-vault/_config/ -> vault-config.zip on push to main
├── .gitignore                      # Excludes demo-vault/.obsidian/, Python caches, OS junk
├── ReadMe.md
├── vault_config_scripts/           # Pull scripts for production vaults (Shell Commands)
│   ├── pull_vault_config.sh
│   └── pull_vault_config.ps1
└── demo-vault/                     # Local dev/test vault (open in Obsidian)
    ├── .backups/                   # Untracked reversible backup sessions for bulk scripts
    ├── .obsidian/                  # Gitignored local app state (excluded from release)
    ├── files/                      # Test attachments & media (excluded from release)
    ├── notes/                      # Test Markdown notes (excluded from release)
    └── _config/                    # Standalone deliverable packaged as vault-config.zip
        ├── templates/              # Platform-agnostic Mustache templates
        │   ├── daily.md
        │   ├── journal.md
        │   ├── note.md
        │   └── thread.md
        ├── obsidian/               # Visible Obsidian-specific artifacts (NOT .obsidian/)
        │   ├── bases/              # .base YAML view definitions
        │   ├── css/                # Custom CSS snippets (symlinked to .obsidian/snippets)
        │   ├── dashboards/         # Dashboard notes operating on notes/ (Home.md)
        │   ├── dataview/           # Dataview query blocks and shared JS view scripts (scripts/)
        │   └── documentation/      # Architecture & feature documentation
        └── scripts/                # General-purpose Python scripts & dev test suite
            ├── requirements.txt    # Python dependencies (pure stdlib >= 3.10)
            ├── onboard_demo_notes.py
            ├── tests/              # Automated unit & integration tests
            ├── vault_utils.py
            ├── frontmatter_utils.py
            ├── create_daily_note.py
            ├── create_journal_note.py
            ├── create_note.py
            ├── create_thread_note.py
            ├── rename_notes.py
            ├── bulk_frontmatter.py
            └── bulk_tags.py
```

---

## 2. Data & Portability Contracts

### `notes/` (Content Layer)
* **Format:** Standard Markdown with YAML frontmatter and `[[wikilinks]]`.
* **Restrictions:** Must remain 100% tool-agnostic. No Dataview queries, `.base` embeds, inline HTML/CSS, or proprietary plugin syntax inside content notes.

### `templates/` (Template Layer)
* **Format:** Platform-agnostic Markdown + YAML frontmatter using standard Mustache/Core-compatible tokens (`{{title}}`, `{{date:YYYY-MM-DD}}`, `{{time:HH:mm}}`, or QuickAdd `{{VALUE:...}}` prompts).
* **Restrictions:** Never use Templater JavaScript (`<% ... %>`) or Obsidian-only execution tags inside templates.

### `_config/scripts/` (Automation & Test Layer)
* **Format:** Portable Python scripts executable both from Obsidian (e.g., Shell Commands) and standalone CLI/external workflows.
* **Goal:** Migrate complex logic and transformations out of Obsidian plugins into standard Python modules here.
* **Vault Path Resolution:** Scripts must never rely on `os.getcwd()` or purely hardcoded paths. Resolve `<vault_root>` in priority order:
  1. `--vault` CLI argument (explicit override for tests/external runs)
  2. `OBSIDIAN_VAULT_PATH` environment variable
  3. Relative fallback from script location: `Path(__file__).resolve().parents[2]` (when inside `_config/scripts/`)
* **Safety Check:** Verify `(vault_root / "notes").is_dir()` before reading or writing files.
* **Tests & Onboarding:** `_config/scripts/tests/` houses the automated `unittest` suite; `_config/scripts/onboard_demo_notes.py` populates demo notes on fresh clones and optionally bootstraps `.obsidian/`.

### `_config/obsidian/` (Presentation & Documentation Layer)
* **Purpose:** Houses non-portable, Obsidian-specific views, styling, and vault documentation operating on `notes/` without mutating data contracts.
* **Subfolders:**
  * `bases/` — `.base` YAML definitions.
  * `dataview/` — Reusable Dataview/DataviewJS view notes, with shared JavaScript utilities and renderers placed in `dataview/scripts/` (loaded via `dv.app.vault.adapter.read("_config/obsidian/dataview/scripts/...")`).
  * `dashboards/` — Aggregated dashboard notes (use `cssclasses` in frontmatter for layout styling).
  * `css/` — Modular custom CSS snippets (prefix with load-order numbers, e.g., `00-tokens.css`, `10-dashboards.css`; use Obsidian CSS variables).
  * `documentation/` — Vault specification and feature docs (`whitepaper.md`, `journal.md`, `notes.md`, `bulk_editing.md`).

---

## 3. Environment Bootstrap (One-Time per Vault)

Because `.obsidian/` is untracked and never overwritten by releases, configure these local pointers once per vault (or run `python3 _config/scripts/onboard_demo_notes.py --bootstrap-obsidian`):

* **Templates:** Set Core Templates (or QuickAdd) template directory to `_config/templates`.
* **CSS Snippets Symlink:** Link `.obsidian/snippets` directly to `_config/obsidian/css`:
  * **macOS / Linux:** `rm -rf .obsidian/snippets && ln -s ../_config/obsidian/css .obsidian/snippets`
  * **Windows (Admin PowerShell):** `Remove-Item -Recurse -Force .obsidian\snippets -ErrorAction SilentlyContinue; New-Item -ItemType SymbolicLink -Path .obsidian\snippets -Target ..\_config\obsidian\css`
* **Shell Commands:** Point commands to `_config/scripts/<script>.py` (no path arguments needed for default vault execution).

---

## 4. CI/CD Deployment & Change Management

### Deployment Flow (`dev` -> `prod`)
1. **Develop:** Edit `demo-vault/_config/` (`templates/`, `obsidian/`, or `scripts/`), test in Obsidian with `demo-vault/`, and run `python3 -m unittest discover -s demo-vault/_config/scripts/tests -v`.
2. **Release via GitHub Actions:** Pushing to `main` triggers `.github/workflows/release.yml`, which zips only `demo-vault/_config/` (with `_config/` as archive root, excluding `__pycache__`, `.DS_Store`, etc.) and overwrites `vault-config.zip` on the `latest` GitHub Release.
3. **Pull to Production (No `git pull`):** Run `vault_config_scripts/pull_vault_config.sh` (or `.ps1` on Windows) via Obsidian's Shell Commands plugin to download and cleanly replace `<prod_vault>/_config/`. Reload Obsidian if CSS or views changed.

### Documentation Governance (`whitepaper.md`)
* **Single Source of Truth:** `whitepaper.md` must always reflect the current structure and conventions of the vault.
* **Major Changes:** Must begin by proposing an updated `whitepaper.md` specification before implementation.
* **Spontaneous Changes:** Any ad-hoc additions, folder changes, or convention shifts must be documented in `whitepaper.md` within the same commit.
