from __future__ import annotations

import io
import json
import os
import subprocess
import threading
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from product_pipeline.cli import main
from product_pipeline.integrations import PROJECT_SKILLS, initialize, sync_integrations
from product_pipeline.model import Inventory
from product_pipeline.openviking import sync_openviking
from product_pipeline.projections import export_jsonl, export_records, reconcile
from product_pipeline.lifecycle import status
from support import (
    FIXTURE_ROOT,
    PACKAGE_ROOT,
    FakeBeads,
    PipelineTestCase,
    RepositoryFactory,
    snapshot_tree,
)


class FakeOpenVikingServer:
    def __init__(self):
        self.document = ""
        self.uploads = {}
        self.ingestions = []
        self.requests = []
        self.mode = "ok"
        self.closed = False
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def _send(self, code, value):
                body = value if isinstance(value, bytes) else json.dumps(value).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _body(self):
                return self.rfile.read(int(self.headers.get("Content-Length", "0")))

            def do_GET(self):
                outer.requests.append(("GET", self.path, None))
                if outer.mode == "malformed":
                    self._send(200, b"not-json")
                    return
                if outer.mode == "array":
                    self._send(200, b"[]")
                    return
                if self.path.startswith("/api/v1/tasks/"):
                    self._send(200, {"status": "ok", "result": {
                        "status": "completed",
                        "result": {"root_uri": "viking://resources/product-pipeline", "status": "completed"},
                    }})
                    return
                if self.path.startswith("/api/v1/content/read?"):
                    if not outer.document:
                        self._send(404, {"status": "error", "error": "resource not found"})
                    else:
                        self._send(200, {"status": "ok", "result": outer.document})
                    return
                self._send(404, {"status": "error", "error": "unknown endpoint"})

            def do_POST(self):
                body = self._body()
                if self.path == "/api/v1/resources/temp_upload":
                    outer.requests.append(("UPLOAD", self.path, len(body)))
                    document = body.split(b"\r\n\r\n", 1)[1].rsplit(b"\r\n--", 1)[0].decode("utf-8")
                    upload_id = f"upload-{len(outer.uploads) + 1}"
                    outer.uploads[upload_id] = document
                    self._send(200, {"status": "ok", "result": {"temp_file_id": upload_id}})
                    return
                if self.path == "/api/v1/resources":
                    payload = json.loads(body)
                    outer.requests.append(("INGEST", self.path, payload))
                    if outer.mode == "wrong-root":
                        self._send(200, {"status": "ok", "result": {"root_uri": "viking://resources/wrong.md", "status": "success"}})
                        return
                    outer.document = outer.uploads[payload["temp_file_id"]]
                    outer.ingestions.append(payload)
                    if outer.mode == "async":
                        self._send(200, {"status": "ok", "result": {"task_id": "task-1"}})
                        return
                    self._send(200, {"status": "ok", "result": {"root_uri": payload["to"], "status": "success"}})
                    return
                self._send(404, {"status": "error", "error": "unknown endpoint"})

            def do_DELETE(self):
                outer.requests.append(("DELETE", self.path, None))
                outer.document = ""
                self._send(200, {"status": "ok", "result": {"deleted": True}})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.endpoint = f"http://127.0.0.1:{self.server.server_port}"

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


class OpenVikingIntegrationTest(PipelineTestCase):
    def setUp(self):
        super().setUp()
        self.inventory = self.repository("derived-export")
        self.server = FakeOpenVikingServer()
        self.addCleanup(self.server.close)

    def test_ingestion_is_idempotent_and_revision_aware(self):
        before = snapshot_tree(self.root)
        first = sync_openviking(self.inventory, self.server.endpoint)
        self.assertEqual("ok", first["status"])
        self.assertFalse(first["unchanged"])
        self.assertEqual(len(export_records(self.inventory)), first["records"])
        revision = first["revision"]
        ingestions = len(self.server.ingestions)
        second = sync_openviking(Inventory.load(self.root), self.server.endpoint)
        self.assertTrue(second["unchanged"])
        self.assertEqual(0, second["records"])
        self.assertEqual(revision, second["revision"])
        self.assertEqual(ingestions, len(self.server.ingestions))
        rebuilt = sync_openviking(Inventory.load(self.root), self.server.endpoint, rebuild=True)
        self.assertFalse(rebuilt["unchanged"])
        self.assertEqual(ingestions + 1, len(self.server.ingestions))
        self.assertTrue(any(item[0] == "DELETE" for item in self.server.requests))
        self.assertNoRepositoryWrites(before)

    def test_delete_and_rebuild_preserves_content_links_and_source_provenance(self):
        sync_openviking(self.inventory, self.server.endpoint)
        original_document = self.server.document
        self.server.document = ""
        self.server.uploads.clear()
        before = snapshot_tree(self.root)
        result = sync_openviking(Inventory.load(self.root), self.server.endpoint, rebuild=True)
        self.assertEqual("ok", result["status"])
        self.assertEqual(original_document, self.server.document)
        for record in export_records(Inventory.load(self.root)):
            self.assertIn(f"## {record['id']}", self.server.document)
            self.assertIn(record["source_path"], self.server.document)
            self.assertIn(record["source_revision"], self.server.document)
            self.assertIn(record["content_sha256"], self.server.document)
        self.assertNoRepositoryWrites(before)

    def test_live_execution_chatter_does_not_change_exported_projection(self):
        first = sync_openviking(self.inventory, self.server.endpoint)
        beads = FakeBeads([{
            "id": "live-only", "status": "in_progress", "assignee": "worker",
            "work_log": "private unsynchronized chatter",
            "metadata": {
                "product_pipeline.schema": "1",
                "product_pipeline.change": "memory-change",
                "product_pipeline.task": "live",
                "product_pipeline.identity": "memory-change/live",
            },
        }])
        beads.issue("live-only")["work_log"] += " and more chatter"
        second = sync_openviking(Inventory.load(self.root), self.server.endpoint)
        self.assertTrue(second["unchanged"])
        self.assertEqual(first["revision"], second["revision"])
        self.assertNotIn("private unsynchronized chatter", self.server.document)

    def test_retrieval_references_point_back_to_canonical_sources(self):
        sync_openviking(self.inventory, self.server.endpoint)
        proposal = next(record for record in export_records(self.inventory) if record["kind"] == "openspec-proposal")
        reference = {
            "id": proposal["id"],
            "source_path": proposal["source_path"],
            "source_revision": proposal["source_revision"],
            "content_sha256": proposal["content_sha256"],
        }
        self.assertEqual("openspec/changes/archive/2026-01-05-memory-change/proposal.md", reference["source_path"])
        canonical = self.root / reference["source_path"]
        self.assertTrue(canonical.is_file())
        self.assertIn("Delivered outcome", proposal["text"])
        self.assertIn(reference["source_path"], self.server.document)
        self.assertIn(reference["source_revision"], self.server.document)
        self.assertIn(reference["content_sha256"], self.server.document)

    def test_malformed_server_responses_fail_without_canonical_writes(self):
        before = snapshot_tree(self.root)
        for mode, message in (("malformed", "malformed JSON"), ("array", "JSON object"), ("wrong-root", "unexpected root URI")):
            with self.subTest(mode=mode):
                self.server.mode = mode
                self.server.document = "<!-- product-pipeline-revision: stale -->"
                with self.assertRaisesRegex(RuntimeError, message):
                    sync_openviking(self.inventory, self.server.endpoint, rebuild=True)
        self.assertNoRepositoryWrites(before)

    def test_async_ingestion_waits_for_the_server_task(self):
        self.server.mode = "async"
        before = snapshot_tree(self.root)
        result = sync_openviking(self.inventory, self.server.endpoint)
        self.assertEqual("ok", result["status"])
        self.assertEqual("viking://resources/product-pipeline", result["root_uri"])
        self.assertTrue(any(item[0] == "GET" and item[1].startswith("/api/v1/tasks/task-1") for item in self.server.requests))
        self.assertNoRepositoryWrites(before)

    def test_invalid_target_is_rejected_before_network_or_repository_writes(self):
        before = snapshot_tree(self.root)
        requests = len(self.server.requests)
        with self.assertRaisesRegex(ValueError, "dedicated viking"):
            sync_openviking(self.inventory, self.server.endpoint, target="viking://user/not-a-shared-resource")
        self.assertEqual(requests, len(self.server.requests))
        self.assertNoRepositoryWrites(before)

    def test_unavailable_openviking_does_not_block_git_operations(self):
        endpoint = self.server.endpoint
        self.server.close()
        before = snapshot_tree(self.root)
        with self.assertRaisesRegex(RuntimeError, "unavailable"):
            sync_openviking(self.inventory, endpoint, timeout=0.2)
        self.assertIn("memory-change", export_jsonl(self.inventory))
        self.assertIn("status", status(self.inventory))
        self.assertNoRepositoryWrites(before)


class IntegrationSynchronizationTest(PipelineTestCase):
    def setUp(self):
        super().setUp()
        self.inventory = self.repository("direct-user-facing-fix")
        self.source = self.temp / "pinned-skills" / "openresearch"
        (self.source / "literature").mkdir(parents=True)
        (self.source / "literature" / "SKILL.md").write_text("# Upstream literature\n", encoding="utf-8")
        (self.source / "literature" / "references.txt").write_text("Pinned supporting resource\n", encoding="utf-8")
        (self.source / "commands").mkdir()
        (self.source / "commands" / "discover.md").write_text("# Scoped literature command\n", encoding="utf-8")
        self.bin = self.temp / "bin"
        self.bin.mkdir()
        for name, source in (
            ("productspec", "fake_productspec.py"),
            ("bd", "fake_bd.py"),
            ("orx", "fake_orx.py"),
        ):
            (self.bin / name).symlink_to(FIXTURE_ROOT / "bin" / source)
        self.environment = mock.patch.dict(os.environ, {
            "PATH": str(self.bin) + os.pathsep + os.environ.get("PATH", ""),
            "PRODUCT_PIPELINE_SKILL_SOURCES": json.dumps({"openresearch": str(self.source)}),
            "PRODUCT_PIPELINE_TOOLCHAIN": json.dumps({"productspec": "0.1.0", "bd": "1.2.3", "orx": "2.3.4"}),
        })
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def test_initial_sync_materializes_only_scoped_local_skills_and_manifest(self):
        before = snapshot_tree(self.root)
        self.assertFalse((self.root / ".opencode").exists())
        self.assertNoRepositoryWrites(before)
        result = sync_integrations(self.root, PACKAGE_ROOT)
        self.assertEqual("ok", result["status"], result)
        self.assertFalse(result["global_installers_invoked"])
        for name in PROJECT_SKILLS:
            self.assertTrue((self.root / ".opencode" / "skills" / name / "SKILL.md").is_file())
            self.assertTrue((self.root / ".pi" / "skills" / name / "SKILL.md").is_file())
        self.assertTrue((self.root / ".opencode" / "skills" / "upstream-openresearch-literature" / "SKILL.md").is_file())
        self.assertTrue((self.root / ".opencode" / "skills" / "upstream-openresearch-literature" / "references.txt").is_file())
        self.assertTrue((self.root / ".opencode" / "commands" / "discover.md").is_file())
        self.assertTrue((self.root / ".pi" / "prompts" / "discover.md").is_file())
        manifest = json.loads((self.root / ".product-pipeline" / "integrations.json").read_text(encoding="utf-8"))
        self.assertEqual(1, manifest["manifest_version"])
        self.assertFalse(manifest["global_installers"])
        self.assertEqual([".opencode/skills", ".pi/skills"], manifest["scope"])
        self.assertEqual({"bd": "1.2.3", "orx": "2.3.4", "productspec": "0.1.0"}, manifest["tools"]["observed"])

    def test_repeated_sync_and_check_are_idempotent(self):
        first = sync_integrations(self.root, PACKAGE_ROOT)
        before = snapshot_tree(self.root)
        second = sync_integrations(self.root, PACKAGE_ROOT)
        check = sync_integrations(self.root, PACKAGE_ROOT, check=True)
        self.assertEqual([], second["changed"])
        self.assertEqual("ok", check["status"])
        self.assertEqual([], check["changed"])
        self.assertNoRepositoryWrites(before)

    def test_check_reports_initial_drift_without_writes(self):
        before = snapshot_tree(self.root)
        result = sync_integrations(self.root, PACKAGE_ROOT, check=True)
        self.assertEqual("drift", result["status"])
        self.assertTrue(result["changed"])
        self.assertNoRepositoryWrites(before)

    def test_toolchain_drift_is_reported_without_global_installation(self):
        sync_integrations(self.root, PACKAGE_ROOT)
        before = snapshot_tree(self.root)
        with mock.patch.dict(os.environ, {"PRODUCT_PIPELINE_TOOLCHAIN": json.dumps({"productspec": "9.9.9"})}):
            result = sync_integrations(self.root, PACKAGE_ROOT, check=True)
        self.assertEqual("blocked", result["status"])
        self.assertIn("toolchain-drift", self.codes(result))
        self.assertIn("expected 9.9.9", result["diagnostics"][0]["message"])
        self.assertIn("refusing to materialize", result["diagnostics"][0]["message"])
        self.assertNoRepositoryWrites(before)

    def test_malformed_configuration_and_missing_sources_fail_before_writes(self):
        before = snapshot_tree(self.root)
        for value in ("not-json", "[]", '{"name": 4}'):
            with self.subTest(value=value), mock.patch.dict(os.environ, {"PRODUCT_PIPELINE_SKILL_SOURCES": value}):
                with self.assertRaises(ValueError):
                    sync_integrations(self.root, PACKAGE_ROOT)
        with mock.patch.dict(os.environ, {"PRODUCT_PIPELINE_SKILL_SOURCES": json.dumps({"missing": str(self.temp / "missing")})}):
            result = sync_integrations(self.root, PACKAGE_ROOT)
        self.assertEqual("error", result["status"])
        self.assertIn("skill-source", self.codes(result))
        self.assertNoRepositoryWrites(before)

    def test_initialize_writes_embedded_config_only_for_existing_openspec_repo(self):
        result = initialize(self.root, PACKAGE_ROOT)
        self.assertEqual("ok", result["status"], result)
        config = json.loads((self.root / ".product-pipeline" / "config.json").read_text(encoding="utf-8"))
        self.assertEqual({"beads_mode": "embedded", "format": 1, "productspec_format": "0.1"}, config)
        before = snapshot_tree(self.root)
        repeated = initialize(self.root, PACKAGE_ROOT)
        self.assertEqual([], repeated["changed"])
        self.assertNoRepositoryWrites(before)
        empty = self.temp / "not-openspec"
        empty.mkdir()
        invalid = initialize(empty, PACKAGE_ROOT)
        self.assertEqual("error", invalid["status"])
        self.assertEqual([], list(empty.iterdir()))

    def test_scoped_skills_route_without_generic_beads_or_global_orx_profiles(self):
        result = sync_integrations(self.root, PACKAGE_ROOT)
        self.assertEqual("ok", result["status"])
        execution = (self.root / ".opencode" / "skills" / "product-pipeline-execution" / "SKILL.md").read_text(encoding="utf-8")
        research = (self.root / ".opencode" / "skills" / "product-pipeline-research" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("never edit task meaning", execution)
        self.assertIn("sync-execution", execution)
        self.assertIn("Review the sources", research)
        self.assertFalse((self.root / ".opencode" / "skills" / "beads-task-management").exists())
        self.assertNotIn("bd setup opencode", result["skills"])
        self.assertNotIn("orx install-skills", result["skills"])


class OfflineCliAndResearchSmokeTest(PipelineTestCase):
    def test_openresearch_discover_and_paper_smoke_use_only_fake_cli(self):
        command = str(FIXTURE_ROOT / "bin" / "fake_orx.py")
        discover = subprocess.run([command, "discover", "lifecycle evidence", "--json"], text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual(0, discover.returncode, discover.stderr)
        envelope = json.loads(discover.stdout)
        self.assertEqual("1", envelope["schema_version"])
        source = envelope["results"][0]["source_id"]
        paper = subprocess.run([command, "paper", source, "--json"], text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual(0, paper.returncode, paper.stderr)
        self.assertEqual(source, json.loads(paper.stdout)["paper"]["source_id"])

    def test_external_services_stopped_never_block_canonical_commands(self):
        inventory = self.repository("research-literature")
        before = snapshot_tree(self.root)
        with mock.patch.dict(os.environ, {"PATH": str(self.temp / "empty-path"), "OPENVIKING_URL": "http://127.0.0.1:1"}):
            output = io.StringIO()
            with redirect_stdout(output):
                code = main(["--root", str(self.root), "status", "--json"])
            self.assertEqual(0, code)
            self.assertEqual("ok", json.loads(output.getvalue())["status"])
            self.assertIn("literature-topic", export_jsonl(Inventory.load(self.root)))
            self.assertEqual("ok", reconcile(Inventory.load(self.root))["status"])
        self.assertEqual(before.keys() | {
            ".product-pipeline/backlog.md", ".product-pipeline/export.jsonl", "CHANGELOG.md"
        }, snapshot_tree(self.root).keys())

    def test_cli_json_envelopes_and_export_are_deterministic(self):
        self.repository("direct-user-facing-fix")
        outputs = []
        for _ in range(2):
            output = io.StringIO()
            with redirect_stdout(output):
                code = main(["--root", str(self.root), "status", "--json"])
            self.assertEqual(0, code)
            outputs.append(output.getvalue())
        self.assertEqual(outputs[0], outputs[1])
        route_output = io.StringIO()
        with redirect_stdout(route_output):
            code = main(["--root", str(self.root), "route", "direct-fix", "--json"])
        self.assertEqual(0, code)
        self.assertEqual("direct-fix", json.loads(route_output.getvalue())["subject"])
        exported = io.StringIO()
        with redirect_stdout(exported):
            code = main(["--root", str(self.root), "export"])
        self.assertEqual(0, code)
        self.assertEqual(export_jsonl(Inventory.load(self.root)), exported.getvalue())
