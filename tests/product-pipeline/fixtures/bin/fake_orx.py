#!/usr/bin/env python3
"""Offline OpenResearch smoke CLI returning the pinned literature envelope."""
from __future__ import annotations

import json
import sys


def main(argv: list[str]) -> int:
    if argv == ["--version"]:
        print("orx 2.3.4")
        return 0
    if argv and argv[0] == "discover":
        print(json.dumps({
            "schema_version": "1",
            "query": " ".join(argv[1:]),
            "results": [{
                "source_id": "doi:10.1000/example",
                "title": "Offline fixture literature",
                "url": "https://example.test/article",
                "evidence": "A reviewed abstract used only as fixture input."
            }]
        }, sort_keys=True))
        return 0
    if argv and argv[0] == "paper":
        print(json.dumps({
            "schema_version": "1",
            "paper": {
                "source_id": argv[1] if len(argv) > 1 else "doi:10.1000/example",
                "title": "Offline fixture literature",
                "sections": [{"heading": "Abstract", "text": "Reviewed fixture evidence."}]
            }
        }, sort_keys=True))
        return 0
    print("offline orx fixture supports discover, paper, and --version", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
