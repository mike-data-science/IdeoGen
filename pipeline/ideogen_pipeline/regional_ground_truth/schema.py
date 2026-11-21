"""RegionalVisualGroundTruthV1: human facts and assistance remain separate."""
import math
import re

VERSION = 'regional_visual_ground_truth_v1'
CLASSES = {'EXACT_SOURCE', 'TRANSFORMED_SOURCE', 'SOURCE_NATIVE_LAYOUT', 'MIXED_SOURCE_AND_INSERT', 'INSERTED_VISUAL', 'UNKNOWN'}
SOURCE_CLASSES = {'EXACT_SOURCE', 'TRANSFORMED_SOURCE', 'SOURCE_NATIVE_LAYOUT'}
REGIONAL = {'SOURCE', 'INSERTED', 'UNKNOWN'}
CONFIDENCE = {'HIGH', 'MEDIUM', 'LOW'}
VISUAL_CONTENT = {'TALKING_HEAD', 'SUPPORTING_FOOTAGE', 'STILL_IMAGE', 'COMPOSED_LAYOUT', 'GRAPHIC', 'SCREEN_RECORDING', 'OTHER_VISUAL', 'CANNOT_TELL'}


def timestamp(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError('Timestamp must be finite non-negative milliseconds')
    return round(value)


def validate_region(region):
    box = region.get('bbox', [])
    if len(box) != 4 or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in box):
        raise ValueError('Region requires a normalized xywh box')
    if min(box) < 0 or min(box[2:]) <= 0 or box[0]+box[2] > 1.00001 or box[1]+box[3] > 1.00001:
        raise ValueError('Region outside normalized canvas')


def decision(value):
    if not isinstance(value, dict) or value.get('classification') not in CLASSES or value.get('regional_provenance') not in REGIONAL or value.get('confidence') not in CONFIDENCE:
        raise ValueError('Choose a classification, regional provenance and confidence; Unknown is valid')
    if value['classification'] in SOURCE_CLASSES and value['regional_provenance'] != 'SOURCE':
        raise ValueError('Source classification requires Source region provenance')
    if value['classification'] == 'INSERTED_VISUAL' and value['regional_provenance'] != 'INSERTED':
        raise ValueError('Inserted classification requires Inserted region provenance')
    notes = value.get('notes', '')
    if not isinstance(notes, str) or len(notes) > 2000:
        raise ValueError('Notes must be at most 2000 characters')
    result = {key: value[key] for key in ['classification', 'regional_provenance', 'confidence']} | {'notes': notes}
    if 'visual_content' in value:
        if not isinstance(value['visual_content'],str) or value['visual_content'] not in VISUAL_CONTENT:
            raise ValueError('Choose a valid visible-content observation')
        result['visual_content'] = value['visual_content']
    return result


def reviewer_id(value):
    if not isinstance(value, str) or not re.fullmatch(r'[\w .@-]{1,80}', value) or not value.strip():
        raise ValueError('Enter a reviewer name (1–80 characters)')
    return value.strip()


def interval(value, item):
    value = value or {'start_ms': None, 'end_ms': None}
    a, b = value.get('start_ms'), value.get('end_ms')
    if a is None and b is None:
        return {'start_ms': None, 'end_ms': None}
    a, b = timestamp(a), timestamp(b)
    if a >= b or b > item['edited_duration_ms'] or not a <= item['edited_timestamp_ms'] <= b:
        raise ValueError('Boundary range must contain this moment and stay inside the media')
    return {'start_ms': a, 'end_ms': b}
