"""Append-only JSONL registry with hash-addressed media references."""

from __future__ import annotations

from datetime import datetime, timezone
from ideogen_pipeline.file_locks import acquire_file_lock
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from ..file_hash import sha256_file

from .contracts import (ArtifactRef, HumanEditLog, HumanLabelRecord, PerformanceRecord, Preference, RepairRequest,
                        ShortRecord, SourceRecord, TrainingExample)
from .calibration_contracts import CalibrationBaseline, MultimodalObservationReviewV1, EditingProfileRecord, LearnedStyleRecord, LearnedStyleCatalogRecord

from .media_knowledge_contracts import MediaKnowledgeRecord

COLLECTIONS = {
    "media_knowledge": ("media_knowledge_v1.jsonl", "record_id", MediaKnowledgeRecord),
    "learned_styles": ("learned_styles_v1.jsonl", "template_id", LearnedStyleRecord),
    "learned_style_catalogs": ("learned_style_catalogs_v1.jsonl", "catalog_id", LearnedStyleCatalogRecord),
    "calibration_baselines": ("calibration_baselines_v1.jsonl", "baseline_id", CalibrationBaseline),
    "observation_reviews": ("multimodal_observation_reviews_v1.jsonl", "review_id", MultimodalObservationReviewV1),
    "editing_profiles": ("editing_profiles_v1.jsonl", "profile_id", EditingProfileRecord),
    "sources": ("sources_v1.jsonl", "source_id", SourceRecord),
    "shorts": ("shorts_v1.jsonl", "short_id", ShortRecord),
    "examples": ("training_examples_v1.jsonl", "example_id", TrainingExample),
    "preferences": ("preferences_v1.jsonl", "preference_id", Preference),
    "human_edits": ("human_edits_v1.jsonl", "edit_log_id", HumanEditLog),
    "human_labels": ("human_labels_v1.jsonl", "label_id", HumanLabelRecord),
    "performance": ("performance_v1.jsonl", "performance_id", PerformanceRecord),
    "repair_requests": ("repair_requests_v1.jsonl", "repair_record_id", RepairRequest),
}




def artifact_ref(path: str | Path, kind: str, *, object_uri: str | None = None) -> ArtifactRef:
    digest = sha256_file(path)
    return ArtifactRef(uri=f"artifact:sha256:{digest}", sha256=digest, kind=kind, object_uri=object_uri)


def verify_local_artifact(reference: ArtifactRef, path: str | Path) -> bool:
    """Verify bytes after cache restore; never trust a location or filename."""
    if not Path(path).is_file() or sha256_file(path) != reference.sha256:
        raise ValueError(f"artifact hash mismatch or missing: {reference.uri}")
    return True


def _json(value: dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class DatasetRegistry:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def path(self, collection: str) -> Path:
        if collection not in COLLECTIONS: raise ValueError("unknown dataset collection")
        return self.root / COLLECTIONS[collection][0]

    def register_local_asset(self, reference: ArtifactRef, path: str | Path) -> None:
        """Cache-only locator. Portable rows never depend on this VM path."""
        local = Path(path).resolve()
        verify_local_artifact(reference, local)
        index = self.root / "local_cache_index_v1.jsonl"
        row = {"uri": reference.uri, "local_path": str(local)}
        with index.open("a+", encoding="utf-8") as stream:
            acquire_file_lock(stream)
            stream.seek(0)
            existing = [json.loads(line) for line in stream if line.strip()]
            if row in existing: return
            stream.seek(0, os.SEEK_END)
            stream.write(_json(row) + "\n")
            stream.flush(); os.fsync(stream.fileno())

    def resolve_local_asset(self, reference: ArtifactRef) -> Path:
        index = self.root / "local_cache_index_v1.jsonl"
        if not index.is_file(): raise FileNotFoundError("local asset cache index unavailable")
        for row in reversed([json.loads(line) for line in index.read_text().splitlines() if line.strip()]):
            if row["uri"] != reference.uri: continue
            path = Path(row["local_path"])
            try:
                verify_local_artifact(reference, path)
            except ValueError:
                continue
            return path
        raise FileNotFoundError(f"no verified local copy for {reference.uri}")

    def read(self, collection: str) -> list[dict]:
        path = self.path(collection)
        if not path.exists(): return []
        values = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        cls = COLLECTIONS[collection][2]
        for item in values: cls.from_dict(item)
        return values

    def append(self, collection: str, record: Any) -> None:
        file_name, id_field, cls = COLLECTIONS[collection]
        if not isinstance(record, cls): raise TypeError(f"{collection} requires {cls.__name__}")
        item = record.to_dict()
        path = self.root / file_name
        with path.open("a+", encoding="utf-8") as stream:
            acquire_file_lock(stream)
            stream.seek(0)
            existing = [json.loads(line) for line in stream if line.strip()]
            if any(row[id_field] == item[id_field] for row in existing):
                raise ValueError(f"duplicate {collection} id: {item[id_field]}")
            if collection in {"sources", "shorts"} and any(
                    row["media"]["sha256"] == item["media"]["sha256"] for row in existing):
                raise ValueError(f"duplicate {collection} media sha256")
            if collection == "shorts" and item["source_id"] is not None:
                if item["source_id"] not in {row["source_id"] for row in self.read("sources")}:
                    raise ValueError("short references missing source")
            if collection == "examples":
                if item["source_id"] not in {row["source_id"] for row in self.read("sources")}:
                    raise ValueError("example references missing source")
                matching = [row for row in self.read("shorts") if row["short_id"] == item["short_id"]]
                if len(matching) != 1 or matching[0]["source_id"] != item["source_id"]:
                    raise ValueError("example references missing or mismatched short")
            if collection == "preferences":
                ids = {row["short_id"] for row in self.read("shorts")}
                if {item["short_a_id"], item["short_b_id"]} - ids:
                    raise ValueError("preference references missing short")
            if collection in {"human_edits", "human_labels", "performance"}:
                if item["short_id"] not in {row["short_id"] for row in self.read("shorts")}:
                    raise ValueError(f"{collection} references missing short")
            if collection == "repair_requests":
                from .repair import validate_repair_append
                validate_repair_append(self, item, existing)
            if collection == "observation_reviews":
                from ..video_intelligence.calibration import validate_review
                validate_review(self, item)
            stream.seek(0, os.SEEK_END)
            stream.write(_json(item) + "\n")
            stream.flush(); os.fsync(stream.fileno())

    def summary(self) -> dict:
        sources, shorts, examples = self.read("sources"), self.read("shorts"), self.read("examples")
        preferences, edits, labels, performance = (self.read("preferences"), self.read("human_edits"),
                                                  self.read("human_labels"), self.read("performance"))
        repairs = self.read("repair_requests")
        from .repair import current_requests
        repair_count = len(current_requests(repairs))
        return {
            "repair_requests": repair_count, "repair_records": len(repairs),
            "schema_version": "dataset_summary_v1", "sources": len(sources), "shorts": len(shorts),
            "training_examples": len(examples),
            "aligned_examples": sum(e["source_alignment"]["status"] in {"aligned", "known_generation"} for e in examples),
            "reverse_edit_aligned_examples": sum(e["source_alignment"]["method"] == "reverse_edit" for e in examples),
            "human_labels": len(labels) + sum(len(e["human_labels"]) for e in examples),
            "preference_pairs": len(preferences), "human_edit_logs": len(edits), "performance_records": len(performance),
            "visual_dna_examples": sum(bool(e["visual_dna"]["framing"] or e["visual_dna"]["motion"] or e["visual_dna"]["cuts"]) for e in examples),
            "visual_graphics_examples": sum(bool(e["visual_dna"]["graphics"] or e["visual_dna"]["broll"]) for e in examples),
            "audio_dna_examples": sum(bool(e["audio_dna"]["speech"] or e["audio_dna"]["music"] or e["audio_dna"]["sfx"]) for e in examples),
            "audio_music_sfx_examples": sum(bool(e["audio_dna"]["music"] or e["audio_dna"]["sfx"]) for e in examples),
            "verified_removed_examples": sum(any(g["classification"] == "verified_removed_gap"
                                                  for g in e["source_alignment"]["gaps"]) for e in examples),
            "origins": {origin: sum(s["origin"] == origin for s in shorts) for origin in sorted({s["origin"] for s in shorts})},
            "unresolved_fields": ["independent short-to-source reverse alignment for generated render",
                                  "verified gap labels from Reverse Edit", "human verdict on current repaired recut",
                                  "caption accuracy by listening", "music/SFX classification", "posted performance"],
        }

    def snapshot_manifest(self) -> dict:
        """Portable checksum inventory; durability requires external object verification."""
        collections = {}
        artifact_hashes: set[str] = set()

        def visit(value: Any) -> None:
            if isinstance(value, dict):
                if isinstance(value.get("sha256"), str) and value.get("uri", "").startswith("artifact:sha256:"):
                    artifact_hashes.add(value["sha256"])
                for child in value.values(): visit(child)
            elif isinstance(value, list):
                for child in value: visit(child)
            elif isinstance(value, str) and value.startswith("artifact:sha256:"):
                artifact_hashes.add(value.rsplit(":", 1)[-1])

        for name in COLLECTIONS:
            path = self.path(name)
            if not path.exists(): continue
            rows = self.read(name)
            collections[path.name] = {"sha256": sha256_file(path), "records": len(rows)}
            visit(rows)
        auxiliary = {}
        for name in ("splits_v1.jsonl",):
            path = self.root / name
            if path.is_file(): auxiliary[name] = {"sha256": sha256_file(path)}
        return {"schema_version": "dataset_snapshot_manifest_v1",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "collections": collections, "auxiliary_files": auxiliary,
                "artifact_sha256": sorted(artifact_hashes),
                "object_storage_verified": False,
                "backup_status": "local_only_not_durable"}


def deterministic_split(source_id: str, story_id: str | None = None, *, validation_fraction: float = .2,
                        test_fraction: float = .1) -> str:
    """Group by source identity: all stories and variants from one source stay together."""
    if not 0 <= validation_fraction < 1 or not 0 <= test_fraction < 1 or validation_fraction + test_fraction >= 1:
        raise ValueError("invalid split fractions")
    if not source_id: raise ValueError("missing source_id")
    bucket = int.from_bytes(hashlib.sha256(f"source_split_v1:{source_id}".encode()).digest()[:8], "big") / 2**64
    return "test" if bucket < test_fraction else "validation" if bucket < test_fraction + validation_fraction else "train"
