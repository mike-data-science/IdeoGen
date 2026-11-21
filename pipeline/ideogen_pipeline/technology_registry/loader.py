"""Strict, dependency-free loader for Technology Registry v1."""

from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import re
from typing import Any
from urllib.parse import urlparse

SCHEMA_VERSION = "technology_registry_v1"
TOP_LEVEL_FIELDS = {"schema_version", "registry_id", "title", "last_updated_at", "contract", "architecture_hypothesis", "technologies"}
CONTRACT_FIELDS = {"categories", "statuses", "risk_levels", "integration_complexity_levels", "maturity_levels", "support_levels", "gpu_requirement_levels"}
SAFE_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
REQUIRED_CATEGORIES = {
    "acquisition", "clipping", "semantic_analysis", "visual_analysis", "audio_analysis",
    "captions", "framing", "dynamic_layout", "motion_graphics", "composition",
    "browser_editor", "timeline", "rendering", "asset_library", "professional_export",
    "agent_skill",
}
REQUIRED_RECORD_FIELDS = {
    "id", "name", "repository_url", "homepage", "category", "purpose",
    "architecture_summary", "license", "language", "browser_support", "server_support",
    "gpu_requirements", "maturity", "integration_complexity", "security_risk",
    "license_risk", "status", "ideogen_modules", "reuse", "do_not_reuse",
    "known_limitations", "decision_notes", "evidence", "last_reviewed_at",
}
STATUSES = {"adopt", "adopt_guidance", "prototype", "primary_prototype", "secondary_prototype",
            "study", "study_low_priority", "study_container", "reject", "reject_dev_vm", "unknown"}
RISKS = {"low", "medium", "high", "unknown"}
COMPLEXITIES = {"low", "medium", "high", "unknown"}
MATURITY = {"research", "experimental", "emerging", "established", "mature", "unknown"}
SUPPORT_LEVELS = {"native", "supported", "limited", "not_applicable", "unknown"}
GPU_LEVELS = {"none", "optional", "recommended", "required", "unknown"}


class RegistryValidationError(ValueError):
    """Raised when a registry document violates the v1 contract."""


def _fail(path: str, message: str) -> None:
    raise RegistryValidationError(f"{path}: {message}")


def _nonempty_string(value: Any, path: str) -> None:
    if not isinstance(value, str) or not value.strip(): _fail(path, "must be a non-empty string")


def _string_list(value: Any, path: str, *, nonempty: bool = False) -> None:
    if not isinstance(value, list) or (nonempty and not value): _fail(path, "must be a non-empty list" if nonempty else "must be a list")
    if any(not isinstance(item, str) or not item.strip() for item in value): _fail(path, "must contain non-empty strings")
    if len(value) != len(set(value)): _fail(path, "must not contain duplicates")


def _url(value: Any, path: str, *, optional: bool = False) -> None:
    if optional and value is None: return
    _nonempty_string(value, path)
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc: _fail(path, "must be an absolute HTTPS URL")


def _support(value: Any, path: str) -> None:
    if not isinstance(value, dict) or set(value) != {"level", "notes"}: _fail(path, "must contain exactly level and notes")
    if value["level"] not in SUPPORT_LEVELS: _fail(f"{path}.level", "unknown support level")
    _nonempty_string(value["notes"], f"{path}.notes")


def validate_registry(document: Any) -> dict[str, Any]:
    """Validate and return a Technology Registry v1 document."""
    if not isinstance(document, dict): _fail("registry", "must be an object")
    if set(document) != TOP_LEVEL_FIELDS: _fail("registry", f"must contain exactly {sorted(TOP_LEVEL_FIELDS)}")
    if document.get("schema_version") != SCHEMA_VERSION: _fail("schema_version", f"must equal {SCHEMA_VERSION}")
    for key in ("registry_id", "title", "last_updated_at"):
        _nonempty_string(document.get(key), key)
    try: date.fromisoformat(document["last_updated_at"])
    except ValueError: _fail("last_updated_at", "must be an ISO date")
    contract = document.get("contract")
    if not isinstance(contract, dict): _fail("contract", "must be an object")
    if set(contract) != CONTRACT_FIELDS: _fail("contract", f"must contain exactly {sorted(CONTRACT_FIELDS)}")
    categories = contract.get("categories")
    _string_list(categories, "contract.categories", nonempty=True)
    missing_categories = REQUIRED_CATEGORIES - set(categories)
    if missing_categories: _fail("contract.categories", f"missing required values: {sorted(missing_categories)}")
    for key, expected in (("statuses", STATUSES), ("risk_levels", RISKS),
                          ("integration_complexity_levels", COMPLEXITIES), ("maturity_levels", MATURITY)):
        if set(contract.get(key, [])) != expected: _fail(f"contract.{key}", f"must equal {sorted(expected)}")
    if set(contract["support_levels"]) != SUPPORT_LEVELS: _fail("contract.support_levels", f"must equal {sorted(SUPPORT_LEVELS)}")
    if set(contract["gpu_requirement_levels"]) != GPU_LEVELS: _fail("contract.gpu_requirement_levels", f"must equal {sorted(GPU_LEVELS)}")
    hypothesis = document.get("architecture_hypothesis")
    if not isinstance(hypothesis, dict): _fail("architecture_hypothesis", "must be an object")
    if hypothesis.get("flow") != ["MediaAsset", "EvidenceTimeline", "Learned Editing Policy",
                                  "EditPlan / EditTimeline", "CompositionGraph", "Execution Adapters"]:
        _fail("architecture_hypothesis.flow", "must preserve the canonical v1 flow")
    _string_list(hypothesis.get("execution_engines"), "architecture_hypothesis.execution_engines", nonempty=True)
    _nonempty_string(hypothesis.get("generation_rule"), "architecture_hypothesis.generation_rule")
    _nonempty_string(hypothesis.get("template_authoring_rule"), "architecture_hypothesis.template_authoring_rule")

    technologies = document.get("technologies")
    if not isinstance(technologies, list) or not technologies: _fail("technologies", "must be a non-empty list")
    ids: set[str] = set()
    allowed_categories = set(categories)
    for index, record in enumerate(technologies):
        path = f"technologies[{index}]"
        if not isinstance(record, dict): _fail(path, "must be an object")
        missing = REQUIRED_RECORD_FIELDS - set(record)
        extra = set(record) - REQUIRED_RECORD_FIELDS
        if missing or extra: _fail(path, f"field mismatch; missing={sorted(missing)}, extra={sorted(extra)}")
        for key in ("id", "name", "purpose", "architecture_summary", "license"):
            _nonempty_string(record[key], f"{path}.{key}")
        if not SAFE_ID.fullmatch(record["id"]): _fail(f"{path}.id", "must be a kebab-case stable identifier")
        if record["id"] in ids: _fail(f"{path}.id", "duplicate id")
        ids.add(record["id"])
        _url(record["repository_url"], f"{path}.repository_url")
        _url(record["homepage"], f"{path}.homepage", optional=True)
        for key in ("category", "language", "ideogen_modules", "reuse", "do_not_reuse",
                    "known_limitations", "decision_notes"):
            _string_list(record[key], f"{path}.{key}", nonempty=True)
        invalid_categories = set(record["category"]) - allowed_categories
        if invalid_categories: _fail(f"{path}.category", f"unknown values: {sorted(invalid_categories)}")
        _support(record["browser_support"], f"{path}.browser_support")
        _support(record["server_support"], f"{path}.server_support")
        gpu = record["gpu_requirements"]
        if not isinstance(gpu, dict) or set(gpu) != {"level", "notes"}: _fail(f"{path}.gpu_requirements", "must contain exactly level and notes")
        if gpu["level"] not in GPU_LEVELS: _fail(f"{path}.gpu_requirements.level", "unknown GPU level")
        _nonempty_string(gpu["notes"], f"{path}.gpu_requirements.notes")
        for key, allowed in (("maturity", MATURITY), ("integration_complexity", COMPLEXITIES),
                             ("security_risk", RISKS), ("license_risk", RISKS), ("status", STATUSES)):
            if record[key] not in allowed: _fail(f"{path}.{key}", f"must be one of {sorted(allowed)}")
        if not isinstance(record["evidence"], list) or not record["evidence"]: _fail(f"{path}.evidence", "must be a non-empty list")
        for evidence_index, evidence in enumerate(record["evidence"]):
            evidence_path = f"{path}.evidence[{evidence_index}]"
            if not isinstance(evidence, dict) or set(evidence) != {"title", "url", "supports"}:
                _fail(evidence_path, "must contain exactly title, url, and supports")
            _nonempty_string(evidence["title"], f"{evidence_path}.title")
            _nonempty_string(evidence["supports"], f"{evidence_path}.supports")
            _url(evidence["url"], f"{evidence_path}.url")
        try: date.fromisoformat(record["last_reviewed_at"])
        except (TypeError, ValueError): _fail(f"{path}.last_reviewed_at", "must be an ISO date")
    return document


def load_registry(path: str | Path | None = None) -> dict[str, Any]:
    """Load the canonical registry or another v1 registry file."""
    registry_path = Path(path) if path else Path(__file__).resolve().parents[3] / "docs" / "technology_registry_v1.json"
    try:
        document = json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RegistryValidationError(f"unable to load {registry_path}: {error}") from error
    return validate_registry(document)
