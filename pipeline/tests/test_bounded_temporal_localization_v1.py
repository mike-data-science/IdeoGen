import ast
import copy
from pathlib import Path
import pytest
from ideogen_pipeline.visual_provenance import bounded_temporal_localization_v1 as worker
from ideogen_pipeline.visual_provenance.bounded_temporal_evaluation_v1 import temporal_metrics,geometry_diagnostics


def truth(q='q',level='T4_FRAME_OR_REGION_EXACT',timestamp=1000):
    return {'query_id':q,'source_video_id':'s','truth_level':level,'exact_source_timestamp_ms':timestamp,
            'eligible_metrics':{'timestamp_error':level.startswith('T4')}}


def row(q='q',t=1000):
    return {'query_id':q,'source_id':'s','raw_selected':{'timestamp_ms':t} if t is not None else None,
            'verification_selected':None,'verification':[]}


def test_bounds_and_absolute_grid():
    assert worker.window(100,5000,10000)==[0,5100]
    assert worker.grid([125,875],250,[625])==[250,500,625,750]
    with pytest.raises(ValueError):worker.window(12000,5000,10000)
    with pytest.raises(ValueError):worker.window(True,100,10000)


def test_coarse_fine_ordering_and_outer_bound():
    peaks=worker.ordered([{'timestamp_ms':3000,'score':2},{'timestamp_ms':1000,'score':2},{'timestamp_ms':5000,'score':1}])
    assert [r['timestamp_ms'] for r in peaks]==[1000,3000,5000]
    times,bounds=worker.fine_times(peaks[:2],1000,250,10000,[500,3500])
    assert min(times)==500 and max(times)==3500 and all(500<=t<=3500 for t in times)
    assert worker.fine_times(peaks[:2],1000,250,10000,[500,3500])==(times,bounds)


def test_source_identity_and_prior_are_not_truth_substitutes():
    q={'recorded_prior_ms':1234,'recorded_candidate_source_id':'original'}
    assert worker.selected_identity(q,{'ranked_sources':[{'candidate_source_id':'selected'}]})==('selected',None,'PRIOR_SOURCE_MISMATCH')
    assert worker.selected_identity(q,{'ranked_sources':[{'candidate_source_id':'original'}]})==('original',1234,'RECORDED_MACHINE')


def test_worker_no_truth_evaluator_or_model_dependencies():
    tree=ast.parse(Path(worker.__file__).read_text())
    modules=[(n.module or '') for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)]
    modules += [alias.name for n in ast.walk(tree) if isinstance(n,ast.Import) for alias in n.names]
    assert not any(s in m for m in modules for s in ['evaluation','truth_bridge','ground_truth','torch','transformers','faiss'])
    assert worker.CONFIG['prior_radius_ms']==5000 and worker.CONFIG['prior_fine_step_ms']==250


def test_worker_integrity_never_opens_human_answers(monkeypatch):
    original=worker.sha
    def guarded(path):
        name=str(path)
        if '/data/experiments/visual_retrieval_truth_v1/' in name or name.endswith('/reviews.jsonl') or name.endswith('/human_ground_truth_v1.json'):
            raise AssertionError('Worker attempted to open human answers, even for hashing')
        return original(path)
    monkeypatch.setattr(worker,'sha',guarded)
    worker.check()


def test_integrity_whitelist_is_candidate_only():
    selected=worker.worker_input_hashes(worker.read(worker.OUT/'input_audit.json'))
    assert any(n.endswith('/predictions_no_prior.json') for n in selected)
    assert not any(s in n for n in selected for s in ['truth_snapshot','reviews.jsonl','human_ground_truth','metrics_','sealed_evaluation'])


def test_cli_guard_blocks_truth_even_for_hashing():
    import subprocess
    command="""import runpy
from pathlib import Path
ns=runpy.run_path('scripts/run_bounded_temporal_localization_v1.py')
ns['install_candidate_read_guard']()
for p in ['data/experiments/visual_retrieval_truth_v1/truth_snapshot.json','data/experiments/regional_visual_ground_truth_v1/reviews.jsonl','artifacts/sscd_source_retrieval_baseline_v1/metrics_no_prior.json']:
    try:Path(p).read_bytes()
    except PermissionError:pass
    else:raise AssertionError('Human/evaluation answers were readable')
assert Path('artifacts/sscd_source_retrieval_baseline_v1/predictions_no_prior.json').read_bytes()
"""
    subprocess.run([str(worker.ROOT/'.venv/bin/python'),'-c',command],cwd=worker.ROOT,check=True)


def test_point_denominator_t2_exclusion_and_abstentions():
    ts=[truth(),truth('no'),truth('approx','T2_SOURCE_WINDOW_APPROXIMATE')]
    out=temporal_metrics([row(t=1250),row('no',None),row('approx',1000)],ts)
    assert out['eligible']==2 and out['localized_correct_video']==1 and out['abstentions']==1
    assert out['within_rates']['1000']==.5 and out['median_error_ms']==250


def test_wrong_video_does_not_receive_timestamp_credit():
    r=row();r['source_id']='wrong'
    out=temporal_metrics([r],[truth()])
    assert out['wrong_video']==1 and out['median_error_ms'] is None
    assert out['within_rates']['1000']==0


def test_geometry_never_silently_mutates_raw_ranking():
    r=row(t=2000);r['verification']=[{'timestamp_ms':1000,'accepted':False,'inliers':0},{'timestamp_ms':1900,'accepted':True,'inliers':30}]
    r['verification_selected']=r['verification'][1];before=copy.deepcopy(r)
    out=geometry_diagnostics([r],[truth()])
    assert r==before and out['rankings_mutated'] is False
    assert out['exact_nominal_point_candidates_tested']==1 and out['exact_nominal_point_rejection_rate']==1
    assert out['timestamp_improved']==1


def test_tampered_prediction_seal_rejected():
    value=worker.seal_value({'selected_timestamp_ms':1000})
    value['selected_timestamp_ms']=2000
    with pytest.raises(ValueError):worker.verify_seal(value)


def test_evaluator_refuses_missing_prediction_before_truth(monkeypatch,tmp_path):
    from ideogen_pipeline.visual_provenance import bounded_temporal_evaluation_v1 as evaluator
    monkeypatch.setattr(evaluator,'OUT',tmp_path);monkeypatch.setattr(evaluator,'check',lambda:{})
    def forbidden():raise AssertionError('Truth accessed before prediction sealing')
    monkeypatch.setattr(evaluator,'load_truth',forbidden)
    with pytest.raises(FileNotFoundError):evaluator.evaluate()


def test_protected_artifacts_and_scientific_implementations_unchanged():
    audit=worker.read(worker.OUT/'input_audit.json')
    for path,h in audit['protected_hashes'].items():assert worker.sha(worker.ROOT/path)==h,path


def test_real_sealed_plans_stay_bounded():
    if not (worker.OUT/'prediction_manifest.json').exists():pytest.skip('Real run not sealed yet')
    p=worker.verify_seal(worker.read(worker.OUT/'prediction_manifest.json'))
    for n,h in p['files'].items():assert worker.sha(worker.OUT/n)==h
    rows=worker.verify_seal(worker.read(worker.OUT/'predictions.json'))['variants']
    assert set(rows)==set(worker.VARIANTS)
    for variant,values in rows.items():
        assert len(values)==80
        for r in values:
            if variant=='RECORDED_PRIOR_ORB' and r['raw_selected']:
                a,b=r['outer_prior_bounds_ms'];assert a<=r['raw_selected']['timestamp_ms']<=b
            if r['verification_selected']:assert r['verification_selected'] in r['verification']
    if (worker.OUT/'sealed_evaluation.json').exists():assert p['sealed_at']<worker.read(worker.OUT/'sealed_evaluation.json')['truth_accessed_at']
