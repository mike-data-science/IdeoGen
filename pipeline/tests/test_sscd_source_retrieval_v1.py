import ast
from pathlib import Path
import numpy as np
import pytest
from ideogen_pipeline.visual_provenance import sscd_source_retrieval_v1 as worker
from ideogen_pipeline.visual_provenance.orb_source_retrieval_evaluation_v1 import score_rows
from ideogen_pipeline.visual_provenance.retrieval_benchmark_v1 import sha,digest


def test_manifests_identical():
    for n in ['source_pool.json','query_manifest.json']:
        assert sha(worker.OUT/n)==sha(worker.ORB/n)


def test_exact_per_query_schedules():
    schedules=worker.schedules()
    assert len(schedules['NO_PRIOR'])==80
    assert sum(map(len,schedules['NO_PRIOR'].values()))==117550
    assert sum(map(len,schedules['RECORDED_PRIOR'].values()))==118099
    union={pair for qs in schedules.values() for pairs in qs.values() for pair in pairs}
    assert len(union)==3869
    queries=worker.read(worker.OUT/'query_manifest.json')['queries']
    for q in queries:
        a=set(schedules['NO_PRIOR'][q['query_id']]); b=set(schedules['RECORDED_PRIOR'][q['query_id']])
        assert a<=b
        if q['recorded_prior_ms'] is None:assert a==b


def test_worker_has_no_truth_dependency():
    tree=ast.parse(Path(worker.__file__).read_text())
    imports=[n.module or '' for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)]
    assert not any('truth_bridge' in n or 'evaluation' in n for n in imports)
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='rank_embeddings')
    names=[n.id.lower() for n in ast.walk(fn) if isinstance(n,ast.Name)]
    assert not any(x in name for name in names for x in ['ransac','inlier','prior','label'])


def test_deterministic_preprocessing():
    frame=np.arange(80*100*3,dtype=np.uint8).reshape(80,100,3)
    a=worker.preprocess(frame)
    assert a.shape==(3,320,320)
    assert a.dtype==np.float32
    assert np.array_equal(a,worker.preprocess(frame))


def test_cosine_only_ranking_preserves_identity():
    v=worker.normalize([[1,0],[0,1],[1,0]])
    pairs=[('z',123),('x',3),('a',456)]
    rows=worker.rank_embeddings(np.array([1,0],np.float32),v,pairs)
    assert [(r['candidate_source_id'],r['candidate_timestamp_ms']) for r in rows]==[('a',456),('z',123),('x',3)]
    assert rows==worker.rank_embeddings(np.array([1,0],np.float32),v,pairs)
    assert np.allclose(worker.normalize([[3,4]]),[[.6,.8]])
    with pytest.raises(ValueError):worker.normalize([[0,0]])


def test_same_evaluator_denominators_t2_not_point():
    truth=[{'query_id':str(i),'source_video_id':'s','truth_level':level,
            'exact_source_timestamp_ms':100,'eligible_metrics':{'source_video_recall':True,'timestamp_error':level.startswith('T4')}}
           for i,level in enumerate(['T2_SOURCE_WINDOW_APPROXIMATE','T4_FRAME_OR_REGION_EXACT'])]
    rows=[{'query_id':str(i),'state':'CANDIDATES','ranked_sources':[{'candidate_source_id':'s','candidate_timestamp_ms':120}]} for i in range(2)]
    m=score_rows(rows,truth)
    assert m['video_recall']['denominator']==2
    assert m['point_diagnostic']['eligible']==1
    assert m['point_diagnostic']['median_error_ms']==20


def test_pinned_model_and_no_production_mutation():
    audit=worker.read(worker.OUT/'input_audit.json')
    for name,h in audit['protected_sha256'].items():assert sha(worker.ROOT/name)==h,name
    assert worker.MODEL.stat().st_size>90_000_000
    if (worker.OUT/'protocol.json').exists():
        assert worker.read(worker.OUT/'protocol.json')['model_sha256']==sha(worker.MODEL)


def test_prediction_seals_before_truth_join():
    if not (worker.OUT/'prediction_manifest.json').exists():pytest.skip('Real prediction run not yet sealed')
    manifest=worker.verify_seal(worker.read(worker.OUT/'prediction_manifest.json'))
    assert manifest['labels_accessed'] is False
    for n,h in manifest['files'].items():assert sha(worker.OUT/n)==h
    for mode in worker.MODES:
        p=worker.verify_seal(worker.read(worker.OUT/('predictions_'+mode.lower()+'.json')))
        assert len(p['rows'])==80
        assert p['labels_accessed'] is False
    if (worker.OUT/'sealed_evaluation.json').exists():
        assert worker.read(worker.OUT/'sealed_evaluation.json')['truth_accessed_at']>manifest['sealed_at']


def test_pair_comparison_keeps_oracle_separate():
    from ideogen_pipeline.visual_provenance.sscd_source_retrieval_evaluation_v1 import paired_outcome
    assert paired_outcome(2,1)=='SSCD_WINS'
    assert paired_outcome(1,3)=='ORB_WINS'
    assert paired_outcome(1,1)=='TIE'
    assert paired_outcome(5,2)=='BOTH_FAIL'


def test_unsealed_predictions_refuse_truth_access(monkeypatch,tmp_path):
    from ideogen_pipeline.visual_provenance import sscd_source_retrieval_evaluation_v1 as evaluator
    monkeypatch.setattr(evaluator,'OUT',tmp_path)
    monkeypatch.setattr(evaluator,'check',lambda:{})
    def forbidden():raise AssertionError('Truth must not be read before prediction seals')
    monkeypatch.setattr(evaluator,'load_truth',forbidden)
    with pytest.raises(FileNotFoundError):evaluator.evaluate()


def test_sealed_cache_and_prior_identity():
    if not (worker.OUT/'prediction_manifest.json').exists():pytest.skip('Cache not sealed yet')
    m=worker.verify_seal(worker.read(worker.OUT/'embedding_manifest.json'))
    assert m['source_frame_count']==3869 and m['query_count']==80 and m['dimensions']==512
    ids=set()
    for source in m['sources']:
        path=worker.ROOT/source['npz_path']
        assert sha(path)==source['npz_sha256']
        with np.load(path,allow_pickle=False) as cache:
            assert cache['embeddings'].shape==(len(source['times']),512)
            assert cache['timestamps'].tolist()==source['times']
        for frame in source['entries']:
            assert frame['orb_replay_identical']
            ids.add((frame['source_id'],frame['timestamp_ms']))
    assert ids=={p for qs in worker.schedules().values() for pairs in qs.values() for p in pairs}
    a={r['query_id']:r for r in worker.read(worker.OUT/'predictions_no_prior.json')['rows']}
    b={r['query_id']:r for r in worker.read(worker.OUT/'predictions_recorded_prior.json')['rows']}
    for q in worker.read(worker.OUT/'query_manifest.json')['queries']:
        if q['recorded_prior_ms'] is None:
            assert a[q['query_id']]['ranked_sources']==b[q['query_id']]['ranked_sources']
        assert all(r['sources_searched']==10 for r in [a[q['query_id']],b[q['query_id']]])
