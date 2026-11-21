import json
from pathlib import Path
import pytest
from ideogen_pipeline.visual_provenance.retrieval_truth_v1 import build_truth,validate_truth,public_row,leakage,truth_hash


def query():return {'query_id':'q','edited_media_id':'edited','edited_timestamp_ms':1000,'edited_region':{'type':'TOP_REGION','bbox':[0,0,1,.5]},'split':'DEVELOPMENT'}


def evidence(**overrides):
    return {'frozen_human':True,'legacy_semantics':False,'source_hash':'a'*64,'human_source_hash':'a'*64,
        'label':'EXACT_SOURCE','human_time_result':'UNKNOWN','raw_time_correct':'CANT_TELL','candidate_ms':2000,'raw_candidate_ms':2000,
        'confidence':'HIGH','gold_excluded':False,'alignment':None,'verified_source_window':None,
        'candidate_artifacts':[{'path':'candidate.json','sha256':'b'*64}],
        'truth_artifacts':[{'path':'frozen_human.json','sha256':'c'*64}],
        'review_freeze_id':'freeze','code_version':'test',**overrides}


def test_candidate_cannot_be_independent_truth():
    t=build_truth(query(),evidence(frozen_human=False,human_time_result='CORRECT',raw_time_correct='YES'))
    assert t['truth_level']=='T0_NO_TRUTH' and not any(t['eligible_metrics'].values())
    assert 'SELF_REFERENTIAL' in t['leakage_flags']


def test_t1_source_video_only():
    t=build_truth(query(),evidence())
    assert t['truth_level']=='T1_SOURCE_VIDEO_ONLY'
    assert t['eligible_metrics']=={'source_video_recall':True,'source_window_recall':False,'timestamp_error':False,'region_source_recall':False}


def test_t2_derived_window_never_becomes_exact():
    t=build_truth(query(),evidence(alignment={'source_start_ms':1500,'source_end_ms':3000,'evidence_refs':['asr']}))
    assert t['truth_level']=='T2_SOURCE_WINDOW_APPROXIMATE'
    assert t['source_window_start_ms']==1500 and t['exact_source_timestamp_ms'] is None
    assert t['eligible_metrics']['source_video_recall'] and not t['eligible_metrics']['source_window_recall']
    assert not t['eligible_metrics']['timestamp_error']


def test_t3_explicit_independent_window():
    t=build_truth(query(),evidence(verified_source_window={'start_ms':1500,'end_ms':2500,'independent':True,'coordinate_system':'SOURCE','evidence_refs':['frozen_source_window']}))
    assert t['truth_level']=='T3_SOURCE_WINDOW_VERIFIED' and t['eligible_metrics']['source_window_recall']
    assert t['eligible_metrics']['region_source_recall'] and not t['eligible_metrics']['timestamp_error']


def test_t4_confirmed_nominal_point_does_not_invent_window_or_tolerance():
    t=build_truth(query(),evidence(human_time_result='CORRECT',raw_time_correct='YES'))
    assert t['truth_level']=='T4_FRAME_OR_REGION_EXACT'
    assert t['exact_source_timestamp_ms']==2000 and t['timestamp_tolerance_ms'] is None
    assert t['source_window_start_ms'] is None and t['source_window_end_ms'] is None
    assert t['eligible_metrics']['timestamp_error'] and t['eligible_metrics']['region_source_recall']
    assert not t['eligible_metrics']['source_window_recall']


def test_unrelated_lacy_is_excluded_even_when_candidate_alignment_exists():
    t=build_truth(query(),evidence(gold_excluded=True,alignment={'source_start_ms':1,'source_end_ms':2}))
    assert t['compatibility']=='UNRELATED_SOURCE' and t['truth_level']=='T0_NO_TRUTH'
    assert not any(t['eligible_metrics'].values())


def test_holdout_projection_hides_answers_and_eligibility():
    t=build_truth({**query(),'split':'HOLDOUT'},evidence(human_time_result='CORRECT',raw_time_correct='YES'))
    row=public_row(t)
    assert row['state']=='HOLDOUT TRUTH SEALED'
    assert not {'truth_level','source_video_id','exact_source_timestamp_ms','eligible_metrics','region_relation'}&set(row)
    assert '2000' not in json.dumps(row)


def test_unknown_query_stays_t0_and_machine_prior_cannot_upgrade():
    t=build_truth(query(),evidence(label='UNKNOWN',alignment={'source_start_ms':100,'source_end_ms':3000}))
    assert t['truth_level']=='T0_NO_TRUTH' and t['source_video_id'] is None
    assert not any(t['eligible_metrics'].values())


def test_leakage_compares_hashes_not_just_paths():
    assert leakage([{'path':'old/a','sha256':'b'*64}],[{'path':'copy/b','sha256':'b'*64}],False)['status']=='SELF_REFERENTIAL'
    assert leakage([{'path':'old/a','sha256':'b'*64}],[{'path':'copy/b','sha256':'b'*64}],True)['status']=='SHARED_SIGNAL'


def test_hash_is_stable_and_tampering_fails_validation():
    a=build_truth(query(),evidence());b=build_truth(query(),dict(reversed(list(evidence().items()))))
    assert a==b and truth_hash(a)==truth_hash(b)
    a['eligible_metrics']['timestamp_error']=True
    with pytest.raises(ValueError):validate_truth(a)


def test_all_real_queries_audited_without_media_or_graphic_truth_access():
    from ideogen_pipeline.visual_provenance.retrieval_truth_bridge_v1 import audit
    value=audit();rows=value['records']
    assert len(rows)==len({r['query_id'] for r in rows})==80
    assert sum(value['summary']['truth_levels'].values())==80
    assert value['summary']['eligible_metrics']['source_window_recall']==0
    assert value['summary']['eligible_metrics']['timestamp_error']==22
    assert value['summary']['split_counts']=={'DEVELOPMENT':49,'HOLDOUT':31}
    lacy=next(m for m in value['gold_compatibility'] if m['dataset']=='Lacyv1')
    assert lacy['excluded_clips']==['manual_short_01','manual_short_02','manual_short_06','manual_short_07']
    assert all('data/human_reviews/graphic_boundary' not in r['path'] for r in value['source_refs'])


def test_candidates_have_no_truth_dependency():
    root=Path(__file__).resolve().parents[1]/'ideogen_pipeline/visual_provenance'
    for name in ['retrieval_benchmark_v1.py','retrieval_index_v1.py','retrieval_foundation_store_v1.py']:
        text=(root/name).read_text()
        assert 'retrieval_truth' not in text and 'truth_snapshot.json' not in text


def test_freeze_never_overwrites_existing_private_snapshot(tmp_path):
    from ideogen_pipeline.visual_provenance.retrieval_truth_bridge_v1 import freeze
    private=tmp_path/'private';private.mkdir();(private/'sentinel').write_text('keep')
    with pytest.raises(ValueError,match='already exists'):freeze(tmp_path/'public',private)
    assert (private/'sentinel').read_text()=='keep'


def test_no_window_from_conflicting_saved_alignment():
    from ideogen_pipeline.visual_provenance.retrieval_truth_bridge_v1 import alignment_at
    row={'decision':'KEEP','final_start_ms':0,'final_end_ms':2000,'source_start_ms':5000,'source_end_ms':7000}
    assert alignment_at({'frozen_reverse_alignment':{'alignment':[row,row]}},1000) is None
    assert alignment_at({'frozen_reverse_alignment':{'alignment':[row]}},2000) is None


def test_real_freeze_verifies_and_tampered_manifest_is_rejected(monkeypatch):
    import ideogen_pipeline.visual_provenance.retrieval_truth_bridge_v1 as bridge
    a=bridge.load();assert a['snapshot_sha256']==bridge.load()['snapshot_sha256']
    assert len(a['records'])==80
    original=bridge.read
    def changed(path):
        value=original(path)
        if Path(path).name=='truth_manifest.json':value['state']='MODIFIED'
        return value
    monkeypatch.setattr(bridge,'read',changed)
    with pytest.raises(ValueError,match='seal mismatch'):bridge.load()


def test_all_protected_reviews_prior_artifacts_and_production_code_unchanged():
    import hashlib
    root=Path(__file__).resolve().parents[2]
    audit=json.loads((root/'artifacts/visual_retrieval_truth_v1/input_audit.json').read_text())
    for path,expected in audit['protected'].items():
        assert hashlib.sha256((root/path).read_bytes()).hexdigest()==expected,path
