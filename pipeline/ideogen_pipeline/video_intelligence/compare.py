"""Source-scoped read projections; preferences remain owned by Dataset Factory."""
from pathlib import Path

from ..dataset_factory.contracts import PREFERENCES, REASON_TAGS
from .library import _rows
from .reference_shorts import project_reference_detail


def project_compare(root: Path, identity_id: str, source_ids: list[str], overlays: list[dict],
                    reviews: list, short_a: str | None = None, short_b: str | None = None) -> dict:
    review_by_id = {row.short_id: row for row in reviews if row.source_identity == identity_id}
    candidates = []
    for overlay in overlays:
        review = review_by_id.get(overlay['short_id'])
        candidates.append({**overlay, 'short_type': review.short_type if review else 'unknown',
                           'current_status': review.current_status if review else 'unreviewed',
                           'evidence_availability': review.evidence_availability if review else {},
                           'performance_available': review.performance_available if review else False})
    result = {'schema_version': 'compare_projection_v1', 'identity_id': identity_id,
              'candidates': candidates, 'pair': None,
              'options': {'outcomes': sorted(PREFERENCES), 'reason_tags': sorted(REASON_TAGS)}}
    if short_a is None and short_b is None:
        return result
    by_id = {row['short_id']: row for row in candidates}
    if short_a not in by_id or short_b not in by_id:
        raise ValueError('Cannot compare these edits in this mode: short is not linked to this source')
    if short_a == short_b:
        raise ValueError('Choose two different shorts')
    records = {row['short_id']: row for row in _rows(root / 'shorts_v1.jsonl')}
    # Match the existing Dataset writer: last appended example supplies known story ID.
    stories = {row['short_id']: row.get('story_id') for row in _rows(root / 'training_examples_v1.jsonl')}
    a_story, b_story = stories.get(short_a), stories.get(short_b)
    story_state = 'compatible' if a_story and a_story == b_story else 'different' if a_story and b_story else 'unknown'
    native = all(sid in records and records[sid]['source_id'] in source_ids for sid in (short_a, short_b))
    same_source = native and records[short_a]['source_id'] == records[short_b]['source_id']
    media = all(by_id[sid].get('media_url') for sid in (short_a, short_b))
    reason = ('Different known stories' if story_state == 'different' else
              'Dataset source relationships differ or registration is missing' if not same_source else
              'Short media unavailable' if not media else None)
    history = []
    for preference in _rows(root / 'preferences_v1.jsonl'):
        if {preference['short_a_id'], preference['short_b_id']} == {short_a, short_b}:
            outcome = preference['outcome']
            if preference['short_a_id'] != short_a:
                outcome = {'A>B': 'B>A', 'B>A': 'A>B'}.get(outcome, outcome)
            history.append({**preference, 'display_outcome': outcome})
    performance = _rows(root / 'performance_v1.jsonl')
    sides = []
    for sid in (short_a, short_b):
        detail = project_reference_detail(root, sid, source_ids)
        sides.append({**by_id[sid], 'story_id': stories.get(sid), 'evidence': detail['evidence'],
                      'caption_words': detail['caption_words'], 'evidence_provenance': detail['provenance'],
                      'performance': [row for row in performance if row.get('short_id') == sid]})
    result['pair'] = {'a': sides[0], 'b': sides[1], 'story_compatibility': story_state,
                      'can_save': reason is None, 'save_block_reason': reason,
                      'preference_count': len(history), 'history': history,
                      'latest_preference': history[-1] if history else None}
    return result
