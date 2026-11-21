import copy
import json
from pathlib import Path

import pytest

from ideogen_pipeline.edit_receipt import audit_joins, build_receipt, sha256, verify_freeze


def inputs():
    return dict(source={'source_identity_id': 'source'},
        analysis={'schema_version': 'semantic_edit_analysis_v2_1', 'units': [], 'provenance': {'model_calls': 1}},
        variants=[{'variant': 'tight', 'duration_s': 2, 'eligible': True, 'safety_status': 'safe', 'spans': [[0, 1], [2, 3]]}],
        critic={'selected_variant': 'tight', 'fallback_variant': 'safe'},
        plan={'raw_selected_candidate': {'candidate_id': 'story', 'start': 0, 'end': 3},
              'semantic_removals': [{'source_start_ms': 1000, 'source_end_ms': 2000}],
              'micro_removals': [{'source_start_ms': 2500, 'source_end_ms': 2700}], 'approved_reference_guidance': []},
        execution={'final_retained_ranges': [{'start_ms': 0, 'end_ms': 1000}, {'start_ms': 2000, 'end_ms': 3000}],
                   'executed_removals': [{'refined_left_boundary_ms': 1000, 'refined_right_boundary_ms': 2000}]},
        timeline={'edit_decisions': {'retained_ranges_ms': [[0, 1000], [2000, 3000]]}, 'tracks': {'video': [{'camera': {}}]}},
        joins=[], render_validation={'ok': True, 'av_sync_delta': .02}, artifact_hashes={'frozen': 'abc'})


def speech(left='Done.', right='Next.', speaker=1):
    return [{'speaker': 0, 'words': [{'word': left, 'start': .3, 'end': .8, 'score': .95}]},
            {'speaker': speaker, 'words': [{'word': right, 'start': 2.1, 'end': 2.8, 'score': .95}]}]


def test_receipt_reconstructs_execution_and_distinguishes_proposals():
    data = inputs()
    before = copy.deepcopy(data)
    r = build_receipt(**data)
    assert r['execution']['retained_spans_ms'] == [[0, 1000], [2000, 3000]]
    assert r['semantic_analysis']['rejected_execution_removals'] == data['plan']['micro_removals']
    assert r['references']['status'] == 'NONE'
    assert r['qa']['render_validation']['av_sync_delta'] == .02
    assert r['qa']['human_rubric']['audio']['rating_1_to_5'] is None
    assert data == before
    assert r == build_receipt(**data)


def test_failed_variant_cannot_be_executed_winner():
    data = inputs()
    data['variants'][0]['eligible'] = False
    with pytest.raises(ValueError, match='Failed safety'):
        build_receipt(**data)


def test_unrecorded_execution_change_rejected():
    data = inputs()
    data['timeline']['edit_decisions']['retained_ranges_ms'] = [[0, 3000]]
    with pytest.raises(ValueError, match='spans disagree'):
        build_receipt(**data)


def test_refined_executed_removal_is_not_reported_as_rejected():
    data = inputs()
    data['variants'][0]['spans'] = [[0, .98], [2.02, 3]]
    data['execution']['final_retained_ranges'] = [{'start_ms': 0, 'end_ms': 980}, {'start_ms': 2020, 'end_ms': 3000}]
    data['timeline']['edit_decisions']['retained_ranges_ms'] = [[0, 980], [2020, 3000]]
    data['execution']['executed_removals'][0].update(desired_start_ms=1000, desired_end_ms=2000,
        refined_left_boundary_ms=980, refined_right_boundary_ms=2020)
    assert build_receipt(**data)['semantic_analysis']['rejected_execution_removals'] == data['plan']['micro_removals']


def test_empty_execution_cannot_be_certified_as_winner():
    data = inputs()
    data['execution']['final_retained_ranges'] = []
    data['timeline']['edit_decisions']['retained_ranges_ms'] = []
    with pytest.raises(ValueError, match='Invalid execution'):
        build_receipt(**data)


def test_open_clause_rejects_publishability():
    joins = audit_joins([[0, 1000], [2000, 3000]], speech('of'))
    assert joins[0]['classification'] == 'REJECT'
    data = inputs()
    data['joins'] = joins
    assert build_receipt(**data)['qa']['publishability'] == 'FAIL'


def test_speaker_change_and_unknown_waveform_require_review():
    join = audit_joins([[0, 1000], [2000, 3000]], speech())[0]
    assert join['speaker_change'] is True
    assert join['classification'] == 'REVIEW'
    assert join['source_gap_ms'] == 1000


def test_crossing_word_rejected():
    segments = speech()
    segments[0]['words'][0]['end'] = 1.2
    assert audit_joins([[0, 1000], [2000, 3000]], segments)[0]['clipped_word_risk']


def test_quiet_measured_join_can_be_clean():
    waves = [{'left_rms': .001, 'right_rms': .001, 'sample_step_local_rms_ratio': .5}]
    join = audit_joins([[0, 1000], [2000, 3000]], speech(), waveforms=waves)[0]
    assert join['classification'] == 'CLEAN'


def test_low_confidence_word_does_not_get_clean_certificate():
    segments = speech()
    segments[1]['words'][0]['score'] = .55
    waves = [{'left_rms': .001, 'right_rms': .001, 'sample_step_local_rms_ratio': .5}]
    assert audit_joins([[0, 1000], [2000, 3000]], segments, waveforms=waves)[0]['classification'] == 'REVIEW'


def test_real_frozen_winner_execution_never_calls_semantic_model(tmp_path, monkeypatch):
    import importlib.util
    from types import SimpleNamespace
    from ideogen_pipeline import retention_semantic_decision
    from ideogen_pipeline.scoring import llm

    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location('rendered_benchmark', root / 'pipeline/benchmark_rendered_edits.py')
    benchmark = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(benchmark)
    monkeypatch.setattr(benchmark, 'OUTPUT', tmp_path)
    def forbidden(*args, **kwargs):
        raise AssertionError('Semantic/model call during frozen execution')
    monkeypatch.setattr(retention_semantic_decision, 'evaluate', forbidden)
    monkeypatch.setattr(llm, 'make_client', forbidden)
    original_read = benchmark.read
    def no_gold_read(path):
        path = Path(path)
        if path.name.endswith('.reverse_edit_v1.json') or path.name == 'gold_comparison.json':
            raise AssertionError('Gold/reference read before frozen winner execution')
        return original_read(path)
    monkeypatch.setattr(benchmark, 'read', no_gold_read)
    monkeypatch.setattr(benchmark.subprocess, 'run', lambda *args, **kwargs: SimpleNamespace(stdout=json.dumps({'streams': [{'codec_type': 'video', 'width': 1920, 'height': 1080}]})))
    monkeypatch.setattr(benchmark.renderer, 'render_timeline', lambda timeline, path, *_: path.write_bytes(b'fixture-render'))
    monkeypatch.setattr(benchmark.renderer, 'verify_clipping_output', lambda *_: {'ok': True, 'av_sync_delta': .01})
    monkeypatch.setattr(benchmark, 'waveform_evidence', lambda *_: [])
    manifest = benchmark.read(benchmark.INPUT / 'freeze_hashes.json')
    hashes = verify_freeze(benchmark.INPUT, manifest)
    before = benchmark.protected_hashes()
    row = next(r for r in benchmark.read(benchmark.INPUT / 'frozen_winners.json')['cases'] if r['case'] == 'normal')
    result = benchmark.render_case(row, hashes)
    assert result['winner_exactly_executed']
    assert result['benchmark_semantic_model_calls'] == 0
    assert result['executed_duration'] == 33.966
    assert before == benchmark.protected_hashes()
    assert hashes == verify_freeze(benchmark.INPUT, manifest)


def test_hash_mismatch_stops_before_render(tmp_path):
    p = tmp_path / 'frozen.json'
    p.write_text('{}')
    manifest = {'artifact_sha256': {'frozen.json': sha256(p)}}
    assert verify_freeze(tmp_path, manifest) == manifest['artifact_sha256']
    p.write_text('changed')
    with pytest.raises(ValueError, match='Frozen artifact mismatch'):
        verify_freeze(tmp_path, manifest)


def test_recorded_frozen_inputs_and_dataset_are_not_mutated():
    root = Path(__file__).resolve().parents[2]
    frozen = root / 'artifacts/editor_brain_v2_1'
    manifest = json.loads((frozen / 'freeze_hashes.json').read_text())
    dataset = root / 'data/dataset_registry/ideogen_dataset'
    before = {str(p): sha256(p) for p in dataset.glob('*') if p.is_file()}
    hashes = verify_freeze(frozen, manifest)
    for n in ('anton', 'boxer', 'lacy', 'normal'):
        assert f'{n}/plan/edit_critic_v1.json' in hashes
    assert before == {str(p): sha256(p) for p in dataset.glob('*') if p.is_file()}


