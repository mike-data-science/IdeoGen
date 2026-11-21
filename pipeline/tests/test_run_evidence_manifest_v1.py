"""Focused read-only provenance contract tests; no model/media execution."""
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ideogen_pipeline import run_evidence_manifest as m

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "data/dataset_registry/ideogen_dataset"
REFERENCES = ["reference_3eceb9db08d504", "reference_534fd99cbeda52", "reference_1e8df1f2ae5b6e", "manual_short_03"]
CREATE = Path("/data/ideogen/jobs/20261013-091529-77877a")


class ManifestContractTests(unittest.TestCase):
    def make(self, spec, identity=None):
        return m.build_manifest({"run_id": "run_test", **(identity or {})}, [spec], m.SavedArtifacts())

    def test_missing_execution_is_unknown_not_not_run(self):
        result = self.make({"stage_id": "asr", "metadata": {"historical_status": "done"}})
        self.assertEqual(result["stage_records"][0]["status"], "UNKNOWN")
        self.assertEqual(result["execution_summary"]["not_run_stage_count"], 0)

    def test_explicit_cache_is_not_execution_or_normal_tool_inference(self):
        stage = self.make({"stage_id": "asr", "cache_evidence": "saved explicit cache_reused.asr=true"})["stage_records"][0]
        self.assertEqual(stage["status"], "CACHED")
        self.assertIsNone(stage["runtime_ms"])
        self.assertIsNone(stage["tool"])
        self.assertIsNone(stage["implementation"])

    def test_explicit_bound_runtime_proves_execution(self):
        stage = self.make({"stage_id": "asr", "execution_record": {"run_id": "run_test", "stage_id": "asr", "status": "EXECUTED", "runtime_ms": 3900.5, "evidence_refs": ["saved_timing"]}})["stage_records"][0]
        self.assertEqual(stage["status"], "EXECUTED")
        self.assertEqual(stage["runtime_ms"], 3900.5)
        self.assertIsNone(stage["started_at"])

    def test_unbound_runtime_does_not_prove_this_execution(self):
        for run_id, stage_id in [("old_run", "asr"), ("run_test", "other_stage")]:
            stage = self.make({"stage_id": "asr", "execution_record": {"run_id": run_id, "stage_id": stage_id, "status": "EXECUTED", "runtime_ms": 5, "evidence_refs": ["row"]}})["stage_records"][0]
            self.assertEqual(stage["status"], "UNKNOWN")
            self.assertIsNone(stage["runtime_ms"])

    def test_invalid_runtime_never_becomes_execution(self):
        for value in [-1, True, float("nan"), "3"]:
            stage = self.make({"stage_id": "asr", "execution_record": {"run_id": "run_test", "stage_id": "asr", "status": "EXECUTED", "runtime_ms": value, "evidence_refs": ["row"]}})["stage_records"][0]
            self.assertEqual(stage["status"], "UNKNOWN")

    def test_derived_and_composite_are_not_model_execution(self):
        for key, expected in [("derivation_evidence", "DERIVED"), ("composition_evidence", "COMPOSITE")]:
            result = self.make({"stage_id": "projection", key: "saved provenance explicitly records this"})
            self.assertEqual(result["stage_records"][0]["status"], expected)
            self.assertEqual(result["execution_summary"]["actually_executed_stage_count"], 0)

    def test_not_run_requires_explicit_run_bound_evidence(self):
        spec = {"stage_id": "vision", "execution_record": {"run_id": "run_test", "stage_id": "vision", "status": "NOT_RUN", "evidence_refs": ["explicit_skip"]}}
        self.assertEqual(self.make(spec)["stage_records"][0]["status"], "NOT_RUN")
        spec["execution_record"]["evidence_refs"] = []
        self.assertEqual(self.make(spec)["stage_records"][0]["status"], "UNKNOWN")

    def test_explicit_cache_disposition_is_known_without_inventing_runtime(self):
        result = self.make({"stage_id": "asr", "execution_record": {"run_id": "run_test", "stage_id": "asr", "status": "CACHED", "evidence_refs": ["timing_cache_hits"]}})
        self.assertEqual(result["execution_summary"]["telemetry_completeness"], "COMPLETE")
        self.assertEqual(result["execution_summary"]["actually_executed_stage_count"], 0)
        self.assertIsNone(result["stage_records"][0]["runtime_ms"])

    def test_missing_artifact_is_explicit_and_does_not_crash(self):
        store = m.SavedArtifacts()
        aid = store.add(path=Path("/no/such/saved_artifact.json"), kind="canonical")
        manifest = m.build_manifest({}, [{"stage_id": "canonical", "inputs": [aid]}], store)
        record = manifest["artifact_records"][0]
        self.assertEqual(record["availability"], "UNAVAILABLE")
        self.assertIsNone(record["sha256"])
        self.assertFalse(record["immutable_snapshot"])
        self.assertTrue(manifest["execution_summary"]["warnings"])

    def test_hash_mismatch_not_accepted_and_hash_path_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); expected = "a" * 64
            p = root / "objects" / expected[:2] / expected;p.parent.mkdir(parents=True);p.write_text('{"wrong": true}')
            store = m.SavedArtifacts(root);aid = store.add(expected)
            self.assertEqual(store.records[aid]["hash_verification"], "HASH_MISMATCH")
            self.assertEqual(store.records[aid]["availability"], "UNAVAILABLE")
            with self.assertRaises(ValueError):store.add({"sha256": "../../secret"})
            with self.assertRaises(ValueError):store.add({"sha256": expected, "uri": "artifact:sha256:" + "b" * 64})

    def test_deterministic_and_atomic_create_only(self):
        first = self.make({"stage_id": "asr"}); second = self.make({"stage_id": "asr"})
        self.assertEqual(m.canonical_bytes(first), m.canonical_bytes(second))
        with tempfile.TemporaryDirectory() as directory:
            p = m.write_manifest(first, Path(directory))
            self.assertEqual(p, m.write_manifest(second, Path(directory)))
            p.write_text("tampered")
            with self.assertRaises(ValueError):m.write_manifest(first, Path(directory))
            self.assertEqual(p.read_text(), "tampered")

    def test_lineage_has_valid_record_references_and_does_not_invent_producer(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "artifact.json";p.write_text('{}')
            store = m.SavedArtifacts();aid = store.add(path=p)
            manifest = m.build_manifest({}, [{"stage_id": "asr", "inputs": [aid], "outputs": [aid]}], store)
            self.assertIsNone(manifest["artifact_records"][0]["producer_stage"])
            self.assertIn("UNKNOWN", {e["relation_type"] for e in manifest["lineage_edges"]})
            bad = deepcopy(manifest);bad["lineage_edges"][0]["to"] = "missing"
            with self.assertRaises(ValueError):m.validate_manifest(bad)

    def test_system_lab_adapter_uses_manifest_truth(self):
        result = self.make({"stage_id": "asr", "cache_evidence": "recorded reuse"})
        state = m.system_lab_states(result)["asr"]
        self.assertEqual(state["status"], "CACHED")
        self.assertEqual(state["runtime_label"], "No recorded runtime")

    def test_no_models_pipeline_execution_or_media_tools_imported(self):
        tree = ast.parse(Path(m.__file__).read_text())
        imports = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)] + [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
        self.assertFalse(any(name.startswith(("torch", "cv2", "whisper", "transformers", "ideogen_pipeline", "subprocess", "sqlite3")) for name in imports))

    def test_create_cache_and_execution_are_bound_only_to_timing_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)
            for stage in ["asr", "render", "events"]:
                (p / (stage + ".json")).write_text(json.dumps({"stage": stage, "schema_version": 1, "data": {}}))
            (p / "clipping_timing_v1.json").write_text(json.dumps({"cache_hits": ["asr"], "cache_misses": ["render"], "stage_ms": {"render": 3910}}))
            result = m.export_create(p);states = m.system_lab_states(result)
            self.assertEqual(states["asr"]["status"], "CACHED")
            self.assertEqual(states["render"]["status"], "EXECUTED")
            self.assertEqual(states["events"]["status"], "UNKNOWN")
            self.assertEqual(result["execution_summary"]["actually_executed_stage_count"], 1)
            self.assertFalse(any(e["relation_type"] == "PRODUCED" for e in result["lineage_edges"]))

    def test_canonical_input_does_not_get_replaced_by_unrelated_frozen_baseline(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); reg = root / "registry"
            def blob(value):
                raw = json.dumps(value).encode();h = hashlib.sha256(raw).hexdigest();p = reg / "objects" / h[:2] / h;p.parent.mkdir(parents=True, exist_ok=True);p.write_bytes(raw);return {"sha256": h}
            base = blob({"provenance": {"normalization_only": True}}); actual = blob({"different": "canonical input"})
            c = root / "canonical.json";c.write_text(json.dumps({"version": "canonical_editing_timeline_v1.1", "provenance": {"frozen_result_sha256": actual["sha256"]}}))
            manifest = m.export_reference({"reference_id": "example", "artifacts": {"result": base}}, reg, canonical_path=c)
            stage = next(s for s in manifest["stage_records"] if s["stage_id"] == "canonical")
            self.assertFalse(stage["metadata"]["frozen_baseline_result_matches"])
            self.assertTrue(any(a["reference"] == "json-content-sha256:" + actual["sha256"] for a in manifest["artifact_records"]))
            self.assertNotIn("artifact_" + base["sha256"], stage["inputs"])

    def test_json_content_hash_and_file_byte_hash_are_distinct_but_same_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory);reg = root / "registry"
            value = {"provenance": {"normalization_only": True}, "example": 1}
            raw = json.dumps(value, indent=4).encode();h = hashlib.sha256(raw).hexdigest()
            p = reg / "objects" / h[:2] / h;p.parent.mkdir(parents=True);p.write_bytes(raw)
            c = root / "canonical.json";content_hash = m.json_content_digest(value)
            self.assertNotEqual(h, content_hash)
            c.write_text(json.dumps({"provenance": {"frozen_result_sha256": content_hash}}))
            manifest = m.export_reference({"reference_id": "example", "artifacts": {"result": {"sha256": h}}}, reg, canonical_path=c)
            stage = next(s for s in manifest["stage_records"] if s["stage_id"] == "canonical")
            self.assertTrue(stage["metadata"]["frozen_baseline_result_matches"])
            self.assertIn("artifact_" + h, stage["inputs"])
            self.assertFalse(any(a["reference"] == "artifact:sha256:" + content_hash for a in manifest["artifact_records"]))


class SavedFixtureSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        baselines = {b["reference_id"]: b for b in m.read_rows(REGISTRY / "calibration_baselines_v1.jsonl")}
        if not all(r in baselines for r in REFERENCES) or not CREATE.is_dir():
            raise unittest.SkipTest("Representative real cached artifacts are not available in this checkout")
        cls.baselines = baselines

    def test_four_real_references_and_create_contract(self):
        schema = json.loads((Path(m.__file__).with_name("run_evidence_manifest_v1.schema.json")).read_text())
        for rid in REFERENCES:
            with self.subTest(reference=rid):
                first = m.export_reference(self.baselines[rid], REGISTRY, canonical_path=ROOT / "artifacts/human_validation_calibration_v1" / (rid + ".timeline_v1_1.json"))
                second = m.export_reference(self.baselines[rid], REGISTRY, canonical_path=ROOT / "artifacts/human_validation_calibration_v1" / (rid + ".timeline_v1_1.json"))
                m.validate_manifest(first)
                self.assertEqual(set(first), set(schema["required"]))
                for stage in first["stage_records"]:
                    self.assertEqual(set(stage), set(schema["properties"]["stage_records"]["items"]["required"]))
                self.assertEqual(first, second)
                self.assertEqual(first["execution_summary"]["actually_executed_stage_count"], 0)
                self.assertEqual(first["run_identity"]["snapshot_kind"], "COMPOSITE_EVIDENCE_SNAPSHOT")
                self.assertTrue(any(s["stage_id"] == "canonical" for s in first["stage_records"]))
        create = m.export_create(CREATE)
        m.validate_manifest(create)
        self.assertGreater(create["execution_summary"]["actually_executed_stage_count"], 0)
        self.assertTrue(any(a["artifact_type"] == "executable_edit_timeline" for a in create["artifact_records"]))
        self.assertTrue(all(s["metadata"].get("checkpoint_attempt_binding") == "UNKNOWN" for s in create["stage_records"] if s["stage_category"] == "create_stage"))

    def test_export_does_not_write_reviews_or_analysis(self):
        review = REGISTRY / "multimodal_observation_reviews_v1.jsonl"
        before = hashlib.sha256(review.read_bytes()).hexdigest()
        with patch.object(m.os, "link", side_effect=AssertionError("export must not write")), patch.object(m.tempfile, "mkstemp", side_effect=AssertionError("export must not create files")):
            m.export_reference(self.baselines[REFERENCES[0]], REGISTRY)
            m.export_create(CREATE)
        self.assertEqual(before, hashlib.sha256(review.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
