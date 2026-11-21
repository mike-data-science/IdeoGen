"""Eligibility for a paired editing review using saved source and execution data."""
from ..candidates.selection import candidate_signature
from ..file_hash import sha256_file


def assess_editing_pair(a, b):
    reasons = []
    for field in ('source_sha256', 'candidate_input_hash', 'word_transcript_hash'):
        if not a.get(field) or a[field] != b.get(field):
            reasons.append('different_or_missing_' + field)
    if not b.get('validated_thesis') or not b.get('retention_thesis_map'):
        reasons.append('thesis_did_not_reach_retention')
    if not a.get('retained_spans') or not b.get('retained_spans'):
        reasons.append('missing_executed_spans')
    elif candidate_signature(a['retained_spans']) == candidate_signature(b['retained_spans']):
        reasons.append('unchanged_edit')
    if a.get('media_sha256') and a.get('media_sha256') == b.get('media_sha256'):
        reasons.append('byte_identical_media')
    return {'eligible': not reasons, 'reasons': reasons, 'scope': 'fixed_candidate_editing'}


def write_review_pair(a, b, media_a, media_b, destination):
    """Create a reviewer ZIP only after checking source inputs, edits and media."""
    from zipfile import ZipFile, ZIP_DEFLATED
    a = {**a, 'media_sha256': sha256_file(media_a)}
    b = {**b, 'media_sha256': sha256_file(media_b)}
    decision = assess_editing_pair(a, b)
    if not decision['eligible']:
        raise ValueError('Editing review withheld: ' + ', '.join(decision['reasons']))
    with ZipFile(destination, 'w', ZIP_DEFLATED) as archive:
        archive.write(media_a, 'A.mp4')
        archive.write(media_b, 'B.mp4')
    return decision
