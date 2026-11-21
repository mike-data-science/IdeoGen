"""Optional vocal evidence uses synthetic vectors and mocked extraction only."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from ideogen_pipeline.reverse_edit import AssetSignature, analyze
from ideogen_pipeline.reverse_edit.vocals import prepare_vocals


def _frames(seed: int, count: int) -> list[list[float]]:
    values = np.random.default_rng(seed).normal(size=(count, 12))
    values /= np.linalg.norm(values, axis=1)[:, None]
    return values.tolist()


def test_vocal_evidence_serializes_and_strengthens_asr():
    segments = [{"start": 0, "end": 1.25, "text": "unexpected championship result stunned everyone",
                 "words": [{"word": word, "start": i * .25, "end": (i + 1) * .25}
                           for i, word in enumerate("unexpected championship result stunned everyone".split())]}]
    source_vocal = _frames(7, 16)
    source = AssetSignature.from_asset(asset_id="src", duration_ms=4000, transcript_segments=segments)
    short = AssetSignature.from_asset(asset_id="short", duration_ms=1250, transcript_segments=segments)
    source.vocal_frames = source_vocal
    short.vocal_frames = source_vocal[:5]
    short.vocal_artifact_ref = "vocal_short.json"
    assert AssetSignature.from_dict(short.to_dict()).vocal_artifact_ref == "vocal_short.json"
    doc = analyze(short=short, source=source, mode="exact_source")
    kinds = {e["kind"] for row in doc["alignment"] for e in row["evidence"]}
    assert "vocal_audio_match" in kinds and "asr_local_alignment" in kinds
    assert doc["diagnostics"]["vocal_audio_coverage_percent"] > 0
    assert doc["diagnostics"]["vocal_strengthened_alignment_ids"]


def test_vocal_only_half_second_abstains_and_cannot_create_cut():
    source_vocal = _frames(21, 20)
    source = AssetSignature(asset_id="src", duration_ms=5000, vocal_frames=source_vocal)
    short = AssetSignature(asset_id="short", duration_ms=500, vocal_frames=source_vocal[8:10])
    doc = analyze(short=short, source=source, mode="exact_source")
    assert all(row["decision"] == "UNKNOWN" for row in doc["alignment"])
    assert doc["removed_ranges"] == []


def test_raw_fallback_when_vocal_unavailable():
    raw = _frames(22, 16)
    source = AssetSignature(asset_id="src", duration_ms=4000, audio_frames=raw)
    short = AssetSignature(asset_id="short", duration_ms=1000, audio_frames=raw[4:8])
    doc = analyze(short=short, source=source, mode="exact_source")
    assert any(row["decision"] == "KEEP" for row in doc["alignment"])
    assert not doc["diagnostics"]["vocal_extraction_available"]
    assert doc["diagnostics"]["vocal_audio_coverage_percent"] == 0


@pytest.mark.parametrize("vocal_duration_ms", [500, 1000])
def test_conflicting_vocal_candidate_cannot_displace_asr(monkeypatch, vocal_duration_ms):
    from ideogen_pipeline.reverse_edit import alignment

    words = "unexpected championship result stunned everyone".split()
    def segments(start_ms):
        return [{"start": start_ms / 1000, "end": (start_ms + 1600) / 1000,
                 "text": " ".join(words), "words": [
                     {"word": token, "start": (start_ms + i * 320) / 1000,
                      "end": (start_ms + (i + 1) * 320) / 1000}
                     for i, token in enumerate(words)]}]

    source = AssetSignature.from_asset(asset_id="src", duration_ms=7000,
                                       transcript_segments=segments(2000))
    short = AssetSignature.from_asset(asset_id="short", duration_ms=1600,
                                      transcript_segments=segments(0))
    vocal_candidate = {"final_start_ms": 500, "final_end_ms": 500 + vocal_duration_ms,
                       "source_start_ms": 5000, "source_end_ms": 5000 + vocal_duration_ms,
                       "confidence": .9, "evidence": [{"kind": "vocal_audio_match"}]}
    monkeypatch.setattr(alignment, "_audio_matches",
                        lambda *_, vocal=False: [vocal_candidate] if vocal else [])
    rows, _, details = alignment.align_with_details(short, source)
    assert any(row["decision"] == "KEEP" and row["source_start_ms"] == 2000
               for row in rows)
    if vocal_duration_ms == 500:
        assert details["weak_vocal_candidates_abstained"] == 1
    else:
        assert details["vocal_asr_disagreements"]


def test_vocal_cache_reuses_stem_and_vectors(tmp_path, monkeypatch):
    from ideogen_pipeline.reverse_edit import vocals

    media = tmp_path / "short.wav"
    media.write_bytes(b"tiny fake fixture")
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        output = Path(command[command.index("--out") + 1]) / "htdemucs" / media.stem
        output.mkdir(parents=True)
        (output / "vocals.flac").write_bytes(b"fake stem")
        return SimpleNamespace(returncode=0, stderr="", stdout="")

    monkeypatch.setattr(vocals.subprocess, "run", fake_run)
    monkeypatch.setattr(vocals, "audio_features", lambda _: _frames(9, 4))
    first = prepare_vocals(media_path=media, artifact_dir=tmp_path, device="cpu")
    second = prepare_vocals(media_path=media, artifact_dir=tmp_path, device="cpu")
    assert not first.cached and second.cached
    assert first.frames == second.frames
    assert len(calls) == 1
    assert calls[0][calls[0].index("--segment") + 1].isdigit()
