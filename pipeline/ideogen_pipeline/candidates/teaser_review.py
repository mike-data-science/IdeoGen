"""Source-linked teaser proposals. Structural checks never certify meaning."""
from __future__ import annotations
import math
import unicodedata

# Bounded limits for IDs, speakers, roles, timestamps.
_MAX_ID_LEN = 200
_MAX_TIMESTAMP = 366 * 86400 * 1000
_MAX_RECORDS = 20000


def _base_result():
    return {
        'status': 'rejected',
        'automatic_apply': False,
        'semantic_safety': 'not_verified',
        'fragments': [],
    }


def _safe_str_id(value, label='ID'):
    """Validate that value is a non-empty bounded string ID."""
    if not isinstance(value, str) or not value or len(value) > _MAX_ID_LEN:
        return False
    return True


def _validate_timestamp_ms(value, name):
    """Validate a millisecond timestamp: numeric, finite, bounded, not bool."""
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    if not 0 <= value <= _MAX_TIMESTAMP:
        return False
    if not math.isfinite(value):
        return False
    return True


def propose_teaser(story_semantics: dict, unit_ids: list[str]) -> dict:
    base = _base_result()

    # --- Validate root structure ---
    if not isinstance(story_semantics, dict):
        return {**base, 'reason': 'Malformed story semantics: expected a dict'}

    raw_units = story_semantics.get('semantic_units')
    if not isinstance(raw_units, list):
        return {**base, 'reason': 'Malformed story semantics: missing semantic_units list'}

    raw_segments = story_semantics.get('story_segments')
    if not isinstance(raw_segments, list):
        return {**base, 'reason': 'Malformed story semantics: missing story_segments list'}
    if len(raw_units)>_MAX_RECORDS or len(raw_segments)>_MAX_RECORDS:
        return {**base,'reason':'Source metadata exceeds bounded verification limit'}

    # --- Validate unit_ids selection ---
    if (not isinstance(unit_ids, list)
            or not 1 <= len(unit_ids) <= 2
            or any(not _safe_str_id(x) for x in unit_ids)
            or len(set(unit_ids)) != len(unit_ids)):
        return {**base, 'reason': 'Select one or two distinct source units'}

    # --- Build unit lookup, validating each unit is a dict with valid ID ---
    units = {}
    for u in raw_units:
        if not isinstance(u, dict):
            continue
        uid = u.get('semantic_unit_id')
        if not _safe_str_id(uid, 'semantic_unit_id'):
            continue
        if uid in units:
            # Duplicate source IDs are ambiguous; reject.
            return {**base, 'reason': f'Duplicate source unit ID: {uid}'}
        units[uid] = u

    # --- Check all selected IDs exist ---
    if any(identifier not in units for identifier in unit_ids):
        return {**base, 'reason': 'Unknown source unit'}

    # --- Find unambiguous parent story ---
    chapters=[]; reference_count=0
    for parent in raw_segments:
        if not isinstance(parent,dict):
            return {**base,'reason':'Malformed source story'}
        references=parent.get('semantic_unit_ids')
        if not isinstance(references,list) or len(references)>_MAX_RECORDS or any(not _safe_str_id(item) for item in references):
            return {**base,'reason':'Malformed parent source-unit references'}
        reference_count+=len(references)
        if reference_count>_MAX_RECORDS*2:
            return {**base,'reason':'Parent reference budget exceeded'}
        if set(unit_ids).issubset(references): chapters.append(parent)
    if len(chapters) != 1:
        return {**base, 'reason': 'Fragments require one unambiguous source story'}

    chapter = chapters[0]
    if chapter.get('story_id') is not None and not _safe_str_id(chapter['story_id']):
        return {**base,'reason':'Invalid parent story identifier'}

    # --- Build fragments with full validation ---
    fragments = []
    all_speaker_ids = set()
    for identifier in unit_ids:
        unit = units[identifier]

        # Validate roles
        primary_role = unit.get('primary_story_role')
        if primary_role is not None and (not isinstance(primary_role, str) or len(primary_role)>80):
            return {**base, 'reason': f'Unit {identifier}: primary_story_role must be a string'}
        secondary_roles = unit.get('secondary_roles')
        if secondary_roles is None: secondary_roles=[]
        if not isinstance(secondary_roles, list) or len(secondary_roles)>16 or any(not isinstance(r, str) or len(r)>80 for r in secondary_roles):
            return {**base, 'reason': f'Unit {identifier}: secondary_roles must be a list of strings'}

        roles = {primary_role, *secondary_roles}
        if roles & {'payoff', 'conclusion', 'reveal'}:
            return {**base, 'reason': 'Payoff/reveal units are excluded from teaser proposals'}

        # Validate transcript is an actual string, preserved exactly
        transcript = unit.get('transcript')
        if not isinstance(transcript, str):
            return {**base, 'reason': f'Unit {identifier}: source quote must be a string'}
        if len(transcript)>4000 or any(unicodedata.category(char) in {'Cc','Cs'} or ord(char) in {0x2028,0x2029} for char in transcript):
            return {**base,'reason':'Source quote is oversized or contains control characters'}
        text = transcript.strip()
        if not text or text[-1] not in '.!?…':
            return {**base, 'reason': 'Source sentence boundary is uncertain'}

        # Validate timestamps
        start, end = unit.get('start_ms'), unit.get('end_ms')
        if not _validate_timestamp_ms(start, 'start_ms') or not _validate_timestamp_ms(end, 'end_ms'):
            return {**base, 'reason': 'Invalid source interval'}
        if start < 0 or end <= start:
            return {**base, 'reason': 'Invalid source interval'}

        # Validate speaker_ids
        speaker_ids = unit.get('speaker_ids')
        if speaker_ids is None: speaker_ids=[]
        if not isinstance(speaker_ids, list) or len(speaker_ids)>32 or any(not _safe_str_id(s) for s in speaker_ids):
            return {**base, 'reason': f'Unit {identifier}: speaker_ids must be a list of strings'}
        all_speaker_ids.update(speaker_ids)

        fragments.append({
            'semantic_unit_id': identifier,
            'start_ms': start,
            'end_ms': end,
            'source_quote': transcript,
            'speaker_ids': list(speaker_ids),
        })

    # --- Check fragment ordering, overlap, adjacency, speakers ---
    ordered = sorted(fragments, key=lambda f: f['start_ms'])
    if len(ordered) == 2 and ordered[0]['end_ms'] > ordered[1]['start_ms']:
        return {**base, 'reason': 'Source fragments overlap'}

    review_checks = [
        'Does the reaction refer to the preceding claim?',
        'Is a hypothetical statement, negation or later correction lost?',
        'Does the teaser reveal the ending or imply a different chronology?',
        'Can an unfamiliar viewer identify the people and stakes?',
    ]

    # Detect reordering: if user-supplied order doesn't match temporal order
    reordered = False
    if len(unit_ids) == 2:
        id_to_start = {f['semantic_unit_id']: f['start_ms'] for f in fragments}
        if id_to_start[unit_ids[0]] > id_to_start[unit_ids[1]]:
            reordered = True

    # Detect non-adjacency
    nonadjacent = False
    if len(ordered) == 2:
        # Check if there are units in between
        all_unit_starts = (
            (u.get('start_ms', 0), u.get('semantic_unit_id'))
            for u in raw_units
            if isinstance(u, dict) and _safe_str_id(u.get('semantic_unit_id')) and _validate_timestamp_ms(u.get('start_ms'), 'start_ms')
        )
        selected_set = set(unit_ids)
        between = [
            uid for start, uid in all_unit_starts
            if uid not in selected_set
            and isinstance(uid, str)
            and ordered[0]['end_ms'] <= start <= ordered[1]['start_ms']
        ]
        if between:
            nonadjacent = True

    # Multiple speakers flag
    multiple_speakers = len(all_speaker_ids) > 1

    # --- Parent time bounds check ---
    parent_start = chapter.get('start_ms')
    parent_end = chapter.get('end_ms')
    has_parent_bounds = (
        _validate_timestamp_ms(parent_start, 'parent_start_ms')
        and _validate_timestamp_ms(parent_end, 'parent_end_ms')
        and parent_start < parent_end
    )
    if ('start_ms' in chapter or 'end_ms' in chapter) and not has_parent_bounds:
        return {**base,'reason':'Present parent story bounds are invalid'}

    if has_parent_bounds:
        for f in fragments:
            if f['start_ms'] < parent_start or f['end_ms'] > parent_end:
                return {**base, 'reason': 'Fragment falls outside parent story time bounds'}

    result = {
        **base,
        'status': 'requires_editor_review',
        'reason': 'Structural checks passed; meaning is not certified',
        'story_id': chapter.get('story_id'),
        'fragments': fragments,
        'duration_ms': sum(f['end_ms'] - f['start_ms'] for f in fragments),
        'review_checks': review_checks,
    }

    # Flags
    flags = []
    if reordered:
        flags.append('reordered')
    if nonadjacent:
        flags.append('nonadjacent')
    if multiple_speakers:
        flags.append('multiple_speakers')
    if flags:
        result['flags'] = flags

    # Uncertainty flag for fixtures without parent bounds
    if not has_parent_bounds:
        result['uncertainty'] = 'parent_bounds_missing'

    return result
