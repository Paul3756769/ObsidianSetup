# Bulk Frontmatter & Tag Editing

Zero-dependency Python CLI scripts in `scripts/` for safe, reversible schema migrations and tag refactoring across `notes/`.

## Shared Guarantees

* **Lossless preservation:** Untouched frontmatter keys, nested structures, comments, line endings (`\n` / `\r\n`), and markdown bodies are preserved verbatim.
* **Vault path resolution:** Uses `vault_utils.resolve_vault_root` (`--vault`, `OBSIDIAN_VAULT_PATH`, or script-relative fallback) and checks that `notes/` exists.
* **Dry-run previews:** Pass `-n` / `--dry-run` to preview changes without modifying notes or creating backups.
* **Reversibility:** Every mutating run creates a timestamped backup session in `<vault_root>/.backups/` containing original file copies and SHA-256 checksums (`manifest.json`). Roll back with `rollback`, which aborts if files were modified after the backup unless `--force` is passed.
* **Filtering:** Scope operations using `--type`, `--where key=value`, `--where key!=value`, `--has-key`, `--missing-key`, `--has-tag`, `--glob`, or `--files`.

## `bulk_frontmatter.py`

Bulk frontmatter schema manipulation:

* `add <key> <value>` (`--json`, `--overwrite`)
* `set <key> <value>` (`--json`, `--if-exists`, `--only-empty`)
* `rename <old_key> <new_key>` (`--overwrite`)
* `delete <key> [<key>...]`
* `copy <src_key> <dst_key>` (`--overwrite`)
* `cast <key> <list|string|bool|int|float>`
* `map-values <key> <mapping_json>` (`--default`, `--json`)
* `merge-fields <dst_key> <src_key>...` (`--keep-sources`)
* `migrate [<spec.json> | --spec-json <json>]` — executes ordered migration pipelines
* `list-backups` / `rollback [--backup <id_or_path>] [--force]`

## `bulk_tags.py`

Bulk tag refactoring across YAML `tags` frontmatter and inline `#tags` (skipping fenced code blocks, inline code, and URLs):

* `rename <old_tag> <new_tag>` (`--prefix` to also rename nested `old_tag/*` subtags)
* `merge <target_tag> <source_tag>...` (`--prefix`) — merges and deduplicates
* `add <tag>...` — adds tags to frontmatter `tags`
* `remove <tag>...` (`--prefix`)
* `normalize [--lowercase] [--sort]` — deduplicates and normalizes tags
* `list [--json]` — audits tag counts across matching notes
* `list-backups` / `rollback [--backup <id_or_path>] [--force]`
