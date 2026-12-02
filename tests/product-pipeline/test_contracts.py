from __future__ import annotations

import json
import os
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from product_pipeline.beads import BeadsTool
from product_pipeline.model import Inventory, ProductSpecTool, parse_receipts
from product_pipeline.projections import reconcile
from product_pipeline.util import atomic_write_many
from support import (
    FIXTURE_ROOT,
    PipelineTestCase,
    RepositoryFactory,
    manifest_named,
    snapshot_tree,
)

FAKE_PRODUCTSPEC = FIXTURE_ROOT / "bin" / "fake_productspec.py"
FAKE_BD = FIXTURE_ROOT / "bin" / "fake_bd.py"


class ProductSpecCliContractTest(PipelineTestCase):
    def setUp(self):
        super().setUp()
        self.inventory = self.repository("manual-archive")
        self.spec = self.inventory.specs["manual-topic"].path
        self.tool = ProductSpecTool(self.root, executable=str(FAKE_PRODUCTSPEC))

    def test_read_validation_and_acceptance_envelopes_without_writes(self):
        before = snapshot_tree(self.root)
        self.assertEqual({"valid": True, "errors": [], "path": str(self.spec.relative_to(self.root))}, self.tool.validate(self.spec))
        acceptance = self.tool.acceptance(self.spec)
        self.assertEqual(["AC1"], [item["id"] for item in acceptance])
        self.assertTrue(all(item["in_scope"] for item in acceptance))
        self.assertNoRepositoryWrites(before)

    def test_trace_and_run_commands_are_read_only(self):
        before = snapshot_tree(self.root)
        self.tool.validate_receipt("trace", self.spec)
        self.tool.validate_receipt("run", self.spec)
        self.assertNoRepositoryWrites(before)

    def test_malformed_and_wrong_envelopes_have_actionable_errors_and_no_writes(self):
        before = snapshot_tree(self.root)
        scenarios = [
            ("malformed", "malformed JSON", self.tool.validate),
            ("wrong-envelope", "boolean valid", self.tool.validate),
            ("acceptance-wrong-envelope", "array of records", self.tool.acceptance),
            ("failure", "unsupported ProductSpec fixture", self.tool.validate),
        ]
        for mode, message, operation in scenarios:
            with self.subTest(mode=mode), mock.patch.dict(os.environ, {"FAKE_PRODUCTSPEC_MODE": mode}):
                with self.assertRaisesRegex(RuntimeError, message):
                    operation(self.spec)
        self.assertNoRepositoryWrites(before)

    def test_missing_pinned_binary_has_setup_diagnostic(self):
        tool = ProductSpecTool(self.root, executable=str(self.temp / "missing-productspec"))
        with self.assertRaisesRegex(RuntimeError, "pinned development shell"):
            tool.validate(self.spec)


class BeadsCliContractTest(PipelineTestCase):
    def setUp(self):
        super().setUp()
        self.inventory = self.repository("execution-dependencies")
        self.state_path = self.temp / "beads-state.json"
        self.tool = BeadsTool(self.root, executable=str(FAKE_BD))
        self.environment = mock.patch.dict(os.environ, {"FAKE_BD_STATE": str(self.state_path)})
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def test_issue_create_dependency_claim_close_and_list_envelopes(self):
        change = self.inventory.changes["dependency-change"]
        first, second, third = change.tasks
        before = snapshot_tree(self.root)
        one = self.tool.create(change, first, first.identity(change.change_id), False, bead_id="cli-1")
        two = self.tool.create(change, second, second.identity(change.change_id), False, bead_id="cli-2")
        three = self.tool.create(change, third, third.identity(change.change_id), False, bead_id="cli-3")
        self.tool.dependency(two["id"], one["id"])
        listed = self.tool.list()
        self.assertEqual(3, len(listed))
        self.assertEqual("openspec/changes/dependency-change/tasks.md#task-1.1", one["id"] and listed[0]["spec_id"])
        self.assertEqual({one["id"], three["id"]}, {item["id"] for item in self.tool.ready()})
        self.tool.run(["update", one["id"], "--claim"])
        self.assertEqual("in_progress", next(item for item in self.tool.list() if item["id"] == one["id"])["status"])
        self.tool.close(one["id"], "commit:abcdef1 test:unit")
        self.assertEqual({two["id"], three["id"]}, {item["id"] for item in self.tool.ready()})
        self.assertNoRepositoryWrites(before)

    def test_dictionary_issue_envelope_is_accepted(self):
        self.state_path.write_text(json.dumps({"issues": []}), encoding="utf-8")
        # The CLI emits arrays normally; directly test the adapter's documented
        # dictionary alternative without introducing a Dolt dependency.
        with mock.patch.object(self.tool, "run", return_value={"schema_version": 1, "data": [{"id": "one"}]}):
            self.assertEqual([{"id": "one"}], self.tool.list())
        with mock.patch.object(self.tool, "run", return_value={"schema_version": 1, "data": [{"id": "two"}]}):
            self.assertEqual([{"id": "two"}], self.tool.ready())

    def test_malformed_list_and_ready_do_not_write_state_or_repository(self):
        self.state_path.write_text('{"issues": []}\n', encoding="utf-8")
        before_state = self.state_path.read_bytes()
        before = snapshot_tree(self.root)
        for mode, operation, message in (
            ("malformed", self.tool.list, "malformed JSON"),
            ("wrong-envelope", self.tool.list, "schema_version 1"),
            ("wrong-envelope", self.tool.ready, "schema_version 1"),
            ("failure", self.tool.list, "without a Dolt server"),
        ):
            with self.subTest(mode=mode, operation=operation.__name__), mock.patch.dict(os.environ, {"FAKE_BD_MODE": mode}):
                with self.assertRaisesRegex(RuntimeError, message):
                    operation()
        self.assertEqual(before_state, self.state_path.read_bytes())
        self.assertNoRepositoryWrites(before)

    def test_competing_cli_claim_is_atomic_at_the_fake_boundary(self):
        change = self.inventory.changes["dependency-change"]
        task = change.tasks[0]
        created = self.tool.create(change, task, task.identity(change.change_id), False)
        self.tool.run(["update", created["id"], "--claim"])
        with self.assertRaisesRegex(RuntimeError, "already claimed"):
            self.tool.run(["update", created["id"], "--claim"])


class StaticUpstreamContractTest(PipelineTestCase):
    def contract(self, name):
        return json.loads((FIXTURE_ROOT / "contracts" / name).read_text(encoding="utf-8"))

    def test_pinned_openspec_json_surfaces(self):
        status = self.contract("openspec-status.json")
        self.assertEqual("contract-change", status["change"])
        self.assertTrue(status["status"]["artifacts"])
        self.assertTrue(all({"id", "status", "path"} <= item.keys() for item in status["status"]["artifacts"]))
        instructions = self.contract("openspec-instructions.json")
        self.assertEqual("apply", instructions["instruction"])
        self.assertTrue(all("path" in item for item in instructions["artifacts"]))

    def test_assessment_and_productspec_layouts(self):
        layout = self.contract("assessment-layout.json")
        self.assertEqual({"intake.md", "decision.md"}, set(layout["assessment"]["required"]))
        self.assertEqual({"open", "needs-clarification", "go", "kill"}, set(layout["assessment"]["verdicts"]))
        envelope = self.contract("productspec-envelope.json")
        self.assertTrue(envelope["valid"])
        self.assertEqual("0.1", envelope["read"]["spec_format_version"])
        self.assertEqual(["AC1", "AC2"], [item["id"] for item in envelope["acceptance"]])

    def test_openresearch_literature_envelope_has_portable_sources(self):
        envelope = self.contract("openresearch-literature.json")
        self.assertEqual("1", envelope["schema_version"])
        self.assertTrue(envelope["results"])
        for result in envelope["results"]:
            self.assertRegex(result["source_id"], r"^(?:doi:|arxiv:|openalex:|pmid:)")
            self.assertTrue(result["url"].startswith("https://"))
        self.assertEqual(envelope["results"][0]["source_id"], envelope["paper"]["source_id"])

    def test_beads_issue_dependency_claim_and_source_bug_envelopes(self):
        envelope = self.contract("beads-envelopes.json")
        self.assertEqual(1, envelope["schema_version"])
        issue = envelope["data"][0]
        self.assertEqual("contract-change/1.1", issue["metadata"]["product_pipeline.identity"])
        self.assertTrue(issue["spec_id"].endswith("#task-1.1"))
        self.assertEqual("blocks", envelope["dependency"]["type"])
        self.assertEqual("in_progress", envelope["claim"]["status"])
        self.assertEqual("moved to openspec:contract-change", envelope["source_bug"]["close_reason"])


class MalformedCanonicalInputTest(PipelineTestCase):
    def test_unsupported_productspec_version_blocks_reconcile_without_writes(self):
        inventory = self.repository("unsupported-productspec")
        before = snapshot_tree(self.root)
        result = reconcile(inventory)
        self.assertEqual("blocked", result["status"])
        self.assertIn("unsupported-productspec", self.codes(result))
        self.assertIn("99.0", result["diagnostics"][0]["message"])
        self.assertNoRepositoryWrites(before)

    def test_malformed_execution_receipt_json_fails_before_mutation(self):
        inventory = self.repository("execution-receipts")
        path = inventory.changes["receipt-change"].execution_path
        path.write_text("```product-pipeline-receipts\n{not-json\n```\n", encoding="utf-8")
        before = snapshot_tree(self.root)
        with self.assertRaisesRegex(ValueError, "invalid managed execution receipts"):
            Inventory.load(self.root)
        with self.assertRaisesRegex(ValueError, "invalid managed execution receipts"):
            parse_receipts(path)
        self.assertNoRepositoryWrites(before)

    def test_atomic_writer_restores_all_original_files_on_interruption(self):
        self.repository("direct-user-facing-fix")
        one = self.root / "one.txt"
        two = self.root / "nested" / "two.txt"
        one.write_text("old one\n", encoding="utf-8")
        two.parent.mkdir(parents=True)
        two.write_text("old two\n", encoding="utf-8")
        before = snapshot_tree(self.root)
        real_replace = os.replace
        calls = 0

        def interrupted(source, destination):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("injected interruption")
            return real_replace(source, destination)

        with mock.patch("product_pipeline.util.os.replace", side_effect=interrupted):
            with self.assertRaisesRegex(OSError, "injected interruption"):
                atomic_write_many(self.root, {one: "new one\n", two: "new two\n"})
        self.assertNoRepositoryWrites(before)
