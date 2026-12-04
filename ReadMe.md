# Obsidian Vault & Automation Environment

This repository develops, tests, and packages a standalone Obsidian vault configuration package (`demo-vault/_config/`) and deploys it to production vaults via GitHub Releases without requiring production vaults to run `git pull`.

## Repository Structure

```text
.
├── .github/
│   └── workflows/
│       └── release.yml          # Packages demo-vault/_config/ -> vault-config.zip on push to master
├── .gitignore                   # Ignores demo-vault/.obsidian/, .backups/, Python caches, OS artifacts
├── ReadMe.md
├── vault_config_scripts/        # Pull & clean-extract scripts for production vaults
│   ├── pull_vault_config.sh     # macOS/Linux deployment script
│   └── pull_vault_config.ps1    # Windows PowerShell deployment script
└── demo-vault/                  # Complete local dev/test vault (open this folder in Obsidian)
    ├── .backups/                # Untracked reversible backup sessions for bulk scripts
    ├── .obsidian/               # Gitignored local Obsidian state (excluded from release)
    ├── _config/                 # Standalone deliverable packaged as vault-config.zip
    │   ├── templates/           # Platform-agnostic Mustache templates
    │   ├── obsidian/            # Views, dashboards, DataviewJS, CSS snippets, whitepaper
    │   └── scripts/             # Python automation scripts, tests/, requirements.txt
    ├── notes/                   # Test Markdown notes (excluded from release)
    └── files/                   # Test attachments and media (excluded from release)
```

## Quick Onboarding (Local Development)

1. **Install Python dependencies** (pure Python `>= 3.10` standard library; no third-party packages required):
   ```bash
   pip install -r demo-vault/_config/scripts/requirements.txt
   ```
2. **Bootstrap `demo-vault/.obsidian/` pointers and create demo notes**:
   ```bash
   python3 demo-vault/_config/scripts/maintenance/onboard_demo_notes.py --bootstrap-obsidian
   ```
   *(To wire up `.obsidian/templates.json` and `.obsidian/snippets` manually without generating demo notes, symlink `demo-vault/.obsidian/snippets -> ../_config/obsidian/css` and set Core Templates folder to `_config/templates`.)*
3. **Open `demo-vault/` as a Vault in Obsidian** and enable the **Dataview** (and optionally **Shell Commands**) community plugin.

## Running Tests

```bash
python3 -m unittest discover -s demo-vault/_config/scripts/tests -v
```

## CI/CD Deployment Flow (`dev` -> `prod`)

1. **Develop & Test Locally:** Edit `demo-vault/_config/` (`templates/`, `obsidian/`, or `scripts/`), verify views and commands in Obsidian against `demo-vault/`, and run the `unittest` suite above.
2. **Release via GitHub Actions:** Pushing to `master` (or running `workflow_dispatch`) triggers [`.github/workflows/release.yml`](.github/workflows/release.yml), which:
   - Zips only `demo-vault/_config/` into `vault-config.zip` with `_config/` as the archive root (excluding `__pycache__`, `*.py[cod]`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.venv`, `.DS_Store`, `._*`, `Thumbs.db`, `Desktop.ini`).
   - Force-updates the `latest` tag and uploads/overwrites `vault-config.zip` on the `latest` GitHub Release.
3. **Pull to Production (No `git pull`):** Run the platform pull script via Obsidian's **Shell Commands** plugin (or terminal) to download `vault-config.zip` and cleanly replace `<prod_vault>/_config/` without touching `notes/`, `files/`, or `.obsidian/`. Reload Obsidian if CSS or Dataview scripts changed.

- **macOS / Linux (Bash):**
  ```bash
  bash /path/to/vault_config_scripts/pull_vault_config.sh "{{vault_path}}"
  ```
  Or run directly without cloning the repo:
  ```bash
  curl -fsSL https://raw.githubusercontent.com/Paul3756769/ObsidianSetup/master/vault_config_scripts/pull_vault_config.sh | bash -s -- "{{vault_path}}"
  ```
- **Windows (PowerShell):**
  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File "C:\path\to\vault_config_scripts\pull_vault_config.ps1" -VaultPath "{{vault_path}}"
  ```

Both pull scripts default `repo` to `Paul3756769/ObsidianSetup` (overridable via `VAULT_CONFIG_REPO` or `--repo` / `-Repo`) and `vault_path` to `OBSIDIAN_VAULT_PATH` or the current working directory (overridable via `--vault` / `-VaultPath` or positional argument).

## `_config` Architecture Documentation

See [`demo-vault/_config/obsidian/documentation/whitepaper.md`](demo-vault/_config/obsidian/documentation/whitepaper.md) for the single-file specification of the `_config/` package, note contracts, templates, DataviewJS views, and Python automation scripts.
