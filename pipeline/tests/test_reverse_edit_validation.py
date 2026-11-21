"""Controlled validation infrastructure; tiny synthetic media only."""

from __future__ import annotations

import json
import wave

import numpy as np
import pytest

from ideogen_pipeline.reverse_edit import AssetSignature, analyze, load_analysis, validate, with_human_correction
from ideogen_pipeline.reverse_edit.compare import main, run_compare
from ideogen_pipeline.reverse_edit.preparation import SIGNATURE_ARTIFACT_VERSION, prepare_asset
from ideogen_pipeline.reverse_edit.signatures import audio_features


def _wav(path, frequencies):
    t = np.arange(2000) / 8000
    samples = np.concatenate([.5 * np.sin(2 * np.pi * frequency * t) for frequency in frequencies])
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(8000)
        file.writeframes((samples * 32767).astype("<i2").tobytes())


@pytest.fixture
def pair(tmp_path):
    frequencies = [120, 170, 240, 320, 440, 580, 750, 980, 1270, 1680, 2200, 2900]
    source, short = tmp_path / "source.wav", tmp_path / "short.wav"
    _wav(source, frequencies)
    _wav(short, frequencies[2:6] + frequencies[8:12])
    return source, short


def test_persistent_signature_round_trip_and_cache_reuse(tmp_path, pair, monkeypatch):
    source, _ = pair
    prepared = prepare_asset(media_path=source, asset_id="gold-source", role="source",
                             artifact_dir=tmp_path, include_visual=False)
    assert not prepared.cache_hit
    envelope = json.loads(prepared.signature_path.read_text())
    assert envelope["schema_version"] == SIGNATURE_ARTIFACT_VERSION
    assert envelope["signature"]["asset_id"] == "gold-source"
    assert envelope["signature"]["audio_frames"]
    assert envelope["signature"]["transcript_words"] == []
    assert envelope["signature"]["speaker_embedding_ref"] is None
    assert envelope["evidence_availability"]["asr"] is False
    assert "media_fingerprint" in envelope["signature"]["provenance"]
    monkeypatch.setattr("ideogen_pipeline.reverse_edit.signatures.audio_features",
                        lambda path: (_ for _ in ()).throw(AssertionError("cache was not reused")))
    cached = prepare_asset(media_path=source, asset_id="gold-source", role="source",
                           artifact_dir=tmp_path, include_visual=False)
    assert cached.cache_hit
    assert cached.signature.to_dict() == prepared.signature.to_dict()


def test_changed_source_creates_new_signature_artifact(tmp_path, pair):
    source, _ = pair
    first = prepare_asset(media_path=source, asset_id="same-id", role="source",
                          artifact_dir=tmp_path, include_visual=False)
    _wav(source, [350, 450, 550, 650])
    second = prepare_asset(media_path=source, asset_id="same-id", role="source",
                           artifact_dir=tmp_path, include_visual=False)
    assert second.signature_path != first.signature_path
    assert first.signature_path.exists()  # prior run remains recoverable
    assert not second.cache_hit


def test_streaming_reader_never_requests_full_pcm(monkeypatch, tmp_path):
    import ideogen_pipeline.reverse_edit.signatures as signatures

    frame = np.full(2000, .1, dtype="<f4").tobytes()
    requested = []

    class Stream:
        remaining = 80

        def read(self, amount):
            requested.append(amount)
            if self.remaining:
                self.remaining -= 1
                return frame
            return b""

        def close(self):
            pass

    class Process:
        def __init__(self, *args, **kwargs):
            assert kwargs["stderr"] is signatures.subprocess.DEVNULL
            self.stdout = Stream()

        def wait(self):
            return 0

        def poll(self):
            return 0

    monkeypatch.setattr(signatures.subprocess, "Popen", Process)
    result = audio_features(tmp_path / "unused.mp4")
    assert len(result) == 80
    assert max(requested) == 8000
    assert len(set(requested)) == 1


def test_compare_runner_tiny_media_and_diagnostics(tmp_path, pair, capsys):
    source, short = pair
    output = tmp_path / "first" / "reverse_edit_analysis_v1.json"
    summary = run_compare(source_path=source, short_path=short, output_path=output,
                          source_id="source-a", short_id="short-a")
    assert output.exists()
    assert summary["source_resolution"] == "exact_source"
    assert summary["aligned_coverage_percent"] >= 75
    assert summary["keep_spans"] == 2
    assert summary["move_spans"] == 0
    assert summary["removed_range_candidates"] == 1
    assert "audio_spectral_match" in summary["evidence_types"]
    document = load_analysis(output)
    diagnostics = document["diagnostics"]
    assert diagnostics["aligned_coverage_percent"] == summary["aligned_coverage_percent"]
    assert diagnostics["per_evidence_similarity"][0]["similarity"] is not None
    assert any(gap["kind"] == "internal_unmatched" for gap in diagnostics["unmatched_source_gaps"])
    assert document["preparation"]["missing_evidence"]["short_asr"] is True
    second = run_compare(source_path=source, short_path=short,
                         output_path=tmp_path / "first" / "second.json",
                         source_id="source-a", short_id="short-a")
    assert second["source_signature_cache_hit"] and second["short_signature_cache_hit"]
    assert second["short_observations_cache_hit"]
    assert main(["--source", str(source), "--short", str(short),
                 "--output", str(tmp_path / "first" / "third.json"),
                 "--source-id", "source-a", "--short-id", "short-a"]) == 0
    assert json.loads(capsys.readouterr().out)["aligned_coverage_percent"] >= 75


def test_human_correction_hooks_do_not_rewrite_machine_finding(tmp_path, pair):
    source, short = pair
    summary = run_compare(source_path=source, short_path=short,
                          output_path=tmp_path / "reverse_edit_analysis_v1.json")
    document = load_analysis(summary["output"])
    original = document["alignment"][0]["decision"]
    corrected = with_human_correction(document, target_kind="edit_label",
                                       target_id=document["alignment"][0]["id"],
                                       field="decision", value="CUT", reviewer_id="reviewer-1",
                                       note="Manual review of source frames")
    validate(corrected)
    assert corrected["alignment"][0]["decision"] == original
    assert corrected["human_corrections"][0]["value"] == "CUT"
    assert corrected["human_corrections"][0]["id"] in corrected["identities"]["human_correction_ids"]
    source_review = with_human_correction(document, target_kind="source_identity",
                                          target_id=document["source_resolution"]["id"],
                                          field="source_id", value="corrected-source", reviewer_id="reviewer-1",
                                          note="Reviewed source identity")
    assert source_review["source_resolution"]["source_id"] == document["source_resolution"]["source_id"]
    span_review = with_human_correction(document, target_kind="alignment_span",
                                        target_id=document["alignment"][0]["id"],
                                        field="source_start_ms", value=500, reviewer_id="reviewer-1",
                                        note="Frame-level manual check")
    assert span_review["human_corrections"][0]["value"] == 500
    with pytest.raises(ValueError):
        with_human_correction(document, target_kind="alignment_span", target_id="not-real",
                              field="source_start_ms", value=0, reviewer_id="reviewer-1", note="bad target")


def test_story_role_correction_schema_is_separate_from_inference():
    segments = [{"start": 0, "end": 1.5, "text": "Why did that happen?",
                 "words": [{"word": word, "start": i * .5, "end": (i + 1) * .5}
                           for i, word in enumerate(["why", "did", "that"])]}]
    short = AssetSignature.from_asset(asset_id="story-short", duration_ms=1500,
                                      transcript_segments=segments)
    document = analyze(short=short, mode="source_unavailable", short_transcript_segments=segments)
    assert document["story"]["hook"]
    beat = document["story"]["hook"][0]
    reviewed = with_human_correction(document, target_kind="story_role", target_id=beat["id"],
                                     field="beat", value="context", reviewer_id="reviewer-2",
                                     note="Manual story review")
    validate(reviewed)
    assert reviewed["story"]["hook"][0]["id"] == beat["id"]
    assert reviewed["human_corrections"][0]["value"] == "context"


def test_low_confidence_reorder_abstains_from_move_and_cut():
    def segment(tokens, start):
        return {"start": start, "end": start + 1.5, "text": " ".join(tokens),
                "words": [{"word": word, "start": start + i * .5, "end": start + (i + 1) * .5}
                          for i, word in enumerate(tokens)]}

    source_segments = [segment(["alpha", "bravo", "charlie"], 0),
                       segment(["delta", "echo", "foxtrot"], 3)]
    short_segments = [segment(["delta", "echo", "foxtrot"], 0),
                      segment(["alpha", "bravo", "charlie"], 1.5)]
    source = AssetSignature.from_asset(asset_id="source", duration_ms=4500,
                                       transcript_segments=source_segments)
    short = AssetSignature.from_asset(asset_id="short", duration_ms=3000,
                                      transcript_segments=short_segments)
    result = analyze(short=short, mode="exact_source", source=source)
    assert "MOVE" not in [row["decision"] for row in result["alignment"]]
    assert result["removed_ranges"] == []
    assert any(item["kind"] == "reorder_below_move_confidence_threshold"
               for row in result["alignment"] for item in row["evidence"])


def test_no_source_diagnostics_remain_empty():
    document = analyze(short=AssetSignature(asset_id="short", duration_ms=1000),
                       mode="source_unavailable")
    assert document["alignment"] == document["removed_ranges"] == []
    assert document["diagnostics"]["unmatched_source_gaps"] == []
    assert document["diagnostics"]["aligned_coverage_percent"] == 0


def test_verified_job_artifacts_reuse_asr_and_embedding_reference(tmp_path, pair):
    source, _ = pair
    job = tmp_path / "job"
    job.mkdir()
    (job / "ingest.json").write_text(json.dumps({"stage": "ingest", "data": {"media_path": str(source)}}))
    (job / "asr.json").write_text(json.dumps({"stage": "asr", "data": {"segments": [
        {"start": 0, "end": .5, "text": "hello world", "words": [
            {"word": "hello", "start": 0, "end": .2}, {"word": "world", "start": .2, "end": .5}]}]}}))
    np.save(job / "diar_embeddings.npy", np.ones((2, 3)))
    prepared = prepare_asset(media_path=source, asset_id="job-source", role="source",
                             artifact_dir=job, job_dir=job, include_visual=False)
    assert prepared.signature.transcript_artifact_ref == str(job / "asr.json")
    assert prepared.signature.speaker_embedding_ref == str(job / "diar_embeddings.npy")
    assert prepared.signature.speaker_embedding is None  # no misleading pooled speaker identity
    assert [item["token"] for item in prepared.signature.transcript_words] == ["hello", "world"]
    assert prepared.signature.provenance["asr_reused"] is True


def test_mismatched_job_media_cannot_supply_wrong_asr(tmp_path, pair):
    source, short = pair
    job = tmp_path / "wrong-job"
    job.mkdir()
    (job / "ingest.json").write_text(json.dumps({"data": {"media_path": str(source)}}))
    (job / "asr.json").write_text(json.dumps({"data": {"segments": [{"text": "wrong source"}]}}))
    prepared = prepare_asset(media_path=short, asset_id="manual-short", role="short",
                             artifact_dir=tmp_path, job_dir=job, include_visual=False)
    assert prepared.signature.transcript_words == []
    assert "job_ingest_does_not_match_media; job ASR/analysis ignored" in prepared.warnings
