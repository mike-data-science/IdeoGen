"""Read-only ReferenceDNA and operation-specific local retrieval.

Verification is a reviewed, hash-addressed sidecar, not a new Dataset collection.
This module does not call models, write records, or participate in CREATE yet.
"""
from __future__ import annotations

import copy
import math
import re
from types import SimpleNamespace

from ..video_intelligence.reference_shorts import _cached_documents, project_reference_shorts
from ..video_intelligence.review import review_history

VERSION = 'reference_dna_v1'
OPERATIONS = ('presentation_reference', 'selection_reference', 'retention_reference',
              'motion_reference', 'broll_reference')
EXCLUSIONS = {'source_ids', 'source_identity_ids', 'job_ids', 'short_ids', 'creator_ids'}
GENERATED_ORIGINS = {'ideogen', 'opus', 'vizard', 'submagic'}
MOTION_TYPES = {'zoom_punch_in', 'crop_reframe', 'layout_change', 'text_animation', 'punch_in'}
BROLL_TYPES = {'b_roll', 'b_roll_candidate', 'inserted_image_candidate'}


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _range(value):
    return isinstance(value, list) and len(value) == 2 and all(_number(x) for x in value) and 0 <= value[0] < value[1]


def _refs(value):
    return isinstance(value, list) and bool(value) and all(isinstance(x, (str, dict)) and bool(x) for x in value)


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _uri(value):
    return value.get('uri') if isinstance(value, dict) else value


def _tokens(value):
    stop = {'the', 'a', 'an', 'of', 'to', 'and', 'in', 'is', 'it', 'this', 'that'}
    return set(re.findall(r'[\w]+', str(value or '').casefold())) - stop


def _identity_view(identity):
    row = identity if isinstance(identity, dict) else vars(identity)
    return {**row, 'identity_id': row.get('identity_id') or row.get('source_id'),
            'identity_state': row.get('identity_state') or row.get('match_status', 'unresolved')}


def _professional_verification(short, verification, generated):
    professional = verification.get('professional_provenance') or {}
    return bool(not generated and short.get('origin') == 'human' and isinstance(professional, dict)
        and verification.get('schema_version') == 'reference_verification_v1'
        and verification.get('short_id') == short.get('short_id')
        and re.fullmatch(r'[0-9a-f]{64}', str(verification.get('final_sha256', '')))
        and verification.get('final_sha256') == (short.get('media') or {}).get('sha256')
        and _text(verification.get('reviewer')) and _text(verification.get('created_at'))
        and _refs(verification.get('evidence_refs'))
        and professional.get('status') == 'verified' and _refs(professional.get('evidence_refs')))


def _pair_verification(short, source, mapping, verification, identity):
    """Verify binding and reviewed scope; generic aligned is never Tier A."""
    v = verification or {}
    professional = v.get('professional_provenance') or {}
    generated = short.get('origin') in GENERATED_ORIGINS or mapping.get('alignment_state') == 'known_generation'
    if not isinstance(professional, dict) or not isinstance(v.get('verified_retained_units', []), list):
        return False, generated, []
    valid = bool(_professional_verification(short, v, generated) and source
        and v.get('source_id') == short.get('source_id') == source.get('source_id')
        and re.fullmatch(r'[0-9a-f]{64}', str(v.get('source_sha256', '')))
        and v.get('source_sha256') == (source.get('media') or {}).get('sha256')
        and v.get('identity_state') == 'verified' and _text(v.get('source_identity_id'))
        and mapping.get('alignment_state') in {'partial', 'verified'})
    valid = (valid and identity is not None and identity.get('identity_state') == 'verified'
             and identity.get('identity_id') == v.get('source_identity_id')
             and short.get('source_id') in (identity.get('dataset_source_ids') or []))
    accepted = []
    for unit in v.get('verified_retained_units') or []:
        if not isinstance(unit, dict) or not _range(unit.get('source_s')) or not _range(unit.get('output_s')) or not _refs(unit.get('evidence_refs')):
            return False, generated, []
        if source and (unit['source_s'][1] > source['duration_s'] or unit['output_s'][1] > short['duration_s'] + .05):
            return False, generated, []
        if not any(unit['source_s'] == [span['source_start_s'], span['source_end_s']]
                   and unit['output_s'] == [span.get('short_start_s'), span.get('short_end_s')]
                   for span in mapping.get('retained_source_spans') or []):
            return False, generated, []
        accepted.append(copy.deepcopy(unit))
    accepted.sort(key=lambda u: (u['output_s'][0], u['source_s'][0]))
    if any(left['output_s'][1] > right['output_s'][0] for left, right in zip(accepted, accepted[1:])):
        return False, generated, []
    if any(max(a['source_s'][0], b['source_s'][0]) < min(a['source_s'][1], b['source_s'][1])
           for i, a in enumerate(accepted) for b in accepted[i+1:]):
        return False, generated, []
    return bool(valid and accepted), generated, accepted if valid else []


def _observations(analysis, types, final_duration):
    # Sparse derived candidates/configured effects are not verified motion/B-roll.
    return [copy.deepcopy(event) for event in analysis.get('visual_edits') or []
            if event.get('type') in types and (event.get('status') == 'verified' or event.get('source') == 'human')
            and _refs(event.get('evidence')) and _number(event.get('final_start_ms')) and _number(event.get('final_end_ms'))
            and 0 <= event['final_start_ms'] < event['final_end_ms'] <= final_duration * 1000 + 50]


def build_reference_dna(short, *, source=None, example=None, review=None, history_count=0,
                        mapping=None, analysis=None, presentation=None, verification=None, identity=None,
                        final_analysis=None, source_binding=None, validated_gaps=None, visual_grammar=None):
    """Project one existing record; inputs/observations remain immutable."""
    example, mapping, analysis, presentation = example or {}, mapping or {}, analysis or {}, presentation or {}
    identity = _identity_view(identity) if identity is not None and short.get('source_id') else None
    source = source if source and source.get('source_id') == short.get('source_id') else None
    v = verification or {}
    paired, generated, retained = _pair_verification(short, source, mapping, v, identity)
    status = ((review or {}).get('label') or {}).get('status', 'unreviewed')
    approved = status == 'approved'
    warnings = []
    if generated: warnings.append('Generated mapping is not independent professional editing evidence.')
    if not paired: warnings.append('No hash-bound verified professional source/edit scope; source operations excluded.')
    gaps = mapping.get('candidate_gaps') or []
    if gaps: warnings.append('Unresolved or conflicted gaps exclude retention guidance.')
    if identity and identity.get('identity_state') != 'verified': warnings.append('SourceIdentity relationship is not verified; identities remain separate.')
    removed = []
    for gap in mapping.get('verified_removed_spans') or []:
        a, b = gap.get('source_start_s'), gap.get('source_end_s')
        if paired and gap.get('classification') == 'verified_removed_gap' and _range([a, b]) and any(u['source_s'][1] == a for u in retained) and any(u['source_s'][0] == b for u in retained):
            removed.append({'source_s': [a,b], 'classification': 'verified_removed_gap',
                            'evidence_refs': list(v['evidence_refs']), 'confidence': gap.get('confidence')})
    reordered = paired and any(a['source_s'][0] > b['source_s'][0] for a, b in zip(retained, retained[1:]))
    ratio = None
    if paired and not gaps and not reordered:
        complete = retained[0]['output_s'][0] == 0 and abs(retained[-1]['output_s'][1] - short['duration_s']) <= .05 and all(a['output_s'][1] == b['output_s'][0] for a,b in zip(retained,retained[1:]))
        internal = [[a['source_s'][1], b['source_s'][0]] for a,b in zip(retained,retained[1:]) if b['source_s'][0] > a['source_s'][1]]
        if complete and all(gap in [r['source_s'] for r in removed] for gap in internal):
            envelope = retained[-1]['source_s'][1] - retained[0]['source_s'][0]
            ratio = round(1 - sum(u['source_s'][1] - u['source_s'][0] for u in retained) / envelope, 6)
    motion = _observations(analysis, MOTION_TYPES, short['duration_s'])
    broll = _observations(analysis, BROLL_TYPES, short['duration_s'])
    story = example.get('story_dna') or {}
    provenance = short.get('provenance') or {}
    eligible = {}
    supported = {'presentation_reference': bool(short.get('media')),
                 'selection_reference': paired and bool(story.get('source_story_id') and story.get('evidence_refs')),
                 'retention_reference': paired and not gaps,
                 'motion_reference': bool(motion), 'broll_reference': bool(broll)}
    teachings = {'presentation_reference': ['recorded_presentation', 'final_duration'],
                 'selection_reference': ['verified_selected_source_units', 'recorded_story_structure'],
                 'retention_reference': ['KEEP', *(['REMOVE'] if removed else []), *(['MOVE'] if reordered else [])],
                 'motion_reference': ['verified_observed_motion'], 'broll_reference': ['verified_observed_insertions']}
    for op in OPERATIONS:
        allowed = approved and bool(supported[op])
        eligible[op] = {'eligible': allowed, 'allowed_teaching': teachings[op] if allowed else [],
                        'reasons': ([] if approved else ['Latest explicit review is not Approved.']) + ([] if supported[op] else ['Required operation-specific evidence is unavailable or unresolved.'])}
    caption = presentation.get('caption_family')
    recorded_family = (example.get('caption_dna') or {}).get('font_class')
    if not caption and recorded_family not in {None, 'unknown'}: caption = recorded_family
    topic = provenance.get('display_title') or provenance.get('title') or provenance.get('display_name') or mapping.get('display_title')
    dna = {'schema_version': VERSION, 'reference_id': short['short_id'],
        'identity': {'short_id': short['short_id'], 'source_id': short.get('source_id'),
                     'source_identity_id': identity.get('identity_id') if identity else v.get('source_identity_id') if paired else None,
                     'identity_state': identity.get('identity_state') if identity else 'verified' if paired else 'unresolved',
                     'job_id': provenance.get('job_id'), 'creator_id': provenance.get('creator_id'),
                     'style_id': presentation.get('style_id'), 'profile_id': provenance.get('profile_id')},
        'reference_type': 'generated' if generated else 'paired_verified' if paired else 'paired_unverified' if short.get('source_id') else 'final_only',
        'trust': {'tier': 'A' if paired else 'C', 'professional_provenance': 'verified' if _professional_verification(short, v, generated) else 'not_professional' if generated else 'unknown',
                  'generated': generated, 'alignment_state': mapping.get('alignment_state', 'unavailable'),
                  'latest_review': status, 'latest_review_id': (review or {}).get('label_id'), 'review_count': history_count,
                  'verified_unit_count': len(retained), 'unresolved_gap_count': len(gaps)},
        'eligibility': eligible,
        'story': {'topic': topic, 'opening_type': story.get('opening_type'),
                  'source_story_id': story.get('source_story_id') if paired else None, 'payoff_position_s': story.get('time_to_payoff_s')},
        'edit': {'retained_units': retained, 'verified_removed_units': removed,
                 'reorder_evidence': {'source_order_preserved': not reordered, 'evidence_refs': v['evidence_refs']} if paired else None,
                 'source_duration_s': source.get('duration_s') if source else None, 'final_duration_s': short.get('duration_s'),
                 'compression_ratio': ratio, 'compression_basis': 'verified_source_envelope' if ratio is not None else None},
        'presentation': {'caption_family': caption, 'headline_presence': presentation.get('headline_presence'), 'layout_family': presentation.get('layout_family')},
        'motion': {'observed_event_types': sorted({e['type'] for e in motion}),
                   'cadence_summary': {'event_count': len(motion), 'coverage': 'verified_events_only_not_dense_coverage'} if motion else None},
        'broll': {'observed_insert_count': len(broll) if broll else None,
                  'observed_modes': sorted({e['details']['placement'] for e in broll if (e.get('details') or {}).get('placement')}),
                  'semantic_purpose_status': 'recorded' if broll and all((e.get('details') or {}).get('semantic_purpose') for e in broll) else 'unknown'},
        'provenance': {'method': 'existing_dataset_reference_projection_v1',
                       'evidence_refs': [copy.deepcopy(short.get('media')), *copy.deepcopy(v.get('evidence_refs') or [])],
                       'review_ref': {key: (review or {}).get(key) for key in ('label_id','storage','example_id','position')},
                       'confidence': None, 'uncertainty': list(warnings),
                       'observation_evidence_refs': [e['evidence'] for e in motion+broll]}, 'warnings': warnings}
    if _number(short.get('duration_s')) and short['duration_s'] > 0:
        from ..reverse_edit.reference_video import enrich_reference_dna
        dna = enrich_reference_dna(dna, analysis=analysis, final_analysis=final_analysis, source_mapping=mapping,
                                   source_binding=source_binding, validated_gaps=validated_gaps)
        if visual_grammar:
            from ..reverse_edit.visual_grammar import apply_visual_grammar
            dna = apply_visual_grammar(dna, visual_grammar)
    return dna


def project_reference_dna(registry, identities=()):
    """Load existing hash-verified JSON and current append-order judgments once."""
    shorts, examples, sources, labels = [registry.read(k) for k in ('shorts','examples','sources','human_labels')]
    docs, available = _cached_documents(registry.root)
    source_ids = sorted({s['source_id'] for s in shorts if s.get('source_id')})
    mappings = {r['short_id']: r for r in project_reference_shorts(SimpleNamespace(dataset_source_ids=source_ids), registry.root, [],
                                                                cached_documents=(docs, available))} if source_ids else {}
    owners = {}
    for identity in identities:
        row = _identity_view(identity)
        for sid in row.get('dataset_source_ids') or []: owners.setdefault(sid, []).append(row)
    result = []
    for short in sorted(shorts, key=lambda s: s['short_id']):
        matching = [e for e in examples if e.get('short_id') == short['short_id'] and e.get('source_id') == short.get('source_id')]
        example = max(matching, key=lambda e: (e.get('created_at',''),e.get('example_id','')), default={})
        refs = {**(short.get('provenance') or {}).get('artifact_refs',{}), **(example.get('provenance') or {}).get('artifact_refs',{})}
        mapping = mappings.get(short['short_id'], {})
        timeline = docs.get(mapping.get('provenance',{}).get('artifact_ref'), {})
        cfg = timeline.get('generation_config_snapshot') or {}
        present = {'caption_family': (cfg.get('captions') or {}).get('preset_id'),
                   'headline_presence': bool(timeline['tracks'].get('headline')) if 'tracks' in timeline else None,
                   'layout_family': (cfg.get('layout') or {}).get('template_id') or (cfg.get('layout') or {}).get('clip_style_preset_id'),
                   'style_id': (cfg.get('layout') or {}).get('clip_style_preset_id')}
        candidates = owners.get(short.get('source_id'), [])
        identity = candidates[0] if len(candidates)==1 else {'identity_id':None,'identity_state':'conflict'} if candidates else None
        history, review = review_history(short['short_id'], examples, labels)
        verification_ref = refs.get('reference_verification')
        review_evidence = ((review or {}).get('label') or {}).get('evidence_ref')
        if docs.get(_uri(review_evidence), {}).get('schema_version') == 'reference_verification_v1':
            verification_ref = review_evidence
        analysis = docs.get(_uri(refs.get('reverse_edit')), {})
        if (analysis.get('identities') or {}).get('edited_short_id') != short['short_id']:
            analysis = {}  # A hash-valid artifact for another short is still unrelated evidence.
        result.append(build_reference_dna(short, source=next((s for s in sources if s['source_id']==short.get('source_id')),None),
            example=example, review=review, history_count=len(history), mapping=mapping, presentation=present,
            analysis=analysis, verification=docs.get(_uri(verification_ref),{}), identity=identity,
            visual_grammar=docs.get(_uri(refs.get('visual_grammar')))))
        result[-1]['provenance']['evidence_refs'].extend(value for value in refs.values() if value)
        result[-1]['provenance']['verification_ref'] = copy.deepcopy(verification_ref)
        if mapping.get('provenance', {}).get('artifact_ref'):
            result[-1]['provenance']['evidence_refs'].append(mapping['provenance']['artifact_ref'])
    return result


def retrieve_references(references, candidate, operation, *, creator_id=None, style_id=None, profile_id=None, limit=3, exclusions=None):
    """Rank eligible local cases by recorded structural/text relevance, never order."""
    if operation not in OPERATIONS: raise ValueError('Unknown reference operation')
    if isinstance(limit,bool) or not isinstance(limit,int) or not 1 <= limit <= 20: raise ValueError('Reference limit must be1–20')
    exclusions = exclusions or {}
    if set(exclusions) - EXCLUSIONS: raise ValueError('Unknown holdout exclusion field')
    if any(not isinstance(v,(list,tuple,set)) or any(not isinstance(x,str) or not x for x in v) for v in exclusions.values()): raise ValueError('Holdout exclusions require ID lists')
    keys = {'source_ids':'source_id','source_identity_ids':'source_identity_id','job_ids':'job_id','short_ids':'short_id','creator_ids':'creator_id'}
    result = []
    query = _tokens(candidate.get('topic_summary') or candidate.get('topic') or candidate.get('transcript'))
    for ref in references:
        if ref.get('schema_version') != VERSION: raise ValueError('Unsupported ReferenceDNA version')
        eligibility = ref['eligibility'][operation]
        if not eligibility['eligible'] or any(values and (not ref['identity'].get(keys[k]) or ref['identity'].get(keys[k]) in values)
                                              for k,values in exclusions.items()): continue
        evidence, reasons, score = {}, [], 0.0
        topic = _tokens(ref['story'].get('topic'))
        if query and topic:
            similarity = len(query & topic) / len(query | topic)
            evidence['topic_jaccard'] = round(similarity,6)
            if similarity:score+=similarity*4;reasons.append('Recorded topic tokens overlap')
        for key,requested,weight in [('creator_id',creator_id,2),('style_id',style_id,1),('profile_id',profile_id,1)]:
            if requested is not None:
                matched = ref['identity'].get(key)==requested;evidence[key+'_match']=matched
                if matched:score+=weight;reasons.append('Recorded '+key+' matches')
        opening = candidate.get('opening_type') or candidate.get('story_type')
        if opening and ref['story'].get('opening_type') == opening:score+=1;evidence['opening_type_match']=True;reasons.append('Recorded opening type matches')
        duration = candidate.get('duration_s')
        if duration is None and _number(candidate.get('start')) and _number(candidate.get('end')):duration=candidate['end']-candidate['start']
        final = ref['edit'].get('final_duration_s')
        if _number(duration) and _number(final) and duration>0 and final>0:
            similarity = min(duration,final)/max(duration,final);evidence['duration_similarity']=round(similarity,6)
            if similarity>=.5:score+=similarity*.5;reasons.append('Comparable recorded final duration')
        if not score:continue
        result.append({'reference_id':ref['reference_id'],'eligibility':copy.deepcopy(eligibility),
            'relevance_score':round(score,6),'relevance_reason':reasons,'similarity_evidence':evidence,
            'trust':copy.deepcopy(ref['trust']),'warnings':list(ref['warnings'])})
    return sorted(result,key=lambda r:(-r['relevance_score'],r['reference_id']))[:limit]
