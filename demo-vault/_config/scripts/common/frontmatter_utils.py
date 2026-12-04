"""Shared lossless YAML frontmatter editing, filtering, and backup/rollback utilities."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
from typing import Any

TOP_LEVEL_KEY_RE = re.compile(r'^([A-Za-z0-9_.-]+|"[^"\n]+"|\'[^\'\n]+\')\s*:(.*)$')
LIST_ITEM_RE = re.compile(r"^\s*-\s*(.*)$")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def detect_newline(text: str) -> str:
    if "\r\n" in text:
        return "\r\n"
    return "\n"


def _strip_quotes(s: str) -> str:
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        inner = s[1:-1]
        if s[0] == '"':
            inner = inner.replace('\\"', '"').replace("\\\\", "\\")
        else:
            inner = inner.replace("''", "'")
        return inner
    return s


def _split_inline_list(inner: str) -> list[str]:
    """Split a YAML inline list body respecting single and double quotes."""
    items: list[str] = []
    buf: list[str] = []
    quote: str | None = None
    escape = False

    for ch in inner:
        if escape:
            buf.append(ch)
            escape = False
            continue
        if ch == "\\" and quote == '"':
            buf.append(ch)
            escape = True
            continue
        if quote is not None:
            buf.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in ('"', "'"):
            quote = ch
            buf.append(ch)
            continue
        if ch == ",":
            item = "".join(buf).strip()
            if item:
                items.append(item)
            buf.clear()
            continue
        buf.append(ch)

    tail = "".join(buf).strip()
    if tail:
        items.append(tail)
    return items


def parse_scalar(raw: str) -> Any:
    """Parse a YAML scalar or inline list value."""
    val = raw.strip()
    if val == "" or val in ("null", "Null", "NULL", "~"):
        return None
    if val in ("true", "True", "TRUE"):
        return True
    if val in ("false", "False", "FALSE"):
        return False
    if val == "[]":
        return []
    if val == "{}":
        return {}
    if len(val) >= 2 and (
        (val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")
    ):
        return _strip_quotes(val)
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [parse_scalar(part) for part in _split_inline_list(inner)]
    if re.fullmatch(r"-?\d+", val):
        return int(val)
    if re.fullmatch(r"-?\d+\.\d+", val):
        return float(val)
    return val


def format_scalar(val: Any) -> str:
    """Format a Python scalar into safe YAML."""
    if val is None:
        return "null"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        return str(val)
    s = str(val)
    needs_quotes = (
        s == ""
        or s.strip() != s
        or any(ch in s for ch in (":", "#", "[", "]", "{", "}", ",", "&", "*", "!", "|", ">", "%", "@", "`"))
        or s.lower() in ("true", "false", "null", "~", "yes", "no", "on", "off")
        or bool(re.fullmatch(r"-?\d+(?:\.\d+)?", s))
        or s.startswith("-")
    )
    if needs_quotes:
        escaped = s.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return s


def format_key(key: str) -> str:
    if re.fullmatch(r"[A-Za-z0-9_.-]+", key):
        return key
    escaped = key.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


@dataclass
class FrontmatterEntry:
    key: str | None
    value: Any = None
    raw_lines: list[str] = field(default_factory=list)
    modified: bool = False
    renamed_from: str | None = None

    def render(self, newline: str) -> str:
        if not self.modified and self.raw_lines:
            if self.renamed_from is not None and self.key is not None:
                first = self.raw_lines[0]
                colon_idx = first.find(":")
                if colon_idx != -1:
                    rest = first[colon_idx:]
                    rendered_first = f"{format_key(self.key)}{rest}"
                    lines = [rendered_first] + self.raw_lines[1:]
                    return "".join(lines)
            return "".join(self.raw_lines)

        if self.key is None:
            return "".join(self.raw_lines)

        k_str = format_key(self.key)
        return _serialize_kv(k_str, self.value, newline)


def _serialize_kv(k_str: str, val: Any, newline: str, indent: int = 0) -> str:
    pad = " " * indent
    if isinstance(val, list):
        if len(val) == 0:
            return f"{pad}{k_str}: []{newline}"
        lines = [f"{pad}{k_str}:{newline}"]
        for item in val:
            if isinstance(item, dict):
                first = True
                for sub_k, sub_v in item.items():
                    if first:
                        lines.append(f"{pad}  - {format_key(str(sub_k))}: {format_scalar(sub_v)}{newline}")
                        first = False
                    else:
                        lines.append(f"{pad}    {format_key(str(sub_k))}: {format_scalar(sub_v)}{newline}")
            else:
                lines.append(f"{pad}  - {format_scalar(item)}{newline}")
        return "".join(lines)
    if isinstance(val, dict):
        if len(val) == 0:
            return f"{pad}{k_str}: {{}}{newline}"
        lines = [f"{pad}{k_str}:{newline}"]
        for sub_k, sub_v in val.items():
            lines.append(_serialize_kv(format_key(str(sub_k)), sub_v, newline, indent + 2))
        return "".join(lines)
    if val is None:
        return f"{pad}{k_str}:{newline}"
    if isinstance(val, str) and "\n" in val:
        lines = [f"{pad}{k_str}: |{newline}"]
        for sub_line in val.splitlines():
            lines.append(f"{pad}  {sub_line}{newline}")
        return "".join(lines)
    return f"{pad}{k_str}: {format_scalar(val)}{newline}"


@dataclass
class FrontmatterDocument:
    entries: list[FrontmatterEntry]
    body: str
    had_frontmatter: bool
    newline: str = "\n"

    def keys(self) -> list[str]:
        return [e.key for e in self.entries if e.key is not None]

    def has(self, key: str) -> bool:
        return any(e.key == key for e in self.entries)

    def get(self, key: str, default: Any = None) -> Any:
        for e in self.entries:
            if e.key == key:
                return e.value
        return default

    def as_dict(self) -> dict[str, Any]:
        return {e.key: e.value for e in self.entries if e.key is not None}

    def set(self, key: str, value: Any, force_normalize: bool = False) -> bool:
        for e in self.entries:
            if e.key == key:
                if not force_normalize and e.value == value and type(e.value) is type(value):
                    return False
                e.value = value
                e.modified = True
                return True
        self.entries.append(FrontmatterEntry(key=key, value=value, modified=True))
        return True

    def add(self, key: str, value: Any, overwrite: bool = False) -> bool:
        if self.has(key):
            if not overwrite:
                return False
            return self.set(key, value)
        self.entries.append(FrontmatterEntry(key=key, value=value, modified=True))
        return True

    def delete(self, key: str) -> bool:
        before = len(self.entries)
        self.entries = [e for e in self.entries if e.key != key]
        return len(self.entries) != before

    def rename(self, old_key: str, new_key: str, overwrite: bool = False) -> bool:
        if old_key == new_key or not self.has(old_key):
            return False
        if self.has(new_key):
            if not overwrite:
                return False
            self.delete(new_key)
        for e in self.entries:
            if e.key == old_key:
                if e.renamed_from is None and not e.modified:
                    e.renamed_from = old_key
                e.key = new_key
                return True
        return False

    def copy(self, src_key: str, dst_key: str, overwrite: bool = False) -> bool:
        if not self.has(src_key):
            return False
        if self.has(dst_key) and not overwrite:
            return False
        val = self.get(src_key)
        if isinstance(val, list):
            val = list(val)
        elif isinstance(val, dict):
            val = dict(val)
        return self.set(dst_key, val)

    def render(self) -> str:
        has_keys = any(e.key is not None for e in self.entries)
        has_comments = any(e.key is None and "".join(e.raw_lines).strip() for e in self.entries)
        if not has_keys and not has_comments:
            return self.body

        rendered_entries = "".join(e.render(self.newline) for e in self.entries)
        if rendered_entries and not rendered_entries.endswith(("\n", "\r\n")):
            rendered_entries += self.newline
        return f"---{self.newline}{rendered_entries}---{self.newline}{self.body}"


def _parse_block_value(rest: str, continuation_lines: list[str]) -> Any:
    rest_stripped = rest.strip()
    if rest_stripped in ("|", "|-", ">", ">-"):
        content_lines: list[str] = []
        min_indent: int | None = None
        for ln in continuation_lines:
            stripped = ln.rstrip("\r\n")
            if stripped.strip() == "":
                content_lines.append("")
                continue
            indent = len(stripped) - len(stripped.lstrip(" "))
            if min_indent is None or indent < min_indent:
                min_indent = indent
            content_lines.append(stripped)
        if min_indent is None:
            return ""
        unindented = [ln[min_indent:] if len(ln) >= min_indent else "" for ln in content_lines]
        joiner = "\n" if rest_stripped.startswith("|") else " "
        return joiner.join(unindented).rstrip("\n")

    if rest_stripped != "":
        return parse_scalar(rest_stripped)

    # Empty inline value: inspect continuation lines for list or nested mapping
    non_empty = [ln.rstrip("\r\n") for ln in continuation_lines if ln.strip() and not ln.lstrip().startswith("#")]
    if not non_empty:
        return None

    if all(LIST_ITEM_RE.match(ln) for ln in non_empty):
        items: list[Any] = []
        for ln in non_empty:
            m = LIST_ITEM_RE.match(ln)
            if m:
                items.append(parse_scalar(m.group(1)))
        return items

    # Otherwise treat as raw nested lines / mapping
    nested: dict[str, Any] = {}
    parsed_all = True
    for ln in non_empty:
        stripped = ln.strip()
        if ":" in stripped and not stripped.startswith("-"):
            k, v = stripped.split(":", 1)
            nested[k.strip()] = parse_scalar(v)
        else:
            parsed_all = False
            break
    if parsed_all and nested:
        return nested

    return "\n".join(non_empty)


def parse_document(content: str) -> FrontmatterDocument:
    """Parse markdown content into a block-preserving FrontmatterDocument."""
    nl = detect_newline(content)
    lines = content.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return FrontmatterDocument(entries=[], body=content, had_frontmatter=False, newline=nl)

    closing_idx = -1
    for i in range(1, len(lines)):
        stripped = lines[i].strip()
        if stripped in ("---", "..."):
            closing_idx = i
            break

    if closing_idx == -1:
        return FrontmatterDocument(entries=[], body=content, had_frontmatter=False, newline=nl)

    fm_lines = lines[1:closing_idx]
    body = "".join(lines[closing_idx + 1 :])

    entries: list[FrontmatterEntry] = []
    idx = 0
    while idx < len(fm_lines):
        raw_line = fm_lines[idx]
        line_no_nl = raw_line.rstrip("\r\n")

        if not line_no_nl.strip() or line_no_nl.lstrip().startswith("#"):
            entries.append(FrontmatterEntry(key=None, raw_lines=[raw_line]))
            idx += 1
            continue

        m = TOP_LEVEL_KEY_RE.match(line_no_nl)
        if m:
            raw_key, rest = m.group(1), m.group(2)
            key = _strip_quotes(raw_key)
            block_lines = [raw_line]
            idx += 1
            while idx < len(fm_lines):
                nxt = fm_lines[idx]
                nxt_no_nl = nxt.rstrip("\r\n")
                if nxt_no_nl.strip() == "":
                    # Keep blank line with block only if followed by indented/list content
                    lookahead = idx + 1
                    has_more_block = False
                    while lookahead < len(fm_lines):
                        la_no_nl = fm_lines[lookahead].rstrip("\r\n")
                        if la_no_nl.strip() == "":
                            lookahead += 1
                            continue
                        if la_no_nl[0].isspace() or la_no_nl.startswith("- ") or la_no_nl == "-":
                            has_more_block = True
                        break
                    if has_more_block:
                        block_lines.append(nxt)
                        idx += 1
                        continue
                    break
                if nxt_no_nl[0].isspace() or nxt_no_nl.startswith("- ") or nxt_no_nl == "-":
                    block_lines.append(nxt)
                    idx += 1
                    continue
                break

            val = _parse_block_value(rest, block_lines[1:])
            entries.append(FrontmatterEntry(key=key, value=val, raw_lines=block_lines))
            continue

        # Fallback: preserve unrecognized line verbatim
        entries.append(FrontmatterEntry(key=None, raw_lines=[raw_line]))
        idx += 1

    return FrontmatterDocument(entries=entries, body=body, had_frontmatter=True, newline=nl)


# ---------------------------------------------------------------------------
# Note discovery & filtering
# ---------------------------------------------------------------------------

def _resolve_explicit_files(
    explicit_files: list[str],
    roots: list[Path],
    is_default_notes_root: bool,
) -> list[Path]:
    candidates: list[Path] = []
    for raw_f in explicit_files:
        p = Path(raw_f)
        if p.is_absolute():
            resolved = p.resolve()
            if not any(resolved.is_relative_to(r) for r in roots):
                if is_default_notes_root:
                    raise ValueError(f"File '{raw_f}' is outside notes/ directory '{roots[0]}'")
                raise ValueError(f"File '{raw_f}' is outside search roots {[str(r) for r in roots]}")
            if not resolved.is_file():
                raise FileNotFoundError(f"Target note not found: {resolved}")
            candidates.append(resolved)
        else:
            matched: Path | None = None
            for root in roots:
                base = root.parent if root.is_file() else root
                cand = (base / p).resolve()
                if cand.is_relative_to(base) and cand.is_file():
                    matched = cand
                    break
            if matched is None:
                fallback = (roots[0] / p).resolve()
                if not fallback.is_relative_to(roots[0]):
                    if is_default_notes_root:
                        raise ValueError(f"File '{raw_f}' is outside notes/ directory '{roots[0]}'")
                    raise ValueError(f"File '{raw_f}' is outside search roots {[str(r) for r in roots]}")
                raise FileNotFoundError(f"Target note not found: {fallback}")
            candidates.append(matched)
    return sorted(set(candidates))


def iter_target_notes(
    vault_root: Path,
    glob_pattern: str = "**/*.md",
    note_type: str | None = None,
    where_clauses: list[str] | None = None,
    has_keys: list[str] | None = None,
    missing_keys: list[str] | None = None,
    has_tags: list[str] | None = None,
    explicit_files: list[str] | None = None,
    search_roots: list[Path] | None = None,
    exclude_dirs: set[str] | None = None,
) -> list[Path]:
    """Return sorted target note paths matching filters inside notes/ or custom roots."""
    is_default_notes_root = search_roots is None
    roots = (
        [r.resolve() for r in search_roots]
        if search_roots is not None
        else [(vault_root / "notes").resolve()]
    )
    excluded = exclude_dirs or set()

    if explicit_files:
        candidates = _resolve_explicit_files(explicit_files, roots, is_default_notes_root)
    else:
        found: set[Path] = set()
        for root in roots:
            if root.is_file():
                found.add(root)
            elif root.is_dir():
                for p in root.glob(glob_pattern):
                    if not p.is_file():
                        continue
                    if excluded:
                        rel_dir_parts = p.resolve().relative_to(root).parts[:-1]
                        if any(part in excluded for part in rel_dir_parts):
                            continue
                    found.add(p.resolve())
            elif not is_default_notes_root:
                raise FileNotFoundError(f"Search path not found: {root}")
        candidates = sorted(found)

    results: list[Path] = []
    for path in candidates:
        content = path.read_text(encoding="utf-8")
        doc = parse_document(content)

        if note_type is not None and str(doc.get("type", "")) != note_type:
            continue

        if has_keys and any(not doc.has(k) for k in has_keys):
            continue

        if missing_keys and any(doc.has(k) for k in missing_keys):
            continue

        if has_tags:
            raw_tags = doc.get("tags")
            note_tags = (
                {str(t).strip().lstrip("#") for t in raw_tags}
                if isinstance(raw_tags, list)
                else ({str(raw_tags).strip().lstrip("#")} if raw_tags else set())
            )
            if any(t.strip().lstrip("#") not in note_tags for t in has_tags):
                continue

        if where_clauses:
            matched = True
            for clause in where_clauses:
                if "!=" in clause:
                    k, v = clause.split("!=", 1)
                    k = k.strip()
                    expected = parse_scalar(v)
                    if doc.get(k) == expected:
                        matched = False
                        break
                elif "=" in clause:
                    k, v = clause.split("=", 1)
                    k = k.strip()
                    expected = parse_scalar(v)
                    if doc.get(k) != expected:
                        matched = False
                        break
                else:
                    raise ValueError(
                        f"Invalid --where clause '{clause}', expected key=value or key!=value"
                    )
            if not matched:
                continue

        results.append(path)
    return results


# ---------------------------------------------------------------------------
# Backup & Rollback (SHA-256 verified)
# ---------------------------------------------------------------------------

def get_backups_root(vault_root: Path, backup_dir: Path | None = None) -> Path:
    if backup_dir is not None:
        return backup_dir if backup_dir.is_absolute() else (vault_root / backup_dir)
    return vault_root / ".backups"


def create_backup_session(
    vault_root: Path,
    tool_name: str,
    command: str,
    argv: list[str] | None = None,
    backup_dir: Path | None = None,
) -> Path:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    root = get_backups_root(vault_root, backup_dir)
    session_dir = root / f"{tool_name}_{ts}"
    session_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "tool": tool_name,
        "command": command,
        "argv": argv or [],
        "timestamp": ts,
        "rolled_back": False,
        "files": [],
    }
    (session_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return session_dir


def record_backup(
    session_dir: Path,
    vault_root: Path,
    file_path: Path,
    original_bytes: bytes,
    new_bytes: bytes,
) -> None:
    vault_root_res = vault_root.resolve()
    file_path_res = file_path.resolve()
    extra: dict[str, str] = {}
    if file_path_res.is_relative_to(vault_root_res):
        rel = file_path_res.relative_to(vault_root_res)
    else:
        path_hash = hashlib.sha256(str(file_path_res).encode("utf-8")).hexdigest()[:12]
        rel = Path("__external__") / path_hash / file_path_res.name
        extra["target_path"] = str(file_path_res)

    backup_file = session_dir / "files" / rel
    backup_file.parent.mkdir(parents=True, exist_ok=True)
    backup_file.write_bytes(original_bytes)

    manifest_path = session_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["files"].append(
        {
            "path": str(rel),
            "original_sha256": sha256_bytes(original_bytes),
            "post_sha256": sha256_bytes(new_bytes),
            **extra,
        }
    )
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def list_backup_sessions(
    vault_root: Path,
    tool_name: str | None = None,
    backup_dir: Path | None = None,
) -> list[dict[str, Any]]:
    root = get_backups_root(vault_root, backup_dir)
    if not root.is_dir():
        return []
    sessions: list[dict[str, Any]] = []
    for p in sorted(root.iterdir(), key=lambda x: x.name):
        if not p.is_dir():
            continue
        if tool_name and not p.name.startswith(f"{tool_name}_"):
            continue
        manifest_path = p / "manifest.json"
        if not manifest_path.is_file():
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["session_dir"] = str(p)
        manifest["session_id"] = p.name
        sessions.append(manifest)
    return sessions


def rollback_session(
    vault_root: Path,
    tool_name: str,
    backup_path: Path | None = None,
    backup_dir: Path | None = None,
    force: bool = False,
) -> tuple[Path, list[Path]]:
    root = get_backups_root(vault_root, backup_dir)
    if backup_path is None:
        if not root.is_dir():
            raise FileNotFoundError(f"No backups directory found at {root}")
        candidates = sorted(
            [
                p
                for p in root.iterdir()
                if p.is_dir() and p.name.startswith(f"{tool_name}_")
            ],
            key=lambda p: p.name,
        )
        # Prefer the latest session that has not yet been rolled back
        non_rolled = []
        for c in candidates:
            mp = c / "manifest.json"
            if mp.is_file():
                m = json.loads(mp.read_text(encoding="utf-8"))
                if not m.get("rolled_back", False):
                    non_rolled.append(c)
        if non_rolled:
            session_dir = non_rolled[-1]
        elif candidates:
            session_dir = candidates[-1]
        else:
            raise FileNotFoundError(f"No backup sessions found for '{tool_name}'.")
    else:
        if backup_path.is_absolute():
            session_dir = backup_path
        elif (root / backup_path).is_dir():
            session_dir = root / backup_path
        else:
            session_dir = vault_root / backup_path

    manifest_path = session_dir / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Backup manifest not found at {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    file_entries = manifest.get("files", [])

    # Pre-flight check for post-edit drift unless --force
    if not force:
        conflicts: list[str] = []
        for entry in file_entries:
            rel_str = entry["path"] if isinstance(entry, dict) else entry
            target_override = entry.get("target_path") if isinstance(entry, dict) else None
            expected_post = entry.get("post_sha256") if isinstance(entry, dict) else None
            dst = Path(target_override) if target_override else (vault_root / rel_str)
            if expected_post and dst.is_file():
                current_sha = sha256_bytes(dst.read_bytes())
                if current_sha != expected_post and current_sha != entry.get("original_sha256"):
                    conflicts.append(target_override or rel_str)
        if conflicts:
            raise RuntimeError(
                "Rollback aborted: files were modified after this backup was created: "
                + ", ".join(conflicts)
                + ". Re-run with --force to overwrite."
            )

    restored: list[Path] = []
    for entry in file_entries:
        rel_str = entry["path"] if isinstance(entry, dict) else entry
        target_override = entry.get("target_path") if isinstance(entry, dict) else None
        src = session_dir / "files" / rel_str
        dst = Path(target_override) if target_override else (vault_root / rel_str)
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            restored.append(dst)

    manifest["rolled_back"] = True
    manifest["rolled_back_at"] = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return session_dir, restored
