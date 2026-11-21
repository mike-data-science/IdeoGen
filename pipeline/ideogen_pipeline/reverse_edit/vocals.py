"""Optional, content-keyed Demucs vocal evidence; never alters source media."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

from .preparation import file_fingerprint
from .signatures import audio_features

VOCAL_ARTIFACT_VERSION = "reverse_vocal_signature_v1"
VOCAL_MODEL = "htdemucs"


@dataclass
class PreparedVocals:
    frames: list[list[float]]
    artifact_path: Path
    stem_path: Path
    cached: bool
    model: str = VOCAL_MODEL


def _load(path: Path, key: dict) -> PreparedVocals:
    data = json.loads(path.read_text())
    if data.get("schema_version") != VOCAL_ARTIFACT_VERSION or data.get("input_fingerprint") != key:
        raise ValueError(f"Vocal artifact metadata mismatch: {path}")
    stem = Path(data["stem_path"])
    if not stem.is_file() or stem.stat().st_size == 0 or not isinstance(data.get("frames"), list):
        raise ValueError(f"Vocal artifact stem or vectors missing: {path}")
    return PreparedVocals(data["frames"], path, stem, True)


def prepare_vocals(*, media_path: str | Path, artifact_dir: str | Path,
                   device: str = "auto") -> PreparedVocals:
    """Extract a cached stem with optional Demucs, then reuse 250 ms spectral features.

    A missing dependency/model or failed extraction raises; the compare runner may
    warn and continue with raw-audio+ASR evidence. No source or existing artifact
    is replaced. Demucs handles its own GPU segmentation.
    """
    try:
        demucs_version = metadata.version("demucs")
    except metadata.PackageNotFoundError as error:
        raise RuntimeError("vocal separation unavailable; install the reverse-vocal extra") from error
    if device == "auto":
        import torch
        device = "cuda" if torch.cuda.is_available() else "cpu"
    media = Path(media_path).resolve(strict=True)
    key = {"version": VOCAL_ARTIFACT_VERSION, "media": file_fingerprint(media),
           "model": VOCAL_MODEL, "demucs_version": demucs_version, "device": device}
    digest = hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:20]
    directory = Path(artifact_dir) / "reverse_edit" / "vocals"
    artifact = directory / f"vocal_{digest}.{VOCAL_ARTIFACT_VERSION}.json"
    stem = directory / f"vocal_{digest}.flac"
    if artifact.exists():
        return _load(artifact, key)
    directory.mkdir(parents=True, exist_ok=True)
    if not stem.exists():
        with tempfile.TemporaryDirectory(prefix=f"vocal_{digest}_", dir=directory) as scratch:
            command = [sys.executable, "-m", "demucs", "-n", VOCAL_MODEL,
                       "--two-stems", "vocals", "--other-method", "none",
                       "--segment", "7", "--shifts", "0", "--flac",
                       "--device", device, "--out", scratch, str(media)]
            completed = subprocess.run(command, capture_output=True, text=True, check=False)
            if completed.returncode:
                raise RuntimeError("vocal separation failed: " + (completed.stderr or completed.stdout)[-1200:])
            produced = Path(scratch) / VOCAL_MODEL / media.stem / "vocals.flac"
            if not produced.is_file() or produced.stat().st_size == 0:
                raise RuntimeError("vocal separation produced no vocals.flac")
            try:
                os.link(produced, stem)  # exclusive publish, safe under concurrent runs
            except FileExistsError:
                pass
    frames = audio_features(stem)
    payload = {"schema_version": VOCAL_ARTIFACT_VERSION, "input_fingerprint": key,
               "stem_path": str(stem.resolve()), "frames": frames,
               "provenance": {"source": "detector", "implementation": "demucs",
                              "model": VOCAL_MODEL, "version": demucs_version,
                              "feature_method": "ffmpeg-8khz-250ms-spectral-v1"}}
    temp = artifact.with_name(artifact.name + f".{os.getpid()}.tmp")
    try:
        temp.write_text(json.dumps(payload, ensure_ascii=False) + "\n")
        try:
            os.link(temp, artifact)
        except FileExistsError:
            return _load(artifact, key)
    finally:
        temp.unlink(missing_ok=True)
    return PreparedVocals(frames, artifact, stem, False)
