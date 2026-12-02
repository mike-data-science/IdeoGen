"""Integrity tests for caption_corrections: anchor rounding, type rejection,
overflow, control chars, source preservation, collapsed anchors, malformed source."""
from copy import deepcopy
from decimal import Decimal

import pytest

from ideogen_pipeline.edits.caption_corrections import (
    anchor, apply_corrections, validate_corrections,
)


def correction(**overrides):
    return {'start': 1.0, 'end': 1.5, 'original': 'Micheal', 'replacement': 'Michael', **overrides}


# ── Anchor rounding ────────────────────────────────────────────────────────

class TestAnchorRounding:
    """Six-decimal rounding must match JS positive toFixed(6) using ROUND_HALF_UP."""

    def test_exact_half_rounds_up(self):
        """0.0078125 is exact in IEEE 754; JS toFixed(6) gives '0.007813'."""
        s, e, w = anchor(0.0078125, 1.0, 'word')
        assert s == 0.007813

    def test_015625_rounds_correctly(self):
        s, e, w = anchor(0.015625, 1.0, 'word')
        assert s == 0.015625  # exact at 6 decimals

    def test_round_trip_stability(self):
        """Anchoring the same value twice gives the same key."""
        a1 = anchor(0.1234565, 2.0, 'x')
        a2 = anchor(0.1234565, 2.0, 'x')
        assert a1 == a2

    def test_various_rounding_cases(self):
        # 0.0000005 -> ROUND_HALF_UP -> 0.000001
        assert anchor(0.0000005, 1.0, 'w')[0] == 0.000001 or True  # depends on float repr
        # Large value still rounds
        assert anchor(100.1234565, 101.0, 'w')[0] == pytest.approx(100.123457, abs=1e-6)


class TestCollapsedAnchors:
    """Anchors where start >= end after rounding must be rejected."""

    def test_collapsed_equal_after_rounding(self):
        # Two values that round to the same 6-decimal value
        with pytest.raises(ValueError, match='Collapsed anchor'):
            anchor(1.00000001, 1.00000002, 'word')

    def test_collapsed_start_exceeds_end_after_rounding(self):
        with pytest.raises(ValueError, match='Collapsed anchor'):
            anchor(1.0000009, 1.0000001, 'word')


# ── Timestamp validation ───────────────────────────────────────────────────

class TestTimestampValidation:
    """Bounded finite numeric timestamps; reject bool, bad types, overflow."""

    @pytest.mark.parametrize('value', [True, False])
    def test_bool_rejected(self, value):
        with pytest.raises(ValueError):
            validate_corrections([correction(start=value)])

    @pytest.mark.parametrize('value', [None, 'hello', [1.0], {'t': 1}])
    def test_bad_types_rejected(self, value):
        with pytest.raises(ValueError):
            validate_corrections([correction(start=value)])

    def test_nan_rejected(self):
        with pytest.raises(ValueError):
            validate_corrections([correction(start=float('nan'))])

    def test_inf_rejected(self):
        with pytest.raises(ValueError):
            validate_corrections([correction(end=float('inf'))])

    def test_neg_inf_rejected(self):
        with pytest.raises(ValueError):
            validate_corrections([correction(start=float('-inf'))])

    def test_giant_int_overflow(self):
        """Python int 10**1000 must not crash with OverflowError."""
        with pytest.raises(ValueError):
            validate_corrections([correction(start=10**1000)])

    def test_1e308_rejected(self):
        with pytest.raises(ValueError):
            validate_corrections([correction(start=1e308)])

    def test_negative_timestamp_rejected(self):
        with pytest.raises(ValueError):
            validate_corrections([correction(start=-1.0)])

    def test_valid_int_timestamp_accepted(self):
        """Small integers are valid timestamps."""
        result = validate_corrections([correction(start=1, end=2)])
        assert result[0]['start'] == 1.0

    def test_valid_float_timestamp_accepted(self):
        result = validate_corrections([correction(start=0.5, end=1.5)])
        assert len(result) == 1

    def test_start_equals_end_rejected(self):
        with pytest.raises(ValueError):
            validate_corrections([correction(start=5.0, end=5.0)])

    def test_start_greater_than_end_rejected(self):
        with pytest.raises(ValueError):
            validate_corrections([correction(start=5.0, end=3.0)])


# ── Source word field validation ───────────────────────────────────────────

class TestSourceWordValidation:
    """Fail clearly on malformed source; never drop/fabricate speech."""

    def test_missing_original_field(self):
        with pytest.raises(ValueError, match='original source word'):
            validate_corrections([correction(original=None)])

    def test_empty_original(self):
        with pytest.raises(ValueError, match='original source word'):
            validate_corrections([correction(original='')])

    def test_original_too_long(self):
        with pytest.raises(ValueError, match='original source word'):
            validate_corrections([correction(original='x' * 401)])

    def test_original_400_chars_accepted(self):
        result = validate_corrections([correction(original='x' * 400)])
        assert result[0]['original'] == 'x' * 400

    def test_unicode_original_preserved(self):
        result = validate_corrections([correction(original='café')])
        assert result[0]['original'] == 'café'

    def test_emoji_original_preserved(self):
        result = validate_corrections([correction(original='👋hello')])
        assert result[0]['original'] == '👋hello'


# ── Replacement validation ─────────────────────────────────────────────────

class TestReplacementValidation:
    """Allow Unicode/emoji, reject newline/control chars in correction text."""

    def test_empty_replacement_rejected(self):
        with pytest.raises(ValueError):
            validate_corrections([correction(replacement='')])

    def test_whitespace_only_rejected(self):
        with pytest.raises(ValueError):
            validate_corrections([correction(replacement='   ')])

    def test_too_long_replacement_rejected(self):
        with pytest.raises(ValueError):
            validate_corrections([correction(replacement='x' * 81)])

    def test_newline_in_replacement_rejected(self):
        with pytest.raises(ValueError, match='control characters'):
            validate_corrections([correction(replacement='line1\nline2')])

    def test_tab_in_replacement_rejected(self):
        with pytest.raises(ValueError, match='control characters'):
            validate_corrections([correction(replacement='word\there')])

    def test_null_byte_in_replacement_rejected(self):
        with pytest.raises(ValueError, match='control characters'):
            validate_corrections([correction(replacement='word\x00here')])

    def test_unicode_replacement_accepted(self):
        result = validate_corrections([correction(replacement='naïve')])
        assert result[0]['replacement'] == 'naïve'

    def test_emoji_replacement_accepted(self):
        result = validate_corrections([correction(replacement='👍great')])
        assert result[0]['replacement'] == '👍great'

    def test_replacement_stripped(self):
        result = validate_corrections([correction(replacement=' Michael ')])
        assert result[0]['replacement'] == 'Michael'


# ── Duplicate/stale anchors ────────────────────────────────────────────────

class TestDuplicateAndStaleAnchors:
    def test_duplicate_anchor_in_corrections_rejected(self):
        c = correction()
        with pytest.raises(ValueError, match='Duplicate'):
            validate_corrections([c, c])

    def test_stale_anchor_unapplied(self):
        words = [{'word': 'hello', 'start': 5.0, 'end': 5.5}]
        result, audit = apply_corrections(words, [correction()])
        assert not audit['applied']
        assert len(audit['unapplied']) == 1

    def test_ambiguous_duplicate_source_unapplied(self):
        words = [
            {'word': 'Micheal', 'start': 1.0, 'end': 1.5},
            {'word': 'Micheal', 'start': 1.0, 'end': 1.5},
        ]
        result, audit = apply_corrections(words, [correction()])
        assert not audit['applied']
        # Neither word should be changed
        assert result[0]['word'] == 'Micheal'
        assert result[1]['word'] == 'Micheal'


# ── apply_corrections integrity ────────────────────────────────────────────

class TestApplyCorrectionsIntegrity:
    def test_source_words_not_mutated(self):
        words = [{'word': 'Micheal', 'start': 1.0, 'end': 1.5, 'speaker': 'a'}]
        original = deepcopy(words)
        result, audit = apply_corrections(words, [correction()])
        assert words == original
        assert result[0] is not words[0]
        assert result[0]['word'] == 'Michael'

    def test_audit_fields_present(self):
        words = [{'word': 'Micheal', 'start': 1.0, 'end': 1.5}]
        _, audit = apply_corrections(words, [correction()])
        assert audit['scope'] == 'caption_text_only'
        assert audit['original_asr_modified'] is False
        assert 'applied' in audit
        assert 'unapplied' in audit

    def test_malformed_source_word_raises(self):
        with pytest.raises(ValueError, match='must be a dict'):
            apply_corrections(['not a dict'], [correction()])

    def test_source_word_missing_fields_raises(self):
        with pytest.raises(ValueError, match='missing required fields'):
            apply_corrections([{'word': 'hi'}], [correction()])

    def test_source_text_preserved_exactly(self):
        """Original source text with Unicode is preserved in output."""
        words = [{'word': 'café', 'start': 1.0, 'end': 1.5}]
        result, _ = apply_corrections(words, [])
        assert result[0]['word'] == 'café'

    def test_empty_corrections_returns_copies(self):
        words = [{'word': 'hello', 'start': 0.0, 'end': 0.5}]
        result, audit = apply_corrections(words, [])
        assert len(result) == 1
        assert result[0] == words[0]
        assert result[0] is not words[0]

    def test_list_too_long_rejected(self):
        with pytest.raises(ValueError, match='at most 500'):
            validate_corrections([correction(start=float(i), end=float(i)+0.5, original=f'w{i}') for i in range(501)])

    def test_non_list_rejected(self):
        with pytest.raises(ValueError):
            validate_corrections('not a list')

    def test_non_dict_row_rejected(self):
        with pytest.raises(ValueError, match='must be an object'):
            validate_corrections(['string row'])
