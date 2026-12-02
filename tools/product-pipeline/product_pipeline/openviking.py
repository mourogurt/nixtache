from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any

from .model import Inventory
from .projections import export_jsonl, export_records
from .util import canonical_json, sha256_text

DEFAULT_TARGET = "viking://resources/product-pipeline"


def sync_openviking(
    inventory: Inventory, endpoint: str, *, rebuild: bool = False,
    target: str = DEFAULT_TARGET, timeout: float = 30.0,
) -> dict[str, Any]:
    """Ingest one deterministic Markdown projection through OpenViking 0.5.7 APIs."""
    endpoint = endpoint.rstrip("/")
    if not target.startswith("viking://resources/") or target.endswith("/"):
        raise ValueError("OpenViking target must be a dedicated viking://resources/<name> directory URI")
    document_uri = target + "/product-pipeline.md"
    payload = export_jsonl(inventory)
    revision = sha256_text(payload)
    document = render_openviking_document(inventory, revision)
    current = _request(endpoint, "/api/v1/content/read?" + urllib.parse.urlencode({"uri": document_uri, "raw": "true"}), timeout=timeout, allow_missing=True)
    if current and f"<!-- product-pipeline-revision: {revision} -->" in current.get("result", "") and not rebuild:
        return {"status": "ok", "revision": revision, "records": 0, "unchanged": True, "root_uri": target}
    if rebuild and current:
        _request(endpoint, "/api/v1/resources?" + urllib.parse.urlencode({"uri": target, "recursive": "true", "wait": "true"}), method="DELETE", timeout=timeout, allow_missing=True)
    upload = _upload(endpoint, "product-pipeline.md", document, timeout)
    result = _request(endpoint, "/api/v1/resources", method="POST", timeout=timeout, payload={
        "temp_file_id": upload,
        "to": target,
        "strict": True,
        "wait": True,
        "args": {"parse_mode": "no_split"},
    })
    resource = _result(result)
    task_id = resource.get("task_id")
    if task_id:
        resource = _wait_for_task(endpoint, str(task_id), timeout)
    if resource.get("root_uri") not in {None, target}:
        raise RuntimeError(f"OpenViking ingested unexpected root URI {resource.get('root_uri')!r}; expected {target!r}")
    if resource.get("status") not in {None, "success", "completed"}:
        raise RuntimeError(f"OpenViking ingestion did not succeed: {canonical_json(resource)}")
    return {"status": "ok", "revision": revision, "records": len(export_records(inventory)), "unchanged": False, "root_uri": target}


def render_openviking_document(inventory: Inventory, revision: str) -> str:
    lines = [
        "# Product lifecycle projection", "",
        f"<!-- product-pipeline-revision: {revision} -->", "",
        "This is derived read-only memory. Canonical changes require the repository workflow.", "",
    ]
    for record in export_records(inventory):
        lines += [f"## {record['id']}", ""]
        for field in ("kind", "source_path", "source_revision", "content_sha256", "topic", "change", "status", "audience"):
            lines.append(f"- {field}: {json.dumps(record[field], ensure_ascii=False)}")
        lines += ["- links:", ""]
        if record["links"]:
            lines += [f"  - {canonical_json(link)}" for link in record["links"]]
        else:
            lines.append("  - []")
        lines += ["", "### Canonical text", "", record["text"].rstrip(), ""]
    return "\n".join(lines).rstrip() + "\n"


def _upload(endpoint: str, filename: str, content: str, timeout: float) -> str:
    boundary = "----product-pipeline-" + uuid.uuid4().hex
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
        "Content-Type: text/markdown\r\n\r\n"
    ).encode("utf-8") + content.encode("utf-8") + f"\r\n--{boundary}--\r\n".encode("utf-8")
    response = _request(endpoint, "/api/v1/resources/temp_upload", method="POST", data=body, content_type=f"multipart/form-data; boundary={boundary}", timeout=timeout)
    upload = _result(response).get("temp_file_id")
    if not isinstance(upload, str) or not upload:
        raise RuntimeError("OpenViking temp_upload response lacks temp_file_id")
    return upload


def _wait_for_task(endpoint: str, task_id: str, timeout: float) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        task = _result(_request(endpoint, "/api/v1/tasks/" + urllib.parse.quote(task_id), timeout=timeout))
        state = task.get("status")
        if state == "completed":
            result = task.get("result", task)
            return result if isinstance(result, dict) else task
        if state in {"failed", "cancelled"}:
            raise RuntimeError(f"OpenViking task {task_id} ended as {state}: {canonical_json(task)}")
        time.sleep(0.05)
    raise RuntimeError(f"OpenViking task {task_id} did not complete before the client timeout; query it before retrying")


def _result(response: dict[str, Any] | None) -> dict[str, Any]:
    if not response or response.get("status") != "ok" or not isinstance(response.get("result"), dict):
        raise RuntimeError(f"OpenViking returned an unsuccessful response: {canonical_json(response)}")
    return response["result"]


def _request(
    endpoint: str, path: str, *, method: str = "GET", payload: dict[str, Any] | None = None,
    data: bytes | None = None, content_type: str = "application/json", timeout: float,
    allow_missing: bool = False,
) -> dict[str, Any] | None:
    if payload is not None:
        data = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    headers = {"Content-Type": content_type}
    if os.environ.get("OPENVIKING_API_KEY"):
        headers["X-API-Key"] = os.environ["OPENVIKING_API_KEY"]
    request = urllib.request.Request(endpoint + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        if error.code == 404 and allow_missing:
            error.close()
            return None
        detail = error.read().decode("utf-8", errors="replace")
        error.close()
        raise RuntimeError(f"OpenViking {method} {path} failed ({error.code}): {detail}") from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"OpenViking is unavailable at {endpoint}: {error.reason}") from error
    try:
        result = json.loads(body)
    except json.JSONDecodeError as error:
        raise RuntimeError("OpenViking returned malformed JSON") from error
    if not isinstance(result, dict):
        raise RuntimeError("OpenViking response must be a JSON object")
    return result
