#!/usr/bin/env bash
# Download and cleanly extract vault-config.zip into an Obsidian vault's _config/ folder.
# Designed for public GitHub repositories and Obsidian's Shell Commands plugin.

set -euo pipefail

DEFAULT_REPO="${VAULT_CONFIG_REPO:-Paul3756769/ObsidianSetup}"
REPO="$DEFAULT_REPO"
VAULT_DIR=""

usage() {
  cat <<'EOF'
Usage: pull_vault_config.sh [--vault <path>] [--repo <owner/repo>] [<vault_path>]

Downloads the latest vault-config.zip from GitHub Releases and cleanly replaces
<vault_path>/_config/ without modifying notes/, files/, or .obsidian/.

Defaults:
  vault_path  $OBSIDIAN_VAULT_PATH or current working directory
  repo        $VAULT_CONFIG_REPO or Paul3756769/ObsidianSetup
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    -h|--help)
      usage
      exit 0
      ;;
    --vault)
      if [ "$#" -lt 2 ]; then
        echo "Error: --vault requires a path argument." >&2
        exit 1
      fi
      VAULT_DIR="$2"
      shift 2
      ;;
    --repo)
      if [ "$#" -lt 2 ]; then
        echo "Error: --repo requires an owner/repo argument." >&2
        exit 1
      fi
      REPO="$2"
      shift 2
      ;;
    -*)
      echo "Error: Unknown option '$1'." >&2
      usage >&2
      exit 1
      ;;
    *)
      if [ -n "$VAULT_DIR" ]; then
        echo "Error: Unexpected extra positional argument '$1'." >&2
        exit 1
      fi
      VAULT_DIR="$1"
      shift
      ;;
  esac
done

if [ -z "$VAULT_DIR" ]; then
  VAULT_DIR="${OBSIDIAN_VAULT_PATH:-$PWD}"
fi

if [ ! -d "$VAULT_DIR" ]; then
  echo "Error: Target vault directory does not exist: '$VAULT_DIR'." >&2
  exit 1
fi

VAULT_DIR="$(cd "$VAULT_DIR" && pwd)"
if [ "$VAULT_DIR" = "/" ]; then
  echo "Error: Refusing to operate on filesystem root '/'." >&2
  exit 1
fi

URL="https://github.com/${REPO}/releases/latest/download/vault-config.zip"
TMP_DIR="$(mktemp -d)"
cleanup() {
  rm -rf "$TMP_DIR"
}
trap cleanup EXIT

curl -fsSL "$URL" -o "$TMP_DIR/vault-config.zip"
unzip -oq "$TMP_DIR/vault-config.zip" -d "$TMP_DIR/extract"

if [ ! -d "$TMP_DIR/extract/_config" ]; then
  echo "Error: Archive does not contain expected '_config/' root directory." >&2
  exit 1
fi

rm -rf "$VAULT_DIR/_config"
mv "$TMP_DIR/extract/_config" "$VAULT_DIR/_config"

echo "Updated '$VAULT_DIR/_config' from '$URL'."
