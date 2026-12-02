"""Human caption text overrides anchored to unchanged source ASR words."""
from __future__ import annotations

import math
import unicodedata
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

# Match the source-map duration contract, rather than inventing a second limit.
_MAX_TIMESTAMP = 366 * 86400


def _round6(value):
    """Round to six decimals using ROUND_HALF_UP to match JS toFixed(6).

    Decimal.from_float faithfully converts the IEEE 754 binary representation,
    then quantising with ROUND_HALF_UP reproduces the exact-half rounding that
    JavaScript's Number.prototype.toFixed uses.  For example:
        0.0078125 (exact in binary) -> Decimal('0.007813')
    """
    try:
        d = Decimal.from_float(float(value))
        return float(d.quantize(Decimal('0.000001'), rounding=ROUND_HALF_UP))
    except (InvalidOperation, OverflowError, ValueError, TypeError):
        raise ValueError(f'Cannot round timestamp: {value!r}')


def anchor(start, end, original):
    """Canonical anchor key: (rounded_start, rounded_end, original_word)."""
    if not isinstance(original,str) or not original or len(original)>400 or _has_control_chars(original):
        raise ValueError('Source word must be bounded text without control characters')
    s = _round6(_validate_timestamp(start,'start'))
    e = _round6(_validate_timestamp(end,'end'))
    if s >= e:
        raise ValueError(f'Collapsed anchor: start={s} >= end={e}')
    return (s, e, original)


def _validate_timestamp(value, name):
    """Validate a single timestamp: bounded, finite, numeric, not bool."""
    if isinstance(value, bool):
        raise ValueError(f'Caption correction {name} must not be bool')
    if not isinstance(value, (int, float)):
        raise ValueError(f'Caption correction {name} must be numeric, got {type(value).__name__}')
    # Catch giant Python ints that would overflow float conversion.
    if isinstance(value, int):
        try:
            f = float(value)
            if not math.isfinite(f):
                raise ValueError(f'Caption correction {name} overflows to infinity')
        except (OverflowError, ValueError):
            raise ValueError(f'Caption correction {name} integer too large')
    else:
        if not math.isfinite(value):
            raise ValueError(f'Caption correction {name} is not finite')
    if float(value) < 0 or float(value) > _MAX_TIMESTAMP:
        raise ValueError(f'Caption correction {name} out of bounds [0, {_MAX_TIMESTAMP}]')
    return float(value)


def _has_control_chars(text):
    """True if text contains newline/control characters (U+0000–U+001F, U+007F–U+009F).

    Normal Unicode, emoji, and printable characters are allowed."""
    for ch in text:
        cp = ord(ch)
        if unicodedata.category(ch) in {'Cc','Cs'} or cp in {0x2028,0x2029}:
            return True
    return False


def validate_corrections(value):
    """Validate a list of caption corrections.  Returns cleaned list."""
    if not isinstance(value, list) or len(value) > 500:
        raise ValueError('caption_corrections must contain at most 500 word corrections')
    result, seen = [], set()
    for row in value:
        if not isinstance(row, dict):
            raise ValueError('Caption correction must be an object')
        start_raw, end_raw = row.get('start'), row.get('end')
        start = _validate_timestamp(start_raw, 'start')
        end = _validate_timestamp(end_raw, 'end')
        if not start < end:
            raise ValueError('Caption correction has invalid source timestamps')

        original = row.get('original')
        if not isinstance(original, str) or not original or len(original) > 400:
            raise ValueError('Caption correction requires the original source word')

        replacement = row.get('replacement')
        if not isinstance(replacement, str) or not replacement.strip() or len(replacement) > 80:
            raise ValueError('Caption replacement must be 1–80 characters on one line')
        if _has_control_chars(replacement):
            raise ValueError('Caption replacement must not contain control characters')

        key = anchor(start, end, original)
        if key in seen:
            raise ValueError('Duplicate caption correction anchor')
        seen.add(key)
        result.append({
            'start': start, 'end': end,
            'original': original,
            'replacement': replacement.strip(),
        })
    return result


def apply_corrections(words, corrections):
    """Return copies and an audit; stale or ambiguous anchors never edit speech.

    Source words list is never mutated.  Each word dict is shallow-copied.
    """
    corrections = validate_corrections(corrections)
    if not isinstance(words,(list,tuple)):
        raise ValueError('Source words must be a list or tuple')
    # Validate that source words are well-formed dicts with required fields.
    for i, word in enumerate(words):
        if not isinstance(word, dict):
            raise ValueError(f'Source word {i} must be a dict')
        if 'word' not in word or 'start' not in word or 'end' not in word:
            raise ValueError(f'Source word {i} missing required fields (word, start, end)')

    # Count anchors to detect ambiguous (duplicate) source positions.
    counts = {}
    for word in words:
        key = anchor(word['start'], word['end'], word['word'])
        counts[key] = counts.get(key, 0) + 1

    by_key = {anchor(c['start'], c['end'], c['original']): c for c in corrections}
    applied = set()
    result = []
    for word in words:
        key = anchor(word['start'], word['end'], word['word'])
        correction = by_key.get(key)
        copy = dict(word)
        if correction and counts[key] == 1:
            copy['word'] = correction['replacement']
            applied.add(key)
        result.append(copy)
    return result, {
        'scope': 'caption_text_only',
        'original_asr_modified': False,
        'applied': [c for key, c in by_key.items() if key in applied],
        'unapplied': [c for key, c in by_key.items() if key not in applied],
    }
