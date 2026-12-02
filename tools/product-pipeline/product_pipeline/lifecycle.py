from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .model import Assessment, Change, Inventory, ProductSpecTool
from .util import Diagnostic, PipelineError, atomic_write_many, metadata_value, read_text, relative_path


def delivered_spec_revisions(inventory: Inventory) -> dict[str, int]:
    delivered: dict[str, int] = {}
    for change in inventory.changes.values():
        if not change.archived or change.delivery_effect != "completes" or not change.delivered_outcome:
            continue
        if change.product_spec and change.product_spec_revision is not None:
            spec = _spec_for_change(inventory, change)
            if spec:
                delivered[spec.topic] = max(delivered.get(spec.topic, 0), change.product_spec_revision)
    return delivered


def status(inventory: Inventory) -> dict[str, Any]:
    delivered = delivered_spec_revisions(inventory)
    assessments = []
    for topic, assessment in sorted(inventory.assessments.items()):
        if assessment.verdict == "kill":
            continue
        if assessment.verdict == "go" and assessment.handoff:
            continue
        blockers = [item.code for item in inventory._validate_assessment_handoff(assessment)] if assessment.handoff else []
        assessments.append({
            "topic": topic,
            "verdict": assessment.verdict,
            "source": relative_path(inventory.root, assessment.path),
            "blockers": sorted(blockers),
        })
    specs = []
    for topic, spec in sorted(inventory.specs.items()):
        if delivered.get(topic, 0) >= spec.revision:
            continue
        linked = [change for change in inventory.changes.values() if _spec_for_change(inventory, change) == spec]
        specs.append({
            "topic": topic,
            "revision": spec.revision,
            "source": relative_path(inventory.root, spec.path),
            "active_changes": sorted(change.change_id for change in linked if not change.archived),
            "blockers": ["stale-intent"] if any(change.product_spec_revision != spec.revision for change in linked) else [],
        })
    changes = []
    for change_id, change in sorted(inventory.changes.items()):
        if change.archived:
            continue
        blockers = sorted({item.code for item in inventory.validate_change(change)})
        incomplete = [task.task_id for task in change.tasks if not task.checked]
        changes.append({
            "change": change_id,
            "source": relative_path(inventory.root, change.path),
            "product_spec": change.product_spec,
            "product_spec_revision": change.product_spec_revision,
            "delivery_effect": change.delivery_effect,
            "lane": "beads" if change.execution_path.exists() else "manual",
            "incomplete_tasks": incomplete,
            "blockers": blockers,
        })
    return {
        "status": "blocked" if inventory.diagnostics or any(item["blockers"] for item in assessments + specs + changes) else "ok",
        "assessments": assessments,
        "product_specs": specs,
        "changes": changes,
    }


def route(inventory: Inventory, name: str) -> dict[str, Any]:
    if name in inventory.assessments:
        assessment = inventory.assessments[name]
        if assessment.verdict in {"open", "needs-clarification"}:
            operation = "specify assess"
            detail = f"Continue the upstream assessment for {name}; use orx discover/orx paper only when evidence is needed."
        elif assessment.verdict == "kill":
            operation = "none"
            detail = "The rejected assessment is retained; no ProductSpec or OpenSpec handoff is permitted."
        elif not assessment.handoff:
            operation = "productspec init"
            detail = f"Author {name}.product-spec.md, then run product-pipeline handoff discovery {name} --confirm."
        else:
            operation = "openspec proposal"
            detail = f"Engineering changes pin the ProductSpec path and revision for {name}."
        return {"status": "ok" if operation != "none" else "blocked", "subject": name, "operation": operation, "detail": detail}
    try:
        change = inventory.resolve_change(name)
    except KeyError:
        matches = [spec for topic, spec in inventory.specs.items() if name in {topic, relative_path(inventory.root, spec.path), spec.path.name}]
        if len(matches) == 1:
            return {
                "status": "ok", "subject": name, "operation": "openspec proposal",
                "detail": f"Create an OpenSpec change pinned to {relative_path(inventory.root, matches[0].path)} revision {matches[0].revision}.",
            }
        return {"status": "error", "subject": name, "operation": "none", "detail": "No unique assessment, ProductSpec or OpenSpec change matches."}
    diagnostics = inventory.validate_change(change)
    if diagnostics:
        return {"status": "blocked", "subject": change.change_id, "operation": "product-pipeline validate", "detail": "; ".join(str(item) for item in diagnostics)}
    incomplete = [task for task in change.tasks if not task.checked]
    if incomplete:
        if change.execution_path.exists():
            return {"status": "ok", "subject": change.change_id, "operation": "bd ready && bd update <id> --claim", "detail": "Read the canonical OpenSpec task, then close the bead with durable evidence and run product-pipeline sync-execution."}
        return {"status": "ok", "subject": change.change_id, "operation": f"openspec instructions apply --change {change.change_id} --json", "detail": "Complete canonical tasks manually or explicitly materialize the Beads execution lane."}
    return {"status": "ok", "subject": change.change_id, "operation": f"product-pipeline verify-delivery {change.change_id} && openspec archive {change.change_id}", "detail": "Verify delivery evidence before archive, then reconcile derived projections."}


def validate_discovery_handoff(inventory: Inventory, topic: str, confirmed: bool) -> list[Diagnostic]:
    assessment = inventory.assessments.get(topic)
    if not assessment:
        return [Diagnostic("assessment-missing", f"unknown assessment {topic!r}")]
    diagnostics = inventory._validate_assessment_handoff(assessment)
    spec = inventory.specs.get(topic)
    if not spec:
        diagnostics.append(Diagnostic("productspec-missing", f"handoff requires {topic}.product-spec.md with the same topic identity"))
    else:
        diagnostics.extend(item for item in inventory.validate() if item.path == relative_path(inventory.root, spec.path))
        try:
            result = ProductSpecTool(inventory.root).validate(spec.path)
            if not result["valid"]:
                diagnostics.append(Diagnostic("productspec-invalid", f"upstream ProductSpec validation failed for {topic}"))
        except RuntimeError as error:
            diagnostics.append(Diagnostic("productspec-tool", str(error)))
    if not confirmed:
        diagnostics.append(Diagnostic("handoff-confirmation", "repeat with --confirm only after a human has reviewed the structural handoff"))
    return _unique(diagnostics)


def complete_discovery_handoff(inventory: Inventory, topic: str, confirmed: bool) -> dict[str, Any]:
    assessment = inventory.assessments.get(topic)
    if not assessment:
        return {"status": "error", "diagnostics": [Diagnostic("assessment-missing", f"unknown assessment {topic!r}").as_dict()], "changed": []}
    diagnostics: list[Diagnostic] = list(inventory.diagnostics)
    if assessment.verdict != "go":
        diagnostics.append(Diagnostic("handoff-verdict", f"only go can hand off; got {assessment.verdict!r}"))
    spec = inventory.specs.get(topic)
    if not spec:
        diagnostics.append(Diagnostic("productspec-missing", f"handoff requires {topic}.product-spec.md with the same topic identity"))
    else:
        diagnostics.extend(inventory._validate_related_assessment(spec, assessment))
        try:
            result = ProductSpecTool(inventory.root).validate(spec.path)
            if not result["valid"]:
                diagnostics.append(Diagnostic("productspec-invalid", f"upstream ProductSpec validation failed for {topic}"))
        except RuntimeError as error:
            diagnostics.append(Diagnostic("productspec-tool", str(error)))
    if not confirmed:
        diagnostics.append(Diagnostic("handoff-confirmation", "repeat with --confirm only after a human has reviewed the structural handoff"))
    already_frozen = bool(assessment.handoff or assessment.confirmation or assessment.frozen_hash)
    if already_frozen:
        diagnostics.extend(inventory._validate_assessment_handoff(assessment))
    if diagnostics:
        return {"status": "blocked", "diagnostics": [item.as_dict() for item in _unique(diagnostics)], "changed": []}
    if already_frozen:
        return {"status": "ok", "diagnostics": [], "changed": []}
    decision_path = assessment.path / "decision.md"
    text = read_text(decision_path).rstrip()
    handoff = relative_path(inventory.root, spec.path)
    addition = (
        f"\n\n- Handoff: {handoff}\n"
        "- Handoff confirmation: confirmed\n"
        f"- Assessment hash: {assessment.canonical_hash()}\n"
    )
    changed = atomic_write_many(inventory.root, {decision_path: text + addition})
    refreshed = Inventory.load(inventory.root)
    diagnostics = refreshed._validate_assessment_handoff(refreshed.assessments[topic])
    if diagnostics:
        raise RuntimeError("internal freeze verification failed: " + "; ".join(str(item) for item in diagnostics))
    return {"status": "ok", "diagnostics": [], "changed": changed}


def validate_engineering_handoff(inventory: Inventory, name: str, confirmed: bool) -> list[Diagnostic]:
    try:
        change = inventory.resolve_change(name)
    except KeyError as error:
        return [Diagnostic("change-missing", str(error))]
    diagnostics = inventory.validate_change(change, upstream=True)
    if change.product_spec:
        spec = _spec_for_change(inventory, change)
        if spec:
            assessment = inventory.assessments.get(spec.topic)
            if assessment:
                diagnostics.extend(inventory._validate_assessment_handoff(assessment))
    if not confirmed:
        diagnostics.append(Diagnostic("handoff-confirmation", "repeat with --confirm only after a human has reviewed the intent-to-engineering handoff"))
    return _unique(diagnostics)


def verify_delivery(inventory: Inventory, name: str) -> dict[str, Any]:
    try:
        change = inventory.resolve_change(name)
    except KeyError as error:
        return {"status": "error", "change": name, "diagnostics": [Diagnostic("change-missing", str(error)).as_dict()]}
    diagnostics = inventory.validate_change(change, upstream=bool(change.product_spec))
    if not change.tasks:
        diagnostics.append(Diagnostic("tasks-empty", "delivery requires at least one canonical OpenSpec task"))
    incomplete = [task.task_id for task in change.tasks if not task.checked]
    if incomplete:
        diagnostics.append(Diagnostic("tasks-incomplete", f"canonical tasks are incomplete: {', '.join(incomplete)}"))
    evidence = list(change.evidence)
    if change.agent_run:
        try:
            run_path = inventory.root / change.agent_run
            run = json.loads(read_text(run_path))
            run_spec = run.get("product_spec", {})
            if change.product_spec and run_spec.get("spec_revision") != change.product_spec_revision:
                diagnostics.append(Diagnostic("agent-run-revision", "Agent Run revision does not match the proposal's pinned ProductSpec revision"))
            for item in run.get("checked_items", []):
                if item.get("status") != "passed" or not item.get("item_id"):
                    continue
                for reference in item.get("evidence", []):
                    target = reference.get("url", reference.get("path", reference.get("title", "reviewed evidence")))
                    evidence.append(f"{item['item_id']}: {target}")
        except (OSError, ValueError, AttributeError) as error:
            diagnostics.append(Diagnostic("agent-run-invalid", f"cannot read Agent Run evidence: {error}"))
    if change.execution_path.exists():
        for task in change.tasks:
            receipt = change.receipts.get(task.identity(change.change_id))
            if not receipt:
                diagnostics.append(Diagnostic("execution-receipt-missing", f"execution lane has no synchronized receipt for {task.identity(change.change_id)}"))
            else:
                evidence.extend(receipt.get("evidence", []))
    elif not evidence:
        diagnostics.append(Diagnostic("delivery-evidence", "the manual lane requires equivalent human-reviewed Delivery evidence"))
    if change.changelog != "none" and not change.delivered_outcome:
        diagnostics.append(Diagnostic("delivered-outcome", "a user-facing archive requires a confirmed Delivered outcome; do not copy Proposed outcome automatically"))
    if change.delivery_effect == "completes" and change.product_spec:
        spec = _spec_for_change(inventory, change)
        if spec:
            try:
                acceptance = ProductSpecTool(inventory.root).acceptance(spec.path)
                evidence_text = "\n".join(evidence)
                missing = [item["id"] for item in acceptance if item["id"] not in evidence_text]
                if missing:
                    diagnostics.append(Diagnostic("acceptance-evidence", f"completes requires evidence for every in-scope acceptance criterion; missing {', '.join(missing)}"))
            except RuntimeError as error:
                diagnostics.append(Diagnostic("productspec-tool", str(error)))
    if change.archived and not change.archive_date:
        diagnostics.append(Diagnostic("archive-date", "archived delivery requires an Archive date (YYYY-MM-DD)"))
    # Success metrics deliberately do not participate in this implementation gate.
    result = {
        "status": "ok" if not diagnostics else "blocked",
        "change": change.change_id,
        "delivery_effect": change.delivery_effect,
        "evidence": sorted(set(evidence)),
        "diagnostics": [item.as_dict() for item in _unique(diagnostics)],
    }
    return result


def _spec_for_change(inventory: Inventory, change: Change):
    if not change.product_spec:
        return None
    matches = [
        spec for spec in inventory.specs.values()
        if change.product_spec in {relative_path(inventory.root, spec.path), spec.path.name, spec.topic}
    ]
    return matches[0] if len(matches) == 1 else None


def _unique(diagnostics: list[Diagnostic]) -> list[Diagnostic]:
    seen = set()
    result = []
    for item in diagnostics:
        key = (item.code, item.message, item.path)
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result
