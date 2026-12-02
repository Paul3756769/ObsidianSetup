"""Shared vault path resolution and validation utilities."""

from pathlib import Path
import os


def resolve_config_dir(vault_root: Path) -> Path:
    """Return the vault's configuration root directory (``<vault_root>/_config``)."""
    return vault_root / "_config"


def resolve_vault_root(
    vault_arg: str | None = None,
    script_path: Path | None = None,
) -> Path:
    """Resolve the Obsidian vault root and verify its notes/ directory exists.

    Priority order:
    1. Explicit ``--vault`` CLI argument
    2. ``OBSIDIAN_VAULT_PATH`` environment variable
    3. Relative fallback from script location (``_config/scripts/`` -> ``parents[2]``,
       or legacy ``scripts/`` -> ``parents[1]``)
    """
    if vault_arg:
        vault_root = Path(vault_arg).expanduser().resolve()
    elif env_vault := os.environ.get("OBSIDIAN_VAULT_PATH"):
        vault_root = Path(env_vault).expanduser().resolve()
    else:
        anchor = (script_path or Path(__file__)).resolve()
        if len(anchor.parents) > 2 and anchor.parents[1].name == "_config":
            vault_root = anchor.parents[2]
        else:
            vault_root = anchor.parents[1]

    notes_dir = vault_root / "notes"
    if not notes_dir.is_dir():
        raise FileNotFoundError(
            f"Safety check failed: notes directory not found at '{notes_dir}'. "
            f"Resolved vault root: '{vault_root}'."
        )

    return vault_root
