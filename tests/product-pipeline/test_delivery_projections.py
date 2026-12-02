from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from unittest import mock

from product_pipeline.lifecycle import delivered_spec_revisions, status, verify_delivery
from product_pipeline.model import Inventory
from product_pipeline.projections import (
    changelog_diagnostics,
    export_jsonl,
    export_records,
    reconcile,
    render_backlog,
    render_changelog,
)
from support import (
    PipelineTestCase,
    archive_change,
    fake_productspec_adapter,
    manifest_named,
    snapshot_tree,
)


class DeliveryVerificationTest(PipelineTestCase):
    def setUp(self):
        super().setUp()
        self.productspec = self.enterContext(fake_productspec_adapter())

    def test_partial_delivery_fails_on_incomplete_canonical_tasks(self):
        inventory = self.repository("multiple-changes-one-intent")
        before = snapshot_tree(self.root)
        result = verify_delivery(inventory, "shared-second")
        self.assertEqual("blocked", result["status"])
        self.assertIn("tasks-incomplete", self.codes(result))
        self.assertNoRepositoryWrites(before)

    def test_advances_with_reviewed_scope_evidence_leaves_intent_open(self):
        manifest = manifest_named("multiple-changes-one-intent")
        change = manifest["changes"]["shared-first"]
        change["evidence"] = ["test:first-slice", "review:human"]
        change["changelog"] = "added"
        change["delivered_outcome"] = "The first confirmed slice is available."
        change["archived"] = True
        change["archive_date"] = "2026-01-06"
        inventory = self.repository(manifest)
        result = verify_delivery(inventory, "shared-first")
        self.assertEqual("ok", result["status"], result)
        self.assertEqual("advances", result["delivery_effect"])
        self.assertNotIn("shared-topic", delivered_spec_revisions(inventory))
        self.assertIn("shared-topic", [item["topic"] for item in status(inventory)["product_specs"]])

    def test_completes_requires_every_in_scope_acceptance_criterion(self):
        manifest = manifest_named("manual-archive")
        manifest["changes"]["manual-change"]["evidence"] = ["test:build", "review:human"]
        inventory = self.repository(manifest)
        before = snapshot_tree(self.root)
        result = verify_delivery(inventory, "manual-change")
        self.assertEqual("blocked", result["status"])
        self.assertIn("acceptance-evidence", self.codes(result))
        self.assertIn("AC1", next(item["message"] for item in result["diagnostics"] if item["code"] == "acceptance-evidence"))
        self.assertNoRepositoryWrites(before)

    def test_fully_manual_archive_accepts_equivalent_human_evidence(self):
        inventory = self.repository("manual-archive")
        before = snapshot_tree(self.root)
        result = verify_delivery(inventory, "manual-change")
        self.assertEqual("ok", result["status"], result)
        self.assertIn("test:AC1", result["evidence"])
        self.assertNotIn("execution-receipt-missing", self.codes(result))
        self.assertNoRepositoryWrites(before)

    def test_pending_success_metrics_do_not_block_archive(self):
        manifest = manifest_named("manual-archive")
        manifest["changes"]["manual-change"]["success_metrics"] = ["Pending: measure adoption after launch."]
        inventory = self.repository(manifest)
        self.assertEqual("ok", verify_delivery(inventory, "manual-change")["status"])

    def test_synchronized_archive_needs_no_live_tracker_query(self):
        inventory = self.repository("synchronized-archive")
        before = snapshot_tree(self.root)
        with mock.patch("product_pipeline.beads.BeadsTool.list", side_effect=AssertionError("live Beads must not be queried")):
            result = verify_delivery(inventory, "archive-change")
        self.assertEqual("ok", result["status"], result)
        self.assertIn("test:AC1", result["evidence"])
        self.assertEqual({"archive-topic": 1}, delivered_spec_revisions(inventory))
        self.assertNoRepositoryWrites(before)

    def test_stale_execution_receipt_is_not_treated_as_delivered(self):
        inventory = self.repository("execution-drift")
        before = snapshot_tree(self.root)
        result = verify_delivery(inventory, "drift-change")
        self.assertEqual("blocked", result["status"])
        self.assertIn("execution-stale", self.codes(result))
        self.assertNoRepositoryWrites(before)

    def test_execution_lane_requires_a_receipt_for_every_task(self):
        manifest = manifest_named("execution-receipts")
        manifest["changes"]["receipt-change"]["tasks"].append({
            "id": "1.2", "description": "Completed without synchronized evidence", "checked": True
        })
        inventory = self.repository(manifest)
        result = verify_delivery(inventory, "receipt-change")
        self.assertIn("execution-receipt-missing", self.codes(result))

    def test_userFacing_archive_requires_confirmed_not_proposed_outcome(self):
        manifest = manifest_named("direct-user-facing-fix")
        manifest["changes"]["direct-fix"].update({"archived": True, "archive_date": "2026-01-07"})
        inventory = self.repository(manifest)
        result = verify_delivery(inventory, "direct-fix")
        self.assertIn("delivered-outcome", self.codes(result))
        self.assertIn("delivered-outcome", self.codes(changelog_diagnostics(inventory)))

    def test_manual_lane_requires_durable_evidence(self):
        manifest = manifest_named("manual-archive")
        manifest["changes"]["manual-change"]["evidence"] = []
        inventory = self.repository(manifest)
        result = verify_delivery(inventory, "manual-change")
        self.assertIn("delivery-evidence", self.codes(result))

    def test_unknown_change_returns_structured_error(self):
        inventory = self.repository("direct-user-facing-fix")
        result = verify_delivery(inventory, "unknown")
        self.assertEqual("error", result["status"])
        self.assertIn("change-missing", self.codes(result))
    def test_agent_run_supplies_optional_host_neutral_acceptance_evidence(self):
        manifest = manifest_named("manual-archive")
        change = manifest["changes"]["manual-change"]
        change["evidence"] = []
        change["agent_run"] = "product-specs/manual-topic.run.json"
        manifest["extra_files"] = {
            "product-specs/manual-topic.run.json": json.dumps({
                "product_spec": {"path": "product-specs/manual-topic.product-spec.md", "spec_revision": 1},
                "checked_items": [{
                    "item_id": "AC1", "status": "passed",
                    "evidence": [{"url": "https://example.test/reviewed-agent-run"}],
                }],
            }, indent=2) + "\n"
        }
        inventory = self.repository(manifest)
        before = snapshot_tree(self.root)
        result = verify_delivery(inventory, "manual-change")
        self.assertEqual("ok", result["status"], result)
        self.assertIn("AC1: https://example.test/reviewed-agent-run", result["evidence"])
        self.assertNoRepositoryWrites(before)

    def test_malformed_agent_run_has_diagnostic_and_no_writes(self):
        manifest = manifest_named("direct-user-facing-fix")
        manifest["changes"]["direct-fix"]["agent_run"] = "run.json"
        manifest["extra_files"] = {"run.json": "not-json\n"}
        inventory = self.repository(manifest)
        before = snapshot_tree(self.root)
        result = verify_delivery(inventory, "direct-fix")
        self.assertIn("agent-run-invalid", self.codes(result))
        self.assertNoRepositoryWrites(before)

    def test_unknown_self_and_cyclic_correctness_dependencies_are_rejected(self):
        scenarios = (
            ([{"id": "1.1", "description": "Unknown", "depends_on": ["9.9"]}], "task-dependency"),
            ([{"id": "1.1", "description": "Self", "depends_on": ["1.1"]}], "task-dependency"),
            ([
                {"id": "1.1", "description": "First", "depends_on": ["1.2"]},
                {"id": "1.2", "description": "Second", "depends_on": ["1.1"]},
            ], "task-cycle"),
        )
        for tasks, code in scenarios:
            with self.subTest(code=code, tasks=tasks):
                self.root = self.temp / f"{code}-{tasks[0]['depends_on'][0]}"
                manifest = manifest_named("direct-user-facing-fix")
                manifest["changes"]["direct-fix"]["tasks"] = tasks
                inventory = self.repository(manifest)
                before = snapshot_tree(self.root)
                self.assertIn(code, self.codes(inventory.validate()))
                self.assertNoRepositoryWrites(before)


class DeterministicProjectionTest(PipelineTestCase):
    def test_changelog_uses_confirmed_actual_outcome_and_independent_classes(self):
        manifest = manifest_named("derived-export")
        change = manifest["changes"]["memory-change"]
        change["proposed_outcome"] = "The original proposed wording is not the release note."
        change["delivered_outcome"] = "The actual reviewed result after scope drift."
        manifest["changes"]["internal-change"] = {
            "product_spec": "none", "changelog": "none", "archived": True,
            "archive_date": "2026-01-05", "delivered_outcome": "Internal only",
            "tasks": [{"id": "1.1", "description": "Internal task", "checked": True}],
            "evidence": ["review:internal"],
        }
        manifest["changes"]["direct-change"] = {
            "product_spec": "none", "changelog": "fixed", "archived": True,
            "archive_date": "2026-01-06", "delivered_outcome": "A direct user-facing correction.",
            "proposed_outcome": "A direct user-facing correction.",
            "tasks": [{"id": "1.1", "description": "Direct task", "checked": True}],
            "evidence": ["review:direct"],
        }
        inventory = self.repository(manifest)
        rendered = render_changelog(inventory)
        self.assertIn("The actual reviewed result after scope drift.", rendered)
        self.assertNotIn("original proposed wording", rendered)
        self.assertIn("A direct user-facing correction.", rendered)
        self.assertNotIn("Internal only", rendered)
        self.assertIn("intent revision 1", rendered)

    def test_repeated_reconciliation_is_byte_identical_and_deduplicates_archive(self):
        inventory = self.repository("derived-export")
        first = reconcile(inventory)
        self.assertEqual("ok", first["status"], first)
        paths = [
            self.root / ".product-pipeline" / "backlog.md",
            self.root / "CHANGELOG.md",
            self.root / ".product-pipeline" / "export.jsonl",
        ]
        initial = [path.read_bytes() for path in paths]
        second = reconcile(Inventory.load(self.root))
        third = reconcile(Inventory.load(self.root))
        self.assertEqual([], second["changed"])
        self.assertEqual([], third["changed"])
        self.assertEqual(initial, [path.read_bytes() for path in paths])
        changelog = paths[1].read_text(encoding="utf-8")
        self.assertEqual(1, changelog.count("A provenance-bearing capability shipped."))

    def test_check_preflights_all_derived_files_without_writing(self):
        inventory = self.repository("derived-export")
        before = snapshot_tree(self.root)
        result = reconcile(inventory, check=True)
        self.assertEqual("drift", result["status"])
        self.assertEqual([
            ".product-pipeline/backlog.md", ".product-pipeline/export.jsonl", "CHANGELOG.md"
        ], result["changed"])
        self.assertNoRepositoryWrites(before)

    def test_human_managed_file_conflict_blocks_all_projection_writes(self):
        for name in ("CHANGELOG.md", ".product-pipeline/backlog.md"):
            with self.subTest(path=name):
                self.root = self.temp / name.replace("/", "_").replace(".", "_")
                inventory = self.repository("derived-export")
                path = self.root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("Human-owned content\n", encoding="utf-8")
                before = snapshot_tree(self.root)
                result = reconcile(inventory)
                self.assertEqual("blocked", result["status"])
                self.assertIn("managed-file-conflict", self.codes(result))
                self.assertNoRepositoryWrites(before)

    def test_interrupted_reconcile_restores_every_managed_file(self):
        inventory = self.repository("derived-export")
        self.assertEqual("ok", reconcile(inventory)["status"])
        before = snapshot_tree(self.root)
        changelog = self.root / "CHANGELOG.md"
        changelog.write_text(changelog.read_text(encoding="utf-8") + "<!-- product-pipeline:managed v1 -->\nStale managed line\n", encoding="utf-8")
        backlog = self.root / ".product-pipeline" / "backlog.md"
        backlog.write_text(backlog.read_text(encoding="utf-8") + "Stale managed backlog line\n", encoding="utf-8")
        before = snapshot_tree(self.root)
        real_replace = os.replace
        calls = 0

        def interrupt(source, destination):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("reconcile interrupted")
            return real_replace(source, destination)

        with mock.patch("product_pipeline.util.os.replace", side_effect=interrupt):
            with self.assertRaisesRegex(OSError, "reconcile interrupted"):
                reconcile(Inventory.load(self.root))
        self.assertNoRepositoryWrites(before)
        self.assertEqual("ok", reconcile(Inventory.load(self.root))["status"])
        self.assertEqual([], reconcile(Inventory.load(self.root))["changed"])

    def test_native_canonical_edits_are_never_semantically_rewritten(self):
        inventory = self.repository("execution-drift")
        before = snapshot_tree(self.root)
        result = reconcile(inventory)
        self.assertEqual("blocked", result["status"])
        self.assertIn("execution-stale", self.codes(result))
        self.assertNoRepositoryWrites(before)

    def test_derived_backlog_is_rebuilt_from_artifacts_without_roadmap_or_beads(self):
        inventory = self.repository("multiple-changes-one-intent")
        first = render_backlog(inventory)
        second = render_backlog(Inventory.load(self.root))
        self.assertEqual(first, second)
        self.assertIn("shared-first", first)
        self.assertIn("shared-second", first)
        self.assertIn("shared-topic", first)
        self.assertFalse((self.root / "ROADMAP.md").exists())

    def test_export_records_have_stable_provenance_typed_links_and_current_hashes(self):
        inventory = self.repository("derived-export")
        first = export_records(inventory)
        second = export_records(Inventory.load(self.root))
        self.assertEqual(first, second)
        self.assertEqual(first, sorted(first, key=lambda item: item["id"]))
        required = {
            "id", "kind", "source_path", "source_revision", "content_sha256",
            "topic", "change", "status", "audience", "text", "links",
        }
        self.assertTrue(all(required == set(record) for record in first))
        self.assertIn("research-evidence", {record["kind"] for record in first})
        self.assertIn("execution-receipts", {record["kind"] for record in first})
        proposal = next(record for record in first if record["kind"] == "openspec-proposal")
        self.assertIn({"type": "origin", "target": "beads:bug-9"}, proposal["links"])
        self.assertTrue(any(link["type"] == "implements" and link["revision"] == 1 for link in proposal["links"]))
        for record in first:
            self.assertFalse(Path(record["source_path"]).is_absolute())
            self.assertNotIn("/tmp/", record["source_path"])

    def test_export_never_mutates_canonical_artifacts(self):
        inventory = self.repository("derived-export")
        before = snapshot_tree(self.root)
        payload = export_jsonl(inventory)
        self.assertEqual(payload, export_jsonl(Inventory.load(self.root)))
        self.assertTrue(payload.endswith("\n"))
        self.assertEqual(len(payload.splitlines()), len(export_records(inventory)))
        self.assertNoRepositoryWrites(before)
