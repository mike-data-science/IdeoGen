"""Explicit target, pixel provenance and independent canvas/source judgments."""
import copy
from .schema import CONFIDENCE, VISUAL_CONTENT, validate_region

VERSION = 'regional_provenance_contract_v2'
PROVENANCE = {'EXACT_SOURCE', 'TRANSFORMED_SOURCE', 'INSERTED', 'MIXED_SOURCE_AND_INSERT', 'UNKNOWN'}
COMPOSITION = {'FULL_FRAME', 'SPLIT_SCREEN', 'PICTURE_IN_PICTURE', 'OVERLAY', 'OTHER', 'UNKNOWN'}
BOXES = {'FULL_FRAME': [0, 0, 1, 1], 'TOP_REGION': [0, 0, 1, .5], 'BOTTOM_REGION': [0, .5, 1, .5],
         'LEFT_REGION': [0, 0, .5, 1], 'RIGHT_REGION': [.5, 0, .5, 1]}


def target_for(region):
    validate_region(region)
    bbox = list(region['bbox'])
    return {'scope': next((key for key, value in BOXES.items() if bbox == value), 'CUSTOM_REGION'), 'bbox': bbox}


def decision_v2(value, item, *, revealed=False):
    if not isinstance(value, dict) or value.get('schema_version') != VERSION:
        raise ValueError('A versioned provenance v2 decision is required')
    allowed = {'schema_version', 'target', 'pixel_provenance', 'provenance_confidence', 'composition',
               'candidate_source_identity', 'candidate_source_time_result', 'legacy_semantics', 'notes', 'visual_content'}
    if set(value) - allowed or value.get('legacy_semantics') is not False:
        raise ValueError('New answers cannot declare legacy semantics or unsupported fields')
    target = value.get('target')
    if not isinstance(target, dict) or target != target_for(item['region']):
        raise ValueError('Decision target must match the frozen item region')
    validate_region(target)
    if not isinstance(value.get('pixel_provenance'), str) or value['pixel_provenance'] not in PROVENANCE or not isinstance(value.get('provenance_confidence'), str) or value['provenance_confidence'] not in CONFIDENCE:
        raise ValueError('Choose target provenance and provenance confidence; UNKNOWN + HIGH is valid')
    composition = value.get('composition')
    if not isinstance(composition, dict) or set(composition) != {'scope', 'value', 'source_native'} or not all(isinstance(v, str) for v in composition.values()) or composition['scope'] != 'FULL_FRAME' or composition['value'] not in COMPOSITION or composition['source_native'] not in {'YES', 'NO', 'UNKNOWN'}:
        raise ValueError('Composition is an independent full-frame judgment')
    identity, result = value.get('candidate_source_identity'), value.get('candidate_source_time_result')
    if not isinstance(result, str) or result not in {'CORRECT', 'INCORRECT', 'UNKNOWN'}:
        raise ValueError('Choose source timestamp correctness independently')
    if not revealed and (identity is not None or result != 'UNKNOWN' or composition['source_native'] != 'UNKNOWN'):
        raise ValueError('Source evidence is unavailable during blind review')
    if revealed and identity != item.get('source_media_hash'):
        raise ValueError('Candidate identity must match the frozen source, or null when unavailable')
    if result != 'UNKNOWN' and not identity:
        raise ValueError('There is no source candidate to verify')
    if result != 'UNKNOWN' and item['machine']['candidate_ms'] is None:
        raise ValueError('There is no recorded candidate timestamp to judge')
    if composition['source_native'] != 'UNKNOWN' and not identity:
        raise ValueError('Source-native composition cannot be checked without an original source')
    if revealed and not identity and value['pixel_provenance'] != 'UNKNOWN':
        raise ValueError('No candidate source identity: provenance must remain UNKNOWN')
    notes = value.get('notes', '')
    if not isinstance(notes, str) or len(notes) > 2000:
        raise ValueError('Notes must be at most 2000 characters')
    if 'visual_content' in value and (not isinstance(value['visual_content'], str) or value['visual_content'] not in VISUAL_CONTENT):
        raise ValueError('Invalid visible content')
    return copy.deepcopy(value) | {'notes': notes}


def adapt_v1(row, channel='assisted_review'):
    """Read-only view; ambiguous legacy meanings never acquire new certainty."""
    old = row.get(channel)
    if not old:
        return None
    label = 'UNKNOWN'
    identity = row.get('provenance', {}).get('source_media_hash') if channel == 'assisted_review' and row.get('machine_evidence_revealed') else None
    # Blind impressions are not final pixel truth. Legacy crop-only transforms are ambiguous.
    if channel == 'assisted_review' and identity:
        if old.get('classification') == 'EXACT_SOURCE' and old.get('regional_provenance') == 'SOURCE':
            label = 'EXACT_SOURCE'
        elif old.get('classification') == 'INSERTED_VISUAL' and old.get('regional_provenance') == 'INSERTED':
            label = 'INSERTED'
    source = row.get('source_timestamp') or {}
    return {'schema_version': VERSION, 'target': target_for(row['region']), 'pixel_provenance': label,
            'provenance_confidence': old.get('confidence') if label != 'UNKNOWN' else None,
            'composition': {'scope': 'FULL_FRAME', 'value': 'UNKNOWN', 'source_native': 'UNKNOWN'},
            'candidate_source_identity': identity,
            'candidate_source_time_result': {'YES': 'CORRECT', 'NO': 'INCORRECT'}.get(source.get('correct'), 'UNKNOWN') if identity and source.get('candidate_ms') is not None else 'UNKNOWN',
            'legacy_semantics': True, 'legacy_review_confidence': old.get('confidence'), 'notes': old.get('notes', ''),
            'legacy_uncertainty': ['v1 exactness was human visual judgment, not pixel equality.', 'Composition scope and provenance confidence may be ambiguous; original row remains authoritative.']}


def review_decision(row, channel='final'):
    selected = ('assisted_review' if row.get('machine_evidence_revealed') else 'blind_review') if channel == 'final' else channel
    if row.get('schema_version') == VERSION:
        value = copy.deepcopy(row.get(selected))
        if value and selected == 'blind_review':
            value['pixel_provenance'] = 'UNKNOWN'
        return value
    return adapt_v1(row, selected)
