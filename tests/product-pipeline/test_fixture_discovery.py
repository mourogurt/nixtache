from __future__ import annotations

import unittest

from product_pipeline.lifecycle import route, status
from product_pipeline.projections import export_jsonl
from support import PipelineTestCase, load_manifests, snapshot_tree


def _scenario_test(manifest):
    def test(self):
        inventory = self.repository(manifest)
        before = snapshot_tree(self.root)
        diagnostics = inventory.validate(upstream=False)
        expected = set(manifest.get("expected", {}).get("diagnostics", []))
        self.assertTrue(
            expected.issubset(self.codes(diagnostics)),
            f"expected {sorted(expected)}, got {sorted(self.codes(diagnostics))}",
        )
        view = status(inventory)
        self.assertIn(view["status"], {"ok", "blocked"})
        for subject, operation in manifest.get("expected", {}).get("routes", {}).items():
            with self.subTest(subject=subject):
                self.assertEqual(operation, route(inventory, subject)["operation"])
        first = export_jsonl(inventory)
        second = export_jsonl(inventory)
        self.assertEqual(first, second)
        self.assertNoRepositoryWrites(before)
    return test


class FixtureInventoryTest(PipelineTestCase):
    def test_manifest_names_are_unique_and_cover_required_contract_families(self):
        manifests = load_manifests()
        names = {item["name"] for item in manifests}
        self.assertEqual(len(names), len(manifests))
        self.assertTrue({
            "discovery-verdicts", "research-literature", "research-experiment",
            "productspec-stale-revision", "multiple-changes-one-intent",
            "direct-user-facing-fix", "source-bug-openspec", "source-bug-discovery",
            "execution-dependencies", "execution-drift", "execution-receipts",
            "synchronized-archive", "unsupported-productspec",
        }.issubset(names))


def load_tests(loader, standard_tests, pattern):
    suite = unittest.TestSuite()
    suite.addTests(loader.loadTestsFromTestCase(FixtureInventoryTest))
    for manifest in load_manifests():
        class_name = "Fixture_" + manifest["name"].replace("-", "_")
        case = type(
            class_name,
            (PipelineTestCase,),
            {
                "__doc__": manifest["description"],
                "test_scenario": _scenario_test(manifest),
            },
        )
        suite.addTest(case("test_scenario"))
    return suite
