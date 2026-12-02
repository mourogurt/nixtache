from __future__ import annotations

import copy
import os
from unittest import mock

from product_pipeline.beads import check_bead_links, transfer_bead
from product_pipeline.lifecycle import (
    complete_discovery_handoff,
    route,
    status,
    validate_discovery_handoff,
    validate_engineering_handoff,
)
from product_pipeline.model import Inventory
from product_pipeline.projections import export_jsonl, reconcile
from support import (
    FakeBeads,
    PipelineTestCase,
    fake_productspec_adapter,
    manifest_named,
    snapshot_tree,
)


class DiscoveryVerdictAndRouteTest(PipelineTestCase):
    def test_idea_capture_has_stable_topic_and_no_delivery_commitment(self):
        inventory = self.repository("discovery-verdicts")
        assessment = inventory.assessments["open-idea"]
        self.assertEqual("open-idea", assessment.topic)
        self.assertEqual("open", assessment.verdict)
        self.assertFalse(inventory.specs)
        self.assertFalse(inventory.changes)
        self.assertFalse((self.root / "ROADMAP.md").exists())
        self.assertEqual("specify assess", route(inventory, "open-idea")["operation"])

    def test_rejected_assessment_is_retained_without_product_artifacts(self):
        inventory = self.repository("discovery-verdicts")
        result = route(inventory, "rejected-idea")
        self.assertEqual("blocked", result["status"])
        self.assertEqual("none", result["operation"])
        self.assertNotIn("rejected-idea", inventory.specs)
        self.assertTrue((self.root / ".specify" / "assessments" / "rejected-idea" / "decision.md").is_file())

    def test_clarification_cannot_be_accepted_as_a_handoff(self):
        manifest = manifest_named("research-literature")
        manifest["assessments"]["literature-topic"].update({"verdict": "needs-clarification", "handoff": True})
        manifest["specs"] = {"literature-topic": {}}
        inventory = self.repository(manifest)
        with fake_productspec_adapter():
            diagnostics = validate_discovery_handoff(inventory, "literature-topic", True)
        self.assertIn("handoff-verdict", self.codes(diagnostics))
        self.assertEqual("specify assess", route(inventory, "literature-topic")["operation"])

    def test_successful_handoff_requires_human_confirmation_and_freezes_assessment(self):
        inventory = self.repository("research-experiment")
        before = snapshot_tree(self.root)
        with fake_productspec_adapter():
            self.assertEqual([], validate_discovery_handoff(inventory, "experiment-topic", True))
            missing = validate_discovery_handoff(inventory, "experiment-topic", False)
        self.assertIn("handoff-confirmation", self.codes(missing))
        self.assertEqual("openspec proposal", route(inventory, "experiment-topic")["operation"])
        self.assertNoRepositoryWrites(before)

    def test_handoff_without_recorded_confirmation_is_blocked_without_writes(self):
        manifest = manifest_named("research-literature")
        manifest["assessments"]["literature-topic"].update({
            "verdict": "go", "handoff": True, "confirmation": "pending"
        })
        manifest["specs"] = {"literature-topic": {}}
        inventory = self.repository(manifest)
        before = snapshot_tree(self.root)
        with fake_productspec_adapter():
            diagnostics = validate_discovery_handoff(inventory, "literature-topic", True)
        self.assertIn("handoff-confirmation", self.codes(diagnostics))
        self.assertNoRepositoryWrites(before)

    def test_engineering_handoff_validates_current_revision_and_confirmation(self):
        inventory = self.repository("multiple-changes-one-intent")
        before = snapshot_tree(self.root)
        with fake_productspec_adapter():
            self.assertEqual([], validate_engineering_handoff(inventory, "shared-first", True))
            diagnostics = validate_engineering_handoff(inventory, "shared-first", False)
        self.assertIn("handoff-confirmation", self.codes(diagnostics))
        self.assertNoRepositoryWrites(before)
        self.root = self.temp / "stale-repository"
        with fake_productspec_adapter():
            stale = validate_engineering_handoff(self.repository("productspec-stale-revision"), "stale-change", True)
        self.assertIn("stale-intent", self.codes(stale))

    def test_missing_or_ambiguous_subject_has_non_mutating_error(self):
        inventory = self.repository("direct-user-facing-fix")
        before = snapshot_tree(self.root)
        result = route(inventory, "not-a-topic")
        self.assertEqual("error", result["status"])
        self.assertEqual("none", result["operation"])
        self.assertNoRepositoryWrites(before)


class DiscoveryHandoffMutationTest(PipelineTestCase):
    def go_manifest(self):
        manifest = manifest_named("research-literature")
        manifest["assessments"]["literature-topic"]["verdict"] = "go"
        manifest["specs"] = {"literature-topic": {}}
        return manifest

    def test_confirmed_go_handoff_freezes_assessment_and_is_idempotent(self):
        inventory = self.repository(self.go_manifest())
        with fake_productspec_adapter():
            result = complete_discovery_handoff(inventory, "literature-topic", True)
        self.assertEqual("ok", result["status"], result)
        self.assertEqual([".specify/assessments/literature-topic/decision.md"], result["changed"])
        frozen = Inventory.load(self.root)
        assessment = frozen.assessments["literature-topic"]
        self.assertEqual("confirmed", assessment.confirmation)
        self.assertEqual(assessment.canonical_hash(), assessment.frozen_hash.removeprefix("sha256:"))
        self.assertEqual([], frozen.validate())
        before = snapshot_tree(self.root)
        with fake_productspec_adapter():
            repeated = complete_discovery_handoff(frozen, "literature-topic", True)
        self.assertEqual("ok", repeated["status"])
        self.assertEqual([], repeated["changed"])
        self.assertNoRepositoryWrites(before)

    def test_unconfirmed_or_rejected_handoff_performs_no_writes(self):
        for verdict, confirmed, code in (("go", False, "handoff-confirmation"), ("kill", True, "handoff-verdict"), ("needs-clarification", True, "handoff-verdict")):
            with self.subTest(verdict=verdict, confirmed=confirmed):
                self.root = self.temp / f"{verdict}-{confirmed}"
                manifest = self.go_manifest()
                manifest["assessments"]["literature-topic"]["verdict"] = verdict
                inventory = self.repository(manifest)
                before = snapshot_tree(self.root)
                with fake_productspec_adapter():
                    result = complete_discovery_handoff(inventory, "literature-topic", confirmed)
                self.assertEqual("blocked", result["status"])
                self.assertIn(code, self.codes(result))
                self.assertNoRepositoryWrites(before)

    def test_handoff_without_productspec_performs_no_writes(self):
        manifest = self.go_manifest()
        manifest["specs"] = {}
        inventory = self.repository(manifest)
        before = snapshot_tree(self.root)
        result = complete_discovery_handoff(inventory, "literature-topic", True)
        self.assertEqual("blocked", result["status"])
        self.assertIn("productspec-missing", self.codes(result))
        self.assertNoRepositoryWrites(before)


class ResearchEvidenceTest(PipelineTestCase):
    def test_literature_and_experiment_evidence_are_portable(self):
        for name, topic in (("research-literature", "literature-topic"), ("research-experiment", "experiment-topic")):
            with self.subTest(fixture=name):
                inventory = self.repository(name)
                self.assertEqual([], [item for item in inventory.validate() if item.code.startswith("research-")])
                text = (inventory.assessments[topic].path / "research.md").read_text(encoding="utf-8")
                self.assertIn("Reviewed synthesis", text)
                self.assertIn("Source provenance", text)

    def test_missing_synthesis_provenance_and_workspace_paths_are_actionable(self):
        manifest = manifest_named("research-literature")
        manifest["assessments"]["literature-topic"]["research"] = (
            "# Research\n\nOpenResearch ORX database: /tmp/private.sqlite\n"
        )
        inventory = self.repository(manifest)
        before = snapshot_tree(self.root)
        codes = self.codes(inventory.validate())
        self.assertTrue({"research-synthesis", "research-provenance", "research-workspace"}.issubset(codes))
        self.assertNoRepositoryWrites(before)

    def test_missing_and_escaping_supporting_files_are_rejected(self):
        for supporting in ("product-specs/missing.txt", "../outside.txt", "/absolute.txt"):
            with self.subTest(supporting=supporting):
                self.root = self.temp / supporting.replace("/", "_").replace(".", "_")
                manifest = manifest_named("research-literature")
                manifest["assessments"]["literature-topic"]["research"] = (
                    "# Research\n\nOpenResearch\n\n## Reviewed synthesis\n\nReviewed.\n\n"
                    "## Source provenance\n\ndoi:10.1000/example\n\n"
                    f"Supporting file: {supporting}\n"
                )
                inventory = self.repository(manifest)
                self.assertIn("research-support", self.codes(inventory.validate()))

    def test_deleted_external_workspace_does_not_block_git_lifecycle_operations(self):
        inventory = self.repository("research-literature")
        external = self.temp / "deleted-openresearch-workspace"
        external.mkdir()
        (external / "database.sqlite").write_text("auxiliary only", encoding="utf-8")
        for path in external.iterdir():
            path.unlink()
        external.rmdir()
        before = snapshot_tree(self.root)
        self.assertIn("literature-topic", [item["topic"] for item in status(inventory)["assessments"]])
        self.assertIn("research-evidence", export_jsonl(inventory))
        self.assertNoRepositoryWrites(before)
        result = reconcile(inventory)
        self.assertEqual("ok", result["status"])
        self.assertTrue((self.root / ".product-pipeline" / "export.jsonl").is_file())

    def test_post_handoff_intent_change_uses_trace_and_preserves_assessment(self):
        manifest = manifest_named("post-handoff-intent")
        inventory = self.repository(manifest)
        assessment = inventory.assessments["evolving-topic"]
        original = assessment.canonical_hash()
        spec_path = inventory.specs["evolving-topic"].path
        text = spec_path.read_text(encoding="utf-8").replace("spec_revision: 2", "spec_revision: 3")
        spec_path.write_text(text, encoding="utf-8")
        trace = self.root / "product-specs" / "evolving-topic.trace.md"
        trace.write_text(trace.read_text(encoding="utf-8") + "Revision 3 records new reviewed evidence.\n", encoding="utf-8")
        reloaded = Inventory.load(self.root)
        self.assertEqual(original, reloaded.assessments["evolving-topic"].canonical_hash())
        self.assertEqual(3, reloaded.specs["evolving-topic"].revision)
        self.assertEqual([], reloaded.validate())


class IntentIdentityTest(PipelineTestCase):
    def test_multiple_changes_keep_independent_identities_and_delivery_effects(self):
        inventory = self.repository("multiple-changes-one-intent")
        first = inventory.changes["shared-first"]
        second = inventory.changes["shared-second"]
        self.assertNotEqual(first.change_id, second.change_id)
        self.assertEqual(first.product_spec, second.product_spec)
        self.assertEqual({"advances", "completes"}, {first.delivery_effect, second.delivery_effect})
        view = status(inventory)
        spec = next(item for item in view["product_specs"] if item["topic"] == "shared-topic")
        self.assertEqual(["shared-first", "shared-second"], spec["active_changes"])

    def test_stale_revision_is_visible_in_status_and_route(self):
        inventory = self.repository("productspec-stale-revision")
        spec = status(inventory)["product_specs"][0]
        self.assertEqual(["stale-intent"], spec["blockers"])
        self.assertEqual("product-pipeline validate", route(inventory, "stale-change")["operation"])

    def test_direct_user_facing_fix_needs_no_assessment_but_keeps_changelog(self):
        inventory = self.repository("direct-user-facing-fix")
        self.assertFalse(inventory.assessments)
        change = inventory.changes["direct-fix"]
        self.assertIsNone(change.product_spec)
        self.assertEqual("fixed", change.changelog)
        self.assertEqual([], inventory.validate())
        self.assertIn("verify-delivery", route(inventory, "direct-fix")["operation"])

    def test_direct_user_facing_change_without_outcome_is_blocked(self):
        manifest = manifest_named("direct-user-facing-fix")
        manifest["changes"]["direct-fix"]["proposed_outcome"] = None
        inventory = self.repository(manifest)
        self.assertIn("proposed-outcome", self.codes(inventory.validate()))

    def test_frozen_assessment_edit_is_diagnosed_after_handoff(self):
        inventory = self.repository("research-experiment")
        intake = inventory.assessments["experiment-topic"].path / "intake.md"
        intake.write_text(intake.read_text(encoding="utf-8") + "Later product wording must not be written here.\n", encoding="utf-8")
        diagnostics = Inventory.load(self.root).validate()
        self.assertIn("assessment-frozen", self.codes(diagnostics))


class SourceBugTransferTest(PipelineTestCase):
    def test_direct_fix_transfer_closes_source_with_moved_reason(self):
        inventory = self.repository("source-bug-openspec")
        beads = FakeBeads([
            {"id": "bug-7", "issue_type": "bug", "status": "open", "close_reason": ""}
        ])
        before = snapshot_tree(self.root)
        result = transfer_bead(inventory, "bug-7", "openspec:bug-fix", True, beads)
        self.assertEqual("ok", result["status"])
        self.assertEqual("moved to openspec:bug-fix", beads.issue("bug-7")["close_reason"])
        self.assertEqual("closed", beads.issue("bug-7")["status"])
        self.assertNoRepositoryWrites(before)
        links = check_bead_links(inventory, beads)
        self.assertEqual("ok", links["status"])

    def test_product_question_transfer_targets_discovery(self):
        inventory = self.repository("source-bug-discovery")
        beads = FakeBeads([{"id": "bug-8", "issue_type": "bug", "status": "open"}])
        result = transfer_bead(inventory, "bug-8", "discovery:bug-question", True, beads)
        self.assertEqual("ok", result["status"])
        self.assertEqual("moved to discovery:bug-question", result["reason"])
        self.assertEqual("ok", check_bead_links(inventory, beads)["status"])

    def test_unconfirmed_ambiguous_or_incomplete_transfers_never_close_source(self):
        inventory = self.repository("source-bug-openspec")
        for confirmed, destination, expected in (
            (False, "openspec:bug-fix", "handoff-confirmation"),
            (True, "bug-fix", "handoff-destination"),
            (True, "openspec:missing", "handoff-destination"),
        ):
            with self.subTest(destination=destination, confirmed=confirmed):
                beads = FakeBeads([{"id": "bug-7", "issue_type": "bug", "status": "open"}])
                before = snapshot_tree(self.root)
                result = transfer_bead(inventory, "bug-7", destination, confirmed, beads)
                self.assertEqual("blocked", result["status"])
                self.assertIn(expected, self.codes(result))
                self.assertEqual("open", beads.issue("bug-7")["status"])
                self.assertNoRepositoryWrites(before)

    def test_missing_origin_or_reproduction_blocks_transfer(self):
        manifest = manifest_named("source-bug-openspec")
        manifest["changes"]["bug-fix"]["source_bead"] = None
        inventory = self.repository(manifest)
        beads = FakeBeads([{"id": "bug-7", "issue_type": "bug", "status": "open"}])
        result = transfer_bead(inventory, "bug-7", "openspec:bug-fix", True, beads)
        self.assertIn("handoff-origin", self.codes(result))
        self.assertEqual("open", beads.issue("bug-7")["status"])

    def test_duplicate_non_reproducible_and_abandoned_reports_create_no_git_work(self):
        inventory = self.repository("source-bug-openspec")
        beads = FakeBeads([
            {"id": "duplicate", "issue_type": "bug", "status": "closed", "close_reason": "duplicate of bug-7"},
            {"id": "abandoned", "issue_type": "bug", "status": "closed", "close_reason": "moved to openspec:abandoned"},
        ])
        before = snapshot_tree(self.root)
        result = check_bead_links(inventory, beads)
        self.assertIn("moved-destination", self.codes(result))
        self.assertEqual(1, len(inventory.changes))
        self.assertNoRepositoryWrites(before)

    def test_reopened_report_for_delivered_change_needs_triage_without_semantic_writes(self):
        inventory = self.repository("derived-export")
        beads = FakeBeads([{
            "id": "bug-9", "issue_type": "bug", "status": "open",
            "close_reason": "moved to openspec:memory-change",
        }])
        before = snapshot_tree(self.root)
        result = check_bead_links(inventory, beads)
        self.assertIn("reopened-delivered", self.codes(result))
        self.assertNotIn("accepted-bug-open", self.codes(result))
        self.assertNoRepositoryWrites(before)

    def test_ambiguous_handoff_is_reported_read_only(self):
        manifest = manifest_named("source-bug-openspec")
        manifest["assessments"] = {
            "duplicate-destination": {
                "verdict": "open", "source_beads": ["beads:bug-7"],
                "reproduction": "Same source incorrectly linked twice."
            }
        }
        inventory = self.repository(manifest)
        beads = FakeBeads([{
            "id": "bug-7", "issue_type": "bug", "status": "closed",
            "close_reason": "moved to openspec:bug-fix",
        }])
        before = snapshot_tree(self.root)
        result = check_bead_links(inventory, beads)
        self.assertIn("ambiguous-handoff", self.codes(result))
        self.assertNoRepositoryWrites(before)

    def test_unavailable_tracker_does_not_block_git_inventory_or_export(self):
        inventory = self.repository("source-bug-openspec")

        class Unavailable(FakeBeads):
            def list(self):
                raise RuntimeError("embedded tracker unavailable")

        before = snapshot_tree(self.root)
        self.assertEqual("unavailable", check_bead_links(inventory, Unavailable())["status"])
        self.assertEqual("bug-fix", status(inventory)["changes"][0]["change"])
        self.assertIn("beads:bug-7", export_jsonl(inventory))
        self.assertNoRepositoryWrites(before)
