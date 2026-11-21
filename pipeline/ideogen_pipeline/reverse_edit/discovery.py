"""Cheap source-library shortlisting; never converts similarity into a source fact."""

from __future__ import annotations

from collections import Counter
from typing import Any

import numpy as np

from .alignment import stable_id
from .signatures import AssetSignature


def _overlap(short: list[str], source: list[str]) -> float | None:
    if not short or not source:
        return None
    return sum((Counter(short) & Counter(source)).values()) / len(short)


def _ngrams(tokens: list[str], width: int = 3) -> list[str]:
    return [" ".join(tokens[i:i + width]) for i in range(max(0, len(tokens) - width + 1))]


def _speaker_score(short: list[float] | None, source: list[float] | None) -> float | None:
    if short is None or source is None or len(short) != len(source) or not short:
        return None
    a, b = np.asarray(short), np.asarray(source)
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.dot(a, b) / denom) if denom else None


def rank_candidates(short: AssetSignature, candidates: list[AssetSignature], *, limit: int = 3) -> list[dict[str, Any]]:
    ranked = []
    for candidate in candidates:
        if candidate.asset_id == short.asset_id:
            continue
        audio = _overlap(short.audio_hashes, candidate.audio_hashes)
        transcript = _overlap(_ngrams([w["token"] for w in short.transcript_words]),
                              _ngrams([w["token"] for w in candidate.transcript_words]))
        speaker = _speaker_score(short.speaker_embedding, candidate.speaker_embedding)
        signals = [("audio_fingerprint", audio, .5), ("transcript_trigrams", transcript, .4),
                   ("speaker_embedding", max(0.0, speaker) if speaker is not None else None, .1)]
        available = [(name, value, weight) for name, value, weight in signals if value is not None]
        score = sum(value * weight for _, value, weight in available) / sum(weight for _, _, weight in available) if available else 0.0
        # A shared duration is weak metadata, not source evidence; it does not affect rank.
        evidence = [{"kind": name, "value": round(value, 4), "method": "cheap_signature_overlap"}
                    for name, value, _ in available]
        ranked.append({"id": stable_id("candidate", short.asset_id, candidate.asset_id),
                       "source_id": candidate.asset_id, "media_kind": candidate.media_kind,
                       "score": round(score, 4), "confidence": round(min(.85, score * .85), 4),
                       "source": "derived", "evidence": evidence})
    return sorted(ranked, key=lambda item: (-item["score"], item["source_id"]))[:max(0, limit)]
