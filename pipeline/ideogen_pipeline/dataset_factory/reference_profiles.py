"""Positive editorial references require the latest explicit human approval."""
from types import SimpleNamespace

from ..video_intelligence.review import review_history
from ..video_intelligence.reference_shorts import _cached_documents, project_reference_shorts


def learning_eligibility(registry):
    examples, labels = registry.read('examples'), registry.read('human_labels')
    result = []
    for short in registry.read('shorts'):
        history, current = review_history(short['short_id'], examples, labels)
        status = current['label']['status'] if current else 'unreviewed'
        result.append({'short_id': short['short_id'], 'source_id': short.get('source_id'),
                       'selection_verdict': None, 'edit_verdict': None,
                       'overall_human_review': status, 'reference_eligible': status == 'approved',
                       'review_count': len(history), 'approval': current if status == 'approved' else None,
                       'usage': 'positive_reference' if status == 'approved' else 'diagnostic_only' if status == 'needs_fix'
                       else 'negative_or_preference_only' if status == 'rejected' else 'excluded'})
    return result


def reference_edit_profiles(registry):
    eligible = {r['short_id']: r for r in learning_eligibility(registry) if r['reference_eligible']}
    if not eligible:
        return []
    source_ids = list(dict.fromkeys(r['source_id'] for r in eligible.values() if r['source_id']))
    identity = SimpleNamespace(dataset_source_ids=source_ids, source_id='reference_profiles')
    mappings = project_reference_shorts(identity, registry.root, [])
    documents, _ = _cached_documents(registry.root)
    examples = registry.read('examples')
    result = []
    for mapping in mappings:
        if mapping['short_id'] not in eligible or not mapping['retained_source_spans']:
            continue
        spans = mapping['retained_source_spans']
        ordered = sorted(spans, key=lambda s: s.get('short_start_s', float('inf')))
        doc = documents.get(mapping['provenance'].get('artifact_ref'), {})
        cfg = doc.get('generation_config_snapshot') or {}
        tracks = doc.get('tracks') or {}
        video = next(iter(tracks.get('video') or []), {})
        captions = next(iter(tracks.get('captions') or []), {})
        headline = next(iter(tracks.get('headline') or []), None)
        example = next((e for e in reversed(examples) if e['short_id'] == mapping['short_id']), {})
        lengths = [s['source_end_s']-s['source_start_s'] for s in spans]
        result.append({**eligible[mapping['short_id']], 'schema_version': 'reference_edit_profile_v1',
            'alignment_state': mapping['alignment_state'], 'mapping_method': mapping['source_mapping_method'],
            'retained_source_spans': ordered, 'verified_removed_spans': mapping['verified_removed_spans'],
            'candidate_gaps': mapping['candidate_gaps'], 'reordered_spans': mapping['reordered_spans'],
            'recorded_removal_decisions': (doc.get('edit_decisions') or {}).get('removed_ranges'),
            'duration_s': mapping['duration_s'], 'mapped_retained_duration_s': sum(lengths),
            'opening_source_span': ordered[0], 'average_retained_segment_length_s': sum(lengths)/len(lengths),
            'retained_join_count': max(0,len(spans)-1),
            'number_of_cuts': None,
            'hook_wording': headline.get('text') if headline else None,
            'hook_type': (doc.get('story_recut') or {}).get('hook_type') or (example.get('story_dna') or {}).get('opening_type'),
            'story_evidence': example.get('story_dna'), 'ending_payoff_behavior': (example.get('story_dna') or {}).get('ending_complete'),
            'clip_style_id': (cfg.get('layout') or {}).get('clip_style_preset_id'),
            'frame_ratio': (video.get('viewport') or {}).get('aspect_ratio'),
            'recorded_source_crop': cfg.get('source_crop'),
            'manual_crop': cfg.get('source_crop') if ((cfg.get('user_overrides') or {}).get('manual_choices') or {}).get('crop') is True else None,
            'persistent_headline': headline,
            'caption_preset': (cfg.get('captions') or {}).get('preset_id'),
            'caption_position': (captions.get('style') or {}).get('position') or ((cfg.get('user_overrides') or {}).get('positions') or {}).get('caption'),
            'logo_state': bool(tracks.get('logo')) if 'logo' in tracks else None,
            'provenance': mapping['provenance']})
    return result


def editorial_hints(profiles):
    """Bounded structure only: never send another video's words or timestamps."""
    result = []
    for p in profiles or []:
        if p.get('schema_version') != 'reference_edit_profile_v1' or p.get('reference_eligible') is not True or p.get('overall_human_review') != 'approved' or (p.get('approval') or {}).get('label', {}).get('status') != 'approved':
            raise ValueError('Only explicitly approved ReferenceEditProfiles can be positive examples')
        if not p.get('retained_source_spans'):
            raise ValueError('Reference source mapping required')
        result.append({'reference_short_id':p['short_id'], 'duration_s':p.get('duration_s'),
                       'retained_span_count':len(p['retained_source_spans']),
                       'average_retained_segment_length_s':p.get('average_retained_segment_length_s'),
                       'retained_join_count':p.get('retained_join_count'), 'clip_style_id':p.get('clip_style_id'),
                       'mapping_state':p.get('alignment_state')})
        if len(result) == 3:
            break
    return result
