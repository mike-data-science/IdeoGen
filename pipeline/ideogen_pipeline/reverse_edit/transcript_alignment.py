"""Bounded local word alignment across cuts, filler, typos and reordered speech."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

import numpy as np

from .signatures import AssetSignature

STOPWORDS = {"a", "an", "and", "as", "at", "be", "but", "by", "do", "for", "from", "he", "i", "in",
             "is", "it", "of", "on", "or", "she", "so", "that", "the", "they", "this", "to", "was",
             "we", "were", "what", "when", "with", "you"}


def _token(value: str) -> str:
    return re.sub(r"[^\w]", "", value.casefold().replace("’", "'"))


def _one_edit(left: str, right: str) -> bool:
    if min(len(left), len(right)) < 5 or abs(len(left) - len(right)) > 1:
        return False
    i = j = errors = 0
    while i < len(left) and j < len(right):
        if left[i] == right[j]:
            i += 1
            j += 1
            continue
        errors += 1
        if errors > 1:
            return False
        if len(left) > len(right):
            i += 1
        elif len(right) > len(left):
            j += 1
        else:
            i += 1
            j += 1
    return errors + (len(left) - i) + (len(right) - j) <= 1


def _score(left: str, right: str, source_count: int) -> float:
    if left == right and left:
        return 1.2 if left in STOPWORDS else 3.0 + min(1.2, 3 / max(1, source_count))
    return 1.5 if _one_edit(left, right) else -2.4


def _traceback(trace: np.ndarray, end_i: int, end_j: int,
               short_tokens: list[str], source_tokens: list[str]) -> list[tuple[int, int, str]]:
    pairs = []
    i, j = end_i, end_j
    while i and j and trace[i, j]:
        direction = trace[i, j]
        if direction == 1:
            if short_tokens[i - 1] == source_tokens[j - 1]:
                pairs.append((i - 1, j - 1, "exact"))
            elif _one_edit(short_tokens[i - 1], source_tokens[j - 1]):
                pairs.append((i - 1, j - 1, "fuzzy"))
            i -= 1
            j -= 1
        elif direction == 2:
            i -= 1
        else:
            j -= 1
    return pairs[::-1]


def _parts(pairs: list[tuple[int, int, str]], short_words: list[dict], source_words: list[dict]):
    """Do not bridge a source time jump that the short does not contain."""
    chunks = []
    current = []
    for pair in pairs:
        if current:
            left_i, left_j, _ = current[-1]
            i, j, _ = pair
            final_gap = short_words[i]["start_ms"] - short_words[left_i]["end_ms"]
            source_gap = source_words[j]["start_ms"] - source_words[left_j]["end_ms"]
            if max(final_gap, source_gap) > 1500 and abs(final_gap - source_gap) > 900:
                chunks.append(current)
                current = []
        current.append(pair)
    if current:
        chunks.append(current)
    return chunks


def transcript_matches(short: AssetSignature, source: AssetSignature,
                       *, max_blocks: int = 24) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    a, b = short.transcript_words, source.transcript_words
    diagnostics = {"strong_anchor_count": 0, "ambiguous_phrase_count": 0,
                   "matched_word_count": 0, "short_word_count": len(a), "source_word_count": len(b)}
    if len(a) < 3 or len(b) < 3:
        return [], diagnostics
    at, bt = [_token(word["token"]) for word in a], [_token(word["token"]) for word in b]
    counts = Counter(bt)
    unique_source = sorted(set(bt))
    lexical = {(left, right): _score(left, right, counts[right])
               for left in set(at) for right in unique_source}
    used_final: set[int] = set()
    output = []
    for _ in range(max_blocks):
        scores = np.zeros((len(a) + 1, len(b) + 1), dtype=np.float32)
        trace = np.zeros(scores.shape, dtype=np.uint8)
        best = 0.0
        end_i = end_j = 0
        for i in range(1, len(a) + 1):
            if i - 1 in used_final:
                continue
            left = at[i - 1]
            row, prior = scores[i], scores[i - 1]
            for j in range(1, len(b) + 1):
                diag = prior[j - 1] + lexical[(left, bt[j - 1])]
                up, across = prior[j] - 2.1, row[j - 1] - 2.1
                value = max(0.0, diag, up, across)
                if value <= 0:
                    continue
                row[j] = value
                trace[i, j] = 1 if value == diag else 2 if value == up else 3
                if value > best:
                    best, end_i, end_j = float(value), i, j
        if best < 7.0:
            break
        pairs = _traceback(trace, end_i, end_j, at, bt)
        if len(pairs) < 3:
            break
        # Equal-strength distant source matches of the same short phrase are
        # possible repeats. Retain alternatives only for audio corroboration.
        alternatives = []
        near_best = np.argwhere(scores >= best - .2)
        for alt_i, alt_j in near_best:
            if abs(int(alt_i) - end_i) > 3:
                continue
            if (abs(int(alt_j) - end_j) <= max(8, len(pairs))
                    and abs(b[int(alt_j) - 1]["start_ms"] - b[end_j - 1]["start_ms"]) <= 1500):
                continue
            alt_pairs = _traceback(trace, int(alt_i), int(alt_j), at, bt)
            if alt_pairs and len(alt_pairs) >= len(pairs) - 1 and alt_pairs[0][0] <= pairs[-1][0] and alt_pairs[-1][0] >= pairs[0][0]:
                alternatives.append(alt_pairs)
                if len(alternatives) >= 4:
                    break
        ambiguous = bool(alternatives)
        if ambiguous:
            diagnostics["ambiguous_phrase_count"] += 1
        selected_paths = [pairs, *alternatives] if ambiguous else [pairs]
        for path in selected_paths:
            for chunk in _parts(path, a, b):
                if len(chunk) < 3:
                    continue
                exact = sum(kind == "exact" for _, _, kind in chunk)
                anchors = sum(kind == "exact" and at[i] not in STOPWORDS and counts[bt[j]] == 1
                              for i, j, kind in chunk)
                if exact < 2 or (anchors == 0 and len(chunk) < 4 and not ambiguous):
                    continue
                first_i, first_j, _ = chunk[0]
                last_i, last_j, _ = chunk[-1]
                confidence = min(.78, .49 + .037 * len(chunk) + .025 * min(anchors, 3))
                output.append({"final_start_ms": a[first_i]["start_ms"],
                               "final_end_ms": a[last_i]["end_ms"],
                               "source_start_ms": b[first_j]["start_ms"],
                               "source_end_ms": b[last_j]["end_ms"],
                               "confidence": round(confidence, 4), "ambiguous": ambiguous,
                               "evidence": [{"kind": "asr_local_alignment", "matched_words": len(chunk),
                                             "exact_words": exact, "fuzzy_words": len(chunk) - exact,
                                             "strong_anchors": anchors, "local_score": round(best, 3),
                                             "repeated_phrase_ambiguity": ambiguous,
                                             "final_word_range": [first_i, last_i],
                                             "source_word_range": [first_j, last_j]}]})
                if not ambiguous:
                    diagnostics["strong_anchor_count"] += anchors
        used_final.update(i for i, _, _ in pairs)
        diagnostics["matched_word_count"] = len(used_final)
    return sorted(output, key=lambda item: (item["final_start_ms"], -item["confidence"])), diagnostics
