from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

from .model import Change, Inventory, parse_receipts, receipt_for, render_receipts, render_tasks
from .util import Diagnostic, atomic_write_many, canonical_json, read_text, relative_path

METADATA_PREFIX = "product_pipeline."


class BeadsTool:
    def __init__(self, root: Path, executable: str | None = None):
        self.root = root
        self.executable = executable or os.environ.get("PRODUCT_PIPELINE_BEADS", "bd")

    def run(self, arguments: list[str], expect_json: bool = False) -> Any:
        try:
            process = subprocess.run(
                [self.executable, *arguments], cwd=self.root, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
                env={**os.environ, "NO_COLOR": "1", "BD_NO_DEP_TYPE_WARNING": "1", "BD_JSON_ENVELOPE": "1"},
            )
        except FileNotFoundError as error:
            raise RuntimeError("bd is unavailable; use the manual lane or enter the pinned development shell") from error
        if process.returncode:
            detail = process.stderr.strip() or process.stdout.strip() or "unknown Beads error"
            raise RuntimeError(f"bd {' '.join(arguments)} failed: {detail}")
        if not expect_json:
            return process.stdout
        try:
            return json.loads(process.stdout)
        except json.JSONDecodeError as error:
            raise RuntimeError(f"bd {' '.join(arguments)} returned malformed JSON") from error

    def list(self) -> list[dict[str, Any]]:
        result = self.run(["list", "--all", "--flat", "--limit", "0", "--json"], expect_json=True)
        if isinstance(result, dict):
            if result.get("schema_version") != 1:
                raise RuntimeError("bd list envelope requires schema_version 1; check the pinned Beads version")
            result = result.get("data")
        if not isinstance(result, list) or any(not isinstance(item, dict) or not item.get("id") for item in result):
            raise RuntimeError("bd list JSON must be an issue array with id fields")
        return result

    def ready(self) -> list[dict[str, Any]]:
        result = self.run(["ready", "--limit", "0", "--json"], expect_json=True)
        if isinstance(result, dict):
            if result.get("schema_version") != 1:
                raise RuntimeError("bd ready envelope requires schema_version 1; check the pinned Beads version")
            result = result.get("data")
        if not isinstance(result, list):
            raise RuntimeError("bd ready JSON must be an issue array")
        return result

    def create(self, change: Change, task, identity: str, closed: bool, evidence: list[str] | None = None, bead_id: str | None = None) -> dict[str, Any]:
        spec_id = relative_path(self.root, change.tasks_path) + f"#task-{task.task_id}"
        metadata = task_metadata(change, task)
        arguments = [
            "create", f"{identity}: {task.description}", "--type", "task",
            "--description", f"Canonical definition: {spec_id}\nTask hash: {metadata['product_pipeline.task_sha256']}\nDo not edit engineering meaning here.",
            "--spec-id", spec_id, "--metadata", canonical_json(metadata), "--silent",
        ]
        if bead_id:
            arguments.extend(["--id", bead_id])
        result = self.run(arguments).strip().splitlines()
        created_id = bead_id or (result[-1].strip() if result else "")
        if not created_id:
            raise RuntimeError(f"bd create returned no issue ID for {identity}")
        if closed:
            reason = "manual OpenSpec completion" if not evidence else "synchronized completion: " + ", ".join(evidence)
            self.run(["close", created_id, "--reason", reason])
        return {"id": created_id, "status": "closed" if closed else "open", "metadata": metadata, "evidence": evidence or []}

    def refresh(self, bead_id: str, change: Change, task) -> None:
        identity = task.identity(change.change_id)
        metadata = task_metadata(change, task)
        spec_id = relative_path(self.root, change.tasks_path) + f"#task-{task.task_id}"
        self.run([
            "update", bead_id, "--title", f"{identity}: {task.description}",
            "--description", f"Canonical definition: {spec_id}\nTask hash: {metadata['product_pipeline.task_sha256']}\nDo not edit engineering meaning here.",
            "--metadata", canonical_json(metadata),
        ])

    def close(self, bead_id: str, reason: str) -> None:
        self.run(["close", bead_id, "--reason", reason])

    def dependency(self, child: str, parent: str) -> None:
        self.run(["dep", "add", child, parent, "--type", "blocks"])

    def remove_dependency(self, child: str, parent: str) -> None:
        self.run(["dep", "remove", child, parent])

    def delete(self, bead_id: str) -> None:
        self.run(["delete", bead_id, "--force"])

    def reopen(self, bead_id: str) -> None:
        self.run(["reopen", bead_id, "--reason", "roll back interrupted product-pipeline synchronization"])

    def restore(self, issue: dict[str, Any]) -> None:
        arguments = [
            "update", str(issue["id"]), "--title", str(issue.get("title", "")),
            "--description", str(issue.get("description", "")),
            "--metadata", canonical_json(_metadata(issue)),
            "--spec-id", str(issue.get("spec_id", "")),
            "--status", str(issue.get("status", "open")),
            "--assignee", str(issue.get("assignee", "")),
        ]
        self.run(arguments)


def task_metadata(change: Change, task) -> dict[str, Any]:
    return {
        "product_pipeline.schema": "1",
        "product_pipeline.change": change.change_id,
        "product_pipeline.task": task.task_id,
        "product_pipeline.identity": task.identity(change.change_id),
        "product_pipeline.task_sha256": task.content_hash(change.change_id),
        "product_pipeline.product_spec": change.product_spec or "none",
        "product_pipeline.product_spec_revision": str(change.product_spec_revision or 0),
    }


def execution_view(inventory: Inventory, tool: BeadsTool | None = None) -> dict[str, Any]:
    tool = tool or BeadsTool(inventory.root)
    try:
        issues = tool.list()
        ready = tool.ready()
    except RuntimeError as error:
        return {"status": "unavailable", "error": str(error), "ready": [], "claimed": []}
    execution = [item for item in issues if _metadata(item).get("product_pipeline.schema") == "1"]
    ids = {str(item.get("id")) for item in ready}
    return {
        "status": "ok",
        "ready": [_summary(item) for item in execution if item.get("id") in ids and not item.get("assignee")],
        "claimed": [_summary(item) for item in execution if item.get("status") == "in_progress" or item.get("assignee")],
    }


def sync_execution(inventory: Inventory, name: str, *, check: bool = False, rebuild: bool = False, tool: BeadsTool | None = None) -> dict[str, Any]:
    tool = tool or BeadsTool(inventory.root)
    try:
        change = inventory.resolve_change(name)
    except KeyError as error:
        return _blocked([Diagnostic("change-missing", str(error))])
    diagnostics = list(inventory.diagnostics) + [item for item in inventory.validate_change(change) if not item.code.startswith("execution-")]
    if not change.tasks:
        diagnostics.append(Diagnostic("tasks-empty", "execution materialization requires canonical tasks"))
    try:
        live = tool.list()
    except RuntimeError as error:
        return _blocked([Diagnostic("beads-unavailable", str(error))])
    beads, duplicates = _execution_beads(change, live)
    diagnostics.extend(duplicates)
    updates: dict[Path, str] = {}
    new_receipts = dict(change.receipts)
    operations: list[tuple] = []
    drift: list[str] = []

    for task in change.tasks:
        identity = task.identity(change.change_id)
        expected_hash = task.content_hash(change.change_id)
        bead = beads.get(identity)
        receipt = change.receipts.get(identity)
        if bead is None:
            if task.checked:
                evidence = receipt.get("evidence") if receipt else [f"manual:{relative_path(inventory.root, change.tasks_path)}#task-{task.task_id}"]
                operations.append(("create", task, True, evidence, receipt.get("bead_id") if receipt else None))
            else:
                operations.append(("create", task, False, None, receipt.get("bead_id") if receipt else None))
            drift.append(f"create {identity}")
            continue
        bead_id = str(bead["id"])
        metadata = _metadata(bead)
        state = str(bead.get("status", "open"))
        claimed = bool(bead.get("assignee")) or state == "in_progress"
        closed = state == "closed"
        hash_changed = metadata.get("product_pipeline.task_sha256") != expected_hash
        revision_changed = metadata.get("product_pipeline.product_spec_revision", "0") != str(change.product_spec_revision or 0)
        if (hash_changed or revision_changed) and not rebuild:
            if claimed or closed:
                diagnostics.append(Diagnostic("execution-scope-conflict", f"{identity} changed canonically after its bead was claimed or closed; review OpenSpec and Beads explicitly"))
                continue
            operations.append(("refresh", bead_id, task))
            drift.append(f"refresh {identity}")
        if task.checked and not closed and receipt:
            diagnostics.append(Diagnostic("execution-state-conflict", f"{identity} is checked in Git but open in Beads after synchronization"))
            continue
        if closed:
            candidate = receipt_for(change, task, bead)
            if receipt and receipt.get("task_sha256") == expected_hash:
                candidate = receipt
                candidate["bead_id"] = str(bead.get("id", candidate["bead_id"]))
            if not candidate.get("evidence"):
                diagnostics.append(Diagnostic("execution-evidence", f"closed bead {bead_id} for {identity} has no durable evidence; close with commit, test or review references"))
                continue
            if not task.checked or receipt != candidate:
                new_receipts[identity] = candidate
                task.checked = True
                drift.append(f"synchronize {identity}")
        elif task.checked and not receipt:
            diagnostics.append(Diagnostic("execution-state-conflict", f"{identity} is checked in Git but its existing bead is not closed"))

    canonical_ids = {task.identity(change.change_id) for task in change.tasks}
    for identity, bead in beads.items():
        if identity in canonical_ids:
            continue
        if bead.get("status") == "closed" or bead.get("assignee") or bead.get("status") == "in_progress":
            diagnostics.append(Diagnostic("execution-removed", f"{identity} was removed from OpenSpec after its bead was claimed or closed; reconcile scope explicitly"))
        else:
            operations.append(("close-removed", str(bead["id"]), identity))
            drift.append(f"close removed {identity}")

    if diagnostics:
        return _blocked(diagnostics, drift)
    if check:
        return {"status": "drift" if drift else "ok", "change": change.change_id, "diagnostics": [], "operations": sorted(drift), "changed": []}

    try:
        for operation in operations:
            if operation[0] == "create":
                _, task, closed, evidence, requested_id = operation
                identity = task.identity(change.change_id)
                created = tool.create(change, task, identity, closed, evidence, requested_id)
                beads[identity] = created
                if closed:
                    new_receipts[identity] = receipt_for(change, task, {**created, "evidence": evidence})
            elif operation[0] == "refresh":
                tool.refresh(operation[1], change, operation[2])
            elif operation[0] == "close-removed":
                tool.close(operation[1], f"removed from canonical OpenSpec: {operation[2]}")
        for task in change.tasks:
            for dependency_id in task.depends_on:
                child = beads.get(task.identity(change.change_id))
                parent = beads.get(f"{change.change_id}/{dependency_id}")
                if not child or not parent:
                    return _blocked([Diagnostic("execution-dependency", f"cannot map {task.task_id} depends on {dependency_id} to materialized beads")])
                if not _dependency_present(child, str(parent["id"])):
                    tool.dependency(str(child["id"]), str(parent["id"]))
        if any(task.checked for task in change.tasks) or change.execution_path.exists() or operations:
            updates[change.execution_path] = render_receipts(change, new_receipts)
        updates[change.tasks_path] = render_tasks(change)
        changed = atomic_write_many(inventory.root, updates)
    except (RuntimeError, OSError, ValueError) as error:
        rollback_errors = _rollback_live(tool, live)
        message = str(error) + "; rerun to converge from complete Git files"
        if rollback_errors:
            message += "; live rollback also reported: " + "; ".join(rollback_errors)
        return _blocked([Diagnostic("execution-sync", message)], drift)
    return {"status": "ok", "change": change.change_id, "diagnostics": [], "operations": sorted(drift), "changed": changed}


def transfer_bead(inventory: Inventory, bead_id: str, destination: str, confirmed: bool, tool: BeadsTool | None = None) -> dict[str, Any]:
    tool = tool or BeadsTool(inventory.root)
    diagnostics: list[Diagnostic] = list(inventory.diagnostics)
    if not confirmed:
        diagnostics.append(Diagnostic("handoff-confirmation", "bead transfer requires --confirm after reviewing the destination and reproduction"))
    kind, separator, name = destination.partition(":")
    if not separator or kind not in {"discovery", "openspec"} or not name:
        diagnostics.append(Diagnostic("handoff-destination", "destination must be discovery:<topic> or openspec:<change>"))
    if kind == "discovery":
        assessment = inventory.assessments.get(name)
        if not assessment:
            diagnostics.append(Diagnostic("handoff-destination", f"unknown assessment {name!r}"))
        elif f"beads:{bead_id}" not in {*assessment.source_beads}:
            diagnostics.append(Diagnostic("handoff-origin", f"assessment {name!r} must retain Source bead: beads:{bead_id}"))
        elif not assessment.reproduction:
            diagnostics.append(Diagnostic("reproduction-missing", "destination must contain durable Reproduction context"))
    elif kind == "openspec":
        try:
            change = inventory.resolve_change(name)
            if change.source_bead != f"beads:{bead_id}":
                diagnostics.append(Diagnostic("handoff-origin", f"proposal must retain Source bead: beads:{bead_id}"))
            if not change.reproduction:
                diagnostics.append(Diagnostic("reproduction-missing", "proposal must contain durable Reproduction context"))
        except KeyError as error:
            diagnostics.append(Diagnostic("handoff-destination", str(error)))
    if diagnostics:
        return _blocked(diagnostics)
    try:
        tool.close(bead_id, f"moved to {destination}")
    except RuntimeError as error:
        return _blocked([Diagnostic("beads-unavailable", str(error))])
    return {"status": "ok", "bead": bead_id, "destination": destination, "reason": f"moved to {destination}"}


def check_bead_links(inventory: Inventory, tool: BeadsTool | None = None) -> dict[str, Any]:
    tool = tool or BeadsTool(inventory.root)
    try:
        issues = tool.list()
    except RuntimeError as error:
        return {"status": "unavailable", "diagnostics": [Diagnostic("beads-unavailable", str(error)).as_dict()]}
    diagnostics: list[Diagnostic] = []
    linked_origins: dict[str, list[str]] = {}
    for assessment in inventory.assessments.values():
        for bead in assessment.source_beads:
            linked_origins.setdefault(bead.removeprefix("beads:"), []).append(f"discovery:{assessment.topic}")
    for change in inventory.changes.values():
        if change.source_bead:
            linked_origins.setdefault(change.source_bead.removeprefix("beads:"), []).append(("archived:" if change.archived else "openspec:") + change.change_id)
    for bead_id, destinations in sorted(linked_origins.items()):
        if len(destinations) != 1:
            diagnostics.append(Diagnostic("ambiguous-handoff", f"beads:{bead_id} has multiple destinations: {', '.join(destinations)}"))
    for issue in issues:
        if issue.get("issue_type", issue.get("type")) != "bug":
            continue
        bead_id = str(issue.get("id", ""))
        status = issue.get("status")
        reason = issue.get("close_reason", issue.get("closed_reason", "")) or ""
        destinations = linked_origins.get(bead_id, [])
        if reason.startswith("moved to "):
            destination = reason.removeprefix("moved to ").strip()
            if destination not in destinations and not (destination.startswith("openspec:") and "archived:" + destination.removeprefix("openspec:") in destinations):
                diagnostics.append(Diagnostic("moved-destination", f"beads:{bead_id} names {destination}, but Git has no unique matching origin link"))
        elif destinations and status != "closed":
            diagnostics.append(Diagnostic("accepted-bug-open", f"beads:{bead_id} has a Git destination but is not closed with a moved reason"))
        if status == "open" and reason.startswith("moved to ") and any(item.startswith("archived:") for item in destinations):
            diagnostics.append(Diagnostic("reopened-delivered", f"reopened beads:{bead_id} links to a delivered change and needs triage"))
    return {"status": "ok" if not diagnostics else "blocked", "diagnostics": [item.as_dict() for item in diagnostics]}


def _rollback_live(tool: BeadsTool, original: list[dict[str, Any]]) -> list[str]:
    """Compensate ordinary operation failures; a hard kill is recovered by the next sync."""
    errors: list[str] = []
    try:
        current = tool.list()
    except RuntimeError as error:
        return [str(error)]
    before = {str(issue["id"]): issue for issue in original}
    after = {str(issue["id"]): issue for issue in current}
    for bead_id, issue in after.items():
        if bead_id not in before:
            continue
        old = before[bead_id]
        old_dependencies = {str(item) for item in old.get("dependencies", [])}
        new_dependencies = {str(item) for item in issue.get("dependencies", [])}
        for parent in sorted(new_dependencies - old_dependencies):
            try:
                tool.remove_dependency(bead_id, parent)
            except RuntimeError as error:
                errors.append(str(error))
    for bead_id in sorted(set(after) - set(before)):
        try:
            tool.delete(bead_id)
        except RuntimeError as error:
            errors.append(str(error))
    for bead_id in sorted(set(before) & set(after)):
        old = before[bead_id]
        new = after[bead_id]
        if old == new:
            continue
        try:
            if old.get("status") != "closed" and new.get("status") == "closed":
                tool.reopen(bead_id)
            tool.restore(old)
        except RuntimeError as error:
            errors.append(str(error))
    return errors


def _execution_beads(change: Change, issues: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], list[Diagnostic]]:
    result: dict[str, dict[str, Any]] = {}
    diagnostics: list[Diagnostic] = []
    for issue in issues:
        metadata = _metadata(issue)
        if metadata.get("product_pipeline.schema") != "1" or metadata.get("product_pipeline.change") != change.change_id:
            continue
        identity = metadata.get("product_pipeline.identity")
        task_id = metadata.get("product_pipeline.task")
        if not identity or identity != f"{change.change_id}/{task_id}":
            diagnostics.append(Diagnostic("execution-identity", f"bead {issue.get('id')} has malformed product_pipeline identity metadata"))
            continue
        if identity in result:
            diagnostics.append(Diagnostic("execution-duplicate", f"multiple beads own canonical task {identity}; remove the duplicate projection explicitly"))
            continue
        result[identity] = issue
    return result, diagnostics


def _dependency_present(issue: dict[str, Any], parent_id: str) -> bool:
    for key in ("dependencies", "blocked_by", "blocks"):
        values = issue.get(key) or []
        if not isinstance(values, list):
            continue
        for value in values:
            if value == parent_id or (isinstance(value, dict) and parent_id in {value.get("id"), value.get("depends_on_id"), value.get("to")}):
                return True
    return False


def _metadata(issue: dict[str, Any]) -> dict[str, Any]:
    metadata = issue.get("metadata") or {}
    if isinstance(metadata, str):
        try:
            metadata = json.loads(metadata)
        except json.JSONDecodeError:
            return {}
    return metadata if isinstance(metadata, dict) else {}


def _summary(issue: dict[str, Any]) -> dict[str, Any]:
    metadata = _metadata(issue)
    return {
        "id": issue.get("id"), "identity": metadata.get("product_pipeline.identity"),
        "spec_id": issue.get("spec_id"), "status": issue.get("status"), "assignee": issue.get("assignee"),
    }


def _blocked(diagnostics: list[Diagnostic], operations: list[str] | None = None) -> dict[str, Any]:
    return {"status": "blocked", "diagnostics": [item.as_dict() for item in diagnostics], "operations": sorted(operations or []), "changed": []}
