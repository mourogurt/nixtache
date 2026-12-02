from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .beads import BeadsTool, check_bead_links, execution_view, sync_execution, transfer_bead
from .integrations import initialize, sync_integrations
from .lifecycle import complete_discovery_handoff, route, status, validate_engineering_handoff, verify_delivery
from .model import Inventory
from .openviking import sync_openviking
from .projections import export_jsonl, reconcile
from .util import Diagnostic

EXIT_CODES = {"ok": 0, "unavailable": 0, "drift": 1, "needs_confirmation": 2, "blocked": 2, "error": 3}


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(prog="product-pipeline", description="Validate and route repository-owned product lifecycle artifacts.")
    result.add_argument("--root", type=Path, default=Path.cwd(), help="OpenSpec repository root (default: current directory)")
    result.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = result.add_subparsers(dest="command", required=True)

    initialize_parser = commands.add_parser("init", help="Initialize integrations in an existing OpenSpec repository")
    initialize_parser.set_defaults(handler=_init)
    sync_integrations_parser = commands.add_parser("sync-integrations", help="Materialize pinned local agent skills")
    sync_integrations_parser.add_argument("--check", action="store_true")
    sync_integrations_parser.set_defaults(handler=_sync_integrations)

    status_parser = commands.add_parser("status", help="Derive product and delivery status from Git artifacts")
    status_parser.add_argument("--json", action="store_true", dest="json_output")
    status_parser.add_argument("--execution", action="store_true", help="Augment with optional live Beads coordination")
    status_parser.set_defaults(handler=_status)

    route_parser = commands.add_parser("route", help="Print the next upstream operation without invoking it")
    route_parser.add_argument("subject")
    route_parser.add_argument("--json", action="store_true", dest="json_output")
    route_parser.set_defaults(handler=_route)

    handoff_parser = commands.add_parser("handoff", help="Validate a confirmed lifecycle handoff")
    handoff_commands = handoff_parser.add_subparsers(dest="handoff_command", required=True)
    discovery = handoff_commands.add_parser("discovery")
    discovery.add_argument("topic")
    discovery.add_argument("--confirm", action="store_true")
    discovery.set_defaults(handler=_handoff_discovery)
    engineering = handoff_commands.add_parser("engineering")
    engineering.add_argument("change")
    engineering.add_argument("--confirm", action="store_true")
    engineering.set_defaults(handler=_handoff_engineering)
    bead = handoff_commands.add_parser("bead")
    bead.add_argument("bead_id")
    bead.add_argument("destination", help="discovery:<topic> or openspec:<change>")
    bead.add_argument("--confirm", action="store_true")
    bead.set_defaults(handler=_handoff_bead)

    validate_parser = commands.add_parser("validate", help="Validate all canonical lifecycle links without writes")
    validate_parser.add_argument("--json", action="store_true", dest="json_output")
    validate_parser.add_argument("--upstream", action="store_true", help="Also call the pinned ProductSpec validator")
    validate_parser.set_defaults(handler=_validate)

    reconcile_parser = commands.add_parser("reconcile", help="Rebuild managed backlog, changelog and JSONL projections")
    reconcile_parser.add_argument("--check", action="store_true")
    reconcile_parser.set_defaults(handler=_reconcile)

    export_parser = commands.add_parser("export", help="Emit deterministic canonical JSONL")
    export_parser.add_argument("--output", type=Path)
    export_parser.set_defaults(handler=_export)

    verify_parser = commands.add_parser("verify-delivery", help="Verify task, intent and acceptance evidence before archive")
    verify_parser.add_argument("change")
    verify_parser.set_defaults(handler=_verify)

    execution_parser = commands.add_parser("sync-execution", help="Materialize or synchronize canonical OpenSpec tasks in Beads")
    execution_parser.add_argument("change")
    mode = execution_parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--rebuild", action="store_true")
    execution_parser.set_defaults(handler=_sync_execution)

    bead_links = commands.add_parser("check-bead-links", help="Read-only diagnostics for source-bug transfers")
    bead_links.set_defaults(handler=_check_bead_links)

    viking = commands.add_parser("openviking-sync", help="Replace the derived OpenViking projection idempotently")
    viking.add_argument("--endpoint", default=os.environ.get("OPENVIKING_URL"))
    viking.add_argument("--rebuild", action="store_true")
    viking.set_defaults(handler=_openviking)
    return result


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    root = args.root.resolve()
    try:
        result = args.handler(args, root)
    except (RuntimeError, ValueError, OSError) as error:
        result = {"status": "error", "diagnostics": [Diagnostic("pipeline-error", str(error)).as_dict()]}
    if result is None:
        return 0
    if not isinstance(result, dict):
        raise TypeError("command handlers must return dictionaries")
    if not getattr(args, "json_output", False) and args.command == "route":
        print(f"{result['operation']}\n{result['detail']}")
    elif not getattr(args, "json_output", False) and args.command == "status":
        _print_status(result)
    else:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return EXIT_CODES.get(str(result.get("status", "ok")), 0)


def _inventory(root: Path) -> Inventory:
    return Inventory.load(root)


def _package_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _init(args, root):
    return initialize(root, _package_root())


def _sync_integrations(args, root):
    return sync_integrations(root, _package_root(), check=args.check)


def _status(args, root):
    inventory = _inventory(root)
    result = status(inventory)
    if args.execution:
        result["execution"] = execution_view(inventory)
    return result


def _route(args, root):
    return route(_inventory(root), args.subject)


def _handoff_discovery(args, root):
    return complete_discovery_handoff(_inventory(root), args.topic, args.confirm)


def _handoff_engineering(args, root):
    diagnostics = validate_engineering_handoff(_inventory(root), args.change, args.confirm)
    return _diagnostic_result(diagnostics)


def _handoff_bead(args, root):
    return transfer_bead(_inventory(root), args.bead_id, args.destination, args.confirm)


def _validate(args, root):
    diagnostics = _inventory(root).validate(upstream=args.upstream)
    result = _diagnostic_result(diagnostics)
    if args.json_output:
        return result
    return result


def _reconcile(args, root):
    return reconcile(_inventory(root), check=args.check)


def _export(args, root):
    payload = export_jsonl(_inventory(root))
    if args.output:
        from .util import atomic_write_many
        if args.output.is_absolute() or not args.output.parts or args.output.parts[0] != ".product-pipeline" or args.output.suffix != ".jsonl":
            return {"status": "error", "diagnostics": [Diagnostic("export-output", "export output must be a repository-relative .product-pipeline/*.jsonl path; use stdout for other destinations").as_dict()]}
        output = root / args.output
        atomic_write_many(root, {output: payload})
        return None
    sys.stdout.write(payload)
    return None


def _verify(args, root):
    return verify_delivery(_inventory(root), args.change)


def _sync_execution(args, root):
    return sync_execution(_inventory(root), args.change, check=args.check, rebuild=args.rebuild)


def _check_bead_links(args, root):
    return check_bead_links(_inventory(root))


def _openviking(args, root):
    if not args.endpoint:
        return {"status": "error", "diagnostics": [Diagnostic("openviking-endpoint", "pass --endpoint or set OPENVIKING_URL").as_dict()]}
    return sync_openviking(_inventory(root), args.endpoint, rebuild=args.rebuild)


def _diagnostic_result(diagnostics):
    return {
        "status": "blocked" if diagnostics else "ok",
        "diagnostics": [item.as_dict() for item in diagnostics],
    }


def _print_status(result: dict[str, Any]) -> None:
    print(f"Lifecycle status: {result['status']}")
    for key, singular in (("assessments", "assessment"), ("product_specs", "intent"), ("changes", "change")):
        print(f"\n{key.replace('_', ' ').title()}:")
        values = result[key]
        if not values:
            print("  none")
        for item in values:
            identity = item.get("topic", item.get("change"))
            blockers = f" [blocked: {', '.join(item['blockers'])}]" if item.get("blockers") else ""
            print(f"  {identity}: {item['source']}{blockers}")
    if "execution" in result:
        execution = result["execution"]
        print(f"\nExecution: {execution['status']}")
        for item in execution.get("ready", []):
            print(f"  ready {item['identity']} ({item['id']})")
        for item in execution.get("claimed", []):
            print(f"  claimed {item['identity']} ({item['id']}, {item.get('assignee') or 'unassigned'})")


if __name__ == "__main__":
    raise SystemExit(main())
