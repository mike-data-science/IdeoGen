"""Small, serializable source signatures. No model loading or media writes."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np


GRID_MS = 250
SAMPLE_RATE = 8000


def words_from_segments(segments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Accept the existing ASR stage's second-based word/segment records."""
    result = []
    for segment in segments:
        words = segment.get("words") or []
        if not words:
            words = [{"word": token, "start": segment.get("start", 0), "end": segment.get("end", 0)}
                     for token in re.findall(r"\b[\w']+\b", segment.get("text") or "")]
        for word in words:
            token = re.sub(r"[^\w']", "", str(word.get("word") or word.get("text") or "").lower())
            if token:
                item = {"token": token,
                               "start_ms": round(float(word.get("start_ms", float(word.get("start") or 0) * 1000))),
                               "end_ms": round(float(word.get("end_ms", float(word.get("end") or 0) * 1000)))}
                speaker = word.get("speaker", segment.get("speaker"))
                if speaker is not None:
                    item["speaker_id"] = str(speaker)
                result.append(item)
    return result


def _audio_windows(path: Path):
    """Yield one decoded 250 ms window at a time; never buffer full PCM."""
    frame_bytes = SAMPLE_RATE * GRID_MS // 1000 * 4
    command = ["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1",
               "-ar", str(SAMPLE_RATE), "-f", "f32le", "pipe:1"]
    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        assert proc.stdout is not None
        while chunk := proc.stdout.read(frame_bytes):
            if len(chunk) < frame_bytes:
                break  # an incomplete trailing window has no valid grid position
            yield np.frombuffer(chunk, dtype="<f4")
        if proc.wait() != 0:
            raise RuntimeError(f"ffmpeg audio decode failed for {path}")
    finally:
        if proc.stdout is not None:
            proc.stdout.close()
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def audio_features(path: Path) -> list[list[float]]:
    """250 ms spectral vectors. RAM is bounded by one PCM window + output."""
    width = SAMPLE_RATE * GRID_MS // 1000
    bands = np.geomspace(80, 3800, 13)
    freqs = np.fft.rfftfreq(width, 1 / SAMPLE_RATE)
    masks = [(freqs >= bands[i]) & (freqs < bands[i + 1]) for i in range(12)]
    taper = np.hanning(width)
    output = []
    for frame in _audio_windows(path):
        if np.sqrt(np.mean(frame * frame)) < .002:
            output.append([0.0] * 12)
            continue
        spectrum = abs(np.fft.rfft(frame * taper))
        vector = np.array([np.log1p(float(np.sum(spectrum[mask]) / 10)) for mask in masks], dtype=np.float64)
        vector -= vector.mean()
        norm = np.linalg.norm(vector)
        output.append([round(float(value), 5) for value in vector / norm] if norm > 0 else [0.0] * 12)
    return output


def fingerprint(frames: list[list[float]]) -> list[str]:
    """Coarse top-band hashes, used for shortlisting only (not proof of origin)."""
    result = []
    for frame in frames:
        if any(frame):
            top = np.argsort(frame)[-3:][::-1]
            result.append("-".join(map(str, top)))
    return result


def visual_hashes(path: Path) -> list[str]:
    """64-bit difference hashes sampled on the same grid; optional video cue."""
    import cv2

    capture = cv2.VideoCapture(str(path))
    fps = capture.get(cv2.CAP_PROP_FPS)
    if not capture.isOpened() or fps <= 0:
        capture.release()
        return []
    hashes = []
    index, next_ms = 0, 0
    try:
        while True:
            okay, frame = capture.read()
            if not okay:
                break
            timestamp_ms = index * 1000 / fps
            if timestamp_ms + 1e-6 >= next_ms:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                small = cv2.resize(gray, (9, 8), interpolation=cv2.INTER_AREA)
                bits = (small[:, 1:] > small[:, :-1]).reshape(-1)
                value = sum(int(bit) << offset for offset, bit in enumerate(bits))
                while timestamp_ms + 1e-6 >= next_ms:
                    hashes.append(f"{value:016x}{min(255, round(float(np.mean(small)) / 32)):02x}")
                    next_ms += GRID_MS
            index += 1
    finally:
        capture.release()
    return hashes


@dataclass
class AssetSignature:
    asset_id: str
    duration_ms: int
    media_kind: str = "video"  # video | audio
    audio_frames: list[list[float]] = field(default_factory=list)
    vocal_frames: list[list[float]] = field(default_factory=list)
    vocal_artifact_ref: str | None = None
    transcript_words: list[dict[str, Any]] = field(default_factory=list)
    speaker_embedding: list[float] | None = None
    audio_hashes: list[str] = field(default_factory=list)
    visual_hashes: list[str] = field(default_factory=list)
    transcript_artifact_ref: str | None = None
    speaker_embedding_ref: str | None = None
    provenance: dict[str, Any] = field(default_factory=dict)
    schema_version: str = "1.0"

    def __post_init__(self) -> None:
        if self.media_kind not in {"video", "audio"} or self.duration_ms < 0:
            raise ValueError("Invalid source signature metadata")
        if self.audio_frames and not self.audio_hashes:
            self.audio_hashes = fingerprint(self.audio_frames)

    @classmethod
    def from_asset(cls, *, asset_id: str, duration_ms: int, media_kind: str = "video",
                   audio_path: str | Path | None = None, transcript_segments: list[dict] | None = None,
                   speaker_embedding: list[float] | None = None,
                   visual_path: str | Path | None = None,
                   transcript_artifact_ref: str | None = None,
                   speaker_embedding_ref: str | None = None,
                   provenance: dict[str, Any] | None = None) -> "AssetSignature":
        return cls(asset_id=asset_id, duration_ms=duration_ms, media_kind=media_kind,
                   audio_frames=audio_features(Path(audio_path)) if audio_path else [],
                   transcript_words=words_from_segments(transcript_segments or []),
                   speaker_embedding=speaker_embedding,
                   visual_hashes=visual_hashes(Path(visual_path)) if visual_path else [],
                   transcript_artifact_ref=transcript_artifact_ref,
                   speaker_embedding_ref=speaker_embedding_ref,
                   provenance=provenance or {})

    def to_dict(self) -> dict[str, Any]:
        return dict(vars(self))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AssetSignature":
        if data.get("schema_version") != "1.0":
            raise ValueError("Unsupported signature schema")
        return cls(**data)
