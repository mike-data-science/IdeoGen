import json
from pathlib import Path
import pytest
import numpy as np
from ideogen_pipeline.visual_provenance.retrieval_benchmark_v1 import (
    validate_candidate, validate_verification, validate_mask_policy, seal_protocol, verify_protocol,
    eligible_for, candidate_pool, sampling_times, decision, SSCDProvider,DINOv2Provider,CLIPProvider,
    UnavailableEmbeddingError,
)
from ideogen_pipeline.visual_provenance.retrieval_index_v1 import NumpyVisualRetrievalIndex


def candidate():
    return {'schema_version':'visual_source_retrieval_candidate_v1','query_id':'q','query_frame_id':'f','query_timestamp_ms':1000,
        'query_region':{'type':'TOP_REGION','bbox':[0,0,1,.5]},'query_mask_policy':'NONE','query_representation':'orb900',
        'candidate_source_id':'s','candidate_frame_id':'sf','candidate_timestamp_ms':2000,'candidate_window_ms':[1500,2500],
        'retrieval_method':'orb_local','representation_name':'orb900','representation_version':'v1',
        'distance_or_similarity':{'metric':'ratio_test_match_count','value':30,'higher_is_better':True},'rank':1,
        'source_family':'family','source_duration_ms':10000,'preverification_status':'NOT_VERIFIED',
        'provenance':{'artifact_hashes':{},'source_artifact_ids':[],'model_version':None,'code_version':None,'config_hash':'a'*64,'oracle_diagnostic':False}}


def test_candidate_is_not_verified_and_scores_are_not_geometry():
    assert validate_candidate(candidate())['rank']==1
    for field in ['inliers','verified','provenance_classification']:
        value=candidate();value[field]=True
        with pytest.raises(ValueError):validate_candidate(value)
    value=candidate();value['preverification_status']='VERIFIED'
    with pytest.raises(ValueError):validate_candidate(value)
    with pytest.raises(ValueError):validate_verification({'candidate_id':'c','outcome':'VERIFIED','evidence_refs':[]})


def test_unavailable_models_fail_without_loading_anything():
    for factory in [SSCDProvider,DINOv2Provider,CLIPProvider]:
        provider=factory();assert provider.model_info()['available'] is False
        for function,arg in [(provider.embed_frame,None),(provider.embed_batch,[])]:
            with pytest.raises(UnavailableEmbeddingError):function(arg)


def test_oracle_mask_is_diagnostic_only():
    with pytest.raises(ValueError):validate_mask_policy('HUMAN_TRUTH_MASK',False)
    assert validate_mask_policy('HUMAN_TRUTH_MASK',True)=='HUMAN_TRUTH_MASK'
    value=candidate();value['query_mask_policy']='HUMAN_TRUTH_MASK'
    with pytest.raises(ValueError):validate_candidate(value)


def test_protocol_edit_invalidates_seal():
    protocol=seal_protocol({'schema_version':'test','split_hashes':{'development':'x'},'policies':['NONE']})
    verify_protocol(protocol);protocol['policies'].append('CURRENT')
    with pytest.raises(ValueError):verify_protocol(protocol)


def test_incompatible_truth_cannot_enter_metrics():
    for status in ['NO_GROUND_TRUTH','UNRELATED_SOURCE','SOURCE_VIDEO_ONLY']:
        assert eligible_for({'truth_compatibility':status,'truth_frozen':False},'source_window_recall') is False
    assert eligible_for({'truth_compatibility':'SOURCE_VIDEO_ONLY','truth_frozen':True},'source_video_recall') is True
    assert eligible_for({'truth_compatibility':'EXACT_SOURCE_AVAILABLE','truth_frozen':True},'timestamp_error') is True


def test_hard_negatives_are_not_pruned_by_prior_or_query_label():
    sources=[{'source_id':'a'},{'source_id':'b'},{'source_id':'c'}]
    assert candidate_pool(sources,['b'])==['a','b','c']
    with pytest.raises(ValueError):candidate_pool(sources,['missing'])


def test_sampling_is_deterministic_and_never_runs_a_detector():
    assert sampling_times(2100,{'strategy':'UNIFORM','step_ms':1000,'max_samples':5})==[0,1000,2000]
    assert sampling_times(3000,{'strategy':'SHOT_KEYFRAME','max_samples':5,'evidence_sha256':'a'*64},[1000,500])==[500,1000]
    with pytest.raises(ValueError):sampling_times(3000,{'strategy':'SCENE_BOUNDARY','max_samples':5})


def test_numpy_test_index_ties_persistence_and_integrity(tmp_path):
    index=NumpyVisualRetrievalIndex('synthetic-vector-v1');index.build_index(['b','a'],[[1,0],[1,0]])
    assert [r['frame_id'] for r in index.query([1,0],2)]==['a','b']
    p=tmp_path/'index.npz';index.save(p);loaded=NumpyVisualRetrievalIndex.load(p)
    assert loaded.query([1,0],2)==index.query([1,0],2)
    with pytest.raises(ValueError):loaded.add('c',[0,1])
    with pytest.raises(FileExistsError):index.save(p)
    with pytest.raises(ValueError):index.query([0,0],1)


def test_no_run_cannot_have_fake_metrics_or_promotion():
    assert decision(None)['decision']=='INSUFFICIENT_EVIDENCE'
    assert decision({'executed':False,'recall_at_1':1})['decision']=='INSUFFICIENT_EVIDENCE'


def test_unknown_identity_fields_remain_unknown():
    row=candidate();row.update(source_duration_ms=None,source_family=None,representation_version=None)
    row['distance_or_similarity']['value']=None
    result=validate_candidate(row)
    assert result['source_duration_ms'] is None and result['source_family'] is None
    assert result['distance_or_similarity']['value'] is None


def test_invalid_bbox_and_nonfinite_score_are_rejected():
    row=candidate();row['query_region']['bbox']=[0,0,2,1]
    with pytest.raises(ValueError):validate_candidate(row)
    row=candidate();row['distance_or_similarity']['value']=float('nan')
    with pytest.raises(ValueError):validate_candidate(row)


def test_providers_never_import_model_libraries(monkeypatch):
    import builtins
    original=builtins.__import__
    def guarded(name,*a,**k):
        if name.split('.')[0] in {'torch','transformers','faiss','clip','timm'}:raise AssertionError('Real model import forbidden')
        return original(name,*a,**k)
    monkeypatch.setattr(builtins,'__import__',guarded)
    for provider in [SSCDProvider(),DINOv2Provider(),CLIPProvider()]:
        with pytest.raises(UnavailableEmbeddingError):provider.embed_frame(np.zeros((4,4,3),np.uint8))


def test_stored_protocol_has_no_fake_holdout_or_metrics_and_retains_missing_candidates():
    from ideogen_pipeline.visual_provenance.retrieval_foundation_store_v1 import OUT,validate
    summary=validate(OUT)
    assert summary['queries']==80 and summary['eligible_metric_queries']==0
    q=json.loads((OUT/'query_manifest.json').read_text());d=json.loads((OUT/'dataset_manifest.json').read_text())
    assert all(v['retrieval_candidates'] is None and v['source_condition']=='UNKNOWN' for v in q['queries'])
    assert all(not s['truth_frozen'] and not s['retrieval_truth_joined'] for s in d['samples'])
    assert all(not m['executable'] for m in json.loads((OUT/'method_registry.json').read_text())['methods'])


def test_preparer_does_not_open_human_answer_files(tmp_path,monkeypatch):
    import importlib.util
    root=Path(__file__).resolve().parents[2]
    spec=importlib.util.spec_from_file_location('retrieval_preparer',root/'scripts/prepare_visual_retrieval_benchmark_v1.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    old=Path.open
    def guarded(path,*a,**k):
        if path.name in {'reviews.jsonl','human_ground_truth_v1.json','truth.json','workbench_private.json'}:raise AssertionError('Human answer read')
        return old(path,*a,**k)
    monkeypatch.setattr(Path,'open',guarded)
    assert module.prepare(tmp_path/'fresh')['queries']==80


def test_recall_alone_and_development_only_cannot_justify_model():
    result=decision({'executed':True,'truth_frozen':True,'recall_at_5':1.0,'source_families':10,'independent_holdout':False})
    assert result['decision']=='INSUFFICIENT_EVIDENCE' and result['production_replacement'] is False


def test_prior_evidence_reviews_and_production_hashes_unchanged():
    import hashlib
    root=Path(__file__).resolve().parents[2]
    audit=json.loads((root/'artifacts/visual_retrieval_benchmark_v1/input_audit.json').read_text())
    for path,expected in audit['protected'].items():assert hashlib.sha256((root/path).read_bytes()).hexdigest()==expected,path


def test_geometry_score_cannot_be_passed_off_as_retrieval_score():
    row=candidate();row['distance_or_similarity']['metric']='ransac_inliers'
    with pytest.raises(ValueError,match='geometric'):validate_candidate(row)


def test_json_schema_and_runtime_contract_share_fields_and_score_boundary():
    from ideogen_pipeline.visual_provenance.retrieval_benchmark_v1 import FIELDS,VERSION
    root=Path(__file__).resolve().parents[2]
    schema=json.loads((root/'pipeline/ideogen_pipeline/visual_provenance/visual_source_retrieval_candidate_v1.schema.json').read_text())
    assert set(schema['required'])==set(FIELDS) and schema['additionalProperties'] is False
    assert schema['properties']['schema_version']['const']==VERSION
    assert 'ransac_inliers' not in schema['properties']['distance_or_similarity']['properties']['metric']['enum']


def test_existing_design_protocol_is_preserved_and_superseded_explicitly():
    from ideogen_pipeline.visual_provenance.retrieval_foundation_store_v1 import OUT
    current=json.loads((OUT/'retrieval_protocol_v1.json').read_text());verify_protocol(current)
    previous=json.loads((OUT/'protocol_history'/(current['supersedes_protocol_sha256']+'.json')).read_text())
    assert verify_protocol(previous)==current['supersedes_protocol_sha256']
    assert current['protocol_revision']==2 and current['models_executed'] is False
