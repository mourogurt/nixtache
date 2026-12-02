from __future__ import annotations

import copy
import json
import os
import threading
from unittest import mock

from product_pipeline.beads import execution_view, sync_execution, task_metadata
from product_pipeline.lifecycle import status, verify_delivery
from product_pipeline.model import Inventory
from product_pipeline.projections import export_jsonl
from support import (
    FakeBeads,
    FakeWorker,
    PipelineTestCase,
    execution_issue,
    fake_productspec_adapter,
    manifest_named,
    snapshot_tree,
)


class ExecutionMaterializationTest(PipelineTestCase):
    def materialize(self, manifest="execution-dependencies", change_id="dependency-change"):
        inventory = self.repository(manifest)
        beads = FakeBeads()
        result = sync_execution(inventory, change_id, tool=beads)
        self.assertEqual("ok", result["status"], result)
        return Inventory.load(self.root), beads

    def test_every_canonical_task_maps_to_one_stable_execution_bead(self):
        inventory, beads = self.materialize()
        change = inventory.changes["dependency-change"]
        self.assertEqual(3, len(beads.issues))
        for task in change.tasks:
            issue = beads.by_identity(task.identity(change.change_id))
            metadata = issue["metadata"]
            self.assertEqual("1", metadata["product_pipeline.schema"])
            self.assertEqual(task.task_id, metadata["product_pipeline.task"])
            self.assertEqual(task.content_hash(change.change_id), metadata["product_pipeline.task_sha256"])
            self.assertEqual("0", metadata["product_pipeline.product_spec_revision"])
            self.assertTrue(issue["spec_id"].endswith(f"tasks.md#task-{task.task_id}"))
            self.assertIn("Do not edit engineering meaning here", issue["description"])

    def test_only_explicit_depends_on_suffix_creates_blocks_edges(self):
        inventory, beads = self.materialize()
        one = beads.by_identity("dependency-change/1.1")
        two = beads.by_identity("dependency-change/1.2")
        three = beads.by_identity("dependency-change/1.3")
        self.assertEqual([], one["dependencies"])
        self.assertEqual([one["id"]], two["dependencies"])
        self.assertEqual([], three["dependencies"])
        self.assertEqual({one["id"], three["id"]}, {item["id"] for item in beads.ready()})

    def test_check_reports_materialization_drift_without_git_or_live_writes(self):
        inventory = self.repository("execution-dependencies")
        beads = FakeBeads()
        before = snapshot_tree(self.root)
        result = sync_execution(inventory, "dependency-change", check=True, tool=beads)
        self.assertEqual("drift", result["status"])
        self.assertEqual(3, len(result["operations"]))
        self.assertEqual([], beads.issues)
        self.assertNoRepositoryWrites(before)

    def test_repeated_sync_is_a_noop(self):
        inventory, beads = self.materialize()
        before = snapshot_tree(self.root)
        live_before = beads.state()
        result = sync_execution(inventory, "dependency-change", tool=beads)
        self.assertEqual("ok", result["status"])
        self.assertEqual([], result["operations"])
        self.assertEqual([], result["changed"])
        self.assertEqual(live_before, beads.state())
        self.assertNoRepositoryWrites(before)

    def test_unclaimed_task_snapshot_refreshes_only_during_explicit_sync(self):
        inventory, beads = self.materialize()
        change = inventory.changes["dependency-change"]
        path = change.tasks_path
        path.write_text(path.read_text(encoding="utf-8").replace("Build foundation", "Build revised foundation"), encoding="utf-8")
        changed = Inventory.load(self.root)
        before = snapshot_tree(self.root)
        live_before = beads.state()
        check = sync_execution(changed, "dependency-change", check=True, tool=beads)
        self.assertIn("refresh dependency-change/1.1", check["operations"])
        self.assertEqual(live_before, beads.state())
        self.assertNoRepositoryWrites(before)
        result = sync_execution(changed, "dependency-change", tool=beads)
        self.assertEqual("ok", result["status"], result)
        self.assertIn("Build revised foundation", beads.by_identity("dependency-change/1.1")["title"])

    def test_added_and_removed_unclaimed_tasks_converge(self):
        inventory, beads = self.materialize()
        change = inventory.changes["dependency-change"]
        path = change.tasks_path
        text = path.read_text(encoding="utf-8")
        text = text.replace("- [ ] 1.3 Write independent documentation\n", "")
        text += "- [ ] 1.4 Newly added task\n"
        path.write_text(text, encoding="utf-8")
        result = sync_execution(Inventory.load(self.root), "dependency-change", tool=beads)
        self.assertEqual("ok", result["status"], result)
        self.assertIn("create dependency-change/1.4", result["operations"])
        self.assertIn("close removed dependency-change/1.3", result["operations"])
        self.assertEqual("closed", beads.by_identity("dependency-change/1.3")["status"])
        self.assertEqual("open", beads.by_identity("dependency-change/1.4")["status"])

    def test_claimed_or_closed_removed_tasks_block_automatic_mutation(self):
        for state in ("claimed", "closed"):
            with self.subTest(state=state):
                self.root = self.temp / f"removed-{state}"
                inventory, beads = self.materialize()
                issue = beads.by_identity("dependency-change/1.3")
                if state == "claimed":
                    beads.claim(issue["id"], "worker")
                else:
                    beads.complete(issue["id"], ["test:removed"])
                change = inventory.changes["dependency-change"]
                change.tasks_path.write_text(
                    change.tasks_path.read_text(encoding="utf-8").replace("- [ ] 1.3 Write independent documentation\n", ""),
                    encoding="utf-8",
                )
                before = snapshot_tree(self.root)
                live_before = beads.state()
                result = sync_execution(Inventory.load(self.root), "dependency-change", tool=beads)
                self.assertEqual("blocked", result["status"])
                self.assertIn("execution-removed", self.codes(result))
                self.assertEqual(live_before, beads.state())
                self.assertNoRepositoryWrites(before)

    def test_duplicate_or_malformed_execution_identities_block_all_writes(self):
        inventory, beads = self.materialize()
        duplicate = copy.deepcopy(beads.by_identity("dependency-change/1.1"))
        duplicate["id"] = "duplicate"
        beads.issues.append(duplicate)
        malformed = copy.deepcopy(beads.by_identity("dependency-change/1.2"))
        malformed["id"] = "malformed"
        malformed["metadata"]["product_pipeline.identity"] = "wrong"
        beads.issues.append(malformed)
        before = snapshot_tree(self.root)
        live_before = beads.state()
        result = sync_execution(Inventory.load(self.root), "dependency-change", tool=beads)
        self.assertEqual("blocked", result["status"])
        self.assertTrue({"execution-duplicate", "execution-identity"}.issubset(self.codes(result)))
        self.assertEqual(live_before, beads.state())
        self.assertNoRepositoryWrites(before)


class TwoWorkerExecutionTest(PipelineTestCase):
    def setUp(self):
        super().setUp()
        self.inventory = self.repository("execution-dependencies")
        self.beads = FakeBeads()
        result = sync_execution(self.inventory, "dependency-change", tool=self.beads)
        self.assertEqual("ok", result["status"], result)
        self.inventory = Inventory.load(self.root)
        self.one = FakeWorker("worker-one", self.beads)
        self.two = FakeWorker("worker-two", self.beads)

    def test_workers_see_only_unblocked_unclaimed_work_and_competing_claims_are_atomic(self):
        first = self.one.claim_ready()
        second = self.two.claim_ready()
        self.assertEqual({"dependency-change/1.1", "dependency-change/1.3"}, {
            first["metadata"]["product_pipeline.identity"], second["metadata"]["product_pipeline.identity"]
        })
        self.assertIsNone(self.one.claim_ready())
        with self.assertRaisesRegex(RuntimeError, "not claimable"):
            self.beads.claim(first["id"], "worker-two")
        self.assertEqual("worker-one", self.beads.issue(first["id"])["assignee"])
        canonical = self.inventory.changes["dependency-change"].tasks_path.read_text(encoding="utf-8")
        self.assertEqual(3, canonical.count("- [ ]"))
        self.assertNotIn("worker-one", canonical)

    def test_parallel_competing_claims_have_one_winner(self):
        issue = self.beads.by_identity("dependency-change/1.1")
        outcomes = []
        barrier = threading.Barrier(3)

        def claim(worker):
            barrier.wait()
            try:
                self.beads.claim(issue["id"], worker)
                outcomes.append(worker)
            except RuntimeError:
                outcomes.append("blocked")

        threads = [threading.Thread(target=claim, args=(name,)) for name in ("worker-one", "worker-two")]
        for thread in threads:
            thread.start()
        barrier.wait()
        for thread in threads:
            thread.join()
        self.assertEqual(2, len(outcomes))
        self.assertEqual(1, outcomes.count("blocked"))
        self.assertIn(self.beads.issue(issue["id"])["assignee"], {"worker-one", "worker-two"})

    def test_completion_synchronizes_tasks_receipts_and_unblocks_dependent_work(self):
        first = self.one.claim_ready()
        independent = self.two.claim_ready()
        self.one.finish(first["id"], ["commit:abcdef1", "test:foundation"])
        before = snapshot_tree(self.root)
        canonical_export = export_jsonl(Inventory.load(self.root))
        result = sync_execution(Inventory.load(self.root), "dependency-change", tool=self.beads)
        self.assertEqual("ok", result["status"], result)
        synced = Inventory.load(self.root)
        change = synced.changes["dependency-change"]
        self.assertTrue(change.task_map()["1.1"].checked)
        self.assertFalse(change.task_map()["1.2"].checked)
        self.assertFalse(change.task_map()["1.3"].checked)
        receipt = change.receipts["dependency-change/1.1"]
        self.assertEqual(first["id"], receipt["bead_id"])
        self.assertEqual(change.task_map()["1.1"].content_hash(change.change_id), receipt["task_sha256"])
        self.assertEqual(["commit:abcdef1", "test:foundation"], receipt["evidence"])
        self.assertNotEqual(canonical_export, export_jsonl(synced))
        ready = self.beads.ready()
        self.assertEqual(["dependency-change/1.2"], [item["metadata"]["product_pipeline.identity"] for item in ready])
        second_worker = FakeWorker("worker-three", self.beads)
        dependent = second_worker.claim_ready()
        second_worker.finish(dependent["id"], ["test:consumer"])
        self.two.finish(independent["id"], ["review:documentation"])
        final = sync_execution(Inventory.load(self.root), "dependency-change", tool=self.beads)
        self.assertEqual("ok", final["status"], final)
        final_inventory = Inventory.load(self.root)
        self.assertTrue(all(task.checked for task in final_inventory.changes["dependency-change"].tasks))
        self.assertEqual(3, len(final_inventory.changes["dependency-change"].receipts))

    def test_live_claim_scheduling_dependency_and_work_log_stay_out_of_git_and_export(self):
        claim = self.one.claim_ready()
        issue = self.beads.by_identity("dependency-change/1.3")
        self.beads.dependency(issue["id"], claim["id"])
        issue["work_log"] = "Unsynchronized agent chatter"
        inventory = Inventory.load(self.root)
        before = snapshot_tree(self.root)
        exported = export_jsonl(inventory)
        self.assertNotIn("worker-one", exported)
        self.assertNotIn("Unsynchronized agent chatter", exported)
        self.assertNotIn(claim["id"], exported)
        self.assertNoRepositoryWrites(before)
        view = execution_view(inventory, self.beads)
        self.assertEqual("ok", view["status"])
        self.assertTrue(view["claimed"])
        self.assertNotIn("work_log", json.dumps(view))

    def test_canonical_edit_to_claimed_work_conflicts_without_partial_state(self):
        claim = self.one.claim_ready()
        identity = claim["metadata"]["product_pipeline.identity"]
        inventory = Inventory.load(self.root)
        change = inventory.changes["dependency-change"]
        task = change.task_map()[claim["metadata"]["product_pipeline.task"]]
        path = change.tasks_path
        path.write_text(path.read_text(encoding="utf-8").replace(task.description, "Conflicting canonical scope"), encoding="utf-8")
        before = snapshot_tree(self.root)
        live_before = self.beads.state()
        result = sync_execution(Inventory.load(self.root), "dependency-change", tool=self.beads)
        self.assertEqual("blocked", result["status"])
        self.assertIn("execution-scope-conflict", self.codes(result))
        self.assertIn(identity, result["diagnostics"][0]["message"])
        self.assertEqual(live_before, self.beads.state())
        self.assertNoRepositoryWrites(before)

    def test_closed_bead_without_durable_evidence_blocks_synchronization(self):
        claim = self.one.claim_ready()
        self.beads.complete(claim["id"], [])
        before = snapshot_tree(self.root)
        result = sync_execution(Inventory.load(self.root), "dependency-change", tool=self.beads)
        self.assertEqual("blocked", result["status"])
        self.assertIn("execution-evidence", self.codes(result))
        self.assertNoRepositoryWrites(before)

    def test_interrupted_git_replacement_rolls_back_tasks_and_receipts(self):
        first = self.one.claim_ready()
        independent = self.two.claim_ready()
        self.one.finish(first["id"], ["test:first"])
        self.two.finish(independent["id"], ["test:second"])
        before = snapshot_tree(self.root)
        real_replace = os.replace
        calls = 0

        def interrupt(source, destination):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("interrupted execution write")
            return real_replace(source, destination)

        with mock.patch("product_pipeline.util.os.replace", side_effect=interrupt):
            result = sync_execution(Inventory.load(self.root), "dependency-change", tool=self.beads)
        self.assertEqual("blocked", result["status"])
        self.assertIn("execution-sync", self.codes(result))
        self.assertNoRepositoryWrites(before)
        retry = sync_execution(Inventory.load(self.root), "dependency-change", tool=self.beads)
        self.assertEqual("ok", retry["status"], retry)
        self.assertTrue(Inventory.load(self.root).changes["dependency-change"].task_map()["1.1"].checked)


class ExecutionInterruptionTest(PipelineTestCase):
    def test_interruption_before_live_mutation_can_be_retried_to_convergence(self):
        inventory = self.repository("execution-dependencies")
        beads = FakeBeads()
        beads.fail_on = "create"
        before = snapshot_tree(self.root)
        result = sync_execution(inventory, "dependency-change", tool=beads)
        self.assertEqual("blocked", result["status"])
        self.assertIn("execution-sync", self.codes(result))
        self.assertNoRepositoryWrites(before)
        self.assertEqual([], beads.issues)
        beads.fail_on = None
        retry = sync_execution(Inventory.load(self.root), "dependency-change", tool=beads)
        self.assertEqual("ok", retry["status"], retry)
        self.assertEqual(3, len(beads.issues))

    def test_interruption_after_live_create_does_not_leave_partial_projection(self):
        inventory = self.repository("execution-dependencies")
        beads = FakeBeads()
        beads.fail_on = "create"
        beads.fail_after = True
        live_before = beads.state()
        before = snapshot_tree(self.root)
        result = sync_execution(inventory, "dependency-change", tool=beads)
        self.assertEqual("blocked", result["status"])
        self.assertNoRepositoryWrites(before)
        self.assertEqual(live_before, beads.state(), "Git and Beads must not diverge after an interrupted sync")


class ExecutionRebuildTest(PipelineTestCase):
    def test_deleted_projection_rebuilds_checked_closed_and_unchecked_open(self):
        manifest = manifest_named("execution-receipts")
        manifest["changes"]["receipt-change"]["tasks"].append({
            "id": "1.2", "description": "Still open", "checked": False
        })
        inventory = self.repository(manifest)
        beads = FakeBeads()
        before = snapshot_tree(self.root)
        result = sync_execution(inventory, "receipt-change", rebuild=True, tool=beads)
        self.assertEqual("ok", result["status"], result)
        self.assertEqual("closed", beads.by_identity("receipt-change/1.1")["status"])
        self.assertEqual("open", beads.by_identity("receipt-change/1.2")["status"])
        self.assertEqual("task-1", beads.by_identity("receipt-change/1.1")["id"])
        reloaded = Inventory.load(self.root)
        self.assertTrue(reloaded.changes["receipt-change"].task_map()["1.1"].checked)
        self.assertEqual(["commit:abcdef1", "test:unit"], reloaded.changes["receipt-change"].receipts["receipt-change/1.1"]["evidence"])
        # Materializing an open projection creates its managed empty receipt file
        # only when needed; canonical task wording and prior evidence are stable.
        self.assertEqual(before[reloaded.changes["receipt-change"].tasks_path.relative_to(self.root).as_posix()], reloaded.changes["receipt-change"].tasks_path.read_bytes())

    def test_manual_change_can_enter_execution_lane_preserving_completion(self):
        manifest = manifest_named("execution-dependencies")
        manifest["changes"]["dependency-change"]["tasks"][0]["checked"] = True
        inventory = self.repository(manifest)
        beads = FakeBeads()
        result = sync_execution(inventory, "dependency-change", tool=beads)
        self.assertEqual("ok", result["status"], result)
        self.assertEqual("closed", beads.by_identity("dependency-change/1.1")["status"])
        self.assertEqual("open", beads.by_identity("dependency-change/1.2")["status"])
        receipt = Inventory.load(self.root).changes["dependency-change"].receipts["dependency-change/1.1"]
        self.assertTrue(receipt["evidence"][0].startswith("manual:openspec/changes/"))

    def test_projection_loss_discards_only_unsynchronized_live_coordination(self):
        manifest = manifest_named("execution-receipts")
        inventory = self.repository(manifest)
        original = FakeBeads()
        sync_execution(inventory, "receipt-change", tool=original)
        issue = original.by_identity("receipt-change/1.1")
        issue["work_log"] = "disposable"
        issue["scheduling_only"] = ["other"]
        rebuilt = FakeBeads()
        canonical_before = Inventory.load(self.root).changes["receipt-change"].execution_path.read_bytes()
        result = sync_execution(Inventory.load(self.root), "receipt-change", rebuild=True, tool=rebuilt)
        self.assertEqual("ok", result["status"], result)
        issue = rebuilt.by_identity("receipt-change/1.1")
        self.assertNotIn("work_log", issue)
        self.assertNotIn("scheduling_only", issue)
        self.assertEqual(canonical_before, Inventory.load(self.root).changes["receipt-change"].execution_path.read_bytes())

    def test_beads_unavailable_leaves_git_status_export_and_delivery_available(self):
        inventory = self.repository("synchronized-archive")

        class Unavailable(FakeBeads):
            def list(self):
                raise RuntimeError("tracker stopped")

        before = snapshot_tree(self.root)
        view = execution_view(inventory, Unavailable())
        self.assertEqual("unavailable", view["status"])
        self.assertEqual([], view["ready"])
        self.assertIn("archive-change", export_jsonl(inventory))
        self.assertFalse(status(inventory)["changes"])
        with fake_productspec_adapter():
            self.assertEqual("ok", verify_delivery(inventory, "archive-change")["status"])
        self.assertNoRepositoryWrites(before)

    def test_productspec_revision_change_refreshes_unstarted_and_blocks_claimed_work(self):
        for claimed in (False, True):
            with self.subTest(claimed=claimed):
                self.root = self.temp / f"revision-{claimed}"
                inventory = self.repository("multiple-changes-one-intent")
                beads = FakeBeads()
                result = sync_execution(inventory, "shared-second", tool=beads)
                self.assertEqual("ok", result["status"], result)
                issue = beads.by_identity("shared-second/1.1")
                if claimed:
                    beads.claim(issue["id"], "worker")
                spec_path = inventory.specs["shared-topic"].path
                spec_path.write_text(spec_path.read_text(encoding="utf-8").replace("spec_revision: 1", "spec_revision: 2"), encoding="utf-8")
                proposal = inventory.changes["shared-second"].proposal_path
                proposal.write_text(proposal.read_text(encoding="utf-8").replace("Product spec revision: 1", "Product spec revision: 2"), encoding="utf-8")
                before = snapshot_tree(self.root)
                live_before = beads.state()
                result = sync_execution(Inventory.load(self.root), "shared-second", tool=beads)
                if claimed:
                    self.assertEqual("blocked", result["status"])
                    self.assertIn("execution-scope-conflict", self.codes(result))
                    self.assertEqual(live_before, beads.state())
                    self.assertNoRepositoryWrites(before)
                else:
                    self.assertEqual("ok", result["status"], result)
                    self.assertEqual("2", beads.by_identity("shared-second/1.1")["metadata"]["product_pipeline.product_spec_revision"])

    def test_stale_productspec_pin_blocks_execution_before_live_mutation(self):
        inventory = self.repository("productspec-stale-revision")
        beads = FakeBeads()
        before = snapshot_tree(self.root)
        result = sync_execution(inventory, "stale-change", tool=beads)
        self.assertEqual("blocked", result["status"])
        self.assertIn("stale-intent", self.codes(result))
        self.assertEqual([], beads.issues)
        self.assertNoRepositoryWrites(before)
