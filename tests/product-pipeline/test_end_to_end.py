from __future__ import annotations

import copy
import json
import os
from unittest import mock

from product_pipeline.beads import execution_view, sync_execution
from product_pipeline.lifecycle import (
    delivered_spec_revisions,
    route,
    status,
    validate_discovery_handoff,
    validate_engineering_handoff,
    verify_delivery,
)
from product_pipeline.model import Inventory
from product_pipeline.projections import export_jsonl, reconcile, render_changelog
from support import (
    FakeBeads,
    FakeWorker,
    PipelineTestCase,
    archive_change,
    fake_productspec_adapter,
    manifest_named,
    snapshot_tree,
)


class FullLifecycleIntegrationTest(PipelineTestCase):
    def execution_manifest(self):
        manifest = manifest_named("research-literature")
        topic = "literature-topic"
        manifest["assessments"][topic].update({"verdict": "go", "handoff": True})
        manifest["specs"] = {topic: {"acceptance": ["AC1", "AC2"]}}
        manifest["changes"] = {
            "full-delivery": {
                "product_spec": topic,
                "delivery_effect": "completes",
                "changelog": "added",
                "tasks": [
                    {"id": "1.1", "description": "Build the reviewed capability"},
                    {"id": "1.2", "description": "Finish the dependent behavior", "depends_on": ["1.1"]},
                    {"id": "1.3", "description": "Review independent documentation"},
                ],
            }
        }
        return manifest

    def test_7_2_assessment_intent_execution_archive_and_productspec_completion(self):
        manifest = self.execution_manifest()
        # Start with an open assessment and no committed delivery artifacts.
        discovery_only = copy.deepcopy(manifest)
        topic = "literature-topic"
        discovery_only["assessments"][topic] = {"verdict": "open", "research": "literature"}
        discovery_only["specs"] = {}
        discovery_only["changes"] = {}
        inventory = self.repository(discovery_only)
        self.assertEqual("specify assess", route(inventory, topic)["operation"])
        self.assertFalse(inventory.specs)
        self.assertFalse(inventory.changes)

        # Humans author the confirmed ProductSpec and canonical OpenSpec files;
        # rebuilding the fixture merely materializes those native-tool outputs.
        inventory = self.rebuild(manifest)
        with fake_productspec_adapter():
            self.assertEqual([], validate_discovery_handoff(inventory, topic, True))
            self.assertEqual([], validate_engineering_handoff(inventory, "full-delivery", True))
        self.assertEqual("openspec proposal", route(inventory, topic)["operation"])

        beads = FakeBeads()
        materialized = sync_execution(inventory, "full-delivery", tool=beads)
        self.assertEqual("ok", materialized["status"], materialized)
        one = FakeWorker("worker-one", beads)
        two = FakeWorker("worker-two", beads)
        first = one.claim_ready()
        independent = two.claim_ready()
        self.assertEqual("full-delivery/1.1", first["metadata"]["product_pipeline.identity"])
        self.assertEqual("full-delivery/1.3", independent["metadata"]["product_pipeline.identity"])
        with self.assertRaises(RuntimeError):
            beads.claim(first["id"], "worker-two")
        one.finish(first["id"], ["test:AC1", "commit:abcdef1"])
        two.finish(independent["id"], ["review:documentation"])
        synced = sync_execution(Inventory.load(self.root), "full-delivery", tool=beads)
        self.assertEqual("ok", synced["status"], synced)
        dependent = one.claim_ready()
        self.assertEqual("full-delivery/1.2", dependent["metadata"]["product_pipeline.identity"])
        one.finish(dependent["id"], ["test:AC2", "review:acceptance"])
        final_sync = sync_execution(Inventory.load(self.root), "full-delivery", tool=beads)
        self.assertEqual("ok", final_sync["status"], final_sync)

        inventory = Inventory.load(self.root)
        change = inventory.changes["full-delivery"]
        self.assertTrue(all(task.checked for task in change.tasks))
        self.assertEqual(3, len(change.receipts))
        change.proposal_path.write_text(
            change.proposal_path.read_text(encoding="utf-8")
            + "Delivered outcome: Both reviewed acceptance criteria are satisfied.\n",
            encoding="utf-8",
        )
        archive_change(self.root, "full-delivery", "2026-02-01")
        archived = Inventory.load(self.root).changes["full-delivery"]
        archived.proposal_path.write_text(
            archived.proposal_path.read_text(encoding="utf-8") + "Archive date: 2026-02-01\n",
            encoding="utf-8",
        )
        archived_inventory = Inventory.load(self.root)
        with fake_productspec_adapter():
            verified = verify_delivery(archived_inventory, "full-delivery")
        self.assertEqual("ok", verified["status"], verified)
        self.assertEqual({topic: 1}, delivered_spec_revisions(archived_inventory))
        self.assertEqual([], status(archived_inventory)["product_specs"])
        self.assertEqual("ok", reconcile(archived_inventory)["status"])
        derived_once = snapshot_tree(self.root)
        self.assertEqual([], reconcile(Inventory.load(self.root))["changed"])
        self.assertEqual(derived_once, snapshot_tree(self.root))
        execution_changelog = (self.root / "CHANGELOG.md").read_text(encoding="utf-8")
        execution_delivery_tasks = [
            (task.task_id, task.checked) for task in archived_inventory.changes["full-delivery"].tasks
        ]

        # The equivalent fully manual lane has the same canonical delivery and
        # release outcome without creating execution.md or querying Beads.
        self.root = self.temp / "manual-equivalent"
        manual_manifest = self.execution_manifest()
        manual = manual_manifest["changes"]["full-delivery"]
        for task in manual["tasks"]:
            task["checked"] = True
        manual.update({
            "delivered_outcome": "Both reviewed acceptance criteria are satisfied.",
            "evidence": ["test:AC1", "test:AC2", "review:acceptance", "review:documentation"],
            "archived": True,
            "archive_date": "2026-02-01",
        })
        manual_inventory = self.repository(manual_manifest)
        self.assertFalse(manual_inventory.changes["full-delivery"].execution_path.exists())
        with fake_productspec_adapter(), mock.patch("product_pipeline.beads.BeadsTool.list", side_effect=AssertionError("manual archive queried Beads")):
            manual_result = verify_delivery(manual_inventory, "full-delivery")
        self.assertEqual("ok", manual_result["status"], manual_result)
        self.assertEqual(execution_delivery_tasks, [(task.task_id, task.checked) for task in manual_inventory.changes["full-delivery"].tasks])
        self.assertEqual({topic: 1}, delivered_spec_revisions(manual_inventory))
        self.assertEqual("ok", reconcile(manual_inventory)["status"])
        self.assertEqual(execution_changelog, (self.root / "CHANGELOG.md").read_text(encoding="utf-8"))
        manual_once = snapshot_tree(self.root)
        self.assertEqual([], reconcile(Inventory.load(self.root))["changed"])
        self.assertEqual(manual_once, snapshot_tree(self.root))

    def test_7_2_direct_fix_and_manual_archive_have_independent_delivery_paths(self):
        manifest = manifest_named("direct-user-facing-fix")
        direct = manifest["changes"]["direct-fix"]
        direct.update({
            "delivered_outcome": "Errors now retain actionable context.",
            "archived": True,
            "archive_date": "2026-02-02",
        })
        inventory = self.repository(manifest)
        self.assertFalse(inventory.assessments)
        self.assertFalse(inventory.specs)
        result = verify_delivery(inventory, "direct-fix")
        self.assertEqual("ok", result["status"], result)
        self.assertEqual("ok", reconcile(inventory)["status"])
        changelog = (self.root / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("### Fixed", changelog)
        self.assertIn("Errors now retain actionable context.", changelog)
        before = snapshot_tree(self.root)
        self.assertEqual([], reconcile(Inventory.load(self.root))["changed"])
        self.assertNoRepositoryWrites(before)

    def test_7_3_competing_workers_interrupted_sync_and_projection_rebuild_preserve_evidence(self):
        inventory = self.repository("execution-dependencies")
        beads = FakeBeads()
        self.assertEqual("ok", sync_execution(inventory, "dependency-change", tool=beads)["status"])
        one = FakeWorker("worker-one", beads)
        two = FakeWorker("worker-two", beads)
        first = one.claim_ready()
        independent = two.claim_ready()
        with self.assertRaises(RuntimeError):
            beads.claim(first["id"], "worker-two")

        # A claimed canonical edit blocks both Git and live projection changes.
        current = Inventory.load(self.root)
        tasks_path = current.changes["dependency-change"].tasks_path
        original_tasks = tasks_path.read_text(encoding="utf-8")
        tasks_path.write_text(original_tasks.replace("Build foundation", "Changed while claimed"), encoding="utf-8")
        conflict_before = snapshot_tree(self.root)
        live_before = beads.state()
        conflict = sync_execution(Inventory.load(self.root), "dependency-change", tool=beads)
        self.assertEqual("blocked", conflict["status"])
        self.assertIn("execution-scope-conflict", self.codes(conflict))
        self.assertNoRepositoryWrites(conflict_before)
        self.assertEqual(live_before, beads.state())
        tasks_path.write_text(original_tasks, encoding="utf-8")

        one.finish(first["id"], ["test:foundation", "commit:abcdef1"])
        two.finish(independent["id"], ["review:documentation"])
        real_replace = os.replace
        calls = 0

        def interrupt(source, destination):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("integration interruption")
            return real_replace(source, destination)

        before = snapshot_tree(self.root)
        with mock.patch("product_pipeline.util.os.replace", side_effect=interrupt):
            interrupted = sync_execution(Inventory.load(self.root), "dependency-change", tool=beads)
        self.assertEqual("blocked", interrupted["status"])
        self.assertNoRepositoryWrites(before)
        retried = sync_execution(Inventory.load(self.root), "dependency-change", tool=beads)
        self.assertEqual("ok", retried["status"], retried)
        dependent = one.claim_ready()
        one.finish(dependent["id"], ["test:consumer"])
        self.assertEqual("ok", sync_execution(Inventory.load(self.root), "dependency-change", tool=beads)["status"])
        synchronized = Inventory.load(self.root)
        self.assertEqual(3, len(synchronized.changes["dependency-change"].receipts))
        canonical_export = export_jsonl(synchronized)
        execution_receipts = synchronized.changes["dependency-change"].execution_path.read_bytes()

        rebuilt = FakeBeads()
        rebuilt_result = sync_execution(synchronized, "dependency-change", rebuild=True, tool=rebuilt)
        self.assertEqual("ok", rebuilt_result["status"], rebuilt_result)
        self.assertEqual(3, len(rebuilt.issues))
        self.assertTrue(all(issue["status"] == "closed" for issue in rebuilt.issues))
        self.assertFalse(any("assignee" in issue for issue in rebuilt.issues))
        self.assertEqual(execution_receipts, Inventory.load(self.root).changes["dependency-change"].execution_path.read_bytes())
        self.assertEqual(canonical_export, export_jsonl(Inventory.load(self.root)))

    def test_7_4_external_research_and_tracker_are_optional_for_synchronized_git(self):
        inventory = self.repository("synchronized-archive")

        class OfflineBeads(FakeBeads):
            def list(self):
                raise RuntimeError("offline")

        before = snapshot_tree(self.root)
        self.assertEqual("unavailable", execution_view(inventory, OfflineBeads())["status"])
        with fake_productspec_adapter(), mock.patch.dict(os.environ, {"PATH": str(self.temp / "empty")}):
            self.assertEqual("ok", verify_delivery(inventory, "archive-change")["status"])
        self.assertEqual("ok", reconcile(inventory)["status"])
        exported = export_jsonl(Inventory.load(self.root))
        self.assertIn("test:AC1", exported)
        self.assertNotIn("worker", exported)
        self.assertTrue((self.root / "CHANGELOG.md").is_file())
        # Only the three derived files changed; all canonical inputs survived
        # with viewers, OpenResearch, OpenViking, and the tracker stopped.
        current = snapshot_tree(self.root)
        for name, content in before.items():
            self.assertEqual(content, current[name])
