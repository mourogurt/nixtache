from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from . import SUPPORTED_MANIFEST_VERSION
from .util import Diagnostic, atomic_write_many, canonical_json, read_text, relative_path, sha256_file

PROJECT_SKILLS = [
    "product-pipeline-research",
    "product-pipeline-discovery",
    "product-pipeline-intent",
    "product-pipeline-openspec",
    "product-pipeline-bug-transfer",
    "product-pipeline-execution",
]


def sync_integrations(root: Path, package_root: Path, *, check: bool = False) -> dict[str, Any]:
    root = root.resolve()
    sources = _configured_sources()
    expected_tools = _configured_tools()
    observed_tools = _tool_versions(expected_tools)
    drift = [
        f"{name}: expected {expected}, found {observed_tools.get(name, 'unavailable')}"
        for name, expected in expected_tools.items() if observed_tools.get(name) != expected
    ]
    files: dict[Path, str] = {}
    skill_records: dict[str, Any] = {}
    available_skills = list(PROJECT_SKILLS)
    for name in PROJECT_SKILLS:
        source = package_root / "skills" / name / "SKILL.md"
        if not source.is_file():
            return {"status": "error", "diagnostics": [Diagnostic("skill-source", f"project-owned skill source is missing: {source}").as_dict()], "changed": []}
        content = read_text(source)
        files[root / ".opencode" / "skills" / name / "SKILL.md"] = content
        files[root / ".pi" / "skills" / name / "SKILL.md"] = content
        skill_records[name] = {"source": "project", "content_sha256": sha256_file(source)}
    for name, source_value in sorted(sources.items()):
        source = Path(source_value)
        if not source.is_dir():
            return {"status": "error", "diagnostics": [Diagnostic("skill-source", f"pinned skill source for {name} does not exist: {source}").as_dict()], "changed": []}
        for skill_file in sorted(source.rglob("SKILL.md")):
            relative_parent = skill_file.parent.relative_to(source)
            suffix = "root" if str(relative_parent) == "." else str(relative_parent).replace("/", "-")
            target_name = f"upstream-{name}-{suffix}"
            resources: dict[str, str] = {}
            for resource in sorted(path for path in skill_file.parent.rglob("*") if path.is_file()):
                relative = resource.relative_to(skill_file.parent)
                content = read_text(resource)
                for host_root in (root / ".opencode" / "skills" / target_name, root / ".pi" / "skills" / target_name):
                    files[host_root / relative] = content
                resources[relative.as_posix()] = sha256_file(resource)
            skill_records[target_name] = {"source": source_value, "content_sha256": sha256_file(skill_file), "resources": resources}
            available_skills.append(target_name)
        commands = source / "commands"
        if commands.is_dir():
            for command in sorted(commands.glob("*.md")):
                target_name = command.stem.replace(".", "-")
                for target_root in (root / ".opencode" / "commands", root / ".pi" / "prompts"):
                    files[target_root / f"{target_name}.md"] = read_text(command)
                skill_records[f"upstream-{name}-{target_name}"] = {"source": source_value, "content_sha256": sha256_file(command), "kind": "command"}
                available_skills.append(f"upstream-{name}-{target_name}")
    manifest = {
        "manifest_version": SUPPORTED_MANIFEST_VERSION,
        "skills": skill_records,
        "tools": {"expected": expected_tools, "observed": observed_tools},
        "scope": [".opencode/skills", ".pi/skills"],
        "global_installers": False,
    }
    files[root / ".product-pipeline" / "integrations.json"] = json.dumps(manifest, sort_keys=True, indent=2) + "\n"
    if drift:
        return {
            "status": "blocked",
            "diagnostics": [Diagnostic("toolchain-drift", item + "; refusing to materialize integrations for an unsupported toolchain").as_dict() for item in drift],
            "changed": [],
            "global_installers_invoked": False,
        }
    changed = atomic_write_many(root, files, check=check)
    return {
        "status": "drift" if check and changed else "ok",
        "diagnostics": [Diagnostic("toolchain-drift", item).as_dict() for item in drift],
        "changed": changed,
        "skills": sorted(available_skills),
        "global_installers_invoked": False,
    }


def initialize(root: Path, package_root: Path) -> dict[str, Any]:
    if not (root / "openspec" / "config.yaml").is_file():
        return {"status": "error", "diagnostics": [Diagnostic("openspec-root", "product-pipeline init requires an existing OpenSpec repository with openspec/config.yaml").as_dict()], "changed": []}
    result = sync_integrations(root, package_root)
    if result["status"] in {"error", "blocked"}:
        return result
    config = root / ".product-pipeline" / "config.json"
    content = json.dumps({"format": 1, "beads_mode": "embedded", "productspec_format": "0.1"}, sort_keys=True, indent=2) + "\n"
    result["changed"] = sorted(set(result["changed"] + atomic_write_many(root, {config: content})))
    return result


def _configured_sources() -> dict[str, str]:
    value = os.environ.get("PRODUCT_PIPELINE_SKILL_SOURCES", "{}")
    try:
        sources = json.loads(value)
    except json.JSONDecodeError as error:
        raise ValueError("PRODUCT_PIPELINE_SKILL_SOURCES must be a JSON object") from error
    if not isinstance(sources, dict) or any(not isinstance(key, str) or not isinstance(path, str) for key, path in sources.items()):
        raise ValueError("PRODUCT_PIPELINE_SKILL_SOURCES must map names to directories")
    return sources


def _configured_tools() -> dict[str, str]:
    value = os.environ.get("PRODUCT_PIPELINE_TOOLCHAIN", "{}")
    try:
        tools = json.loads(value)
    except json.JSONDecodeError as error:
        raise ValueError("PRODUCT_PIPELINE_TOOLCHAIN must be a JSON object") from error
    if not isinstance(tools, dict) or any(not isinstance(key, str) or not isinstance(value, str) for key, value in tools.items()):
        raise ValueError("PRODUCT_PIPELINE_TOOLCHAIN must map binary names to pinned versions")
    return tools


def _tool_versions(tools: dict[str, str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for name in tools:
        try:
            process = subprocess.run([name, "--version"], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False, timeout=10)
            output = process.stdout.strip()
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
        match = re.search(r"\d+\.\d+(?:\.\d+)?(?:[-+][A-Za-z0-9.-]+)?", output)
        if process.returncode == 0 and match:
            result[name] = match.group(0)
    return result
