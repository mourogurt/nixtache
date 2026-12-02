"""Shared fixtures and service fakes for the product-pipeline test suite.

The JSON manifests are the source of truth for fixture discovery.  The factory
below turns them into ordinary files; tests then use the real Inventory loader
and command implementations rather than a second lifecycle model.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import tempfile
import threading
import unittest
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from unittest import mock

from product_pipeline.model import Inventory

TEST_ROOT = Path(__file__).resolve().parent
FIXTURE_ROOT = TEST_ROOT / "fixtures"
MANIFEST_PATH = FIXTURE_ROOT / "scenarios.json"
PACKAGE_ROOT = Path(os.environ.get("PRODUCT_PIPELINE_TEST_PACKAGE_ROOT", str(TEST_ROOT.parent.parent / "tools" / "product-pipeline")))


def load_manifests() -> list[dict[str, Any]]:
    manifests = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assert isinstance(manifests, list)
    names = [item["name"] for item in manifests]
    assert len(names) == len(set(names)), "fixture scenario names must be unique"
    return manifests


def manifest_named(name: str) -> dict[str, Any]:
    return copy.deepcopy(next(item for item in load_manifests() if item["name"] == name))


def snapshot_tree(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def proposal_text(data: dict[str, Any]) -> str:
    lines = ["# Proposal", "", "## Product documentation", ""]
    lines.append(f"Product spec: {data.get('product_spec', 'none')}")
    if data.get("product_spec_revision") is not None:
        lines.append(f"Product spec revision: {data['product_spec_revision']}")
    if data.get("delivery_effect"):
        lines.append(f"Delivery effect: {data['delivery_effect']}")
    lines.append(f"Changelog: {data.get('changelog', 'none')}")
    for key, label in (
        ("proposed_outcome", "Proposed outcome"),
        ("delivered_outcome", "Delivered outcome"),
        ("source_bead", "Source bead"),
        ("reproduction", "Reproduction"),
        ("archive_date", "Archive date"),
        ("decision_trace", "Decision trace"),
        ("agent_run", "Agent run"),
    ):
        if data.get(key):
            lines.append(f"{label}: {data[key]}")
    evidence = data.get("evidence", [])
    if evidence:
        lines.extend(["", "## Delivery evidence", ""])
        lines.extend(f"- {item}" for item in evidence)
    if data.get("success_metrics"):
        lines.extend(["", "## Success metrics", "", *data["success_metrics"]])
    return "\n".join(lines) + "\n"


def tasks_text(tasks: list[dict[str, Any]]) -> str:
    lines = ["# Tasks", ""]
    for task in tasks:
        mark = "x" if task.get("checked") else " "
        suffix = ""
        if task.get("depends_on"):
            suffix = " depends on: " + ", ".join(task["depends_on"])
        lines.append(f"- [{mark}] {task['id']} {task['description']}{suffix}")
    return "\n".join(lines) + "\n"


def receipts_text(receipts: list[dict[str, Any]]) -> str:
    return (
        "# Execution receipts\n\n"
        "Synchronized durable evidence only.\n\n"
        "```product-pipeline-receipts\n"
        + json.dumps(receipts, indent=2, sort_keys=True)
        + "\n```\n"
    )


class RepositoryFactory:
    """Materialize a manifest without hiding lifecycle semantics in assertions."""

    def __init__(self, root: Path):
        self.root = root
        self.manifest: dict[str, Any] = {}

    def build(self, manifest: dict[str, Any]) -> Path:
        self.manifest = copy.deepcopy(manifest)
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "openspec").mkdir(exist_ok=True)
        (self.root / "openspec" / "config.yaml").write_text("schema: spec-driven\n", encoding="utf-8")
        for topic, data in self.manifest.get("assessments", {}).items():
            self._assessment(topic, data)
        for topic, data in self.manifest.get("specs", {}).items():
            self._spec(topic, data)
        for change_id, data in self.manifest.get("changes", {}).items():
            self._change(change_id, data)
        # Freeze after all assessment files exist, using the same canonical file
        # set as the public Assessment contract.
        for topic, data in self.manifest.get("assessments", {}).items():
            if data.get("handoff") and data.get("frozen", True):
                inventory = Inventory.load(self.root)
                digest = inventory.assessments[topic].canonical_hash()
                decision = self.root / ".specify" / "assessments" / topic / "decision.md"
                with decision.open("a", encoding="utf-8") as handle:
                    handle.write(f"Assessment hash: sha256:{digest}\n")
        # Receipt hashes are derived from the just-written canonical tasks.  A
        # fixture can request a stale hash explicitly to model execution drift.
        for change_id, data in self.manifest.get("changes", {}).items():
            if "receipts" not in data:
                continue
            inventory = Inventory.load(self.root)
            change = inventory.changes[change_id]
            records = []
            for record in data["receipts"]:
                task = change.task_map()[record["task_id"]]
                records.append({
                    "id": task.identity(change_id),
                    "change": change_id,
                    "task_id": task.task_id,
                    "bead_id": record.get("bead_id", f"bead-{task.task_id}"),
                    "task_sha256": record.get("task_sha256", task.content_hash(change_id)),
                    "product_spec": change.product_spec,
                    "product_spec_revision": change.product_spec_revision,
                    "evidence": record.get("evidence", []),
                })
            change.execution_path.write_text(receipts_text(records), encoding="utf-8")
        for name, content in self.manifest.get("extra_files", {}).items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        return self.root

    def _assessment(self, topic: str, data: dict[str, Any]) -> None:
        path = self.root / ".specify" / "assessments" / topic
        path.mkdir(parents=True, exist_ok=True)
        intake = [f"# {topic}", "", f"Idea: {data.get('idea', 'Explore a contributor need.')}"]
        if data.get("source_beads"):
            intake.append("Source beads: " + ", ".join(data["source_beads"]))
        if data.get("reproduction"):
            intake.append(f"Reproduction: {data['reproduction']}")
        (path / "intake.md").write_text("\n".join(intake) + "\n", encoding="utf-8")
        research = data.get("research")
        if research:
            if research == "literature":
                text = (
                    "# Research\n\n## Reviewed synthesis\n\nReviewed evidence supports the problem; contrary evidence is recorded.\n\n"
                    "## Source provenance\n\n- doi:10.1000/example\n- https://example.test/review\n"
                )
            elif research == "experiment":
                text = (
                    "# Experiment\n\nOpenResearch reproduction was reviewed by a human.\n\n"
                    "## Reviewed synthesis\n\nThe committed measurements support feasibility.\n\n"
                    "## Source provenance\n\n- https://example.test/experiment\n\n"
                    f"Supporting file: product-specs/{topic}-measurements.txt\n"
                )
            else:
                text = research
            (path / "research.md").write_text(text, encoding="utf-8")
        for name, content in data.get("files", {}).items():
            (path / name).write_text(content, encoding="utf-8")
        decision = ["# Decision", "", f"Verdict: {data.get('verdict', 'open')}"]
        if data.get("handoff"):
            decision.extend([
                f"Handoff: product-specs/{topic}.product-spec.md",
                f"Handoff confirmation: {data.get('confirmation', 'confirmed')}",
            ])
        if data.get("source_beads"):
            decision.append("Source beads: " + ", ".join(data["source_beads"]))
        (path / "decision.md").write_text("\n".join(decision) + "\n", encoding="utf-8")

    def _spec(self, topic: str, data: dict[str, Any]) -> None:
        path = self.root / "product-specs" / f"{topic}.product-spec.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        acceptance = data.get("acceptance", ["AC1"])
        body = [
            "---",
            f"spec_format_version: {data.get('format_version', '0.1')}",
            "artifact_type: prd",
            f"spec_revision: {data.get('revision', 1)}",
            f"title: {data.get('title', topic)}",
            "---",
            "",
            f"Assessment: .specify/assessments/{topic}/decision.md",
            "",
            "## Acceptance criteria",
            "",
            *[f"- {item}: observable outcome" for item in acceptance],
            "",
            "## Success metrics",
            "",
            "- Pending post-launch adoption measurement",
        ]
        if data.get("decision_trace"):
            body.insert(7, f"Decision Trace: {data['decision_trace']}")
        path.write_text("\n".join(body) + "\n", encoding="utf-8")

    def _change(self, change_id: str, data: dict[str, Any]) -> None:
        archived = data.get("archived", False)
        directory = "archive" if archived else "."
        folder = f"{data.get('archive_date', '2026-01-02')}-{change_id}" if archived else change_id
        path = self.root / "openspec" / "changes" / directory / folder
        path.mkdir(parents=True, exist_ok=True)
        normalized = copy.deepcopy(data)
        spec = data.get("product_spec", "none")
        if spec not in (None, "none") and not str(spec).endswith(".product-spec.md"):
            spec = f"product-specs/{spec}.product-spec.md"
        normalized["product_spec"] = spec or "none"
        if spec and spec != "none":
            normalized.setdefault("product_spec_revision", data.get("revision", 1))
            normalized.setdefault("delivery_effect", "advances")
        (path / "proposal.md").write_text(proposal_text(normalized), encoding="utf-8")
        (path / "tasks.md").write_text(tasks_text(data.get("tasks", [])), encoding="utf-8")


class PipelineTestCase(unittest.TestCase):
    """A noisy-on-purpose base: verbose output identifies every scenario."""

    maxDiff = None

    def setUp(self) -> None:
        super().setUp()
        print(f"SCENARIO {self.id()}", flush=True)
        self._temporary = tempfile.TemporaryDirectory(prefix="product-pipeline-test-")
        self.addCleanup(self._temporary.cleanup)
        self.temp = Path(self._temporary.name)
        self.root = self.temp / "repo"

    def repository(self, manifest: str | dict[str, Any]) -> Inventory:
        data = manifest_named(manifest) if isinstance(manifest, str) else copy.deepcopy(manifest)
        RepositoryFactory(self.root).build(data)
        return Inventory.load(self.root)

    def rebuild(self, manifest: dict[str, Any]) -> Inventory:
        RepositoryFactory(self.root).build(manifest)
        return Inventory.load(self.root)

    def assertNoRepositoryWrites(self, before: dict[str, bytes]) -> None:
        self.assertEqual(before, snapshot_tree(self.root))

    def codes(self, result_or_diagnostics: Any) -> set[str]:
        diagnostics = result_or_diagnostics
        if isinstance(result_or_diagnostics, dict):
            diagnostics = result_or_diagnostics.get("diagnostics", [])
        return {
            item.code if hasattr(item, "code") else item["code"]
            for item in diagnostics
        }


@contextmanager
def fake_productspec_adapter():
    """Replace only the upstream CLI boundary, retaining all lifecycle logic."""
    with mock.patch("product_pipeline.lifecycle.ProductSpecTool", FakeProductSpec), \
         mock.patch("product_pipeline.model.ProductSpecTool", FakeProductSpec):
        yield FakeProductSpec


class FakeProductSpec:
    """Structural upstream fake; it deliberately makes no product decisions."""

    calls: list[tuple[str, str]] = []
    malformed_acceptance = False

    def __init__(self, root: Path, executable: str | None = None):
        self.root = root
        self.executable = executable

    def validate(self, path: Path) -> dict[str, Any]:
        type(self).calls.append(("validate", str(path)))
        text = path.read_text(encoding="utf-8")
        version = re.search(r"^spec_format_version:\s*(.+)$", text, re.MULTILINE)
        valid = bool(version and version.group(1).strip() == "0.1")
        return {"valid": valid, "errors": [] if valid else [{"message": "unsupported format"}]}

    def acceptance(self, path: Path) -> list[dict[str, str]]:
        type(self).calls.append(("acceptance", str(path)))
        if type(self).malformed_acceptance:
            return [{"identifier": "missing-id"}]
        text = path.read_text(encoding="utf-8")
        return [
            {"id": match.group(1), "text": "observable outcome"}
            for match in re.finditer(r"^- (AC[0-9]+):", text, re.MULTILINE)
        ]

    def validate_receipt(self, kind: str, path: Path) -> None:
        type(self).calls.append((f"validate-{kind}", str(path)))
        if not path.is_file():
            raise RuntimeError(f"missing {kind} receipt")


class FakeBeads:
    """Embedded Beads fake with atomic claims and inspectable live-only state."""

    def __init__(self, issues: list[dict[str, Any]] | None = None):
        self.issues = copy.deepcopy(issues or [])
        self.calls: list[tuple[str, tuple[Any, ...]]] = []
        self.next_id = 1
        self.fail_on: str | None = None
        self.fail_after = False
        self._claim_lock = threading.Lock()
        for issue in self.issues:
            match = re.search(r"(\d+)$", str(issue.get("id", "")))
            if match:
                self.next_id = max(self.next_id, int(match.group(1)) + 1)

    def list(self) -> list[dict[str, Any]]:
        self.calls.append(("list", ()))
        return copy.deepcopy(sorted(self.issues, key=lambda item: str(item["id"])))

    def ready(self) -> list[dict[str, Any]]:
        self.calls.append(("ready", ()))
        closed = {item["id"] for item in self.issues if item.get("status") == "closed"}
        return copy.deepcopy([
            item for item in self.issues
            if item.get("status") == "open" and not item.get("assignee")
            and all(parent in closed for parent in item.get("dependencies", []))
        ])

    def _maybe_fail(self, operation: str) -> None:
        if self.fail_on == operation and not self.fail_after:
            raise RuntimeError(f"interrupted during {operation}")

    def create(self, change, task, identity: str, closed: bool,
               evidence: list[str] | None = None, bead_id: str | None = None) -> dict[str, Any]:
        self._maybe_fail("create")
        from product_pipeline.beads import task_metadata
        issue_id = bead_id or f"fake-{self.next_id}"
        self.next_id += 1
        metadata = task_metadata(change, task)
        issue = {
            "id": issue_id,
            "title": f"{identity}: {task.description}",
            "issue_type": "task",
            "status": "closed" if closed else "open",
            "spec_id": f"openspec/changes/{change.change_id}/tasks.md#task-{task.task_id}",
            "description": (
                f"Canonical definition: openspec/changes/{change.change_id}/tasks.md#task-{task.task_id}\n"
                f"Task hash: {metadata['product_pipeline.task_sha256']}\n"
                "Do not edit engineering meaning here."
            ),
            "metadata": task_metadata(change, task),
            "evidence": list(evidence or []),
            "dependencies": [],
        }
        if closed:
            issue["close_reason"] = "synchronized completion: " + ", ".join(evidence or [])
        self.issues.append(issue)
        self.calls.append(("create", (identity,)))
        if self.fail_on == "create" and self.fail_after:
            raise RuntimeError("interrupted after create")
        return copy.deepcopy(issue)

    def refresh(self, bead_id: str, change, task) -> None:
        self._maybe_fail("refresh")
        from product_pipeline.beads import task_metadata
        issue = self.issue(bead_id)
        issue["title"] = f"{task.identity(change.change_id)}: {task.description}"
        issue["metadata"] = task_metadata(change, task)
        self.calls.append(("refresh", (bead_id,)))

    def close(self, bead_id: str, reason: str) -> None:
        self._maybe_fail("close")
        issue = self.issue(bead_id)
        issue["status"] = "closed"
        issue["close_reason"] = reason
        issue.pop("assignee", None)
        self.calls.append(("close", (bead_id, reason)))

    def dependency(self, child: str, parent: str) -> None:
        self._maybe_fail("dependency")
        issue = self.issue(child)
        issue.setdefault("dependencies", [])
        if parent not in issue["dependencies"]:
            issue["dependencies"].append(parent)
        self.calls.append(("dependency", (child, parent)))

    def remove_dependency(self, child: str, parent: str) -> None:
        issue = self.issue(child)
        issue["dependencies"] = [item for item in issue.get("dependencies", []) if item != parent]
        self.calls.append(("remove_dependency", (child, parent)))

    def delete(self, bead_id: str) -> None:
        self.issues = [item for item in self.issues if item["id"] != bead_id]
        for item in self.issues:
            item["dependencies"] = [parent for parent in item.get("dependencies", []) if parent != bead_id]
        self.calls.append(("delete", (bead_id,)))

    def reopen(self, bead_id: str) -> None:
        issue = self.issue(bead_id)
        issue["status"] = "open"
        issue.pop("close_reason", None)
        self.calls.append(("reopen", (bead_id,)))

    def restore(self, original: dict[str, Any]) -> None:
        issue = self.issue(original["id"])
        issue.clear()
        issue.update(copy.deepcopy(original))
        self.calls.append(("restore", (original["id"],)))

    def issue(self, bead_id: str) -> dict[str, Any]:
        return next(item for item in self.issues if item["id"] == bead_id)

    def by_identity(self, identity: str) -> dict[str, Any]:
        return next(
            item for item in self.issues
            if item.get("metadata", {}).get("product_pipeline.identity") == identity
        )

    def claim(self, bead_id: str, worker: str) -> None:
        with self._claim_lock:
            issue = self.issue(bead_id)
            if issue.get("assignee") or issue.get("status") != "open":
                raise RuntimeError("bead is not claimable")
            issue["assignee"] = worker
            issue["status"] = "in_progress"
            self.calls.append(("claim", (bead_id, worker)))

    def complete(self, bead_id: str, evidence: list[str]) -> None:
        issue = self.issue(bead_id)
        issue["status"] = "closed"
        issue["evidence"] = list(evidence)
        issue["close_reason"] = "completed: " + ", ".join(evidence)
        issue.pop("assignee", None)
        self.calls.append(("complete", (bead_id,)))

    def state(self) -> list[dict[str, Any]]:
        return copy.deepcopy(self.issues)


class FakeWorker:
    def __init__(self, name: str, beads: FakeBeads):
        self.name = name
        self.beads = beads
        self.claimed: list[str] = []

    def claim_ready(self) -> dict[str, Any] | None:
        ready = self.beads.ready()
        if not ready:
            return None
        issue = sorted(ready, key=lambda item: item["id"])[0]
        self.beads.claim(issue["id"], self.name)
        self.claimed.append(issue["id"])
        return copy.deepcopy(issue)

    def finish(self, bead_id: str, evidence: list[str]) -> None:
        self.beads.complete(bead_id, evidence)


def execution_issue(change, task, bead_id: str, *, status: str = "open",
                    evidence: list[str] | None = None, assignee: str | None = None,
                    task_sha256: str | None = None,
                    revision: str | None = None) -> dict[str, Any]:
    from product_pipeline.beads import task_metadata
    metadata = task_metadata(change, task)
    if task_sha256 is not None:
        metadata["product_pipeline.task_sha256"] = task_sha256
    if revision is not None:
        metadata["product_pipeline.product_spec_revision"] = revision
    issue = {
        "id": bead_id,
        "title": f"{task.identity(change.change_id)}: {task.description}",
        "issue_type": "task",
        "status": status,
        "metadata": metadata,
        "spec_id": f"openspec/changes/{change.change_id}/tasks.md#task-{task.task_id}",
        "evidence": evidence or [],
        "dependencies": [],
    }
    if assignee:
        issue["assignee"] = assignee
    return issue


def archive_change(root: Path, change_id: str, date: str = "2026-01-02") -> Path:
    inventory = Inventory.load(root)
    change = inventory.changes[change_id]
    archive = root / "openspec" / "changes" / "archive"
    archive.mkdir(parents=True, exist_ok=True)
    destination = archive / f"{date}-{change_id}"
    change.path.rename(destination)
    return destination
