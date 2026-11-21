"""Conservative, transcript-only cut checks for experimental source-only plans."""

from __future__ import annotations

import re
from difflib import SequenceMatcher


PERSON_INTROS = {"someone", "somebody", "person", "guy", "woman", "man", "friend", "viewer", "donor",
                 "company", "boss", "host", "guest", "customer"}
PERSON_REFERENCES = {"he", "she", "they", "him", "her", "them"}
THING_REFERENCES = {"it", "this", "that", "these", "those"}
NEGATIONS = {"not", "never", "no", "didnt", "wasnt", "isnt", "dont", "cant"}


def tokens(text: str) -> list[str]:
    text = re.sub(r"sub[- ]a[- ]thon", "subathon", text.casefold())
    return re.findall(r"[a-z0-9]+", text)


def _referent(text: str) -> str | None:
    words = tokens(text)[:6]
    if words and words[0] == "then":
        words = words[1:]
    if not words:
        return None
    if words[0] in PERSON_REFERENCES or words[:2] in (["the", "person"], ["the", "guy"], ["the", "company"],
                                                      ["the", "man"], ["the", "woman"]):
        return "person"
    if words[0] in THING_REFERENCES:
        return "thing"
    return None


def _has_antecedent(text: str, kind: str) -> bool:
    words = tokens(text)
    if kind == "person":
        return any(word in PERSON_INTROS for word in words) or "the person" in text.casefold()
    return any(word.isdigit() or word in {"offer", "money", "amount", "payment", "refund", "photo", "picture", "subathon"} for word in words)


def _intro_end(removed_words: list[dict], kind: str) -> float | None:
    if kind != "person":
        return None
    for i, word in enumerate(removed_words):
        if tokens(word["word"]) and tokens(word["word"])[0] in PERSON_INTROS:
            for later in removed_words[i + 1:]:
                if re.search(r"[,.;!?]$", later["word"]):
                    return float(later["end"])
    return None


def assess_cut(left_text: str, removed_text: str, right_text: str,
               removed_words: list[dict] | None = None) -> dict:
    """Abstain if a new referent cannot be established from retained speech."""
    kind = _referent(right_text)
    if kind is None:
        return {"classification": "safe", "reason": "No opening back-reference detected."}
    # A newly introduced person in the removed passage may supersede an older
    # person in retained speech, so protect that introduction first.
    if kind == "person" and _has_antecedent(removed_text, kind):
        end = _intro_end(removed_words or [], kind)
        if end is not None:
            return {"classification": "requires_context", "reason": "First referent introduction is inside the proposed removal.",
                    "minimum_context_end_s": round(end, 3)}
        return {"classification": "unsafe_semantic_jump", "reason": "First referent introduction is removed; minimum safe boundary is unclear."}
    if _has_antecedent(left_text, kind):
        return {"classification": "safe", "reason": "Referent is established in retained speech before the cut."}
    if _has_antecedent(removed_text, kind):
        return {"classification": "unsafe_semantic_jump", "reason": "Possible first referent introduction is removed; minimum safe boundary is unclear."}
    return {"classification": "uncertain", "reason": "Opening back-reference has no clear antecedent in the local transcript."}


def assess_duplicate_setup(earlier: str, later: str) -> dict:
    """Only remove an earlier setup when a fuller later statement repeats its meaning."""
    a, b = tokens(earlier), tokens(later)
    if not a or not b:
        return {"classification": "uncertain", "reason": "Missing setup transcript."}
    if bool(set(a) & NEGATIONS) != bool(set(b) & NEGATIONS):
        return {"classification": "uncertain", "reason": "Negation changes the meaning."}
    nums_a = {w for w in a if w.isdigit()}
    nums_b = {w for w in b if w.isdigit()}
    if nums_a != nums_b:
        return {"classification": "uncertain", "reason": "Numeric claims differ."}
    keep = {"i", "we", "he", "she", "they"}
    if (set(a) & keep) != (set(b) & keep):
        return {"classification": "uncertain", "reason": "Speaker or subject differs."}
    a_core = [w for w in a if w not in {"and", "a", "the"}]
    b_core = [w for w in b if w not in {"and", "a", "the"}]
    similarity = SequenceMatcher(None, a_core, b_core[:len(a_core)]).ratio()
    if len(b_core) > len(a_core) and similarity >= .8:
        return {"classification": "redundant_setup", "reason": "Later passage repeats the earlier setup and adds detail.",
                "retained_version": "later", "similarity": round(similarity, 3)}
    return {"classification": "uncertain", "reason": "Meaning-equivalent, fuller setup was not established.",
            "similarity": round(similarity, 3)}
