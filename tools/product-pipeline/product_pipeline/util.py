from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


@dataclass(frozen=True)
class Diagnostic:
    code: str
    message: str
    path: str | None = None

    def as_dict(self) -> dict[str, Any]:
        value: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.path:
            value["path"] = self.path
        return value

    def __str__(self) -> str:
        return f"{self.code}: {self.message}" + (f" ({self.path})" if self.path else "")


class PipelineError(RuntimeError):
    def __init__(self, diagnostics: Iterable[Diagnostic]):
        self.diagnostics = list(diagnostics)
        super().__init__("\n".join(str(item) for item in self.diagnostics))


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def relative_path(root: Path, path: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def safe_repository_path(root: Path, value: str) -> Path:
    if not value or Path(value).is_absolute():
        raise ValueError("path must be repository-relative")
    candidate = (root / value).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as error:
        raise ValueError("path escapes the repository") from error
    return candidate


def _single_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _journal_path(root: Path) -> Path:
    return root / ".product-pipeline" / "transaction.json"


def recover_transactions(root: Path) -> None:
    """Roll forward a fully rendered transaction after a hard interruption."""
    journal = _journal_path(root)
    if not journal.exists():
        return
    try:
        transaction = json.loads(read_text(journal))
        if transaction.get("format") != 1 or not isinstance(transaction.get("files"), list):
            raise ValueError("unsupported transaction journal")
        for record in transaction["files"]:
            path = safe_repository_path(root, record["path"])
            expected_old = record["old_sha256"]
            new_content = record["content"]
            current_hash = sha256_file(path) if path.exists() else None
            new_hash = sha256_text(new_content)
            if current_hash == new_hash:
                continue
            if current_hash != expected_old:
                raise RuntimeError(f"recovery conflict for {record['path']}: file is neither the preflight nor rendered state; resolve it manually")
            _single_write(path, new_content)
        journal.unlink()
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        raise RuntimeError(f"invalid recovery journal {journal}: {error}") from error


def atomic_write_many(root: Path, updates: dict[Path, str], check: bool = False) -> list[str]:
    """Render first and make multi-file replacement recoverable after interruption."""
    root = root.resolve()
    recover_transactions(root)
    normalized: dict[Path, str] = {}
    for path, content in updates.items():
        path = path.resolve()
        path.relative_to(root)
        if not content.endswith("\n"):
            content += "\n"
        normalized[path] = content
    changed = [
        path for path, content in normalized.items()
        if not path.exists() or read_text(path) != content
    ]
    if check or not changed:
        return [relative_path(root, path) for path in sorted(changed)]

    backups: dict[Path, bytes | None] = {path: path.read_bytes() if path.exists() else None for path in changed}
    journal = _journal_path(root)
    if len(changed) > 1:
        transaction = {
            "format": 1,
            "files": [
                {
                    "path": relative_path(root, path),
                    "old_sha256": sha256_file(path) if path.exists() else None,
                    "content": normalized[path],
                }
                for path in changed
            ],
        }
        _single_write(journal, json.dumps(transaction, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    written: list[Path] = []
    try:
        for path in changed:
            _single_write(path, normalized[path])
            written.append(path)
        if len(changed) > 1:
            journal.unlink()
    except BaseException:
        for path in reversed(written):
            previous = backups[path]
            if previous is None:
                path.unlink(missing_ok=True)
            else:
                _single_write(path, previous.decode("utf-8"))
        if len(changed) > 1:
            journal.unlink(missing_ok=True)
        raise
    return [relative_path(root, path) for path in sorted(changed)]


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Read scalar frontmatter for identity; semantic ProductSpec validation stays upstream."""
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end < 0:
        return {}, text
    values: dict[str, str] = {}
    for line in text[4:end].splitlines():
        match = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)$", line)
        if not match:
            continue
        value = match.group(2).strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[match.group(1)] = value
    return values, text[end + 5:]


def metadata_value(text: str, *names: str) -> str | None:
    normalized = {re.sub(r"[^a-z0-9]", "", name.lower()) for name in names}
    for line in text.splitlines():
        match = re.match(r"^\s*(?:[-*]\s*)?([^:]+):\s*(.*?)\s*$", line)
        if not match:
            continue
        key = re.sub(r"[^a-z0-9]", "", match.group(1).lower())
        if key in normalized:
            value = match.group(2).strip()
            return value or None
    return None


def section(text: str, heading: str) -> str | None:
    pattern = re.compile(rf"^##\s+{re.escape(heading)}\s*$", re.MULTILINE | re.IGNORECASE)
    match = pattern.search(text)
    if not match:
        return None
    next_heading = re.search(r"^##\s+", text[match.end():], re.MULTILINE)
    end = match.end() + next_heading.start() if next_heading else len(text)
    return text[match.end():end].strip()
