#!/usr/bin/env python3
"""Embedded Beads CLI fixture backed by one explicit JSON state file."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path


def load_state(path: Path) -> dict:
    if not path.exists():
        return {"issues": []}
    return json.loads(path.read_text(encoding="utf-8"))


def save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def issue(state: dict, issue_id: str) -> dict:
    return next(item for item in state["issues"] if item["id"] == issue_id)


def main(argv: list[str]) -> int:
    if argv == ["--version"]:
        print("bd 1.2.3")
        return 0
    mode = os.environ.get("FAKE_BD_MODE", "ok")
    if mode == "failure":
        print("embedded Beads fixture failed without a Dolt server", file=sys.stderr)
        return 9
    if mode == "malformed":
        print("not-json")
        return 0
    state_path = Path(os.environ["FAKE_BD_STATE"])
    state = load_state(state_path)
    if not argv:
        print("missing bd command", file=sys.stderr)
        return 2
    command = argv[0]
    if command in {"list", "ready"}:
        values = state["issues"]
        if command == "ready":
            closed = {item["id"] for item in values if item.get("status") == "closed"}
            values = [
                item for item in values
                if item.get("status") == "open" and not item.get("assignee")
                and all(parent in closed for parent in item.get("dependencies", []))
            ]
        if mode == "wrong-envelope":
            print(json.dumps({"unexpected": values}))
        else:
            print(json.dumps({"schema_version": 1, "data": values}, sort_keys=True))
        return 0
    if command == "create":
        title = argv[1]
        metadata = json.loads(argv[argv.index("--metadata") + 1])
        requested = argv[argv.index("--id") + 1] if "--id" in argv else None
        issue_id = requested or f"cli-{len(state['issues']) + 1}"
        state["issues"].append({
            "id": issue_id,
            "title": title,
            "issue_type": "task",
            "status": "open",
            "description": argv[argv.index("--description") + 1],
            "spec_id": argv[argv.index("--spec-id") + 1],
            "metadata": metadata,
            "dependencies": [],
            "evidence": [],
        })
        save_state(state_path, state)
        print(issue_id)
        return 0
    if command == "update":
        item = issue(state, argv[1])
        if "--claim" in argv:
            if item.get("assignee") or item.get("status") != "open":
                print("bead is already claimed or closed", file=sys.stderr)
                return 4
            item["assignee"] = os.environ.get("FAKE_BD_WORKER", "cli-worker")
            item["status"] = "in_progress"
        if "--title" in argv:
            item["title"] = argv[argv.index("--title") + 1]
        if "--metadata" in argv:
            item["metadata"] = json.loads(argv[argv.index("--metadata") + 1])
        save_state(state_path, state)
        return 0
    if command == "close":
        item = issue(state, argv[1])
        reason = argv[argv.index("--reason") + 1] if "--reason" in argv else ""
        item["status"] = "closed"
        item["close_reason"] = reason
        item.pop("assignee", None)
        evidence = re.findall(r"(?:https?://\S+|commit:[0-9a-fA-F]{7,40}|test:[A-Za-z0-9_.-]+|review:[A-Za-z0-9_.-]+)", reason)
        item["evidence"] = evidence
        save_state(state_path, state)
        return 0
    if command == "dep" and len(argv) >= 6 and argv[1] == "add":
        child = issue(state, argv[2])
        parent = argv[3]
        child.setdefault("dependencies", [])
        if parent not in child["dependencies"]:
            child["dependencies"].append(parent)
        save_state(state_path, state)
        return 0
    print(f"unsupported arguments: {' '.join(argv)}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
