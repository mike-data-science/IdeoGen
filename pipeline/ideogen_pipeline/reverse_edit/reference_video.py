"""Observational ReferenceDNA extensions from existing evidence; no inference/execution."""
from __future__ import annotations

import copy
import math
from collections import Counter
from dataclasses import asdict

from .alignment import stable_id
from ..dataset_factory.importers import reverse_edit_to_alignment
from ..video_intelligence.reference_shorts import project_alignment

MOTION_TYPES = {'cut', 'zoom_in', 'zoom_out', 'punch_in', 'reframe', 'pan', 'layout_change',
                'text_enter', 'text_exit', 'overlay_enter', 'overlay_exit', 'unknown_motion'}
LAYOUTS = {'speaker_full', 'speaker_framed', 'split', 'full_broll', 'picture_in_picture', 'graphic_full', 'unknown'}


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def interval(row, duration, *, point=False):
    a = row.get('start_ms', row.get('final_start_ms'))
    b = row.get('end_ms', row.get('final_end_ms'))
    if not number(a) or not number(b) or not 0 <= a <= b <= duration or (a == b and not point):
        return None
    return [round(a), round(b)]


def union_duration(spans):
    total = 0
    end = -1
    for a, b in sorted(spans):
        total += max(0, b - max(a, end))
        end = max(end, b)
    return total


def evidence(row, refs):
    return copy.deepcopy(row.get('evidence') or refs)


def motion_observations(analysis, duration, refs):
    events = []
    names = {'scene_change': 'cut', 'crop_reframe': 'reframe'}
    for row in analysis.get('visual_edits') or []:
        kind = row.get('type')
        if kind in {'b_roll', 'b_roll_candidate', 'inserted_image_candidate', 'overlay'}:
            continue
        span = interval(row, duration, point=True)
        if span is None:
            continue
        # Existing sparse zoom hypotheses do not establish digital zoom direction.
        event_type = names.get(kind, kind if kind in MOTION_TYPES else 'unknown_motion')
        events.append({'schema_version': 'motion_observation_v1',
            'event_id': row.get('id') or stable_id('motion', event_type, *span),
            'start_ms': span[0], 'end_ms': span[1], 'type': event_type,
            'target': row.get('target') or 'video', 'magnitude': row.get('magnitude') if number(row.get('magnitude')) else None,
            'confidence': row.get('confidence'), 'status': row.get('status') or 'observed_candidate',
            'original_type': kind, 'evidence_refs': evidence(row, refs)})
    return sorted(events, key=lambda e: (e['start_ms'], e['end_ms'], e['type'], e['event_id']))


def caption_observations(analysis, final, duration, refs):
    system = final.get('caption_system') or {}
    tracks = [r for r in system.get('caption_tracks') or [] if interval(r, duration)]
    legacy = analysis.get('captions') or {}
    detected = bool(tracks) or legacy.get('presence') == 'detected'
    presence = 'detected' if detected else 'not_detected' if legacy.get('presence') == 'not_detected' and system.get('status') != 'unavailable' else 'unknown'
    counts = Counter(str(r.get('line_count') or r.get('style', {}).get('line_count')) for r in tracks
                     if r.get('line_count') or r.get('style', {}).get('line_count'))
    cases = Counter(r.get('style', {}).get('case') for r in tracks if r.get('style', {}).get('case'))
    positions = Counter(r.get('style', {}).get('placement') for r in tracks if r.get('style', {}).get('placement'))
    words = [len(str(r.get('text') or '').split()) for r in tracks if r.get('text')]
    boxes = [r.get('style', {}).get('background_box') for r in tracks]
    box_values = [b.get('present') for b in boxes if isinstance(b, dict) and b.get('status') in {'observed', 'verified'} and isinstance(b.get('present'), bool)]
    active = [e for e in system.get('emphasis_events') or [] if e.get('type') == 'active_word_highlight'
              and e.get('status') in {'observed', 'verified'} and interval(e, duration)]
    return {'presence': presence,
        'approximate_words_per_caption': round(sum(words) / len(words), 3) if words else legacy.get('words_per_caption'),
        'line_count_distribution': dict(sorted(counts.items())),
        'position_class': positions.most_common(1)[0][0] if positions else legacy.get('placement'),
        'capitalization': cases.most_common(1)[0][0] if cases else legacy.get('approximate_style', {}).get('case'),
        'background_box': any(box_values) if box_values else None,
        'active_word_highlighting': True if active else None,
        'emphasis_observations': sorted({e.get('emphasis_type') for e in system.get('emphasis_events') or [] if e.get('emphasis_type')}),
        'changes_per_10s': round(len({r['start_ms'] for r in tracks}) / duration * 10000, 4) if tracks else None,
        'timed_tracks': [{k: r.get(k) for k in ('id', 'start_ms', 'end_ms', 'text', 'line_count', 'confidence')} for r in tracks],
        'coverage': 'sparse_observations' if detected else 'unknown', 'evidence_refs': list(refs)}


def headline_observations(analysis, final, duration, refs):
    rows = list((final.get('caption_system') or {}).get('overlays') or [])
    heads = []
    for r in rows:
        span = interval(r, duration)
        if not span or r.get('role') != 'title_hook':
            continue
        box = r.get('bbox') or {}
        size = r.get('style', {}).get('relative_font_size')
        zone = r.get('style', {}).get('placement')
        if not zone and number(box.get('y')) and number(box.get('height')):
            center = box['y'] + box['height'] / 2
            zone = 'top' if center < 1 / 3 else 'bottom' if center > 2 / 3 else 'middle'
        heads.append({'start_ms': span[0], 'end_ms': span[1], 'text': r.get('text'),
            'persistence': 'persistent' if (span[1] - span[0]) / duration >= .7 else 'temporary',
            'coverage_ratio': round((span[1] - span[0]) / duration, 4),
            'vertical_zone': zone, 'line_count': r.get('line_count'),
            'size_class': 'large' if number(size) and size >= .07 else 'small' if number(size) and size < .035 else 'medium' if number(size) else None,
            'entrance': None, 'exit': None, 'evidence_refs': evidence(r, refs)})
    return {'presence': True if heads else None, 'observations': sorted(heads, key=lambda r: (r['start_ms'], r['end_ms'], str(r['text']))),
            'spoken_or_unverified_candidates': copy.deepcopy(analysis.get('headline') or []),
            'measurement_basis': 'OCR title-role tracks; spoken title candidates are not visible text proof'}


def layout_observations(final, duration, refs):
    rows = list(final.get('layout_observations') or [])
    source_layout = final.get('source_layout') or final.get('layout_signature') or {}
    mode = source_layout.get('layout_mode')
    for unit in (final.get('visual_understanding') or {}).get('visual_units') or []:
        if unit.get('visual_type') == 'talking_head' and mode:
            family = 'speaker_full' if mode == 'full_canvas' else 'speaker_framed' if mode.startswith('centered_') or mode == 'pillarboxed_content' else 'unknown'
            rows.append({**unit, 'layout': family, 'evidence': [*refs, {'artifact': 'source_analysis:source_layout', 'layout_mode': mode}]})
    result = []
    for r in rows:
        span = interval(r, duration)
        if span:
            result.append({'start_ms': span[0], 'end_ms': span[1],
                'layout': r.get('layout') if r.get('layout') in LAYOUTS else 'unknown',
                'confidence': r.get('confidence'), 'evidence_refs': evidence(r, refs)})
    return sorted(result, key=lambda r: (r['start_ms'], r['end_ms'], r['layout']))


def paired_scope(dna, analysis, binding):
    """Byte-bound explicit pairing is observational, never a professional attestation."""
    if dna['identity'].get('identity_state') in {'probable', 'conflict', 'conflicted'}:
        return False
    if dna['trust'].get('tier') == 'A' and dna['edit'].get('retained_units'):
        return True
    b = binding or {}
    return bool(b.get('schema_version') == 'reference_media_binding_v1' and b.get('state') == 'verified'
        and b.get('source_id') == dna['identity'].get('source_id') == (analysis.get('identities') or {}).get('source_asset_id')
        and b.get('short_id') == dna['identity']['short_id'] == (analysis.get('identities') or {}).get('edited_short_id')
        and analysis.get('mode') == 'exact_source' and (analysis.get('source_resolution') or {}).get('status') == 'exact_source'
        and all(isinstance(b.get(k), str) and len(b[k]) == 64 and all(c in '0123456789abcdef' for c in b[k]) for k in ('source_sha256', 'final_sha256'))
        and b.get('final_sha256') == (dna['provenance']['evidence_refs'][0] or {}).get('sha256')
        and b.get('evidence_refs'))


def source_alignment(dna, analysis, pair, validated_gaps, refs, mapping=None):
    result = {'status': 'verified_pair' if pair else 'unresolved' if dna['identity'].get('source_id') else 'unavailable',
        'learning_eligible': dna['eligibility']['retention_reference']['eligible'],
        'retained_source_spans': [], 'verified_removed_spans': [], 'unresolved_gaps': [],
        'reorder_evidence': None, 'compression_ratio': None, 'compression_basis': None,
        'opening_source_position_ms': None, 'payoff_preservation': None,
        'evidence_refs': list(refs)}
    if not pair:
        return result
    result['unresolved_gaps'] = copy.deepcopy((mapping or {}).get('candidate_gaps') or [])
    if analysis.get('schema_version') == 'reverse_edit_analysis_v1':
        if validated_gaps:
            candidates = {r['id']: (r['source_start_ms'], r['source_end_ms']) for r in analysis.get('removed_ranges') or []}
            if validated_gaps.get('short_id') != dna['identity']['short_id'] or validated_gaps.get('source_id') != dna['identity'].get('source_id') or any(
                    candidates.get(r.get('candidate_gap_id')) != (r.get('source_start_ms'), r.get('source_end_ms'))
                    for r in validated_gaps.get('validated_gaps') or []):
                raise ValueError('Gap validation does not bind this reference/source scope')
        mapping = project_alignment(asdict(reverse_edit_to_alignment(analysis, validated_gaps)))
        result['retained_source_spans'] = [{**r, 'classification': 'alignment_observation'} for r in mapping['retained_source_spans']]
        result['verified_removed_spans'] = mapping['verified_removed_spans']
        result['unresolved_gaps'] = mapping['candidate_gaps']
        result['unresolved_final_spans'] = [{k: r.get(k) for k in ('id', 'final_start_ms', 'final_end_ms', 'confidence')}
            for r in analysis.get('alignment') or [] if r.get('decision') == 'UNKNOWN']
        result['reorder_evidence'] = {'status': 'observed_candidate' if mapping['reordered_spans'] else 'unknown',
            'spans': mapping['reordered_spans'], 'warning': 'No MOVE teaching without reviewed operation-specific eligibility'}
        first = min(result['retained_source_spans'], key=lambda r: r.get('short_start_s', math.inf), default=None)
        if first and first.get('short_start_s') == 0:
            result['opening_source_position_ms'] = round(first['source_start_s'] * 1000)
    # Preserve the existing strict contract's independently verified source scope.
    if dna['edit'].get('retained_units'):
        result['verified_retained_units'] = copy.deepcopy(dna['edit']['retained_units'])
        result['verified_removed_spans'] = [{**r, 'classification': 'verified_removed_gap'} for r in dna['edit']['verified_removed_units']]
        result['reorder_evidence'] = copy.deepcopy(dna['edit']['reorder_evidence'])
        result['compression_ratio'] = dna['edit']['compression_ratio']
        result['compression_basis'] = dna['edit']['compression_basis']
        if dna['edit']['retained_units'][0]['output_s'][0] == 0:
            result['opening_source_position_ms'] = round(dna['edit']['retained_units'][0]['source_s'][0] * 1000)
    return result


def broll_observations(analysis, duration, pair, refs):
    results = []
    for r in analysis.get('visual_edits') or []:
        if r.get('type') not in {'b_roll', 'b_roll_candidate', 'inserted_image_candidate'}:
            continue
        span = interval(r, duration)
        if span is None:
            continue
        details = r.get('details') or {}
        verified = bool((r.get('status') == 'verified' or r.get('source') == 'human') and evidence(r, []))
        relation, status, hypothesis = 'unknown', 'verified' if verified else 'candidate', None
        rows = [a for a in analysis.get('alignment') or [] if a.get('decision') != 'UNKNOWN'
            and a.get('final_start_ms', duration) < span[1] and a.get('final_end_ms', 0) > span[0]
            and number(a.get('confidence')) and a['confidence'] >= .7
            and any(isinstance(e, dict) and e.get('kind') in {'raw_audio_match', 'audio_spectral_match', 'vocal_audio_match', 'asr_local_alignment', 'ordered_asr_words'} for e in a.get('evidence') or [])]
        comparisons = sum(e['comparable_source_frames'] for e in r.get('evidence') or [] if isinstance(e, dict) and number(e.get('comparable_source_frames')))
        matches = sum(e['matching_source_frames'] for e in r.get('evidence') or [] if isinstance(e, dict) and number(e.get('matching_source_frames')))
        mismatch = comparisons >= 2 and matches / comparisons < .3
        overlap_ratio = union_duration([[max(span[0], a['final_start_ms']), min(span[1], a['final_end_ms'])] for a in rows]) / (span[1] - span[0])
        if pair and r.get('source_vs_inserted') == 'source_frame_match' and comparisons >= 2 and matches / comparisons >= .7:
            relation = 'source_visual'
        if pair and overlap_ratio >= .7 and mismatch:
            status, hypothesis = 'verified' if verified else 'supporting_evidence', 'inserted_visual'
        if pair and r.get('status') == 'verified' and r.get('source_vs_inserted') == 'inserted_visual' and evidence(r, []):
            relation, status = 'inserted_visual', 'verified'
        mode = details.get('placement') or details.get('mode')
        semantic = details.get('semantic_purpose')
        results.append({'schema_version': 'broll_observation_v1',
            'event_id': r.get('id') or stable_id('broll', *span), 'start_ms': span[0], 'end_ms': span[1],
            'mode': mode if mode in {'full', 'split', 'overlay'} else 'unknown', 'source_relation': relation,
            'semantic_relation': semantic if semantic in {'literal', 'illustrative', 'product/demo', 'reaction', 'decorative'} else 'unknown',
            'status': status, 'hypothesis': hypothesis, 'confidence': r.get('confidence'),
            'audio_alignment_refs': [a['id'] for a in rows] if pair else [], 'visual_mismatch': mismatch if pair else None,
            'audio_alignment_coverage_ratio': round(overlap_ratio, 4) if pair else None,
            'evidence_refs': evidence(r, refs),
            'warning': 'Audio match plus visual mismatch supports an insert hypothesis; crop/overlay/matching failure remain alternatives'})
    return sorted(results, key=lambda r: (r['start_ms'], r['end_ms'], r['event_id']))


def build_reference_timeline(dna, duration):
    motion, broll = dna['motion']['observations'], dna['broll']['observations']
    caps, heads = dna['presentation']['captions']['timed_tracks'], dna['presentation']['headline']['observations']
    layouts = dna['presentation']['layout']['observations']
    beats = dna['story']['observations']
    points = sorted({0, duration, *[t for r in motion + broll + caps + heads + layouts + beats for t in (r['start_ms'], r['end_ms'])]})
    timeline = []
    for a, b in zip(points, points[1:]):
        active = lambda rows: [r for r in rows if r['start_ms'] < b and r['end_ms'] > a]
        roles = active(beats)
        layout = active(layouts)
        timeline.append({'start_ms': a, 'end_ms': b,
            'story_role': sorted(roles, key=lambda r: (-(r.get('confidence') or 0), r['role']))[0]['role'] if roles else 'unknown',
            'layout': layout[0]['layout'] if len({r['layout'] for r in layout}) == 1 else 'unknown',
            'headline': True if active(heads) else None, 'caption': True if active(caps) else None,
            'motion': sorted({r['type'] for r in motion if r['start_ms'] < b and (r['end_ms'] > a or a <= r['start_ms'])}),
            'broll': sorted({r['semantic_relation'] for r in active(broll)}) or None,
            'evidence_refs': sorted({r['event_id'] for r in active(broll) + [r for r in motion if a <= r['start_ms'] < b]})})
    return {'schema_version': 'reference_timeline_v1', 'reference_id': dna['reference_id'],
            'duration_ms': duration, 'intent': 'observations_only_not_renderer_commands', 'segments': timeline}


def enrich_reference_dna(dna, *, analysis=None, final_analysis=None, source_binding=None, validated_gaps=None, evidence_refs=(), source_mapping=None):
    """Add observations without changing existing approval/eligibility authority."""
    result = copy.deepcopy(dna)
    analysis, final = analysis or {}, final_analysis or {}
    if analysis.get('schema_version') == 'reverse_edit_analysis_v1' and (analysis.get('identities') or {}).get('edited_short_id') != dna['identity']['short_id']:
        raise ValueError('Reverse analysis belongs to another short')
    duration_s = result['edit']['final_duration_s']
    if not number(duration_s) or duration_s <= 0:
        raise ValueError('Reference duration must be positive and finite')
    duration = round(duration_s * 1000)
    if final:
        from .short_only import analyze_short
        normalized = analyze_short(short_id=dna['identity']['short_id'], duration_ms=duration, analysis=final)
        analysis = copy.deepcopy(analysis)
        for key in ('visual_edits', 'audio_edits'):
            rows = {r['id']: r for r in normalized[key]}
            rows.update({r.get('id') or stable_id(key, r): r for r in analysis.get(key) or []})
            analysis[key] = list(rows.values())
        for key in ('story', 'captions', 'headline'):
            if not analysis.get(key):
                analysis[key] = normalized[key]
    refs = list(evidence_refs) or result['provenance']['evidence_refs']
    pair = paired_scope(result, analysis, source_binding)
    result['provenance']['evidence_mode'] = 'verified_source_and_final' if pair else 'final_video_only'
    motion = motion_observations(analysis, duration, refs)
    caps = caption_observations(analysis, final, duration, refs)
    heads = headline_observations(analysis, final, duration, refs)
    layouts = layout_observations(final, duration, refs)
    broll = broll_observations(analysis, duration, pair, refs)
    beats = []
    for role, rows in (analysis.get('story') or {}).items():
        for r in rows:
            span = interval(r, duration)
            if span:
                beats.append({'start_ms': span[0], 'end_ms': span[1], 'role': role,
                    'text': r.get('text'), 'confidence': r.get('confidence'), 'evidence_refs': evidence(r, refs)})
    result['story']['observations'] = sorted(beats, key=lambda r: (r['start_ms'], r['end_ms'], r['role']))
    result['presentation'].update(captions=caps, headline=heads, layout={'observations': layouts, 'family': result['presentation'].get('layout_family') or 'unknown'})
    result['motion']['observations'] = motion
    result['broll']['observations'] = broll
    audio = [{**copy.deepcopy(r), 'evidence_refs': evidence(r, refs)} for r in analysis.get('audio_edits') or [] if interval(r, duration, point=True)]
    result['audio'] = {'observations': audio, 'music_presence': True if any(r['type'] == 'music_presence' for r in audio) else None,
        'sfx_presence': True if any(r['type'] == 'sfx_presence' for r in audio) else None,
        'coverage': 'sparse_observations' if audio else 'unknown'}
    cut_coverage = any(r['type'] == 'cut' for r in motion) or (final.get('source_editing') or {}).get('status') == 'available'
    changes = sorted({r['start_ms'] for r in motion if r['type'] in {'cut', 'layout_change', 'reframe', 'zoom_in', 'zoom_out', 'punch_in', 'pan'}})
    known_broll = [r for r in broll if r['status'] == 'verified']
    result['attention'] = {
        'first_visual_change_ms': min(changes) if changes else None,
        'cuts_per_10s': round(len({r['start_ms'] for r in motion if r['type'] == 'cut'}) / duration * 10000, 4) if cut_coverage else None,
        'layout_changes_per_10s': round(sum(r['type'] == 'layout_change' for r in motion) / duration * 10000, 4) if layouts else None,
        'motion_events_per_10s': round(len(motion) / duration * 10000, 4) if motion else None,
        'caption_changes_per_10s': caps['changes_per_10s'],
        'broll_time_ratio': round(union_duration([ [r['start_ms'], r['end_ms']] for r in known_broll]) / duration, 4) if known_broll else None,
        'longest_static_interval_ms': max(b - a for a, b in zip([0] + changes, changes + [duration])) if cut_coverage else None,
        'measurement_basis': 'Recorded event cadence; static means no detected edit change, not absence of physical motion',
        'coverage': 'sparse_observations' if cut_coverage else 'unknown'}
    result['source_alignment'] = source_alignment(result, analysis, pair, validated_gaps,
        refs + list((source_binding or {}).get('evidence_refs') or []), source_mapping)
    result['provenance'].update(observation_version='reference_video_reverse_engineering_v1',
        source_media_binding=copy.deepcopy(source_binding), observation_model_calls=0,
        observational_not_execution=True)
    result['reference_timeline'] = build_reference_timeline(result, duration)
    return result
