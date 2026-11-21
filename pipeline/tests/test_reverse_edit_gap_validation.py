"""Focused tests for the read-only source-gap validator."""

from ideogen_pipeline.reverse_edit.gap_validation import phrase_matches, validate_gap


def words(text, start_ms):
    return [{"token": token.lower(), "text": token, "start_ms": start_ms + index * 300,
             "end_ms": start_ms + index * 300 + 200}
            for index, token in enumerate(text.split())]


def fixture(left_confidence=.9, right_confidence=.9):
    left = {"id": "left", "decision": "KEEP", "confidence": left_confidence,
            "final_start_ms": 0, "final_end_ms": 1000,
            "source_start_ms": 0, "source_end_ms": 1000, "evidence": []}
    right = {"id": "right", "decision": "KEEP", "confidence": right_confidence,
             "final_start_ms": 3000, "final_end_ms": 4000,
             "source_start_ms": 5000, "source_end_ms": 6000, "evidence": []}
    gap = {"id": "gap", "source_start_ms": 1000, "source_end_ms": 5000,
           "evidence": [{"kind": "gap_between_aligned_source_spans",
                         "left_alignment_id": "left", "right_alignment_id": "right"}]}
    return gap, [left, right]


def test_source_phrase_present_cannot_be_verified_removed():
    gap, alignment = fixture()
    result = validate_gap(gap, alignment, words("the company has many active builders now", 1300),
                          words("company has many active builders", 1500))
    assert result["status"] == "transcript_conflicted_gap"
    assert result["recovered_source_mappings"]


def test_absent_phrase_with_reliable_bounds_is_verified():
    gap, alignment = fixture()
    result = validate_gap(gap, alignment, words("the company has many active builders now", 1300),
                          words("a completely different final statement", 1500))
    assert result["status"] == "verified_removed_gap"


def test_weak_surrounding_alignment_abstains():
    gap, alignment = fixture(left_confidence=.69)
    result = validate_gap(gap, alignment, words("the company has many active builders now", 1300),
                          words("a completely different final statement", 1500))
    assert result["status"] == "unresolved_gap"


def test_reordered_speech_cannot_become_false_removal():
    gap, alignment = fixture()
    result = validate_gap(gap, alignment, words("the company has many active builders now", 1300),
                          words("company has many active builders", 4500))
    assert result["status"] == "transcript_conflicted_gap"
    assert result["recovered_source_mappings"] == []  # Outside the local final interval.


def test_one_character_transcript_typo_still_conflicts():
    gap, alignment = fixture()
    source = words("not geared for profitability right now", 1300)
    short = words("not geared for profitabilty right now", 1500)
    assert phrase_matches(source, short)[0]["fuzzy_word_count"] == 1
    assert validate_gap(gap, alignment, source, short)["status"] == "transcript_conflicted_gap"
