import copy
import hashlib
import json
import sqlite3
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from backend import analyzer_quality as quality
from backend import video_intelligence_collections_api as api
from ideogen_pipeline.video_intelligence.automated.store import CollectionStore

@pytest.fixture
def fixture(tmp_path,monkeypatch):
    store=CollectionStore(tmp_path/'jobs.db');col=store.create({'name':'Running','inputs':[{'kind':'creator','role':'reference','value':'https://www.youtube.com/@test'}]})
    cid=col['collection_id'];store.update(cid,status='RUNNING',current_stage='asr')
    root=tmp_path/'registry';root.mkdir();(root/'human_labels_v1.jsonl').write_text('');(root/'performance_v1.jsonl').write_text('')
    monkeypatch.setattr(quality.config,'db_path',lambda:store.path);monkeypatch.setattr(quality,'registry_root',lambda:root)
    return store,cid,root


def row(id='r',**extra):return {'item_id':id,'role':'reference','state':'COMPLETE','artifact_refs':{},**extra}
def source(**extra):return {'item_id':'s','record_id':'source1','role':'source','state':'COMPLETE','artifact_refs':{'signature':{'sha256':'b'*64}},**extra}
def save_artifact(root,value):
    data=json.dumps(value).encode();sha=hashlib.sha256(data).hexdigest();p=root/'objects'/sha[:2]/sha;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);return {'sha256':sha}


def test_projection_does_not_mutate_running_collection_or_dataset(fixture):
    store,cid,root=fixture
    store.save_item(cid,row(match={'verdict':'NO_MATCH','timing':{'candidate_count':1,'alignment_count':0}}));store.save_item(cid,source())
    before=store.path.read_bytes();files={p:p.read_bytes() for p in root.rglob('*') if p.is_file()}
    assert quality.load_summary(cid)['collection_status']=='RUNNING'
    assert quality.reference_list(cid)['total']==1
    assert quality.reference_detail(cid,'r')['verdict']=='NO_MATCH'
    assert store.path.read_bytes()==before
    assert files=={p:p.read_bytes() for p in root.rglob('*') if p.is_file()}
    assert store.get(cid)['current_stage']=='asr'


def test_summary_never_reads_dna_transcripts_or_frame_artifacts(fixture,monkeypatch):
    store,cid,_=fixture
    store.save_item(cid,row(artifact_refs={'reference_dna':{'sha256':'a'*64},'transcript':{'sha256':'b'*64}}))
    monkeypatch.setattr(quality,'artifact',lambda *_:pytest.fail('Summary cannot read evidence artifacts'))
    assert quality.load_summary(cid)['funnel'][1]['count']==1


def test_unknown_never_becomes_no_event_or_zero_ratio():
    r=row(analysis={'status':'partial'},coverage={'visual_coverage':{'status':'UNKNOWN','ratio':0},'motion_coverage':{'status':'UNKNOWN','ratio':0}})
    facts=quality.coverage(r)
    assert facts['Visual']['state']=='UNKNOWN' and facts['Visual']['observed_ratio'] is None
    assert facts['B-roll']['state']=='UNKNOWN'
    s=quality.summary({'status':'RUNNING'},[r]);assert s['coverage']['Visual']['recorded_items']==0
    assert s['coverage']['Visual']['counts']['UNKNOWN']==1
    assert s['coverage']['Visual']['recorded_percent'] is None


def test_waiting_is_not_no_match_and_probable_is_not_exact():
    waiting=row(match={'verdict':'NO_MATCH'},waiting_for_sources=True)
    assert quality.outcome(waiting,3)=='WAITING_FOR_SOURCE'
    assert quality.outcome(row(match={'verdict':'NO_MATCH'}),3)=='NO_MATCH'
    probable=row(match={'verdict':'PROBABLE_SOURCE'},waiting_for_sources=True)
    assert quality.outcome(probable,3)=='PROBABLE'
    s=quality.summary({'status':'RUNNING'},[waiting,probable,source()]);assert s['outcomes']['EXACT']==0
    assert s['learning']['verified_pairs']==0


def test_diagnostic_classification_uses_existing_failure_evidence():
    assert quality.outcome(row(speech_status='UNAVAILABLE',match={'verdict':'NO_MATCH'}),1)=='INSUFFICIENT_TRANSCRIPT'
    assert quality.outcome(row(coverage={'audio_coverage':{'status':'UNAVAILABLE'}},match={'verdict':'NO_MATCH'}),1)=='INSUFFICIENT_AUDIO'
    assert quality.outcome(row(match={'verdict':'NO_MATCH','timing':{'alignment_count':2}}),1)=='ALIGNMENT_FAILED'
    assert quality.outcome(row(match={'verdict':'AMBIGUOUS'}),1)=='AMBIGUOUS'
    assert quality.outcome(row(),1)=='OTHER'
    assert quality.outcome(row(match={'verdict':'NO_MATCH'},waiting_for_sources=True,error={'phase':'match'}),1)=='ALIGNMENT_FAILED'


def test_coverage_and_funnel_are_deterministic_and_explicit_about_partial():
    rows=[row('a',coverage={'transcript_coverage':{'status':'AVAILABLE','ratio':.4}}),row('b',coverage={'visual_coverage':{'status':'PARTIAL','ratio':.3}}),source()]
    original=copy.deepcopy(rows);a=quality.summary({'status':'RUNNING'},rows);b=quality.summary({'status':'RUNNING'},list(reversed(rows)))
    a.pop('as_of');b.pop('as_of');assert a==b and rows==original
    assert a['coverage']['Transcript']['recorded_items']==1 and a['coverage']['Visual']['counts']['PARTIAL']==1
    assert a['coverage']['Visual']['counts']['UNKNOWN']==2 # A source signature alone does not establish visual observations.


def test_filters_and_pagination(fixture):
    store,cid,_=fixture;store.save_item(cid,source())
    for i in range(15):store.save_item(cid,row(str(i),match={'verdict':'PROBABLE_SOURCE' if i%2 else 'NO_MATCH','alignment_coverage':i/100,'timing':{'alignment_count':1,'candidate_count':1}}))
    assert quality.reference_list(cid,stage='probable')['total']==7
    assert len(quality.reference_list(cid,stage='aligned',limit=5)['items'])==5
    assert quality.reference_list(cid,diagnostic='ALIGNMENT_FAILED')['total']==8
    with pytest.raises(ValueError):quality.reference_list(cid,stage='guessed')


def test_detail_exposes_recorded_metrics_and_gate_failures_only(fixture):
    store,cid,root=fixture;store.save_item(cid,source(title='Recorded source title'))
    data={'verdict':'PROBABLE_SOURCE','source_id':'source1','candidates':[{'source_id':'source1','evidence':[{'kind':'transcript_trigrams','value':.84}]}],
          'similarity_evidence':{'alignment_coverage':.88,'transcript_coverage':.88,'audio_coverage':.81,'visual_coverage':0}}
    ref=save_artifact(root,data);store.save_item(cid,row(match={'verdict':'PROBABLE_SOURCE'},artifact_refs={'source_match':ref}))
    before=(root/'objects'/ref['sha256'][:2]/ref['sha256']).read_bytes()
    result=quality.reference_detail(cid,'r')
    assert result['measurements']=={'text':.84,'word':.88,'audio':.81,'visual':0}
    assert result['source']['title']=='Recorded source title'
    assert [r['metric'] for r in result['missed_exact_gates']]==['alignment_coverage','audio_coverage']
    assert result['calibration_status']=='CALIBRATION_CANDIDATE' and result['verdict']=='PROBABLE_SOURCE'
    assert (root/'objects'/ref['sha256'][:2]/ref['sha256']).read_bytes()==before


def test_missing_artifact_keeps_detail_measurements_unknown(fixture):
    store,cid,_=fixture;store.save_item(cid,row(match={'verdict':'NO_MATCH'},artifact_refs={'source_match':{'sha256':'c'*64}}))
    r=quality.reference_detail(cid,'r');assert all(v is None for v in r['measurements'].values())
    assert r['source'] is None


def test_learning_requires_recorded_operation_eligibility():
    eligible=row('a',record_id='short-a',eligibility={'presentation_reference':{'eligible':True},'motion_reference':{'eligible':False}})
    unreviewed=row('b',record_id='short-b',media={'sha256':'d'*64})
    result=quality.summary({'status':'RUNNING'},[eligible,unreviewed],labels=[{'short_id':'short-a'}],performance=[{'short_id':'short-b'}])['learning']
    assert result['presentation_reference']==1 and result['motion_reference']==0 and result['human_reviewed']==1 and result['performance_snapshots']==1
    assert result['eligibility_unknown']==1


def test_api_routes_do_not_call_engine_or_analysis(fixture,monkeypatch):
    store,cid,_=fixture;store.save_item(cid,row());app=FastAPI();app.include_router(api.router)
    monkeypatch.setattr(api,'engine',lambda:pytest.fail('Quality endpoints must not initialize engine'))
    c=TestClient(app)
    assert c.get(f'/api/video-intelligence/collections/{cid}/quality').status_code==200
    assert c.get(f'/api/video-intelligence/collections/{cid}/quality/references').json()['total']==1
    assert c.get(f'/api/video-intelligence/collections/{cid}/quality/references/r').status_code==200
    assert c.get(f'/api/video-intelligence/collections/{cid}/quality/references?stage=invented').status_code==422
    assert c.get('/api/video-intelligence/collections/missing/quality').status_code==404


def test_snapshot_uses_read_only_sqlite_mode(fixture,monkeypatch):
    store,cid,_=fixture;original=quality.sqlite3.connect;seen=[]
    def connect(path,**kw):
        seen.append(path);assert 'mode=ro' in path and kw['uri']
        db=original(path,**kw)
        with pytest.raises(sqlite3.OperationalError):db.execute('CREATE TABLE forbidden(id)')
        return db
    monkeypatch.setattr(quality.sqlite3,'connect',connect);quality.snapshot(cid);assert len(seen)==1


def test_missing_registry_files_do_not_claim_zero_reviews_or_performance(fixture):
    _,cid,root=fixture
    (root/'human_labels_v1.jsonl').unlink();(root/'performance_v1.jsonl').unlink()
    learning=quality.load_summary(cid)['learning']
    assert learning['human_reviewed'] is None and learning['performance_snapshots'] is None

def test_asr_window_projection_is_lazy_read_only_and_does_not_call_failed_alignment_no_match(fixture):
    store,cid,root=fixture;store.save_item(cid,source(title='Source title'))
    windows=[{'source_id':'source1','start_ms':123000,'end_ms':143000,'text_score':.9,'ordered_phrase_score':.87}]
    data={'schema_version':'source_match_v2','verdict':'NO_MATCH','candidates':[{'source_id':'source1','windows':windows,'evidence':[{'kind':'asr_weighted_overlap','value':.9}]}]}
    ref=save_artifact(root,data);store.save_item(cid,row(match={'schema_version':'source_match_v2','verdict':'NO_MATCH','timing':{'alignment_count':1}},artifact_refs={'source_match':ref}))
    before=store.path.read_bytes();result=quality.reference_detail(cid,'r')
    assert result['asr_retrieval']['windows']==windows and result['source']['title']=='Source title'
    assert result['measurements']['text']==.9 and result['diagnostic']=='NO_MATCH'
    assert before==store.path.read_bytes()

def test_weak_audio_probable_is_not_a_threshold_calibration_recommendation(fixture):
    store,cid,root=fixture;store.save_item(cid,source())
    data={'verdict':'PROBABLE_SOURCE','source_id':'source1','similarity_evidence':{'alignment_coverage':.83,'transcript_coverage':.824,'audio_coverage':.114}}
    ref=save_artifact(root,data);store.save_item(cid,row(match={'verdict':'PROBABLE_SOURCE'},artifact_refs={'source_match':ref}))
    assert quality.reference_detail(cid,'r')['calibration_status'] is None
