import json
from pathlib import Path
from types import SimpleNamespace
from fastapi.testclient import TestClient
from fastapi import FastAPI
import pytest
from backend import video_intelligence_collections_api as api
from backend import video_intelligence_collection_views as views
from ideogen_pipeline.video_intelligence.automated.engine import CollectionEngine
from ideogen_pipeline.video_intelligence.automated.store import CollectionStore
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry

@pytest.fixture
def engine(tmp_path):return CollectionEngine(CollectionStore(tmp_path/'jobs.db'),DatasetRegistry(tmp_path/'registry'))

def create(e):return e.store.create({'name':'Visual fixture','inputs':[{'kind':'creator','role':'reference','value':'https://www.youtube.com/@fixture'}]})['collection_id']

def test_read_only_preview_does_not_create_or_persist(engine,monkeypatch):
    row={'item_id':'short','role':'reference','platform':'youtube','platform_item_id':'id','state':'DISCOVERED','duration_s':20,'artifact_refs':{},'raw_metadata':{}}
    monkeypatch.setattr(engine.adapter,'discover',lambda *args,**kwargs:[row])
    monkeypatch.setattr(engine.adapter,'cached_item',lambda *_:None)
    before=list(engine.registry.root.rglob('*'))
    result=views.preview_inputs(engine,{'name':'Preview','inputs':[{'kind':'creator','role':'reference','value':'https://www.youtube.com/@fixture'}]})
    assert result['preview']['social_items_discovered']==1
    assert not engine.store.list() and list(engine.registry.root.rglob('*'))==before

def test_thumbnail_uses_recorded_metadata_not_generated_images(engine):
    ref=engine.assets.json({'thumbnails':[{'url':'https://i.ytimg.com/real.jpg'}]},'platform_metadata_v1')
    assert views.thumbnail(engine,{'artifact_refs':{'metadata':ref}})=='https://i.ytimg.com/real.jpg'
    assert views.thumbnail(engine,{}) is None

def test_collection_summary_is_lightweight_and_truthful(engine,monkeypatch):
    cid=create(engine)
    for row in [{'item_id':'s','role':'source','state':'DISCOVERED'}, {'item_id':'r','role':'reference','state':'COMPLETE','match':{'verdict':'PROBABLE_SOURCE'}}]:engine.store.save_item(cid,row)
    monkeypatch.setattr(engine.assets,'read',lambda *_:pytest.fail('Overview cannot load full evidence'))
    summary=views.collection_view(engine,cid)['summary']
    assert summary['sources']==1 and summary['references']==1 and summary['matched_pairs']==0
    assert summary['progress'][3]['done']==1

def test_cached_reference_evidence_is_read_without_analysis(engine,tmp_path,monkeypatch):
    from ideogen_pipeline.asr.stage import AsrStage
    from ideogen_pipeline.source_analysis.stage import SourceAnalysisStage
    monkeypatch.setattr(AsrStage,'run',lambda *_:pytest.fail('No ASR'))
    monkeypatch.setattr(SourceAnalysisStage,'run',lambda *_:pytest.fail('No source analysis'))
    directory=tmp_path/'cached';directory.mkdir()
    (directory/'asr.json').write_text(json.dumps({'schema_version':AsrStage.schema_version,'data':{'segments':[{'start':0,'end':1,'text':'Recorded'}]}}))
    (directory/'source_analysis.json').write_text(json.dumps({'schema_version':SourceAnalysisStage.schema_version,'data':{'audio_intelligence':{'music_segments':[{'start_ms':0,'end_ms':1000}]}}}))
    before={p:p.read_bytes() for p in directory.iterdir()}
    evidence=views.cached_evidence(engine,{'cache':{'job_dir':str(directory)}})
    assert evidence['transcript']['segments'][0]['text']=='Recorded'
    assert evidence['audio']['music_segments']
    assert before=={p:p.read_bytes() for p in directory.iterdir()}

def test_alignment_preserves_verified_removals_and_unknown_intervals(engine):
    reverse=engine.assets.json({'alignment':[{'decision':'KEEP','source_start_ms':1000,'source_end_ms':2000,'final_start_ms':0,'final_end_ms':1000},{'decision':'UNKNOWN'}]},'reverse_edit_analysis_v1')
    gaps=engine.assets.json({'validated_gaps':[{'status':'verified_removed_gap','source_start_ms':2000,'source_end_ms':3000},{'status':'unresolved_gap','source_start_ms':3000,'source_end_ms':4000}]},'reverse_edit_validated_v1')
    row={'artifact_refs':{'reverse_alignment':reverse,'validated_gaps':gaps},'match':{'verdict':'EXACT_SOURCE'}}
    a=views.alignment_view(engine,row);assert a['retained_count']==1 and a['verified_removed_count']==1 and a['unresolved_count']==1
    row['match']['verdict']='PROBABLE_SOURCE';assert views.alignment_view(engine,row)['verified_removed_count']==0

def test_api_preview_and_collection_display_contract(engine,monkeypatch):
    monkeypatch.setattr(api,'engine',lambda:engine)
    monkeypatch.setattr(engine.adapter,'discover',lambda *args,**kwargs:[])
    app=FastAPI();app.include_router(api.router);client=TestClient(app)
    body={'name':'Modal preview','inputs':[{'kind':'creator','role':'reference','value':'https://www.youtube.com/@fixture'}]}
    assert client.post('/api/video-intelligence/collections/preview',json=body).status_code==200
    assert not engine.store.list()
    cid=create(engine);response=client.get('/api/video-intelligence/collections/'+cid).json()
    assert response['summary']['sources']==0 and response['preview']['platforms']['instagram']['references'] is None

def test_insights_do_not_turn_unknown_into_zero(engine):
    cid=create(engine)
    engine.store.save_item(cid,{'item_id':'r','role':'reference','state':'DISCOVERED','duration_s':None})
    result=views.insights_view(engine,cid)
    assert result['average_duration']['value'] is None and result['cuts_per_10s']['value'] is None

def test_configured_blocked_platform_is_visible_on_home(engine):
    cid=engine.store.create({'name':'Blocked creator','inputs':[{'kind':'creator','role':'reference','value':'https://www.instagram.com/creator/'}]})['collection_id']
    assert views.collection_view(engine,cid)['summary']['platforms']==['instagram']

def test_legacy_partial_dna_remains_readable_for_insights(engine):
    cid=create(engine)
    for id,data in [('a',{'audio':{'music_presence':True}}),('b',{'story':{}})]:
        ref=engine.assets.json(data,'reference_dna_v1')
        engine.store.save_item(cid,{'item_id':id,'role':'reference','state':'COMPLETE','artifact_refs':{'reference_dna':ref}})
    result=views.insights_view(engine,cid)
    assert result['music_presence']=={'value':1,'sample_count':1}

def test_incomplete_discovery_has_unknown_total_not_fake_full_progress(engine):
    cid=create(engine)
    engine.store.update(cid,discovery=[{'status':'RATE_LIMITED','input':{'value':'https://www.instagram.com/creator/'}}])
    step=views.collection_view(engine,cid)['summary']['progress'][0]
    assert step['total'] is None

def test_collection_get_does_not_open_full_asr_signatures_or_run_dry_run(engine,monkeypatch):
    from ideogen_pipeline.video_intelligence.automated.contracts import PROFILE
    from backend import analyzer_quality
    cid=create(engine);ref=engine.assets.json({'segments':[{'text':'recorded'}]},'transcript')
    media=engine.assets.json({'fixture':'media'},'fixture')
    engine.store.save_item(cid,{'item_id':'r','role':'reference','state':'COMPLETE','platform':'youtube','thumbnail':'https://example.test/image.jpg',
        'duration_s':20,'artifact_refs':{'transcript':ref,'signature':ref},'media':media,'analysis':{'profile':PROFILE['profile_id']},
        'coverage':{'transcript_coverage':{'status':'AVAILABLE','ratio':.8}}})
    monkeypatch.setattr(api,'engine',lambda:engine)
    monkeypatch.setattr(engine,'dry_run',lambda *_:pytest.fail('UI overview must not validate every artifact'))
    monkeypatch.setattr(engine.assets,'read',lambda *_:pytest.fail('UI overview must not read analysis payloads'))
    monkeypatch.setattr(analyzer_quality.config,'db_path',lambda:engine.store.path)
    monkeypatch.setattr(analyzer_quality,'registry_root',lambda:engine.registry.root)
    app=FastAPI();app.include_router(api.router);client=TestClient(app)
    before=engine.store.path.read_bytes();response=client.get('/api/video-intelligence/collections/'+cid)
    assert response.status_code==200
    p=response.json()['preview'];assert p['already_cached']==1 and p['already_transcribed']==1 and p['already_analyzed']==1
    assert p['evidence_basis']=='REGISTERED_NONEMPTY_LOCAL_CHECKPOINTS'
    assert engine.store.path.read_bytes()==before

def test_lightweight_preview_is_not_integrity_validation_and_preserves_unknown(engine):
    from ideogen_pipeline.video_intelligence.automated.preview import cache_state
    from ideogen_pipeline.video_intelligence.automated.contracts import PROFILE
    ref=engine.assets.json({'segments':[]},'transcript')
    row={'artifact_refs':{'transcript':ref,'signature':ref},'analysis':{'profile':PROFILE['profile_id']}}
    assert cache_state(engine,row,lightweight=True)['transcribed'] is False
    row['coverage']={'transcript_coverage':{'status':'AVAILABLE'}}
    assert cache_state(engine,row,lightweight=True)['transcribed'] is True
    engine.assets.path(ref).write_bytes(b'')
    state=cache_state(engine,row,lightweight=True)
    assert state['transcribed'] is False and state['analyzed'] is False
