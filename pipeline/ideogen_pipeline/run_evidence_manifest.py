"""Read-only saved-evidence manifests. No pipeline, model, decoder or database imports."""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
from typing import Any

VERSION = "run_evidence_manifest_v1"
STATUSES = {"EXECUTED", "CACHED", "DERIVED", "COMPOSITE", "NOT_RUN", "UNKNOWN"}
RELATIONS = {"PRODUCED", "CONSUMED", "DERIVED_FROM", "CACHED_FROM", "COMPOSED_FROM", "PROJECTED_FROM", "UNKNOWN"}
SHA = re.compile(r"[0-9a-f]{64}")
METADATA_LIMIT = 24_000_000


def canonical_bytes(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def json_content_digest(value: Any) -> str:
    """Existing calibration identity hashes compact JSON, not stored file bytes."""
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def read_json(path: Path) -> dict:
    try:
        if path.stat().st_size > METADATA_LIMIT:
            return {}
        value = json.loads(path.read_bytes())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def read_rows(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


class SavedArtifacts:
    """Reuse DatasetRegistry's CAS/locator conventions without constructing a writable registry."""

    def __init__(self, registry_root: Path | None = None):
        self.root = Path(registry_root) if registry_root else None
        self.locations: dict[str, list[Path]] = {}
        if self.root:
            for row in read_rows(self.root / "local_cache_index_v1.jsonl"):
                if isinstance(row.get("uri"), str) and isinstance(row.get("local_path"), str):
                    self.locations.setdefault(row["uri"], []).append(Path(row["local_path"]))
        self.records: dict[str, dict] = {}
        self.payloads: dict[str, dict] = {}

    def add(self, reference: dict | str | None = None, *, path: Path | None = None,
            kind: str = "UNKNOWN", immutable: bool = False) -> str:
        if isinstance(reference, str):
            reference = {"sha256": reference} if SHA.fullmatch(reference) else {"uri": reference}
        ref = reference or {}
        expected = ref.get("sha256")
        if expected is not None and not (isinstance(expected, str) and SHA.fullmatch(expected)):
            raise ValueError("Invalid artifact SHA-256")
        uri = ref.get("uri") or ("artifact:sha256:" + expected if expected else None)
        if uri and uri.startswith("artifact:sha256:") and uri != "artifact:sha256:" + str(expected):
            raise ValueError("Artifact URI/hash disagreement")
        candidates = [Path(path)] if path is not None else []
        if expected and self.root:
            candidates.append(self.root / "objects" / expected[:2] / expected)
        candidates.extend(reversed(self.locations.get(uri, [])))
        available = None
        raw = None
        mismatch = False
        for candidate in dict.fromkeys(candidates):
            try:
                if not candidate.is_file():
                    continue
                data = candidate.read_bytes() if candidate.stat().st_size <= METADATA_LIMIT else None
                if expected and data is not None and hashlib.sha256(data).hexdigest() != expected:
                    mismatch = True
                    continue
                available, raw = candidate, data
                break
            except OSError:
                continue
        actual = hashlib.sha256(raw).hexdigest() if raw is not None else None
        content_hash = expected or actual
        locator = str(available or path) if available or path else None
        aid = "artifact_" + (content_hash or digest({"uri": uri, "path": locator, "kind": kind}))
        if aid not in self.records:
            verification = "HASH_VERIFIED" if raw is not None else "RECORDED_HASH_NOT_REHASHED" if available and expected else "HASH_MISMATCH" if mismatch else "UNAVAILABLE"
            self.records[aid] = {
                "artifact_id": aid, "artifact_type": ref.get("kind") or kind,
                "path": locator, "reference": uri, "sha256": content_hash,
                "availability": "AVAILABLE" if available else "UNAVAILABLE",
                "hash_verification": verification, "producer_stage": None,
                "consumer_stages": [], "provenance_state": "RECORDED" if available else "UNKNOWN",
                "immutable_snapshot": bool(immutable and content_hash and available),
                "missing_fields": ["producer_execution_identity"] + (["byte_sha256"] if not content_hash else []) + (["local_path"] if not locator else []),
                "notes": (["Large media is not decoded or rehashed; its hash is a saved assertion."] if available and raw is None else [])
                         + (["The hash pins snapshot bytes; the original local path may remain mutable."] if immutable else []),
            }
            try:
                body = json.loads(raw) if raw is not None else {}
                self.payloads[aid] = body if isinstance(body, dict) else {}
            except (ValueError, UnicodeDecodeError):
                self.payloads[aid] = {}
        return aid

    def data(self, aid: str) -> dict:
        body = self.payloads.get(aid, {})
        return body.get("data", body) if isinstance(body.get("data", body), dict) else {}


def classify_stage(spec: dict, run_id: str) -> tuple[str, dict]:
    """Only explicit, run-bound telemetry can establish execution or non-execution."""
    record = spec.get("execution_record") or {}
    runtime = record.get("runtime_ms")
    valid_runtime = isinstance(runtime, (int, float)) and not isinstance(runtime, bool) and math.isfinite(runtime) and runtime >= 0
    bound = record.get("run_id") == run_id and record.get("stage_id") == spec["stage_id"] and bool(record.get("evidence_refs"))
    disposition = record.get("status")
    if bound and disposition == "EXECUTED" and valid_runtime:
        return "EXECUTED", record
    if bound and disposition in {"CACHED", "NOT_RUN"}:
        return disposition, record
    if spec.get("composition_evidence"):
        return "COMPOSITE", {}
    if spec.get("derivation_evidence"):
        return "DERIVED", {}
    if spec.get("cache_evidence"):
        return "CACHED", {}
    return "UNKNOWN", {}


def build_manifest(identity: dict, specs: list[dict], artifacts: SavedArtifacts,
                   edges: list[dict] | None = None) -> dict:
    identity = {"manifest_schema_version": VERSION, "run_id": None, "snapshot_kind": "COMPOSITE_EVIDENCE_SNAPSHOT",
                "recorded_run_id": None, "project": None, "collection_id": None, "asset_id": None,
                "media_identity": None, "source_identity": None, "analyzer_version": None,
                "canonical_version": None, "time_domains": [], **identity}
    if not identity["run_id"]:
        identity["run_id"] = "snapshot_" + digest({"identity": identity, "artifacts": sorted(artifacts.records)})[:24]
    stages = []
    bound_dispositions = 0
    lineage = list(edges or [])
    for spec in sorted(specs, key=lambda row: row["stage_id"]):
        sid = spec["stage_id"]
        status, execution = classify_stage(spec, identity["run_id"])
        bound_dispositions += bool(execution)
        inputs, outputs = sorted(set(spec.get("inputs", []))), sorted(set(spec.get("outputs", [])))
        row = {"stage_id": sid, "stage_name": spec.get("stage_name", sid),
               "stage_category": spec.get("stage_category", "UNKNOWN"), "status": status,
               "implementation": spec.get("implementation"), "tool": spec.get("tool"), "model": spec.get("model"),
               "implementation_version": spec.get("implementation_version"),
               "started_at": execution.get("started_at"), "finished_at": execution.get("finished_at"),
               "runtime_ms": execution.get("runtime_ms") if status == "EXECUTED" else None,
               "inputs": inputs, "outputs": outputs, "upstream_stage_ids": [], "downstream_stage_ids": [],
               "evidence_references": sorted(set(spec.get("evidence_refs", []) + execution.get("evidence_refs", []))),
               "artifact_references": sorted(set(inputs + outputs)), "metadata": spec.get("metadata", {}),
               "notes": spec.get("notes", []), "uncertainty": list(spec.get("uncertainty", [])),
               "status_basis": execution.get("evidence_refs") or spec.get("composition_evidence") or spec.get("derivation_evidence") or spec.get("cache_evidence") or "No run-bound execution/reuse evidence"}
        if status != "EXECUTED":
            row["uncertainty"].append("Underlying execution/runtime is not established for this snapshot.")
        stages.append(row)
        for aid in inputs:
            artifacts.records[aid]["consumer_stages"].append(sid)
            lineage.append({"from": aid, "to": sid, "relation_type": "CACHED_FROM" if status == "CACHED" else "COMPOSED_FROM" if status == "COMPOSITE" else "DERIVED_FROM" if status == "DERIVED" else "CONSUMED", "basis": "Declared saved-evidence dependency; not an execution read log"})
        for aid in outputs:
            if status in {"COMPOSITE", "DERIVED"} and artifacts.records[aid]["availability"] == "AVAILABLE":
                artifacts.records[aid]["provenance_state"] = status
            # A checkpoint's stage name does not bind its bytes to a timed execution attempt.
            lineage.append({"from": sid, "to": aid, "relation_type": "PROJECTED_FROM" if status in {"COMPOSITE", "DERIVED"} else "UNKNOWN", "basis": "Saved projection provenance" if status in {"COMPOSITE", "DERIVED"} else "Output association exists, exact producing attempt not recorded"})
    for a in stages:
        for b in stages:
            if a is not b and set(a["outputs"]) & set(b["inputs"]):
                a["downstream_stage_ids"].append(b["stage_id"])
                b["upstream_stage_ids"].append(a["stage_id"])
    artifact_rows = []
    for a in artifacts.records.values():
        a["consumer_stages"] = sorted(set(a["consumer_stages"]))
        artifact_rows.append(dict(a))
    counts = {state: sum(s["status"] == state for s in stages) for state in STATUSES}
    warnings = ["Artifact presence and historical job 'done' status do not prove execution in this snapshot.",
                "Unbound producing attempts and model/tool identities remain UNKNOWN; no analysis was run."]
    warnings += [f"{a['artifact_id']}: {a['hash_verification']}" for a in artifact_rows if a["availability"] != "AVAILABLE"]
    manifest = {"run_identity": identity, "stage_records": stages,
                "artifact_records": sorted(artifact_rows, key=lambda a: a["artifact_id"]),
                "lineage_edges": sorted({(e["from"], e["to"], e["relation_type"], e.get("basis", "")): e for e in lineage}.values(), key=lambda e: (e["from"], e["to"], e["relation_type"])),
                "execution_summary": {"actually_executed_stage_count": counts["EXECUTED"], "cached_stage_count": counts["CACHED"],
                "derived_stage_count": counts["DERIVED"], "composite_stage_count": counts["COMPOSITE"],
                "not_run_stage_count": counts["NOT_RUN"], "unknown_stage_count": counts["UNKNOWN"],
                "missing_runtime_count": sum(s["runtime_ms"] is None for s in stages),
                "telemetry_completeness": "COMPLETE" if stages and bound_dispositions == len(stages) else "PARTIAL" if bound_dispositions else "UNKNOWN", "warnings": warnings}}
    manifest["manifest_id"] = "manifest_" + digest(manifest)
    validate_manifest(manifest)
    return manifest


def export_reference(baseline: dict, registry_root: Path, *, canonical_path: Path | None = None) -> dict:
    store = SavedArtifacts(registry_root)
    ids = {key: store.add(ref, immutable=True) for key, ref in sorted(baseline.get("artifacts", {}).items())}
    media = store.add(baseline.get("media"), kind="reference_media", immutable=True)
    result = store.data(ids.get("result", ""))
    provenance = result.get("provenance") or {}
    reused = provenance.get("cache_reused") or {}
    inputs = {key: store.add(ref, kind=key, immutable=True) for key, ref in sorted((provenance.get("input_refs") or {}).items())}
    specs = [{"stage_id": "media", "stage_category": "asset", "inputs": [media], "cache_evidence": "Frozen baseline reuses saved media identity" if store.records[media]["availability"] == "AVAILABLE" else None}]
    for name, aid in inputs.items():
        if name == "transcript" and inputs.get("asr") == aid:
            continue
        if ids.get(name) == aid:
            continue
        data = store.data(aid)
        specs.append({"stage_id": "input_" + name, "stage_name": name, "stage_category": "saved_evidence",
                      "inputs": [aid], "outputs": [], "model": data.get("model"),
                      "implementation_version": data.get("version"), "evidence_refs": [aid],
                      "cache_evidence": f"Analyzer cache_reused.{name}=true" if reused.get(name) is True else None,
                      "metadata": {"schema_version": data.get("schema_version"), "coverage": data.get("coverage")}})
    normalization = provenance.get("normalization_only") is True
    specs.append({"stage_id": "analyzer_projection", "stage_category": "projection", "inputs": sorted(set(inputs.values())),
                  "outputs": [ids["result"]] if "result" in ids else [],
                  "derivation_evidence": "Saved normalization_only=true; underlying model execution is not asserted" if normalization else None,
                  "implementation_version": provenance.get("version"), "evidence_refs": [ids["result"]] if "result" in ids else [],
                  "metadata": {"saved_processing_runtime_ms": provenance.get("total_ms"), "coverage": result.get("coverage"), "input_errors": provenance.get("input_errors"), "sampling_config": provenance.get("config")}})
    for name, aid in ids.items():
        if name == "result":
            continue
        data = store.data(aid)
        p = data.get("provenance") or {}
        declared = p.get("artifact_refs") or p.get("input_refs") or {}
        components = [store.add(ref, kind=key, immutable=True) for key, ref in sorted(declared.items()) if isinstance(ref, (str, dict))]
        specs.append({"stage_id": "frozen_" + name, "stage_name": name, "stage_category": "projection" if name in {"dna", "timeline", "operations"} else "source_evidence",
                      "inputs": sorted(set(components or [aid])), "outputs": [aid] if components else [],
                      "composition_evidence": "Saved ReferenceDNA provenance declares component artifact references" if name == "dna" and len(set(components)) > 1 else None,
                      "cache_evidence": "Frozen baseline references this saved artifact", "implementation_version": p.get("analyzer_version") or data.get("analyzer_version"),
                      "evidence_refs": [aid], "metadata": {"schema_version": data.get("schema_version"), **{k: data[k] for k in ["verdict", "confidence", "confidence_basis", "source_id"] if k in data}},
                      "uncertainty": ["Saved source alignment does not establish regional visual origin."] if name == "source_match" else []})
    canonical = store.add(path=canonical_path, kind="canonical_editing_timeline_v1", immutable=True) if canonical_path else None
    c = store.data(canonical) if canonical else {}
    if canonical:
        dependencies = [canonical]
        cp = c.get("provenance") or {}
        expected_content = cp.get("frozen_result_sha256")
        baseline_content = json_content_digest(result) if result else None
        content_matches = expected_content == baseline_content if expected_content and baseline_content else None
        if expected_content:
            dependencies.append(ids["result"] if content_matches else store.add(
                {"uri": "json-content-sha256:" + expected_content}, kind="unresolved_canonical_json_input"))
        review_ids = cp.get("human_constraint_review_ids") or []
        if review_ids:
            dependencies.append(store.add(path=registry_root / "multimodal_observation_reviews_v1.jsonl", kind="review_ledger_snapshot", immutable=True))
        specs.append({"stage_id": "canonical", "stage_category": "saved_projection", "inputs": dependencies,
                      "cache_evidence": "Existing canonical timeline supplied to the shadow snapshot" if c else None,
                      "implementation_version": c.get("version"), "evidence_refs": [canonical],
                      "metadata": {"human_review_ids": review_ids, "authority": "HUMAN_CONSTRAINED" if review_ids else "DERIVED_OR_UNKNOWN", "canonical_input_json_content_sha256": expected_content,
                                   "baseline_json_content_sha256": baseline_content, "baseline_byte_sha256": baseline.get("artifacts", {}).get("result", {}).get("sha256"),
                                   "frozen_baseline_result_matches": content_matches},
                      "notes": ["Canonical provenance hashes compact JSON; frozen artifact hashes stored bytes. No new canonical projection is computed."]})
    match = store.data(ids.get("source_match", ""))
    dna_identity = store.data(ids.get("dna", "")).get("identity") or {}
    return build_manifest({"snapshot_kind": "COMPOSITE_EVIDENCE_SNAPSHOT", "project": baseline.get("population"),
                           "collection_id": baseline.get("collection_id"), "asset_id": baseline.get("reference_id"),
                           "baseline_id": baseline.get("baseline_id"), "media_identity": baseline.get("media"),
                           "source_identity": match.get("source_id") or dna_identity.get("source_id"),
                           "source_identity_state": match.get("identity_state") or dna_identity.get("identity_state"),
                           "source_identity_scope": "Saved match identity or baseline-scoped DNA alias; not regional pixel identity",
                           "analyzer_version": provenance.get("version"),
                           "canonical_version": c.get("version"), "time_domains": ["reference_milliseconds", "source_milliseconds_when_alignment_recorded"]}, specs, store)


def export_create(job_dir: Path) -> dict:
    job_dir = Path(job_dir)
    store = SavedArtifacts()
    checkpoints = {}
    for path in sorted(job_dir.glob("*.json")):
        body = read_json(path)
        if isinstance(body.get("stage"), str) and isinstance(body.get("data"), dict):
            checkpoints[body["stage"]] = store.add(path=path, kind="stage_checkpoint", immutable=True)
    timing_id = store.add(path=job_dir / "clipping_timing_v1.json", kind="saved_clipping_timing", immutable=True)
    timing = store.data(timing_id)
    run_id = "recorded_timing_" + store.records[timing_id]["sha256"] if timing else "job_snapshot_" + digest({"job": job_dir.name, "artifacts": sorted(store.records)})[:24]
    hits, misses = set(timing.get("cache_hits", [])), set(timing.get("cache_misses", []))
    durations = timing.get("stage_ms") or {}
    specs = []
    for sid in sorted(set(checkpoints) | hits | misses | set(durations)):
        aid = checkpoints.get(sid)
        data = store.data(aid) if aid else {}
        rec = {"run_id": run_id, "stage_id": sid, "evidence_refs": [timing_id]}
        if sid in hits and sid not in misses and sid not in durations:
            rec["status"] = "CACHED"
        elif sid in misses and sid not in hits and sid in durations:
            rec.update(status="EXECUTED", runtime_ms=durations[sid])
        else:
            rec["status"] = "UNKNOWN"
        specs.append({"stage_id": sid, "stage_category": "create_stage", "outputs": [aid] if aid else [],
                      "execution_record": rec, "evidence_refs": [timing_id],
                      "metadata": {"checkpoint_schema_version": store.payloads.get(aid, {}).get("schema_version"), "checkpoint_created_at": store.payloads.get(aid, {}).get("created_at"),
                                   "saved_checkpoint_model": data.get("model"), "model_execution_binding": "UNKNOWN", "checkpoint_attempt_binding": "UNKNOWN"},
                      "uncertainty": ["Timing proves only the saved timing invocation; checkpoint bytes have no matching attempt ID.", "Absolute stage start/end timestamps are not recorded in this timing snapshot."]})
    render = store.data(checkpoints.get("render", ""))
    links = []
    timeline_ids = []
    for output in render.get("outputs") or []:
        if not output.get("edit_timeline"):
            continue
        path = Path(output["edit_timeline"])
        if not path.is_absolute():
            path = job_dir / path
        aid = store.add(path=path, kind="executable_edit_timeline", immutable=True)
        timeline_ids.append(aid)
        links.append({"from": aid, "to": "render", "relation_type": "UNKNOWN", "basis": "Render output explicitly links EditTimeline; exact per-attempt consumption is not logged"})
    if timeline_ids:
        specs.append({"stage_id": "edit_timeline", "stage_category": "executable_contract_view", "inputs": timeline_ids,
                      "cache_evidence": "Saved render checkpoint explicitly references existing EditTimeline artifacts"
                      if any(store.records[a]["availability"] == "AVAILABLE" for a in timeline_ids) else None,
                      "metadata": {"artifact_count": len(timeline_ids)},
                      "notes": ["One contract view, not one executed stage per clip. Executable CREATE contract is separate from descriptive canonical analysis."]})
    ingest = store.data(checkpoints.get("ingest", ""))
    return build_manifest({"run_id": run_id, "recorded_run_id": None, "snapshot_kind": "RECORDED_TIMING_WITH_CHECKPOINT_SNAPSHOT" if timing else "SAVED_JOB_SNAPSHOT",
                           "project": "CREATE", "asset_id": job_dir.name, "media_identity": {"path": ingest.get("media_path"), "sha256": None},
                           "time_domains": ["source_seconds", "edit_timeline_milliseconds"], "execution_evidence": timing_id}, specs, store, links)


def validate_manifest(manifest: dict) -> None:
    stages, artifacts = manifest["stage_records"], manifest["artifact_records"]
    sids = {s["stage_id"] for s in stages}
    aids = {a["artifact_id"] for a in artifacts}
    if len(sids) != len(stages) or len(aids) != len(artifacts) or sids & aids:
        raise ValueError("Duplicate record identity")
    for s in stages:
        if s["status"] not in STATUSES or not set(s["artifact_references"]) <= aids:
            raise ValueError("Invalid stage state or artifact reference")
        if s["status"] == "EXECUTED" and (s["runtime_ms"] is None or not s["evidence_references"]):
            raise ValueError("Execution requires bound saved telemetry")
        if not set(s["upstream_stage_ids"] + s["downstream_stage_ids"]) <= sids:
            raise ValueError("Invalid neighboring stage reference")
    for a in artifacts:
        if not set(a["consumer_stages"]) <= sids or a["producer_stage"] is not None and a["producer_stage"] not in sids:
            raise ValueError("Invalid artifact stage reference")
    for e in manifest["lineage_edges"]:
        if e["from"] not in sids | aids or e["to"] not in sids | aids or e["relation_type"] not in RELATIONS:
            raise ValueError("Invalid lineage edge")
    body = {k: v for k, v in manifest.items() if k != "manifest_id"}
    if manifest["manifest_id"] != "manifest_" + digest(body):
        raise ValueError("Manifest integrity mismatch")


def write_manifest(manifest: dict, directory: Path) -> Path:
    """Atomically create a content-addressed shadow output; never replace existing bytes."""
    validate_manifest(manifest)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / (manifest["manifest_id"] + ".json")
    data = canonical_bytes(manifest)
    fd, temporary = tempfile.mkstemp(prefix=".manifest-", dir=directory)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, target)
        except FileExistsError:
            if target.read_bytes() != data:
                raise ValueError("Refusing to overwrite an existing manifest")
    finally:
        Path(temporary).unlink(missing_ok=True)
    return target


def system_lab_states(manifest: dict) -> dict:
    """Opt-in adapter; existing System Lab views and node mappings are unchanged."""
    validate_manifest(manifest)
    return {s["stage_id"]: {"status": s["status"], "runtime_ms": s["runtime_ms"],
                           "runtime_label": f"{s['runtime_ms'] / 1000:.3f}s" if s["runtime_ms"] is not None else "No recorded runtime",
                           "manifest_id": manifest["manifest_id"]} for s in manifest["stage_records"]}
