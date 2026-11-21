import copy
import json

import pytest

from ideogen_pipeline.dataset_factory.reference_dna import build_reference_dna
from ideogen_pipeline.reverse_edit.reference_video import enrich_reference_dna, motion_observations, build_reference_timeline
from test_reference_dna_retrieval_v1 import inputs


def base(final_only=False, **changes):
    args = inputs()
    if final_only:
        args.update(source=None, verification=None, mapping=None, identity=None)
        args['short']['source_id'] = None
    args.update(changes)
    return build_reference_dna(**args)


def visual_audio(audio=True):
    return {'visual_edits': [{'id': 'visual', 'type': 'b_roll_candidate', 'final_start_ms': 2000,
        'final_end_ms': 4000, 'confidence': .65, 'evidence': [{'comparable_source_frames': 6, 'matching_source_frames': 0}],
        'details': {'placement': 'split'}}],
        'alignment': [{'id': 'align', 'decision': 'KEEP', 'final_start_ms': 2000, 'final_end_ms': 4000,
            'confidence': .9, 'evidence': [{'kind': 'raw_audio_match'}]}] if audio else []}


def test_final_only_cannot_expose_source_edit_operations():
    dna = base(True, analysis=visual_audio())
    assert dna['edit']['retained_units'] == dna['edit']['verified_removed_units'] == []
    assert dna['source_alignment']['retained_source_spans'] == dna['source_alignment']['verified_removed_spans'] == []
    assert dna['source_alignment']['reorder_evidence'] is None
    assert dna['source_alignment']['compression_ratio'] is None
    assert not dna['eligibility']['retention_reference']['eligible']
    assert dna['broll']['observations'][0]['source_relation'] == 'unknown'


def test_verified_pair_reuses_existing_verified_removal():
    dna = base()
    assert dna['source_alignment']['verified_removed_spans'][0]['source_s'] == [25, 30]
    assert dna['source_alignment']['compression_ratio'] == pytest.approx(1 / 3)
    assert dna['source_alignment']['learning_eligible']


def test_unresolved_gap_survives_projection():
    args = inputs()
    args['mapping']['candidate_gaps'] = [{'source_start_s': 40, 'source_end_s': 45, 'classification': 'unresolved_gap'}]
    dna = build_reference_dna(**args)
    assert dna['source_alignment']['unresolved_gaps'] == args['mapping']['candidate_gaps']
    assert dna['source_alignment']['compression_ratio'] is None
    assert not dna['source_alignment']['learning_eligible']


def test_audio_match_plus_visual_mismatch_is_not_proof():
    r = base(analysis=visual_audio())['broll']['observations'][0]
    assert r['hypothesis'] == 'inserted_visual'
    assert r['status'] == 'supporting_evidence'
    assert r['source_relation'] == 'unknown'
    assert r['semantic_relation'] == 'unknown'


def test_visual_mismatch_alone_is_insufficient():
    r = base(analysis=visual_audio(False))['broll']['observations'][0]
    assert r['hypothesis'] is None
    assert r['status'] == 'candidate'


def test_brief_audio_overlap_is_insufficient():
    a = visual_audio()
    a['alignment'][0]['final_end_ms'] = 2100
    assert base(analysis=a)['broll']['observations'][0]['hypothesis'] is None


def test_missing_visual_comparisons_are_not_a_mismatch():
    a = visual_audio()
    a['visual_edits'][0]['evidence'] = ['unmatched-feature-search']
    r = base(analysis=a)['broll']['observations'][0]
    assert not r['visual_mismatch']
    assert r['hypothesis'] is None


def test_final_only_verified_broll_observation_does_not_assert_source_origin():
    a = visual_audio()
    a['visual_edits'][0].update(status='verified', source_vs_inserted='inserted_visual')
    dna = base(True, analysis=a)
    assert dna['broll']['observations'][0]['source_relation'] == 'unknown'
    assert dna['attention']['broll_time_ratio'] == .2


def test_motion_times_and_unknown_motion_preserved():
    a = {'visual_edits': [dict(id='p', type='scene_change', final_start_ms=1000, final_end_ms=1000),
        dict(id='u', type='unclassified_change', final_start_ms=2000, final_end_ms=2500),
        dict(id='bad', type='pan', final_start_ms=-10, final_end_ms=300)]}
    events = motion_observations(a, 10000, ['artifact'])
    assert [r['type'] for r in events] == ['cut', 'unknown_motion']
    assert all(0 <= r['start_ms'] <= r['end_ms'] <= 10000 for r in events)


def test_sparse_zoom_is_not_confirmed_punch():
    a = {'visual_edits': [dict(id='zoom', type='zoom_punch_in', final_start_ms=1000, final_end_ms=1000)]}
    assert motion_observations(a, 10000, ['evidence'])[0]['type'] == 'unknown_motion'


def test_attention_and_timeline_are_deterministic():
    a = {'visual_edits': [dict(id='b', type='scene_change', final_start_ms=6000, final_end_ms=6000),
                         dict(id='a', type='scene_change', final_start_ms=2000, final_end_ms=2000)]}
    first = base(True, analysis=a)
    a['visual_edits'].reverse()
    second = base(True, analysis=a)
    assert first['attention'] == second['attention']
    assert first['attention']['cuts_per_10s'] == 2
    assert first['attention']['first_visual_change_ms'] == 2000
    assert first['attention']['longest_static_interval_ms'] == 4000
    assert first['reference_timeline'] == second['reference_timeline']
    rows = first['reference_timeline']['segments']
    assert rows[0]['start_ms'] == 0 and rows[-1]['end_ms'] == 10000
    assert all(a['end_ms'] == b['start_ms'] for a, b in zip(rows, rows[1:]))


def test_unknown_evidence_is_not_zero_or_absent():
    d = base(True)
    assert d['attention']['cuts_per_10s'] is None
    assert d['audio']['music_presence'] is None
    assert d['presentation']['captions']['presence'] == 'unknown'
    assert d['presentation']['headline']['presence'] is None
    assert d['reference_timeline']['segments'][0]['caption'] is None


def test_caption_and_headline_measurements_use_recorded_ocr():
    final = {'caption_system': {'caption_tracks': [dict(id='c', start_ms=0, end_ms=1000,
        text='NEW PRODUCT', line_count=2, style={'case': 'uppercase', 'placement': 'bottom', 'background_box': {'status': 'unavailable'}})],
        'emphasis_events': [{'emphasis_type': 'color_highlight'}],
        'overlays': [dict(id='h', role='title_hook', start_ms=0, end_ms=9000, text='Headline', line_count=1,
            bbox={'y': .05, 'height': .1}, style={'relative_font_size': .08})]}}
    d = base(True, final_analysis=final)
    cap = d['presentation']['captions']
    assert cap['approximate_words_per_caption'] == 2 and cap['line_count_distribution'] == {'2': 1}
    assert cap['background_box'] is None and cap['active_word_highlighting'] is None
    assert d['presentation']['headline']['observations'][0]['persistence'] == 'persistent'
    assert d['presentation']['headline']['observations'][0]['vertical_zone'] == 'top'


def test_probable_identity_not_promoted_by_explicit_binding():
    args = inputs()
    args['identity']['identity_state'] = 'probable'
    d = build_reference_dna(**args)
    a = {'mode': 'exact_source', 'source_resolution': {'status': 'exact_source'},
         'identities': {'source_asset_id': 'source', 'edited_short_id': 'short'}}
    binding = {'schema_version': 'reference_media_binding_v1', 'state': 'verified', 'source_id': 'source',
        'short_id': 'short', 'source_sha256': 'b' * 64, 'final_sha256': 'a' * 64, 'evidence_refs': ['pair']}
    result = enrich_reference_dna(d, analysis=a, source_binding=binding)
    assert result['identity']['identity_state'] == 'probable'
    assert result['source_alignment']['retained_source_spans'] == []


def test_existing_visual_and_layout_evidence_classifies_framed_speaker():
    final = {'source_layout': {'layout_mode': 'centered_1:1_in_9:16'},
        'visual_understanding': {'visual_units': [{'id': 'unit', 'visual_type': 'talking_head', 'start_ms': 0, 'end_ms': 10000, 'confidence': .8}]}}
    d = base(True, final_analysis=final)
    assert d['presentation']['layout']['observations'][0]['layout'] == 'speaker_framed'
    assert d['reference_timeline']['segments'][0]['layout'] == 'speaker_framed'


def test_cached_audio_and_scene_evidence_reuse_short_only_adapter():
    final = {'source_editing': {'cuts': [{'id': 'cut', 'start_ms': 1500, 'end_ms': 1500, 'confidence': .8}]},
        'audio_intelligence': {'music_segments': [{'id': 'music', 'start_ms': 0, 'end_ms': 10000, 'confidence': .8}]}}
    d = base(True, final_analysis=final)
    assert d['motion']['observations'][0]['type'] == 'cut'
    assert d['audio']['music_presence'] is True
    assert d['audio']['sfx_presence'] is None


def test_foreign_short_analysis_rejected():
    a = {'schema_version': 'reverse_edit_analysis_v1', 'identities': {'edited_short_id': 'other'}}
    with pytest.raises(ValueError, match='another short'):
        base(True, analysis=a)


def test_same_analysis_id_cannot_bind_different_gap_bounds():
    a = {'schema_version': 'reverse_edit_analysis_v1', 'analysis_id': 'shared-id',
         'identities': {'edited_short_id': 'short', 'source_asset_id': 'source'},
         'removed_ranges': [{'id': 'gap', 'source_start_ms': 25000, 'source_end_ms': 30000}]}
    gaps = {'schema_version': 'reverse_edit_validated_gaps_v1', 'analysis_id': 'shared-id',
        'short_id': 'short', 'source_id': 'source', 'validated_gaps': [{'candidate_gap_id': 'gap',
            'source_start_ms': 26000, 'source_end_ms': 30000, 'status': 'verified_removed_gap'}]}
    with pytest.raises(ValueError, match='reference/source scope'):
        enrich_reference_dna(base(), analysis=a, validated_gaps=gaps)


def test_real_dataset_projection_is_read_only():
    from pathlib import Path
    from types import SimpleNamespace
    from ideogen_pipeline.edit_receipt import sha256
    from ideogen_pipeline.dataset_factory.reference_dna import project_reference_dna
    root = Path(__file__).resolve().parents[2] / 'data/dataset_registry/ideogen_dataset'
    files = {'shorts': 'shorts_v1.jsonl', 'sources': 'sources_v1.jsonl',
             'examples': 'training_examples_v1.jsonl', 'human_labels': 'human_labels_v1.jsonl'}
    registry = SimpleNamespace(root=root, read=lambda kind: [json.loads(s) for s in (root / files[kind]).read_text().splitlines() if s.strip()])
    before = {str(p): sha256(p) for p in root.glob('*') if p.is_file() and p.name != 'local_cache_index_v1.jsonl'}
    result = project_reference_dna(registry)
    assert result
    assert all('attention' in d and 'reference_timeline' in d for d in result)
    assert before == {str(p): sha256(p) for p in root.glob('*') if p.is_file() and p.name != 'local_cache_index_v1.jsonl'}


def test_projection_cannot_run_source_analysis_or_models(monkeypatch):
    from ideogen_pipeline.source_analysis.stage import SourceAnalysisStage
    from ideogen_pipeline.scoring import llm
    def forbidden(*args, **kwargs):
        raise AssertionError('Unexpected analysis/model run')
    monkeypatch.setattr(SourceAnalysisStage, 'run', forbidden)
    monkeypatch.setattr(llm, 'make_client', forbidden)
    assert base(True)['provenance']['observation_model_calls'] == 0


def test_dna_inputs_and_eligibility_are_unchanged():
    args = inputs()
    before = copy.deepcopy(args)
    dna = build_reference_dna(**args)
    eligible = copy.deepcopy(dna['eligibility'])
    result = enrich_reference_dna(dna, analysis=visual_audio())
    assert args == before
    assert result['eligibility'] == eligible
    assert 'broll_observation_v1' in json.dumps(result)
