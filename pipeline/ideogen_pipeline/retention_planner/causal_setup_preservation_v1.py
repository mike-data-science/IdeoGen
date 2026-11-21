"""Conservative causal-setup review for optional experimental openings.

Uses ordered cached source speech and existing story-role cues; no model call.
"""

from __future__ import annotations

import re

from .opening_self_containment_v1 import assess_opening
from .semantic_continuity_guard_v1 import assess_duplicate_setup, tokens


EXPLICIT_CAUSE = ("because", "in order to", "so that", "that's why", "the reason", "led to",
                  "caused", "as a result", "wanted to", "needed to", "trying to", "about to")
ACTIVITY = {"subathon", "streaming", "stream", "livestream", "live"}
TRIGGER = {"chat", "viewer", "donate", "donation", "gift", "gifts"}
STAKES = {"money", "rent", "broke", "afford", "needed"}
OFFER = {"donate", "donation", "offered", "offer", "pay", "payment", "gifts"}
STOP = {"i", "we", "you", "he", "she", "they", "it", "the", "a", "an", "and", "but", "so",
        "because", "to", "in", "of", "my", "your", "was", "were", "is", "are", "that", "this"}


def _unit_context(unit: dict, clause_only: bool = False) -> dict:
    words = unit.get("words") or []
    if clause_only and words:
        end_index = next((i for i, word in enumerate(words) if word["word"].endswith((",", ";", "."))),
                         len(words) - 1)
        kept = words[:end_index + 1]
        return {"source_s": [round(kept[0]["start"], 3), round(kept[-1]["end"], 3)],
                "transcript_excerpt": " ".join(word["word"] for word in kept)}
    return {"source_s": unit["source_s"], "transcript_excerpt": unit["text"]}


def _result(classification: str, reason: str, confidence: str, context: dict | None,
            evidence: list[str]) -> dict:
    return {"classification": classification, "reason": reason, "confidence": confidence,
            "causal_context_source_range": context["source_s"] if context else None,
            "causal_context_transcript_excerpt": context["transcript_excerpt"] if context else None,
            "automatic_removal_allowed": classification in {"noncausal_optional_context", "redundant_setup"},
            "evidence": evidence}


def assess_causal_setup(removed_setup: list[dict], entry_text: str, following_text: str = "",
                        source_story_role: str | None = None) -> dict:
    """Judge whether newly removed retained setup explains the next beat.

    The existing entity guard is separate. A grammatical opening can still
    have useful causal context, which this function keeps variant-only.
    """
    if not entry_text.strip() or not removed_setup or not any(unit.get("text", "").strip() for unit in removed_setup):
        return _result("uncertain", "Source transcript is insufficient to assess the lead-in.", "low", None, [])
    for unit in removed_setup:
        duplicate = assess_duplicate_setup(unit["text"], entry_text)
        if duplicate["classification"] == "redundant_setup":
            return _result("redundant_setup", "The later entry repeats and completes this earlier setup.",
                           "medium", _unit_context(unit), [unit["text"], entry_text])

    opening = assess_opening(entry_text, following_text)
    if opening["classification"] != "self_contained":
        return _result("uncertain", "Entry itself is not independently established by source speech.",
                       "low", None, [opening["reason"]])

    entry_words = set(tokens(entry_text + " " + following_text))
    for unit in removed_setup:
        text = unit["text"].casefold()
        if any(marker in text for marker in EXPLICIT_CAUSE):
            setup_words = set(tokens(text)) - STOP
            shared = setup_words & (entry_words - STOP)
            # Directly stated cause and its repeated outcome form a required
            # dependency. A broad motive without the same outcome remains useful.
            if len(shared) >= 2:
                return _result("required_causal_setup", "Removed speech explicitly states the cause of the entry outcome.",
                               "high", _unit_context(unit), [unit["text"], entry_text])
            if shared or (setup_words & STAKES and entry_words & OFFER):
                return _result("useful_causal_setup", "Removed motive or constraint explains the following action.",
                               "medium", _unit_context(unit), [unit["text"], entry_text])

    # Ordered activity -> trigger -> response is an implicit relationship, not
    # merely a shared keyword. Keep only the smallest activity clause.
    for unit in removed_setup:
        setup_words = set(tokens(unit["text"]))
        if setup_words & ACTIVITY and set(tokens(entry_text)) & {"chat", "viewer"} and entry_words & OFFER:
            return _result("useful_causal_setup", "Ongoing stream activity explains the chat entry and ensuing offer.",
                           "medium", _unit_context(unit, clause_only=True),
                           [unit["text"], entry_text, following_text])
    for unit in removed_setup:
        setup_words = set(tokens(unit["text"]))
        if setup_words & STAKES and entry_words & OFFER:
            return _result("useful_causal_setup", "Earlier constraint explains the stakes of the offer.",
                           "medium", _unit_context(unit), [unit["text"], entry_text, following_text])

    if all(len(tokens(unit["text"])) < 4 for unit in removed_setup):
        return _result("uncertain", "Lead-in is too short or vague to assess causal relevance.",
                       "low", None, [unit["text"] for unit in removed_setup])
    role_note = f" Source role cue: {source_story_role}." if source_story_role else ""
    return _result("noncausal_optional_context",
                   "Earlier detail is not established as a cause or prerequisite for the self-contained entry." + role_note,
                   "medium", None, [unit["text"] for unit in removed_setup] + [entry_text])
