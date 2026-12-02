# Obsidian Vault & Automation Environment

This repository develops, tests, and packages an Obsidian vault configuration package (`_config/`) without requiring production vaults to run `git pull`.

## Repository Structure

```text
.
├── .github/
│   └── workflows/
│       └── release.yml          # Zips demo-vault/_config/ into vault-config.zip on push to main
├── .gitignore                   # Ignores demo-vault/.obsidian/, Python caches, and OS artifacts
├── ReadMe.md
├── vault_config_scripts/        # Deployment scripts for production vaults
│   ├── pull_vault_config.sh     # macOS/Linux pull & clean-extract script
│   └── pull_vault_config.ps1    # Windows PowerShell pull & clean-extract script
└── demo-vault/                  # Complete local dev/test vault (open this folder in Obsidian)
    ├── .obsidian/               # Gitignored local Obsidian state (excluded from release)
    ├── _config/                 # Standalone deliverable packaged as vault-config.zip
    │   ├── templates/           # Platform-agnostic Mustache templates
    │   ├── obsidian/            # Views, dashboards, DataviewJS, CSS snippets, docs
    │   └── scripts/             # Python automation scripts, tests/, requirements.txt
    ├── notes/                   # Test Markdown notes (excluded from release)
    └── files/                   # Test attachments and media (excluded from release)
```

## Quick Onboarding (Local Development)

1. **Install Python dependencies** (currently pure Python >= 3.10 stdlib):
   ```bash
   pip install -r demo-vault/_config/scripts/requirements.txt
   ```
2. **Bootstrap `demo-vault/.obsidian/` pointers and create demo notes**:
   ```bash
   python3 demo-vault/_config/scripts/onboard_demo_notes.py --bootstrap-obsidian
   ```
   *(If you only want to wire up `.obsidian/templates.json` and `.obsidian/snippets` without demo notes, symlink `demo-vault/.obsidian/snippets -> ../_config/obsidian/css` and set Core Templates folder to `_config/templates`.)*
3. **Open `demo-vault/` as a Vault in Obsidian** and enable the **Dataview** community plugin.

## Running Tests

```bash
python3 -m unittest discover -s demo-vault/_config/scripts/tests -v
```

## Production Deployment (No `git pull`)

Every push to `main` triggers [`.github/workflows/release.yml`](.github/workflows/release.yml), which packages `demo-vault/_config/` into `vault-config.zip` (with `_config/` as the archive root) and overwrites the `latest` release asset on GitHub Releases.

To update a production vault from Obsidian's **Shell Commands** plugin:

- **macOS / Linux (Bash):**
  ```bash
  bash /path/to/vault_config_scripts/pull_vault_config.sh "{{vault_path}}"
  ```
  Or run directly without cloning the repo:
  ```bash
  curl -fsSL https://raw.githubusercontent.com/Paul3756769/ObsidianSetup/main/vault_config_scripts/pull_vault_config.sh | bash -s -- "{{vault_path}}"
  ```
- **Windows (PowerShell):**
  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File "C:\path\to\vault_config_scripts\pull_vault_config.ps1" -VaultPath "{{vault_path}}"
  ```

## Documentation

See [`demo-vault/_config/obsidian/documentation/whitepaper.md`](demo-vault/_config/obsidian/documentation/whitepaper.md) for the full vault specification and architecture contracts.
