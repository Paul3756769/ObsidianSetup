Design a repository setup and CI/CD release pipeline for an Obsidian vault configuration package with the following structure and deployment rules:

1. **Repository & Directory Structure:**
   - `demo-vault/`: A complete local test vault used for development and testing in Obsidian.
   - `demo-vault/_config/`: The standalone deliverable directory containing:
     - `templates/` (note templates)
     - `scripts/` (Python automation scripts)
     - `obsidian/` (custom views, dashboards, or configuration files — explicitly a visible `obsidian/` folder, NOT the hidden `.obsidian/` system directory)
   - `demo-vault/notes/`: Test Markdown notes (excluded from release).
   - `demo-vault/files/`: Test attachments and media (excluded from release).
   - `demo-vault/.obsidian/`: Local dev-only Obsidian state (gitignored and excluded from release).

2. **Deployment & Release Requirements:**
   - Production vaults must NOT use `git pull` to deploy or update.
   - Configure a GitHub Actions workflow triggered automatically on every push to the `main` branch.
   - The workflow must zip ONLY the `demo-vault/_config/` directory (preserving `_config/` as the root folder inside the archive, excluding `__pycache__`, `.DS_Store`, etc.) and publish/overwrite it as a release asset (`vault-config.zip`) on GitHub Releases.

3. **Deliverables Needed:**
   - The exact `.gitignore` file to keep local Obsidian workspace state and Python caches out of the repo.
   - The complete `.github/workflows/release.yml` GitHub Actions workflow.
   - Cross-platform CLI commands (macOS/Linux Bash and Windows PowerShell) to download and cleanly extract `vault-config.zip` into a production Obsidian vault via the Shell Commands plugin.