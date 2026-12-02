#!/usr/bin/env python3
"""No-write ProductSpec CLI fixture for subprocess contract tests."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path


def emit(value) -> None:
    print(json.dumps(value, sort_keys=True))


def main(argv: list[str]) -> int:
    if argv == ["--version"]:
        print("productspec 0.1.0")
        return 0
    mode = os.environ.get("FAKE_PRODUCTSPEC_MODE", "ok")
    if mode == "malformed":
        print("{not-json")
        return 0
    if mode == "wrong-envelope":
        emit({"unexpected": True})
        return 0
    if mode == "failure":
        print("unsupported ProductSpec fixture requested", file=sys.stderr)
        return 7
    if not argv:
        print("missing command", file=sys.stderr)
        return 2
    command = argv[0]
    if command in {"validate-trace", "validate-run"}:
        if len(argv) != 2 or not Path(argv[1]).is_file():
            print("receipt does not exist", file=sys.stderr)
            return 2
        return 0
    if len(argv) < 2:
        print("missing ProductSpec path", file=sys.stderr)
        return 2
    path = Path(argv[1])
    if not path.is_file():
        print(f"ProductSpec not found: {path}", file=sys.stderr)
        return 2
    text = path.read_text(encoding="utf-8")
    if command == "validate":
        version = re.search(r"^spec_format_version:\s*(.+)$", text, re.MULTILINE)
        valid = bool(version and version.group(1).strip() == "0.1")
        emit({
            "valid": valid,
            "errors": [] if valid else [{"code": "format", "message": "expected spec_format_version 0.1"}],
            "path": str(path),
        })
        return 0
    if command == "get" and len(argv) >= 4 and argv[2] == "acceptance":
        if mode == "acceptance-wrong-envelope":
            emit({"items": []})
            return 0
        records = [
            {"id": match.group(1), "text": "observable outcome", "in_scope": True}
            for match in re.finditer(r"^- (AC[0-9]+):", text, re.MULTILINE)
        ]
        emit(records)
        return 0
    print(f"unsupported arguments: {' '.join(argv)}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
