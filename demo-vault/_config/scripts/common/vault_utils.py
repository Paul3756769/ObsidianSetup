"""Shared vault path resolution and validation utilities."""

from pathlib import Path
import os


def resolve_config_dir(vault_root: Path) -> Path:
    """Return the vault's configuration root directory (``<vault_root>/_config``)."""
    return vault_root / "_config"


def resolve_vault_root(
    vault_arg: str | None = None,
    script_path: Path | None = None,
    *,
    require_notes: bool = True,
) -> Path:
    """Resolve the Obsidian vault root and verify it is a valid vault directory.

    Priority order:
    1. Explicit ``--vault`` CLI argument
    2. ``OBSIDIAN_VAULT_PATH`` environment variable
    3. Relative fallback from script location (walks upward to ``_config`` parent,
       or legacy ``scripts`` parent)
    """
    if vault_arg:
        vault_root = Path(vault_arg).expanduser().resolve()
    elif env_vault := os.environ.get("OBSIDIAN_VAULT_PATH"):
        vault_root = Path(env_vault).expanduser().resolve()
    else:
        anchor = (script_path or Path(__file__)).resolve()
        vault_root = None
        for parent in anchor.parents:
            if parent.name == "_config":
                vault_root = parent.parent
                break
        if vault_root is None:
            for parent in anchor.parents:
                if parent.name == "scripts":
                    vault_root = parent.parent
                    break
        if vault_root is None:
            vault_root = anchor.parents[1] if len(anchor.parents) > 1 else anchor.parent

    if not vault_root.is_dir():
        raise FileNotFoundError(
            f"Safety check failed: vault directory not found at '{vault_root}'."
        )

    if require_notes:
        notes_dir = vault_root / "notes"
        if not notes_dir.is_dir():
            raise FileNotFoundError(
                f"Safety check failed: notes directory not found at '{notes_dir}'. "
                f"Resolved vault root: '{vault_root}'."
            )

    return vault_root
