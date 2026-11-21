"""Read-only EditReceiptV1 projection and conservative, evidence-based join audit."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from pathlib import Path

from .micro_speech_cleanup import timed_words

RUBRIC = {
    "hook": "Does it start strongly?",
    "clarity": "Is the story understandable without missing context?",
    "continuity": "Do cuts preserve semantic continuity?",
    "pacing": "Does the story move efficiently?",
    "payoff": "Does it reach a satisfying result?",
    "audio": "Do joins sound natural?",
    "ending": "Does it finish deliberately?",
}


def sha256(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_freeze(root, manifest):
    """Fail before execution if any recorded immutable artifact changed."""
    root = Path(root).resolve()
    for name, expected in manifest['artifact_sha256'].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root) or sha256(path) != expected:
            raise ValueError(f'Frozen artifact mismatch: {name}')
    return dict(manifest['artifact_sha256'])


def audit_joins(spans_ms, segments, *, waveforms=(), crossfade_ms=0):
    """No acoustic metric can certify subjective naturalness; unknowns require review."""
    words = timed_words(segments)
    output_ms = 0
    joins = []
    for index, (left, right) in enumerate(zip(spans_ms, spans_ms[1:])):
        output_ms += left[1] - left[0]
        end, start = left[1], right[0]
        before = [w for w in words if left[0] <= w['start_ms'] < end]
        after = [w for w in words if start < w['end_ms'] <= right[1]]
        previous = before[-1] if before else None
        following = after[0] if after else None
        clipped = [w['word'] for w in words if any(w['start_ms'] + 12 < edge < w['end_ms'] - 12 for edge in (end, start))]
        token = re.sub(r'\W+', '', previous['word']).casefold() if previous else ''
        open_clause = bool(previous and not previous['word'].rstrip().endswith(('.', '?', '!')) and
                           token in {'of', 'to', 'with', 'because', 'and', 'but', 'a', 'an', 'the'})
        acoustic = copy.deepcopy(waveforms[index]) if index < len(waveforms) else None
        reasons = []
        classification = 'LIKELY_CLEAN'
        if clipped or open_clause:
            classification = 'REJECT'
            reasons += (['ASR word crosses cut boundary'] if clipped else []) + (['Dangling open clause before cut'] if open_clause else [])
        else:
            if previous is None or following is None:
                reasons.append('Missing surrounding word timing')
            elif any(not isinstance(w.get('alignment_confidence'), (int, float)) or w['alignment_confidence'] < .8 for w in (previous, following)):
                reasons.append('Surrounding ASR alignment confidence missing or below 0.8')
            if not previous or not following or previous.get('speaker') is None or following.get('speaker') is None:
                reasons.append('Speaker identity unknown')
            if not acoustic or acoustic.get('sample_step_local_rms_ratio') is None:
                reasons.append('Waveform evidence unavailable')
            elif acoustic['sample_step_local_rms_ratio'] > 6:
                reasons.append('Large rendered waveform step; inspect audibly')
            if reasons:
                classification = 'REVIEW'
            elif acoustic.get('left_rms', 1) < .003 and acoustic.get('right_rms', 1) < .003:
                classification = 'CLEAN'
            else:
                reasons.append('No detected word/clause violation; speech join still needs playback')
        compact = lambda w: {k: w.get(k) for k in ('word', 'start_ms', 'end_ms', 'speaker', 'alignment_confidence')} if w else None
        joins.append({
            'join_id': f'join_{index}', 'output_ms': output_ms,
            'source_left_end_ms': end, 'source_right_start_ms': start, 'source_gap_ms': start - end,
            'preceding_word': compact(previous), 'following_word': compact(following),
            'wordless_padding_ms': {'before_cut': end - previous['end_ms'] if previous else None,
                                    'after_cut': following['start_ms'] - start if following else None},
            'speaker_change': previous['speaker'] != following['speaker'] if previous and following and previous['speaker'] is not None and following['speaker'] is not None else None,
            'clipped_word_risk': bool(clipped), 'crossing_words': clipped,
            'open_clause_risk': open_clause, 'waveform': acoustic,
            'audio_crossfade_ms': crossfade_ms, 'classification': classification, 'reasons': reasons,
        })
    return joins


def build_receipt(*, source, analysis, variants, critic, plan, execution, timeline,
                  joins, render_validation, artifact_hashes, runtime=None):
    """Project existing artifacts; never select, replan, write or inspect references."""
    winner = next((v for v in variants if v['variant'] == critic['selected_variant']), None)
    if not winner or not winner['eligible'] or winner['safety_status'] != 'safe':
        raise ValueError('Failed safety variant cannot be an executed winner')
    spans = [[s['start_ms'], s['end_ms']] for s in execution['final_retained_ranges']]
    if spans != timeline['edit_decisions']['retained_ranges_ms']:
        raise ValueError('Receipt/timeline execution spans disagree')
    raw = plan['raw_selected_candidate']
    if not spans or any(not all(isinstance(t, (int, float)) and math.isfinite(t) for t in s) or s[0] < round(raw['start'] * 1000) or s[1] > round(raw['end'] * 1000) or s[1] <= s[0] for s in spans) or any(a[1] > b[0] for a, b in zip(spans, spans[1:])):
        raise ValueError('Invalid execution spans')
    winner_spans = [[round(a * 1000), round(b * 1000)] for a, b in winner['spans']]
    fallback = execution.get('execution_status') == 'safe_original_fallback'
    if not fallback and spans != winner_spans and not plan.get('executed_micro_removals'):
        raise ValueError('Executed winner differs without recorded mechanical cleanup/fallback')
    proposed = plan.get('semantic_removals', []) + plan.get('micro_removals', [])
    executed = execution.get('executed_removals', [])
    accepted = {(r.get('desired_start_ms', r['refined_left_boundary_ms']), r.get('desired_end_ms', r['refined_right_boundary_ms'])) for r in executed}
    rejected = [r for r in proposed if (r['source_start_ms'], r['source_end_ms']) not in accepted]
    refs = plan.get('approved_reference_guidance') or []
    tracks = timeline['tracks']
    receipt = {
        'schema_version': 'edit_receipt_v1',
        'source': {**source, 'candidate_id': raw['candidate_id'], 'story_id': raw.get('story_id'),
                   'source_range_ms': [round(raw['start'] * 1000), round(raw['end'] * 1000)]},
        'selection': {'score': raw.get('score'), 'reason': raw.get('clip_plan', {}).get('minimum_context_reason'),
                      'evidence': raw.get('evidence'), 'provenance': raw.get('provenance'),
                      'unknown': 'Selection rationale not recorded' if not raw.get('evidence') else None},
        'semantic_analysis': {'schema_version': analysis['schema_version'], 'units': analysis['units'],
            'protected_unit_ids': sorted({u['unit_id'] for u in analysis['units'] if u['editorial_value'] in {'required', 'uncertain'} or u['semantic_role'] in {'proof', 'payoff'} or u.get('depends_on')} | {d for u in analysis['units'] for d in u.get('depends_on', [])} | {v for v in (analysis.get('opening_unit_id'), analysis.get('payoff_unit_id')) if v}),
            'proposed_removals': proposed, 'rejected_execution_removals': rejected,
            'held_semantic_proposals': analysis.get('provenance', {}).get('held_model_proposals', []),
            'proposal_audit': plan.get('semantic_proposal_audit', [])},
        'variants': [{k: v.get(k) for k in ('variant', 'duration_s', 'eligible', 'safety_status')} for v in variants],
        'critic': critic,
        'execution': {'retained_spans_ms': spans, 'removed_spans': executed, 'joins': joins,
                      'mechanical_cleanup': plan.get('micro_cleanup_audit'), 'status': execution.get('execution_status'),
                      'frozen_winner_spans_ms': winner_spans, 'winner_exactly_executed': spans == winner_spans},
        'references': {'status': 'USED' if refs else 'NONE', 'operation': 'retention_reference',
                       'records': refs, 'eligibility': 'Not asserted by receipt; retain operation-specific retrieval evidence',
                       'reason': None if refs else 'No eligible retention reference used'},
        'presentation': {'template': timeline.get('template_plan'), 'captions': bool(tracks.get('captions')),
                         'headline': bool(tracks.get('headline')), 'layout': timeline.get('layout_plan'),
                         'motion': tracks['video'][0].get('camera', {}).get('meta'), 'broll': tracks.get('broll', [])},
        'qa': {'render_validation': render_validation, 'render_fallback': fallback,
               'join_counts': {state: sum(j['classification'] == state for j in joins) for state in ('CLEAN', 'LIKELY_CLEAN', 'REVIEW', 'REJECT')},
               'publishability': 'FAIL' if not render_validation.get('ok') or any(j['classification'] == 'REJECT' for j in joins) else 'REVIEW',
               'human_review_required': True,
               'human_rubric': {k: {'question': v, 'rating_1_to_5': None, 'state': 'REVIEW'} for k, v in RUBRIC.items()}},
        'provenance': {'artifact_sha256': artifact_hashes, 'semantic': analysis.get('provenance'),
                       'planner': plan.get('provenance'), 'renderer_version': timeline.get('renderer_version'),
                       'runtime': runtime, 'semantic_model_calls_during_execution': 0},
    }
    receipt = copy.deepcopy(receipt)
    receipt['receipt_id'] = 'receipt_' + hashlib.sha256(json.dumps(receipt, sort_keys=True, allow_nan=False).encode()).hexdigest()[:20]
    return receipt
