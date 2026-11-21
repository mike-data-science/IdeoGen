"""Source-transcript opening checks for experimental, continuity-guarded plans."""

from __future__ import annotations

import re

from .semantic_continuity_guard_v1 import assess_duplicate_setup, tokens


PERSON_INTROS = {"someone", "somebody", "person", "guy", "woman", "man", "friend", "viewer"}
BACK_REFERENCES = {"he", "she", "they", "it", "this", "that", "these", "those"}
CAUSAL_STARTS = ("because ", "that's why ", "that is why ", "therefore ", "as a result ")
CONCRETE_CONTEXT = {"money", "chat", "fight", "ryan", "project", "people", "visits", "applications",
                    "company", "streaming", "subathon", "rent", "kids", "victory", "photo", "picture"}


def beat_type(text: str) -> str | None:
    lower = text.casefold()
    if "?" in text:
        return "direct_question"
    if re.search(r"\b(no money|problem|couldn.t|could not|lost everything)\b", lower):
        return "concrete_problem"
    if re.search(r"\b(someone|somebody|a person|a guy)\b.{0,70}\b(came|arrived|entered|showed up|called)\b", lower):
        return "event_trigger"
    if re.search(r"\b(donat|offered|offer)\w*\b", lower):
        return "event_trigger"
    if re.search(r"\b\d[\d,.]*\b", text):
        return "quantitative_claim"
    if re.search(r"\b(got hit|bounced back|dominated|won|lost|beat|came back)\b", lower):
        return "conflict_or_result"
    return None


def assess_opening(text: str, following_text: str = "") -> dict:
    """Classify understandability, not predicted viewer response."""
    original = text.strip()
    lower = re.sub(r"^(and|but|so|well)\s+", "", original.casefold())
    words = tokens(lower)
    if not words:
        return {"classification": "ambiguous", "reason": "No source speech at the proposed entry."}
    if lower.startswith(CAUSAL_STARTS):
        return {"classification": "needs_minimal_context", "reason": "A causal answer begins without its trigger."}
    if original.casefold().startswith("so ") and set(words[:8]) & {"that", "this", "these", "those"}:
        return {"classification": "needs_minimal_context", "reason": "Opening refers back to an earlier object or event."}
    if words[0] == "then" and len(words) > 1 and words[1] in BACK_REFERENCES:
        return {"classification": "needs_minimal_context", "reason": "Opening back-reference lacks its introduction."}
    if words[0] in BACK_REFERENCES:
        if re.search(r'[$€£]\s*\d|\b\d+[\d,.]*\s*(k|m|million|thousand|billion|dollars|percent|%)\b', original, re.I):
            return {"classification": "self_contained", "reason": "Quantitative claim with back-reference stands alone as an outcome hook."}
        return {"classification": "needs_minimal_context", "reason": "Opening back-reference lacks its introduction."}
    if "?" in original:
        # A named subject or concrete topic makes a direct question independently legible.
        named = re.search(r"\b[A-Z][a-z]{2,}\b", original[1:])
        topic = re.search(r'\b(?:phrase|term|concept)\s+(.+?)\?$', lower)
        topic_words = tokens(topic[1]) if topic else []
        named_topic = 2<=len(topic_words)<=4 and not set(topic_words)&{'it','this','that','the','a','an','is','was','do','did','you','we','they','used','before','after','last','year','around','back','then'}
        concrete = bool(set(words) & CONCRETE_CONTEXT)
        if named or concrete or named_topic:
            return {"classification": "self_contained", "reason": "Direct question names its subject or concrete topic."}
        return {"classification": "ambiguous", "reason": "Question has no clear subject in the source transcript."}
    if set(words) & PERSON_INTROS and re.search(r"\b(came|arrived|entered|showed|called|said)\b", lower):
        return {"classification": "self_contained", "reason": "Opening introduces the actor and event."}
    if re.search(r"\b\d[\d,.]*\b", original):
        combined = original + " " + following_text
        if set(tokens(combined)) & CONCRETE_CONTEXT or (len(words)>=5 and re.search(r'[$€£]\s*\d',original)):
            return {"classification": "self_contained", "reason": "Quantitative claim receives a concrete referent in the opening passage."}
        return {"classification": "ambiguous", "reason": "Quantitative claim lacks a clear referent."}
    if words[0] in {"i", "we", "you"} and (set(words) & CONCRETE_CONTEXT or beat_type(original)):
        return {"classification": "self_contained", "reason": "Opening states a concrete first- or second-person event or problem."}
    if words[0] in {"i", "we", "you"} and len(words) >= 5:
        return {"classification": "self_contained", "reason": "Opening is a complete first- or second-person statement."}
    return {"classification": "ambiguous", "reason": "Source speech does not establish a concrete referent or event."}


def classify_setup(setup_text: str, candidate_text: str) -> dict:
    duplicate = assess_duplicate_setup(setup_text, candidate_text)
    if duplicate["classification"] == "redundant_setup":
        return {"classification": "redundant_setup", "reason": duplicate["reason"]}
    candidate_words = tokens(candidate_text)
    setup_words = tokens(setup_text)
    if candidate_words and candidate_words[0] in {"he", "she", "they"} and set(setup_words) & PERSON_INTROS:
        return {"classification": "required_identity_context", "reason": "Setup introduces the actor referenced at entry."}
    if candidate_text.casefold().strip().startswith(CAUSAL_STARTS):
        return {"classification": "required_causal_context", "reason": "Setup may supply the trigger for a causal answer."}
    opening = assess_opening(candidate_text)
    if opening["classification"] == "self_contained" and len(setup_words) >= 4:
        return {"classification": "useful_but_optional", "reason": "Entry is understandable without this distinct earlier detail."}
    return {"classification": "uncertain", "reason": "Context necessity cannot be established from source transcript alone."}
