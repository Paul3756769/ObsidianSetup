# Obsidian Vault & Automation Environment

This repository **is** both the Obsidian vault and the development environment.

## Tracked Structure

Only the configuration, templates, scripts, and empty `notes/` scaffold are tracked in Git:

```text
.
├── .gitignore
├── ReadMe.md
├── templates/      # Platform-agnostic Mustache templates (journal.md, note.md)
├── obsidian/       # Obsidian views, dashboards, DataviewJS, CSS snippets, docs
├── scripts/        # Python automation scripts, tests/, requirements.txt, onboarding
└── notes/          # Vault notes (.gitkeep tracked; note *.md content ignored)
```

All dot-folders (`.obsidian/`, `.backups/`, `.trash/`, `.venv/`) and `notes/*` (except `.gitkeep`) are excluded via `.gitignore`.

## Quick Onboarding (Fresh Clone)

1. **Install Python dependencies** (currently pure Python >= 3.10 stdlib):
   ```bash
   pip install -r scripts/requirements.txt
   ```
2. **Bootstrap `.obsidian/` pointers and create demo notes** (optional in production if you already have notes):
   ```bash
   python3 scripts/onboard_demo_notes.py --bootstrap-obsidian
   ```
   *(If you only want to wire up `.obsidian/templates.json` and `.obsidian/snippets` without demo notes, symlink `.obsidian/snippets -> ../obsidian/css` and set Core Templates folder to `templates`.)*
3. **Open this folder as a Vault in Obsidian** and enable the **Dataview** community plugin.

## Running Tests

```bash
python3 -m unittest discover -s scripts/tests -v
```

## Documentation

See [`obsidian/documentation/whitepaper.md`](obsidian/documentation/whitepaper.md) for the full vault specification and architecture contracts.
