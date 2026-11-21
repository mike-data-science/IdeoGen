"""ASR-assisted matching; synthetic words/media, no model execution."""

from __future__ import annotations

import json
import wave

import numpy as np
import pytest

from ideogen_pipeline.reverse_edit import AssetSignature, analyze
from ideogen_pipeline.reverse_edit.preparation import prepare_asset


def _segments(tokens: list[str], start_ms: int = 0, step_ms: int = 320) -> list[dict]:
    return [{"start": start_ms / 1000, "end": (start_ms + len(tokens) * step_ms) / 1000,
             "text": " ".join(tokens), "words": [
                 {"word": token, "start": (start_ms + i * step_ms) / 1000,
                  "end": (start_ms + (i + 1) * step_ms) / 1000}
                 for i, token in enumerate(tokens)]}]


def _sig(asset_id: str, segments: list[dict], duration_ms: int) -> AssetSignature:
    return AssetSignature.from_asset(asset_id=asset_id, duration_ms=duration_ms,
                                     transcript_segments=segments)


def test_exact_transcript_match_and_diagnostics():
    phrase = ["astonishing", "championship", "performance", "delivered", "tonight"]
    source = _sig("source", _segments(phrase, 2000), 5000)
    short = _sig("short", _segments(phrase), 1600)
    doc = analyze(short=short, mode="exact_source", source=source)
    assert doc["alignment"][0]["source_start_ms"] == 2000
    assert doc["alignment"][0]["decision"] == "KEEP"
    assert any(e["kind"] == "asr_local_alignment" for e in doc["alignment"][0]["evidence"])
    assert doc["diagnostics"]["transcript_matched_coverage_percent"] == 100
    assert doc["diagnostics"]["strong_asr_anchor_count"] >= 2


def test_removed_filler_word_does_not_break_phrase():
    source_words = ["championship", "well", "performance", "delivered", "tonight"]
    short_words = ["championship", "performance", "delivered", "tonight"]
    doc = analyze(short=_sig("short", _segments(short_words), 1280), mode="exact_source",
                  source=_sig("source", _segments(source_words), 1600))
    assert doc["alignment"][0]["decision"] == "KEEP"
    assert doc["alignment"][0]["source_end_ms"] == 1600


def test_disjoint_ranges_concatenate_without_inventing_reason():
    a = ["opening", "statement", "revealed", "secret"]
    b = ["boxing", "coach", "explained", "strategy"]
    c = ["final", "punch", "changed", "everything"]
    source_segments = _segments(a, 0) + _segments(b, 5000) + _segments(c, 10000)
    short_segments = _segments(a, 0) + _segments(b, 1280) + _segments(c, 2560)
    doc = analyze(short=_sig("short", short_segments, 3840), mode="exact_source",
                  source=_sig("source", source_segments, 11280))
    assert len([row for row in doc["alignment"] if row["decision"] == "KEEP"]) == 3
    assert len(doc["removed_ranges"]) == 2
    assert all(item["reason_hypothesis"] is None for item in doc["removed_ranges"])


def test_reordered_source_chunks_are_move_only_when_supported():
    a = ["opening", "statement", "revealed", "secret", "detail"]
    b = ["boxing", "coach", "explained", "strategy", "clearly"]
    source = _sig("source", _segments(a, 0) + _segments(b, 5000), 6600)
    short = _sig("short", _segments(b, 0) + _segments(a, 1600), 3200)
    doc = analyze(short=short, mode="exact_source", source=source)
    assert [row["decision"] for row in doc["alignment"] if row["decision"] != "UNKNOWN"] == ["KEEP", "MOVE"]


def test_repeated_phrase_without_audio_is_ambiguous():
    words = ["extraordinary", "boxing", "performance", "tonight"]
    source = _sig("source", _segments(words, 0) + _segments(words, 5000), 6280)
    short = _sig("short", _segments(words), 1280)
    doc = analyze(short=short, mode="exact_source", source=source)
    assert all(row["decision"] == "UNKNOWN" for row in doc["alignment"])
    assert doc["diagnostics"]["ambiguous_phrase_warnings"]
    assert doc["removed_ranges"] == []


def test_one_word_asr_typo_is_tolerated():
    source_words = ["spectacular", "championship", "performance", "delivered", "tonight"]
    short_words = ["spectacular", "championshp", "performance", "delivered", "tonight"]
    doc = analyze(short=_sig("short", _segments(short_words), 1600), mode="exact_source",
                  source=_sig("source", _segments(source_words, 2000), 3600))
    assert doc["alignment"][0]["decision"] == "KEEP"
    assert any(e.get("fuzzy_words", 0) >= 1 for e in doc["alignment"][0]["evidence"])


def test_audio_corrobates_repeated_asr_phrase():
    words = ["extraordinary", "boxing", "performance", "tonight"]
    rng = np.random.default_rng(5)
    frames = rng.normal(size=(24, 12))
    frames /= np.linalg.norm(frames, axis=1)[:, None]
    source = AssetSignature(asset_id="source", duration_ms=6000,
                            audio_frames=frames.tolist(),
                            transcript_words=_sig("tmp", _segments(words, 0) + _segments(words, 3000), 5000).transcript_words)
    short = AssetSignature(asset_id="short", duration_ms=1000,
                           audio_frames=frames[12:16].tolist(),
                           transcript_words=_sig("tmp2", _segments(words, 0, 250), 1000).transcript_words)
    doc = analyze(short=short, mode="exact_source", source=source)
    assert doc["alignment"][0]["source_start_ms"] == 3000
    kinds = {e["kind"] for e in doc["alignment"][0]["evidence"]}
    assert "audio_spectral_match" in kinds and "asr_local_alignment" in kinds
    assert doc["diagnostics"]["audio_only_coverage_percent"] == 0


def test_asr_stage_adapter_caches_and_enriches_existing_signature(tmp_path, monkeypatch):
    from ideogen_pipeline.asr.stage import AsrStage

    path = tmp_path / "tiny.wav"
    samples = np.zeros(8000, dtype="<i2")
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(8000)
        file.writeframes(samples.tobytes())
    base = prepare_asset(media_path=path, asset_id="same", role="source",
                         artifact_dir=tmp_path, include_visual=False)
    calls = []

    def fake_run(self, ctx):
        calls.append(ctx.prior["ingest"]["audio_path"])
        return {"model": "large-v3-turbo", "language": "en", "word_count": 4,
                "segments": _segments(["boxing", "performance", "delivered", "tonight"])}

    monkeypatch.setattr(AsrStage, "run", fake_run)
    monkeypatch.setattr("ideogen_pipeline.reverse_edit.signatures.audio_features",
                        lambda p: (_ for _ in ()).throw(AssertionError("existing audio signature should be reused")))
    first = prepare_asset(media_path=path, asset_id="same", role="source",
                          artifact_dir=tmp_path, include_visual=False, generate_asr=True)
    assert calls == [str(path)]
    assert first.asr_path and first.asr_path.exists()
    assert first.signature_path != base.signature_path
    assert first.signature.transcript_words
    artifact = json.loads(first.asr_path.read_text())
    assert artifact["provenance"]["implementation"].endswith("AsrStage")
    second = prepare_asset(media_path=path, asset_id="same", role="source",
                           artifact_dir=tmp_path, include_visual=False, generate_asr=True)
    assert len(calls) == 1
    assert second.asr_cache_hit and second.cache_hit


def test_unverified_external_asr_artifact_is_rejected(tmp_path):
    path = tmp_path / "tiny.wav"
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(8000)
        file.writeframes(np.zeros(8000, dtype="<i2").tobytes())
    transcript = tmp_path / "other.json"
    transcript.write_text(json.dumps({"data": {"segments": _segments(["wrong", "source", "transcript"])}}))
    with pytest.raises(ValueError, match="cannot be verified"):
        prepare_asset(media_path=path, asset_id="asset", role="source",
                      artifact_dir=tmp_path, asr_path=transcript, include_visual=False)
