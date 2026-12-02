from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from . import SUPPORTED_PRODUCTSPEC_FORMAT
from .util import (
    Diagnostic,
    canonical_json,
    metadata_value,
    parse_frontmatter,
    read_text,
    recover_transactions,
    relative_path,
    safe_repository_path,
    section,
    sha256_text,
)

TASK_PATTERN = re.compile(
    r"^- \[([ xX])\]\s+(\d+(?:\.\d+)*)\s+(.+?)"
    r"(?:\s+depends on:\s*([0-9.,\s]+))?\s*$",
    re.MULTILINE,
)
ARCHIVE_PREFIX = re.compile(r"^\d{4}-\d{2}-\d{2}-")
VALID_CHANGELOG = {"added", "changed", "fixed", "removed", "security", "none"}
VALID_DELIVERY = {"advances", "completes"}


@dataclass
class Task:
    task_id: str
    description: str
    checked: bool
    depends_on: list[str]
    line: int

    @property
    def canonical_text(self) -> str:
        suffix = f" depends on: {', '.join(self.depends_on)}" if self.depends_on else ""
        return f"{self.task_id} {self.description}{suffix}"

    def identity(self, change_id: str) -> str:
        return f"{change_id}/{self.task_id}"

    def content_hash(self, change_id: str) -> str:
        return sha256_text(f"product-pipeline/task/v1\n{self.identity(change_id)}\n{self.canonical_text}\n")


@dataclass
class Assessment:
    topic: str
    path: Path
    verdict: str
    handoff: str | None
    confirmation: str | None
    frozen_hash: str | None
    source_beads: list[str]
    reproduction: str | None

    def canonical_hash(self) -> str:
        chunks: list[str] = []
        for name in ("intake.md", "research.md", "problem.md", "concept.md", "decision.md"):
            path = self.path / name
            if not path.exists():
                continue
            text = "\n".join(
                line for line in read_text(path).splitlines()
                if not re.match(r"^\s*(?:[-*]\s*)?(?:Assessment hash|Handoff|Handoff confirmation|Product spec)\s*:", line, re.IGNORECASE)
            )
            chunks.append(f"{name}\n{text.strip()}\n")
        return sha256_text("".join(chunks))


@dataclass
class ProductSpec:
    topic: str
    path: Path
    revision: int
    format_version: str
    title: str
    related: str | None
    decision_trace: str | None


@dataclass
class Change:
    change_id: str
    path: Path
    archived: bool
    proposal_path: Path
    product_spec: str | None
    product_spec_revision: int | None
    delivery_effect: str | None
    changelog: str
    proposed_outcome: str | None
    delivered_outcome: str | None
    source_bead: str | None
    reproduction: str | None
    evidence: list[str]
    archive_date: str | None
    decision_trace: str | None
    agent_run: str | None
    tasks: list[Task] = field(default_factory=list)
    receipts: dict[str, dict[str, Any]] = field(default_factory=dict)

    @property
    def tasks_path(self) -> Path:
        return self.path / "tasks.md"

    @property
    def execution_path(self) -> Path:
        return self.path / "execution.md"

    def task_map(self) -> dict[str, Task]:
        return {task.task_id: task for task in self.tasks}


class ProductSpecTool:
    """Thin adapter over the pinned upstream CLI; no semantic parser is embedded."""

    def __init__(self, root: Path, executable: str | None = None):
        self.root = root
        self.executable = executable or os.environ.get("PRODUCT_PIPELINE_PRODUCTSPEC", "productspec")

    def _run(self, arguments: list[str], expect_json: bool = True) -> Any:
        try:
            process = subprocess.run(
                [self.executable, *arguments], cwd=self.root, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
                env={**os.environ, "NO_COLOR": "1"},
            )
        except FileNotFoundError as error:
            raise RuntimeError("productspec is unavailable; enter the pinned development shell") from error
        if process.returncode:
            detail = process.stderr.strip() or process.stdout.strip() or "unknown upstream error"
            raise RuntimeError(f"productspec {' '.join(arguments)} failed: {detail}")
        if not expect_json:
            return process.stdout
        try:
            return json.loads(process.stdout)
        except json.JSONDecodeError as error:
            raise RuntimeError(f"productspec returned malformed JSON for {' '.join(arguments)}") from error

    def validate(self, path: Path) -> dict[str, Any]:
        result = self._run(["validate", relative_path(self.root, path), "--json"])
        if not isinstance(result, dict) or not isinstance(result.get("valid"), bool):
            raise RuntimeError("productspec validate JSON lacks a boolean valid field")
        return result

    def acceptance(self, path: Path) -> list[dict[str, str]]:
        result = self._run(["get", relative_path(self.root, path), "acceptance", "--json"])
        if not isinstance(result, list) or any(not isinstance(item, dict) or not item.get("id") for item in result):
            raise RuntimeError("productspec acceptance JSON must be an array of records with id")
        return result

    def validate_receipt(self, kind: str, path: Path) -> None:
        command = {"trace": "validate-trace", "run": "validate-run"}.get(kind)
        if not command:
            raise ValueError(kind)
        self._run([command, relative_path(self.root, path)], expect_json=False)


@dataclass
class Inventory:
    root: Path
    assessments: dict[str, Assessment]
    specs: dict[str, ProductSpec]
    changes: dict[str, Change]
    diagnostics: list[Diagnostic] = field(default_factory=list)

    @classmethod
    def load(cls, root: Path) -> "Inventory":
        root = root.resolve()
        recover_transactions(root)
        assessments: dict[str, Assessment] = {}
        specs: dict[str, ProductSpec] = {}
        changes: dict[str, Change] = {}
        diagnostics: list[Diagnostic] = []

        assessment_roots = [root / ".specify" / "assessments", root / "assessments"]
        for assessment_root in assessment_roots:
            if not assessment_root.is_dir():
                continue
            for path in sorted(item for item in assessment_root.iterdir() if item.is_dir()):
                decision_path = path / "decision.md"
                intake_path = path / "intake.md"
                decision = read_text(decision_path) if decision_path.exists() else ""
                intake = read_text(intake_path) if intake_path.exists() else ""
                topic = path.name
                assessment = Assessment(
                    topic=topic,
                    path=path,
                    verdict=(metadata_value(decision, "verdict", "decision") or "open").lower(),
                    handoff=metadata_value(decision, "handoff", "product spec"),
                    confirmation=metadata_value(decision, "handoff confirmation", "human confirmation"),
                    frozen_hash=metadata_value(decision, "assessment hash"),
                    source_beads=_source_beads(intake + "\n" + decision),
                    reproduction=metadata_value(intake, "reproduction"),
                )
                if topic in assessments:
                    diagnostics.append(Diagnostic("duplicate-topic", f"assessment topic {topic!r} is declared more than once"))
                assessments[topic] = assessment

        for path in sorted(root.glob("**/*.product-spec.md")):
            if _ignored(path.relative_to(root)):
                continue
            frontmatter, _ = parse_frontmatter(read_text(path))
            try:
                revision = int(frontmatter.get("spec_revision", "0"))
            except ValueError:
                revision = 0
            spec = ProductSpec(
                topic=path.name.removesuffix(".product-spec.md"),
                path=path,
                revision=revision,
                format_version=frontmatter.get("spec_format_version", ""),
                title=frontmatter.get("title", ""),
                related=metadata_value(read_text(path), "assessment", "discovery"),
                decision_trace=metadata_value(read_text(path), "decision trace"),
            )
            if spec.topic in specs:
                diagnostics.append(Diagnostic("duplicate-topic", f"ProductSpec topic {spec.topic!r} is declared more than once", relative_path(root, path)))
            specs[spec.topic] = spec

        changes_root = root / "openspec" / "changes"
        candidates: list[tuple[Path, bool]] = []
        if changes_root.is_dir():
            candidates.extend((path, False) for path in changes_root.iterdir() if path.is_dir() and path.name != "archive")
            archive = changes_root / "archive"
            if archive.is_dir():
                candidates.extend((path, True) for path in archive.iterdir() if path.is_dir())
        for path, archived in sorted(candidates, key=lambda item: str(item[0])):
            proposal_path = path / "proposal.md"
            if not proposal_path.exists():
                continue
            proposal = read_text(proposal_path)
            change_id = ARCHIVE_PREFIX.sub("", path.name)
            revision_text = metadata_value(proposal, "product spec revision", "product_spec_revision")
            try:
                revision = int(revision_text.strip("`")) if revision_text is not None else None
            except ValueError:
                revision = None
            change = Change(
                change_id=change_id,
                path=path,
                archived=archived,
                proposal_path=proposal_path,
                product_spec=_normalize_spec(metadata_value(proposal, "product spec", "product_spec")),
                product_spec_revision=revision,
                delivery_effect=(metadata_value(proposal, "delivery effect", "delivery_effect") or "").strip("`").lower() or None,
                changelog=(metadata_value(proposal, "changelog") or "none").strip("`").lower(),
                proposed_outcome=metadata_value(proposal, "proposed outcome", "proposed_outcome"),
                delivered_outcome=metadata_value(proposal, "delivered outcome", "delivered_outcome"),
                source_bead=_one_source_bead(proposal),
                reproduction=metadata_value(proposal, "reproduction"),
                evidence=_evidence(proposal),
                archive_date=metadata_value(proposal, "archive date", "archived at"),
                decision_trace=metadata_value(proposal, "decision trace"),
                agent_run=metadata_value(proposal, "agent run"),
                tasks=parse_tasks(path / "tasks.md"),
                receipts=parse_receipts(path / "execution.md"),
            )
            if change_id in changes:
                diagnostics.append(Diagnostic("duplicate-change", f"OpenSpec change {change_id!r} is declared more than once"))
            changes[change_id] = change
        return cls(root, assessments, specs, changes, diagnostics)

    def resolve_change(self, name: str) -> Change:
        normalized = ARCHIVE_PREFIX.sub("", name)
        if normalized not in self.changes:
            raise KeyError(f"unknown OpenSpec change {name!r}")
        return self.changes[normalized]

    def validate(self, upstream: bool = False) -> list[Diagnostic]:
        diagnostics = list(self.diagnostics)
        tool = ProductSpecTool(self.root)
        for topic, assessment in self.assessments.items():
            if not (assessment.path / "intake.md").exists():
                diagnostics.append(Diagnostic("assessment-intake-missing", f"assessment {topic!r} needs intake.md", self._rel(assessment.path)))
            if assessment.verdict not in {"open", "go", "kill", "needs-clarification"}:
                diagnostics.append(Diagnostic("assessment-verdict", f"assessment {topic!r} has unsupported verdict {assessment.verdict!r}", self._rel(assessment.path / "decision.md")))
            if assessment.handoff:
                diagnostics.extend(self._validate_assessment_handoff(assessment))
            diagnostics.extend(self._validate_research(assessment))
            for bead in assessment.source_beads:
                if not assessment.reproduction:
                    diagnostics.append(Diagnostic("reproduction-missing", f"assessment {topic!r} accepts {bead} but has no durable reproduction", self._rel(assessment.path / "intake.md")))

        for topic, spec in self.specs.items():
            if spec.format_version != SUPPORTED_PRODUCTSPEC_FORMAT:
                diagnostics.append(Diagnostic("unsupported-productspec", f"ProductSpec format {spec.format_version or '<missing>'!r} is unsupported; expected {SUPPORTED_PRODUCTSPEC_FORMAT}", self._rel(spec.path)))
            if spec.revision < 1:
                diagnostics.append(Diagnostic("productspec-revision", "ProductSpec revision must be a positive integer", self._rel(spec.path)))
            assessment = self.assessments.get(topic)
            if assessment:
                if assessment.verdict != "go":
                    diagnostics.append(Diagnostic("handoff-verdict", f"ProductSpec {topic!r} requires a go assessment, not {assessment.verdict!r}", self._rel(spec.path)))
                expected = self._rel(spec.path)
                if assessment.handoff not in {expected, spec.path.name}:
                    diagnostics.append(Diagnostic("handoff-link", f"assessment {topic!r} must link to {expected}", self._rel(assessment.path / "decision.md")))
                diagnostics.extend(self._validate_related_assessment(spec, assessment))
            if upstream and spec.format_version == SUPPORTED_PRODUCTSPEC_FORMAT:
                try:
                    result = tool.validate(spec.path)
                    if not result["valid"]:
                        for error in result.get("errors", []):
                            message = error.get("message", str(error)) if isinstance(error, dict) else str(error)
                            diagnostics.append(Diagnostic("productspec-invalid", message, self._rel(spec.path)))
                except RuntimeError as error:
                    diagnostics.append(Diagnostic("productspec-tool", str(error), self._rel(spec.path)))

        for change in self.changes.values():
            diagnostics.extend(self.validate_change(change, upstream=False))
        return diagnostics

    def validate_change(self, change: Change, upstream: bool = False) -> list[Diagnostic]:
        diagnostics: list[Diagnostic] = []
        rel_proposal = self._rel(change.proposal_path)
        if change.product_spec:
            spec = self.specs.get(change.product_spec)
            if not spec or self._rel(spec.path) != change.product_spec and spec.path.name != change.product_spec:
                matches = [spec for spec in self.specs.values() if self._rel(spec.path) == change.product_spec or spec.path.name == change.product_spec]
                spec = matches[0] if len(matches) == 1 else None
            if spec is None:
                diagnostics.append(Diagnostic("productspec-missing", f"ProductSpec {change.product_spec!r} does not exist or is ambiguous", rel_proposal))
            else:
                if change.product_spec_revision is None:
                    diagnostics.append(Diagnostic("revision-pin-missing", f"change {change.change_id!r} must pin a ProductSpec revision", rel_proposal))
                elif not change.archived and change.product_spec_revision != spec.revision:
                    diagnostics.append(Diagnostic("stale-intent", f"change {change.change_id!r} pins revision {change.product_spec_revision}, but {spec.topic!r} is revision {spec.revision}; review scope and re-pin explicitly", rel_proposal))
                if change.delivery_effect not in VALID_DELIVERY:
                    diagnostics.append(Diagnostic("delivery-effect", "mapped proposals require Delivery effect: advances or completes", rel_proposal))
            if upstream:
                try:
                    ProductSpecTool(self.root).validate(safe_repository_path(self.root, change.product_spec))
                except (RuntimeError, ValueError) as error:
                    diagnostics.append(Diagnostic("productspec-tool", str(error), change.product_spec))
        else:
            if change.changelog != "none" and not change.proposed_outcome and not change.delivered_outcome:
                diagnostics.append(Diagnostic("proposed-outcome", "an unmapped user-facing change requires Proposed outcome", rel_proposal))
        if change.changelog not in VALID_CHANGELOG:
            diagnostics.append(Diagnostic("changelog-classification", f"unsupported changelog class {change.changelog!r}; choose {', '.join(sorted(VALID_CHANGELOG))}", rel_proposal))
        if change.source_bead and not change.reproduction:
            diagnostics.append(Diagnostic("reproduction-missing", f"Source bead {change.source_bead} requires durable Reproduction context", rel_proposal))
        if not change.tasks_path.exists():
            diagnostics.append(Diagnostic("tasks-missing", "OpenSpec change requires tasks.md", self._rel(change.tasks_path)))
        task_ids = [task.task_id for task in change.tasks]
        if len(task_ids) != len(set(task_ids)):
            diagnostics.append(Diagnostic("duplicate-task", "task IDs must be unique within a change", self._rel(change.tasks_path)))
        for task in change.tasks:
            for dependency in task.depends_on:
                if dependency not in task_ids:
                    diagnostics.append(Diagnostic("task-dependency", f"task {task.task_id} depends on unknown task {dependency}", self._rel(change.tasks_path)))
                if dependency == task.task_id:
                    diagnostics.append(Diagnostic("task-dependency", f"task {task.task_id} cannot depend on itself", self._rel(change.tasks_path)))
        task_map = change.task_map()
        visiting: set[str] = set()
        visited: set[str] = set()
        def visit(task_id: str, chain: tuple[str, ...]) -> None:
            if task_id in visiting:
                diagnostics.append(Diagnostic("task-cycle", "correctness dependencies contain a cycle: " + " -> ".join(chain + (task_id,)), self._rel(change.tasks_path)))
                return
            if task_id in visited or task_id not in task_map:
                return
            visiting.add(task_id)
            for dependency in task_map[task_id].depends_on:
                visit(dependency, chain + (task_id,))
            visiting.remove(task_id)
            visited.add(task_id)
        for task_id in task_ids:
            visit(task_id, ())
        diagnostics.extend(self._validate_receipts(change))
        for kind, value, code in (("trace", change.decision_trace, "decision-trace-missing"), ("run", change.agent_run, "agent-run-missing")):
            if not value:
                continue
            try:
                linked = safe_repository_path(self.root, value)
                if not linked.is_file():
                    diagnostics.append(Diagnostic(code, f"linked {kind} does not exist", value))
                elif upstream:
                    ProductSpecTool(self.root).validate_receipt(kind, linked)
            except (RuntimeError, ValueError) as error:
                diagnostics.append(Diagnostic(code, str(error), value))
        return diagnostics

    def _validate_related_assessment(self, spec: ProductSpec, assessment: Assessment) -> list[Diagnostic]:
        decision = self._rel(assessment.path / "decision.md")
        text = read_text(spec.path)
        related = section(text, "Related Artifacts") or ""
        if spec.related != decision and decision not in related:
            return [Diagnostic("related-artifact-link", f"initial ProductSpec must link to the assessment decision {decision} in Related Artifacts", self._rel(spec.path))]
        return []

    def _validate_assessment_handoff(self, assessment: Assessment) -> list[Diagnostic]:
        diagnostics: list[Diagnostic] = []
        path = assessment.path / "decision.md"
        if assessment.verdict != "go":
            diagnostics.append(Diagnostic("handoff-verdict", f"only go can hand off; got {assessment.verdict!r}", self._rel(path)))
        if (assessment.confirmation or "").lower() not in {"yes", "confirmed", "true"}:
            diagnostics.append(Diagnostic("handoff-confirmation", "human handoff confirmation is required; add Handoff confirmation: confirmed after review", self._rel(path)))
        if not assessment.frozen_hash:
            diagnostics.append(Diagnostic("assessment-freeze", "a handed-off assessment requires an Assessment hash freeze marker", self._rel(path)))
        elif assessment.frozen_hash.removeprefix("sha256:") != assessment.canonical_hash():
            diagnostics.append(Diagnostic("assessment-frozen", "frozen assessment content changed; record later intent changes in ProductSpec and its Decision Trace", self._rel(path)))
        return diagnostics

    def _validate_research(self, assessment: Assessment) -> list[Diagnostic]:
        path = assessment.path / "research.md"
        if not path.exists():
            return []
        text = read_text(path)
        diagnostics: list[Diagnostic] = []
        if "openresearch" in text.lower() or "orx" in text.lower():
            if not section(text, "Reviewed synthesis"):
                diagnostics.append(Diagnostic("research-synthesis", "OpenResearch evidence requires a Reviewed synthesis section owned by the assessment", self._rel(path)))
            sources = section(text, "Source provenance")
            if not sources or not re.search(r"(?:doi:|arxiv:|openalex:|pmid:|https?://)", sources, re.IGNORECASE):
                diagnostics.append(Diagnostic("research-provenance", "research requires portable DOI/arXiv/OpenAlex/PMID/URL provenance", self._rel(path)))
            if re.search(r"(?:\.orx/|openresearch/(?:db|database)|sqlite3?|/tmp/)", text, re.IGNORECASE):
                diagnostics.append(Diagnostic("research-workspace", "local OpenResearch workspaces, databases and temporary paths are not portable evidence", self._rel(path)))
        for match in re.finditer(r"Supporting file:\s*([^\s]+)", text, re.IGNORECASE):
            try:
                supporting = safe_repository_path(self.root, match.group(1))
            except ValueError:
                diagnostics.append(Diagnostic("research-support", f"supporting file {match.group(1)!r} must be repository-relative", self._rel(path)))
                continue
            if not supporting.is_file():
                diagnostics.append(Diagnostic("research-support", f"supporting file {match.group(1)!r} does not exist", self._rel(path)))
        return diagnostics

    def _validate_receipts(self, change: Change) -> list[Diagnostic]:
        diagnostics: list[Diagnostic] = []
        tasks = change.task_map()
        for identity, receipt in change.receipts.items():
            task = tasks.get(receipt.get("task_id", ""))
            if not task or identity != f"{change.change_id}/{receipt.get('task_id')}":
                diagnostics.append(Diagnostic("execution-identity", f"receipt {identity!r} has no matching canonical task", self._rel(change.execution_path)))
                continue
            if receipt.get("task_sha256") != task.content_hash(change.change_id):
                diagnostics.append(Diagnostic("execution-stale", f"receipt for {identity} does not match the current task hash", self._rel(change.execution_path)))
            if not receipt.get("bead_id"):
                diagnostics.append(Diagnostic("execution-bead", f"receipt for {identity} lacks a bead ID", self._rel(change.execution_path)))
            if not receipt.get("evidence"):
                diagnostics.append(Diagnostic("execution-evidence", f"receipt for {identity} lacks durable evidence", self._rel(change.execution_path)))
            if not change.archived and change.product_spec and receipt.get("product_spec_revision") != change.product_spec_revision:
                diagnostics.append(Diagnostic("execution-revision", f"receipt for {identity} does not match the pinned ProductSpec revision", self._rel(change.execution_path)))
        return diagnostics

    def _rel(self, path: Path) -> str:
        try:
            return relative_path(self.root, path)
        except ValueError:
            return str(path)


def _ignored(path: Path) -> bool:
    return any(part in {".git", "result", "node_modules", "tests"} for part in path.parts)


def _normalize_spec(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip().strip("`").strip()
    if normalized.lower() in {"none", ""}:
        return None
    return normalized


def _source_beads(text: str) -> list[str]:
    values: list[str] = []
    for match in re.finditer(r"Source beads?\s*:\s*(.+)", text, re.IGNORECASE):
        values.extend(re.findall(r"beads:[A-Za-z0-9_.-]+", match.group(1)))
    return sorted(set(values))


def _one_source_bead(text: str) -> str | None:
    values = _source_beads(text)
    return values[0] if values else None


def _evidence(text: str) -> list[str]:
    evidence_section = section(text, "Delivery evidence")
    if evidence_section is None:
        value = metadata_value(text, "delivery evidence", "evidence")
        return [item.strip() for item in value.split(",") if item.strip()] if value else []
    return [match.group(1).strip() for match in re.finditer(r"^\s*[-*]\s+(.+?)\s*$", evidence_section, re.MULTILINE)]


def parse_tasks(path: Path) -> list[Task]:
    if not path.exists():
        return []
    text = read_text(path)
    tasks: list[Task] = []
    for match in TASK_PATTERN.finditer(text):
        dependencies = []
        if match.group(4):
            dependencies = [item.strip() for item in match.group(4).split(",") if item.strip()]
        tasks.append(Task(
            task_id=match.group(2), description=match.group(3).strip(),
            checked=match.group(1).lower() == "x", depends_on=dependencies,
            line=text.count("\n", 0, match.start()) + 1,
        ))
    return tasks


def render_tasks(change: Change) -> str:
    text = read_text(change.tasks_path)
    for task in change.tasks:
        pattern = re.compile(rf"^- \[[ xX]\](?=\s+{re.escape(task.task_id)}\s)", re.MULTILINE)
        replacement = f"- [{'x' if task.checked else ' '}]"
        text, count = pattern.subn(replacement, text, count=1)
        if count != 1:
            raise RuntimeError(f"task {task.task_id} disappeared while rendering {change.tasks_path}")
    return text


def parse_receipts(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    text = read_text(path)
    match = re.search(r"```product-pipeline-receipts\s*\n(.*?)\n```", text, re.DOTALL)
    if not match:
        return {}
    try:
        records = json.loads(match.group(1))
        if not isinstance(records, list):
            raise ValueError("receipts must be a list")
        result = {}
        for record in records:
            if not isinstance(record, dict) or not isinstance(record.get("id"), str):
                raise ValueError("every receipt needs a string id")
            result[record["id"]] = record
        return result
    except (json.JSONDecodeError, ValueError) as error:
        raise ValueError(f"invalid managed execution receipts in {path}: {error}") from error


def render_receipts(change: Change, receipts: dict[str, dict[str, Any]]) -> str:
    ordered = [receipts[key] for key in sorted(receipts)]
    payload = json.dumps(ordered, ensure_ascii=False, sort_keys=True, indent=2)
    return (
        "# Execution receipts\n\n"
        "This file is managed by `product-pipeline sync-execution`. It contains only\n"
        "synchronized completion and durable evidence; live claims and work logs stay in Beads.\n\n"
        "```product-pipeline-receipts\n" + payload + "\n```\n"
    )


def receipt_for(change: Change, task: Task, bead: dict[str, Any]) -> dict[str, Any]:
    evidence = bead.get("evidence") or bead.get("delivery_evidence") or []
    if isinstance(evidence, str):
        evidence = [evidence]
    if not evidence:
        for key in ("notes", "close_reason", "closed_reason"):
            value = bead.get(key)
            if value:
                evidence = re.findall(r"(?:https?://\S+|[A-Za-z0-9_./-]+\.[A-Za-z0-9]+(?::\d+)?|commit:[0-9a-fA-F]{7,40})", str(value))
                if evidence:
                    break
    return {
        "id": task.identity(change.change_id),
        "change": change.change_id,
        "task_id": task.task_id,
        "bead_id": str(bead.get("id", "")),
        "task_sha256": task.content_hash(change.change_id),
        "product_spec": change.product_spec,
        "product_spec_revision": change.product_spec_revision,
        "evidence": sorted(set(str(item) for item in evidence)),
    }
