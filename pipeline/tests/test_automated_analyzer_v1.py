"""Focused collection behavior: fixtures only for writes/execution."""
import copy
import json
import hashlib
from types import SimpleNamespace
from pathlib import Path
import pytest
from ideogen_pipeline.video_intelligence.automated.store import CollectionStore
from ideogen_pipeline.video_intelligence.automated.engine import CollectionEngine
from ideogen_pipeline.video_intelligence.automated.contracts import collection_config,coverage,PROFILE
from ideogen_pipeline.video_intelligence.automated.adapters import PublicPlatformAdapter,AdapterError,item_metadata
from ideogen_pipeline.video_intelligence.automated.matching import source_match
from ideogen_pipeline.video_intelligence.automated.audio import project_audio,AUDIO_REFERENCE_LIBRARY
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry,sha256_file
from ideogen_pipeline.reverse_edit.signatures import AssetSignature
from ideogen_pipeline.dataset_factory.reference_dna import build_reference_dna

@pytest.fixture
def engine(tmp_path):
    return CollectionEngine(CollectionStore(tmp_path/'jobs.db'),DatasetRegistry(tmp_path/'registry'))

def create(engine,policy=None):
    return engine.store.create({'name':'Fixture','inputs':[{'kind':'url','role':'reference','value':'https://www.youtube.com/watch?v=fixture1'}],
                                'policy':policy or {'download_policy':'cached_only'}})['collection_id']

class Adapter:
    def discover(self,input,refresh=False,max_items=None):
        return [item_metadata({'url':'https://www.youtube.com/watch?v=fixture1'},'reference',{'method':'fixture'})]*2
    def cached_item(self,item):return None

def signature(asset_id='short'):
    return AssetSignature(asset_id=asset_id,duration_ms=10000,media_kind='video')

def pairdoc(source='source',coverage=1,audio=True,transcript=True):
    evidence=[{'kind':k} for k,on in [('asr_local_alignment',transcript),('audio_spectral_match',audio)] if on]
    return {'short_duration_ms':10000,'alignment':[{'decision':'KEEP','final_start_ms':0,'final_end_ms':int(10000*coverage),
             'source_start_ms':20000,'source_end_ms':20000+int(10000*coverage),'evidence':evidence}],
             'source_resolution':{'status':'exact_source','source_id':source},'mode':'exact_source'}

def ranked(monkeypatch,results,docs):
    import ideogen_pipeline.video_intelligence.automated.matching as m
    monkeypatch.setattr(m,'rank_candidates',lambda *a,**k:results)
    def analyze(**kwargs):
        if kwargs['mode']=='exact_source':return copy.deepcopy(docs[kwargs['source'].asset_id])
        return {'mode':kwargs['mode'],'alignment':[],'short_duration_ms':10000,'source_resolution':{'status':'unavailable'}}
    monkeypatch.setattr(m,'analyze',analyze)

def test_platform_item_dedup_and_no_default_external_fetch(engine):
    cid=create(engine);engine.adapter=Adapter();engine.discover(cid)
    assert len(engine.store.items(cid))==1
    assert engine.dry_run(cid)['need_download']==1

def test_media_hash_dedupe(engine,tmp_path,monkeypatch):
    import ideogen_pipeline.ingest.normalize as n
    monkeypatch.setattr(n,'probe',lambda _:SimpleNamespace(duration_sec=10,width=1920,height=1080,fps=30))
    path=tmp_path/'fixture.mp4';path.write_bytes(b'fixture media')
    a={'role':'source','artifact_refs':{},'title':'A','discovery_provenance':[]}
    b={'role':'source','artifact_refs':{},'title':'B','discovery_provenance':[]}
    engine._register(a,path);engine._register(b,path)
    assert a['record_id']==b['record_id'];assert b['duplicate_state']=='EXACT_DUPLICATE'
    assert len(engine.registry.read('sources'))==1

def test_exact_source_requires_audio_and_transcript(monkeypatch):
    ranked(monkeypatch,[{'source_id':'a','score':.9}],{'a':pairdoc('a')})
    result,_=source_match(signature(),[signature('a')])
    assert result['verdict']=='EXACT_SOURCE';assert result['identity_state']=='verified'

@pytest.mark.parametrize('audio,transcript',[(False,True),(True,False)])
def test_single_modality_match_stays_probable(monkeypatch,audio,transcript):
    ranked(monkeypatch,[{'source_id':'a','score':.9}],{'a':pairdoc('a',audio=audio,transcript=transcript)})
    result,_=source_match(signature(),[signature('a')])
    assert result['verdict']=='PROBABLE_SOURCE';assert result['identity_state']=='probable'

def test_ambiguous_match_does_not_choose_source(monkeypatch):
    ranked(monkeypatch,[{'source_id':'a','score':.9},{'source_id':'b','score':.9}],{'a':pairdoc('a'),'b':pairdoc('b')})
    result,_=source_match(signature(),[signature('a'),signature('b')])
    assert result['verdict']=='AMBIGUOUS';assert result['source_id'] is None

def test_no_match(monkeypatch):
    ranked(monkeypatch,[],{})
    result,doc=source_match(signature(),[])
    assert result['verdict']=='NO_MATCH';assert doc['mode']=='source_unavailable'

def test_multispan_alignment_not_collapsed(monkeypatch):
    doc=pairdoc();row=doc['alignment'][0];row['final_end_ms']=5000;row['source_end_ms']=25000
    doc['alignment'].append({**row,'decision':'MOVE','final_start_ms':5000,'final_end_ms':10000,'source_start_ms':1000,'source_end_ms':6000})
    ranked(monkeypatch,[{'source_id':'a','score':.9}],{'a':doc})
    result,output=source_match(signature(),[signature('a')])
    assert result['verdict']=='EXACT_SOURCE';assert len(result['similarity_evidence']['retained_spans'])==2
    assert output['alignment'][1]['decision']=='MOVE'

def test_final_only_does_not_teach_removals():
    short={'short_id':'ref','origin':'human','source_id':None,'duration_s':10,'media':{'sha256':'1'*64,'uri':'artifact:sha256:'+'1'*64},'provenance':{}}
    dna=build_reference_dna(short,review={'label':{'status':'approved'}})
    assert dna['trust']['tier']!='A';assert not dna['eligibility']['retention_reference']['eligible']
    assert dna['source_alignment']['verified_removed_spans']==[]

def test_generated_approved_is_not_tier_a():
    short={'short_id':'ref','origin':'ideogen','source_id':None,'duration_s':10,'media':{'sha256':'1'*64,'uri':'artifact:sha256:'+'1'*64},'provenance':{}}
    dna=build_reference_dna(short,review={'label':{'status':'approved'}})
    assert dna['trust']['tier']!='A'

def test_audio_music_sfx_and_overlap():
    audio=project_audio(duration_s=10,transcript={'segments':[{'start':0,'end':5,'text':'Speech'}]},events={
        'raw_audio_observations':[{'id':'m','type':'music','start':0,'end':8,'confidence':.9},
                                  {'id':'fx','type':'sfx','subtype':'whoosh','start':6,'end':6.5,'confidence':.9}]})
    assert audio['speech_regions'];assert audio['music_regions'];assert audio['sfx_events'][0]['subtype']=='whoosh'
    assert audio['beat_observations']['status']=='UNKNOWN';assert not AUDIO_REFERENCE_LIBRARY['required']

def test_coverage_never_invents_missing_modality():
    c=coverage(duration_s=20,transcript={'segments':[{'start':0,'end':5}]})
    assert c['transcript_coverage']['ratio']==.25
    assert c['audio_coverage']['status']=='UNKNOWN';assert c['broll_coverage']['ratio'] is None

def test_unknown_visual_detectors_do_not_claim_coverage():
    c=coverage(duration_s=20,grammar={'coverage':{'layout_unknown_pct':100,'transform_unknown_pct':100},
        'provenance':{'scene_method':'unavailable'}})
    assert all(c[key+'_coverage']['status']=='UNKNOWN' for key in ['scene','visual','motion','text','broll'])

def test_store_survives_new_process_instance(engine):
    cid=create(engine);engine.store.save_item(cid,{'item_id':'x','role':'source','state':'FAST_ANALYZED','artifact_refs':{}})
    second=CollectionStore(engine.store.path)
    assert second.get(cid)['name']=='Fixture';assert second.items(cid)[0]['state']=='FAST_ANALYZED'

def test_batch_failure_isolated_and_resume(engine,monkeypatch):
    cid=create(engine)
    for item_id in ['bad','good']:
        engine.store.save_item(cid,{'item_id':item_id,'role':'source','state':'DISCOVERED','artifact_refs':{}})
    calls=[]
    def download(cid,row):
        if row['item_id']=='bad':raise AdapterError('UNAVAILABLE','fixture unavailable')
        calls.append(row['item_id']);engine._save(cid,row,'DOWNLOADED',media={'fixture':True})
    monkeypatch.setattr(engine,'_download',download)
    monkeypatch.setattr(engine,'_fast',lambda cid,row:engine._save(cid,row,'FAST_ANALYZED',analysis={'status':'partial'}))
    monkeypatch.setattr(engine,'_deep',lambda cid,row:engine._save(cid,row,'DEEP_ANALYZED',deep_analysis_status='not_requested'))
    engine.run(cid);rows=engine.store.items(cid)
    assert rows[0]['state']=='FAILED';assert rows[1]['state']=='COMPLETE'
    assert engine.store.get(cid)['status']=='PARTIAL'
    engine.store.command(cid,'resume');engine.run(cid);assert calls==['good']

def test_paused_batch_does_not_start(engine,monkeypatch):
    cid=create(engine);engine.store.command(cid,'pause')
    monkeypatch.setattr(engine,'discover',lambda *a,**k:pytest.fail('paused discovery'))
    assert engine.run(cid)['status']=='PAUSED'

def test_retry_retains_artifacts(engine):
    cid=create(engine);engine.store.save_item(cid,{'item_id':'x','role':'source','state':'FAILED','last_successful_state':'TRANSCRIBED','artifact_refs':{'asr':'existing'},'error':{}})
    engine.store.command(cid,'retry');row=engine.store.items(cid)[0]
    assert row['state']=='TRANSCRIBED';assert row['artifact_refs']['asr']=='existing'

def test_unsupported_discovery_no_download(tmp_path):
    adapter=PublicPlatformAdapter(tmp_path/'none')
    with pytest.raises(AdapterError,match='Hashtag') as e:adapter.discover({'kind':'hashtag','role':'reference','value':'#doublecoverage'})
    assert e.value.code=='UNSUPPORTED'

@pytest.mark.parametrize('url',['http://www.youtube.com/watch?v=a','https://localhost/video','https://youtube.com.evil.test/a','https://user:secret@youtube.com/a'])
def test_public_input_boundary(url):
    with pytest.raises(ValueError):collection_config({'name':'Test','inputs':[{'kind':'url','role':'reference','value':url}]})

def test_real_dataset_read_only():
    root=Path('data/dataset_registry/ideogen_dataset')
    before={p:sha256_file(p) for p in root.glob('*.jsonl')}
    registry=DatasetRegistry(root)
    assert registry.summary()['sources']>=1
    assert all(sha256_file(p)==digest for p,digest in before.items())

def test_cached_source_catalog_reuse(engine,tmp_path,monkeypatch):
    import ideogen_pipeline.ingest.normalize as n
    monkeypatch.setattr(n,'probe',lambda _:SimpleNamespace(duration_sec=10,width=1920,height=1080,fps=30))
    path=tmp_path/'source.mp4';path.write_bytes(b'source media')
    row={'item_id':'a','role':'source','artifact_refs':{},'title':'source','canonical_url':'https://www.youtube.com/watch?v=fixture','discovery_provenance':[]}
    engine._register(row,path);cid=create(engine)
    engine._save(cid,row,'FAST_ANALYZED',analysis={'status':'partial'})
    cached=engine.cached_item({'role':'source','canonical_url':row['canonical_url']})
    assert cached['completed']['record_id']==row['record_id']
    assert Path(cached['media_path']).is_file()

def test_cached_asr_and_fast_analysis_do_not_run_stages(engine,tmp_path,monkeypatch):
    from ideogen_pipeline.jobs import queue
    import ideogen_pipeline.reverse_edit.preparation as p
    import ideogen_pipeline.reverse_edit.visual_grammar as v
    media=tmp_path/'media.mp4';media.write_bytes(b'cached source')
    cid=create(engine)
    item={'item_id':'a','role':'source','record_id':'source','media':engine.assets.put(media,'source_media'),
          'artifact_refs':{},'cache':{'media_path':str(media),'job_id':'existing'},'state':'DOWNLOADED','duration_s':10}
    job=SimpleNamespace(id='existing',dir=tmp_path)
    monkeypatch.setattr(queue,'get_job',lambda _:job)
    data={'ingest':{'media_path':str(media)},'asr':{'segments':[{'start':0,'end':10,'text':'A complete cached sentence'}]},
          'diarize':{'segments':[]},'events':{'timeline':[]}}
    monkeypatch.setattr(queue,'read_checkpoint',lambda j,name,version:data.get(name))
    monkeypatch.setattr(queue,'run_stages',lambda *a,**k:pytest.fail('Must not execute cached stages'))
    def prepare(**kw):
        assert kw['generate_asr'] is False
        assert json.loads(kw['asr_path'].read_text())['data']==data['asr']
        return SimpleNamespace(signature=signature('source'),cache_hit=True,asr_cache_hit=True,
              short_analysis={},transcript_segments=data['asr']['segments'])
    monkeypatch.setattr(p,'prepare_asset',prepare)
    monkeypatch.setattr(p,'prepare_short_observations',lambda **kw:({'source_editing':{'status':'available','cuts':[{'start_ms':2500}]}},tmp_path/'unused',True))
    def grammar(*a,**kw):
        assert kw['cached_cuts']==[2500]
        return {'coverage':{'layout_unknown_pct':100,'transform_unknown_pct':100}},[]
    monkeypatch.setattr(v,'analyze_visual_grammar',grammar)
    engine._fast(cid,item)
    assert item['analysis']['cache_hits']['asr'];assert item['state']=='FAST_ANALYZED'
    story=engine.assets.read(item['artifact_refs']['observations'])['story_semantics']
    assert story['semantic_units'];assert story['provenance']['llm_call_count']==0

def test_collection_snapshot_restore_and_conflict(engine,tmp_path):
    from ideogen_pipeline.video_intelligence.automated.portability import snapshot,restore_metadata
    cid=create(engine);ref=engine.assets.json({'test':'evidence'},'fixture')
    engine.store.save_item(cid,{'item_id':'x','role':'reference','state':'FAST_ANALYZED','artifact_refs':{'test':ref}})
    manifest=snapshot(engine)
    second=CollectionEngine(CollectionStore(tmp_path/'restored.db'),engine.registry)
    result=restore_metadata(second,manifest)
    assert result['restored_collections']==1;assert second.assets.read(ref)=={'test':'evidence'}
    second.store.update(cid,name='Changed')
    with pytest.raises(ValueError,match='conflict'):restore_metadata(second,manifest)

def test_missing_config_channel_is_explicit(tmp_path,monkeypatch):
    from ideogen_pipeline.video_intelligence.automated.cli import load_config
    path=tmp_path/'config.json';path.write_text(json.dumps({'inputs':[{'value':'${DOUBLE_COVERAGE_SOURCE_CHANNEL_URL}'}]}))
    monkeypatch.delenv('DOUBLE_COVERAGE_SOURCE_CHANNEL_URL',raising=False)
    with pytest.raises(ValueError,match='verified'):load_config(path)


def test_collection_api_pages_relationships_and_safe_actions(engine,monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend import video_intelligence_collections_api as api
    monkeypatch.setattr(api,'engine',lambda:engine)
    monkeypatch.setattr(api,'launch_worker',lambda e=None:None)
    app=FastAPI();app.include_router(api.router);client=TestClient(app)
    response=client.post('/api/video-intelligence/collections',json={'name':'API fixture','inputs':[{'role':'reference','kind':'url','value':'https://www.youtube.com/watch?v=fixture'}]})
    assert response.status_code==201;cid=response.json()['collection_id']
    engine.store.save_item(cid,{'item_id':'s','record_id':'source','role':'source','state':'COMPLETE'})
    engine.store.save_item(cid,{'item_id':'r','record_id':'short','role':'reference','state':'COMPLETE','matched_source_id':'source','match':{'verdict':'EXACT_SOURCE'}})
    rows=client.get(f'/api/video-intelligence/collections/{cid}/items?limit=1').json()
    assert rows['total']==2
    source=client.get(f'/api/video-intelligence/collections/{cid}/items?offset=1&limit=1').json()['items'][0]
    assert source['linked_reference_count']==1
    sources=client.get(f'/api/video-intelligence/collections/{cid}/items?view=Sources&limit=1').json()
    assert sources['total']==1;assert sources['items'][0]['record_id']=='source'
    references=client.get(f'/api/video-intelligence/collections/{cid}/items?view=Source%20matches&limit=1').json()
    assert references['total']==1;assert references['items'][0]['record_id']=='short'
    assert client.get(f'/api/video-intelligence/collections/{cid}/items?view=unknown').status_code==422
    assert client.post(f'/api/video-intelligence/collections/{cid}/actions/pause').status_code==202
    assert client.get(f'/api/video-intelligence/collections/{cid}').json()['status']=='PAUSED'
    assert client.get('/api/video-intelligence/collections/missing').status_code==404
    assert client.get(f'/api/video-intelligence/collections/{cid}/items?limit=1000').status_code==422

def test_cached_gold_acceptance_keeps_gap_and_final_only_scope():
    output=Path('artifacts/automated_analyzer_v1')
    report=json.loads((output/'acceptance.json').read_text())
    registry=DatasetRegistry(output/'registry')
    from ideogen_pipeline.video_intelligence.automated.assets import Assets
    assets=Assets(registry)
    for row in report['items']:
        if row['role']!='reference':continue
        dna=assets.read(row['reference_dna'])
        assert dna['trust']['tier']!='A'
        if row['match']['verdict']!='EXACT_SOURCE':
            assert dna['source_alignment']['verified_removed_spans']==[]
        if 'Antonv1 / manual' in row['title']:
            assert len(dna['source_alignment']['verified_removed_spans'])==2
            assert len(dna['source_alignment']['unresolved_gaps'])>=1
    assert report['doublecoverage_cached_item']['stage_runs']==0

def test_audio_beat_abstains_without_music_only_signal():
    audio=project_audio(duration_s=10,transcript={'segments':[{'start':0,'end':10,'text':'Speech'}]},
        events={'raw_audio_observations':[{'id':'m','type':'music','start':0,'end':10,'confidence':.9}]},
        curves={'grid_sec':.1,'flux':[0,1]*50})
    assert audio['beat_observations']['status']=='UNKNOWN'

def test_laughter_is_vocal_evidence_not_inserted_effect():
    audio=project_audio(duration_s=10,transcript={'segments':[]},events={'timeline':[{'id':'l','type':'laugh','start':1,'end':2,'confidence':.8}]})
    laughter=next(r for r in audio['sfx_events'] if r['subtype']=='laughter')
    assert laughter['type']=='vocal_event';assert laughter['source_relation']=='unknown'

def test_store_survives_actual_cli_process(engine,tmp_path):
    import os,subprocess,sys
    cid=create(engine)
    env={**os.environ,'PYTHONPATH':'pipeline:.'}
    response=subprocess.run([sys.executable,'-m','ideogen_pipeline.video_intelligence.automated.cli',
         '--db',str(engine.store.path),'--registry',str(engine.registry.root),'status',cid],
         check=True,capture_output=True,text=True,env=env)
    assert json.loads(response.stdout)['collection_id']==cid

def test_new_dataset_source_enters_library_before_analysis_job(engine,tmp_path,monkeypatch):
    import ideogen_pipeline.ingest.normalize as n
    from ideogen_pipeline.video_intelligence.identity_index import build_index,overlay_dataset_sources,overlay_analysis_jobs
    monkeypatch.setattr(n,'probe',lambda _:SimpleNamespace(duration_sec=10,width=1920,height=1080,fps=30))
    media=tmp_path/'new-source.mp4';media.write_bytes(b'new source content')
    row={'role':'source','title':'New source','artifact_refs':{},'discovery_provenance':[]}
    engine._register(row,media)
    original=build_index([])
    projected=overlay_dataset_sources(original,engine.registry.root)
    assert len(projected['source_identities'])==1
    owner=projected['source_identities'][0]
    assert owner['source_id']==row['source_identity_id'];assert owner['dataset_source_ids']==[row['record_id']]
    assert Path(owner['local_media_refs'][0]).is_file()
    linked=overlay_analysis_jobs(projected,[('owned-job','dataset_source:'+row['record_id'])])
    assert linked['source_identities'][0]['analyzer_job_ids']==['owned-job']
    assert original['source_identities']==[]

def test_cached_source_gets_owned_library_job_without_model_rerun(engine,tmp_path,monkeypatch):
    from ideogen_pipeline.jobs import queue
    from ideogen_pipeline import config
    monkeypatch.setattr(config,'db_path',lambda:engine.store.path)
    import ideogen_pipeline.reverse_edit.preparation as p
    import ideogen_pipeline.reverse_edit.visual_grammar as v
    media=tmp_path/'cached.mp4';media.write_bytes(b'cached source bytes')
    old_dir=tmp_path/'old';old_dir.mkdir();new_dir=tmp_path/'new';new_dir.mkdir()
    old=queue.Job('foreign',0,'file',str(media),'Cached','done',None,'{}')
    new=queue.Job('owned',0,'file',str(media),'Cached','pending',None,'{}',source_provenance_json='{}',job_mode='research')
    monkeypatch.setattr(queue.Job,'dir',property(lambda self:old_dir if self.id=='foreign' else new_dir))
    cid=create(engine);item={'item_id':'source-item','role':'source','record_id':'source-native','state':'DOWNLOADED',
        'duration_s':10,'media':engine.assets.put(media,'source_media'),'artifact_refs':{},
        'cache':{'media_path':str(media),'job_id':'foreign'}}
    data={'ingest':{'media_path':str(media)},'asr':{'segments':[{'start':0,'end':10,'text':'Cached words'}]},
          'diarize':{'segments':[]},'events':{'timeline':[]}}
    monkeypatch.setattr(queue,'get_job',lambda jid:old if jid=='foreign' else new)
    monkeypatch.setattr(queue,'read_checkpoint',lambda job,name,version:data.get(name))
    writes=[];created=[]
    monkeypatch.setattr(queue,'create_job',lambda *a,**k:(created.append(k) or new))
    monkeypatch.setattr(queue,'write_checkpoint',lambda job,name,version,value:writes.append((job.id,name)))
    monkeypatch.setattr(queue,'set_job_status',lambda *a,**k:None)
    monkeypatch.setattr(queue,'run_stages',lambda *a,**k:pytest.fail('Source cache must not rerun stages'))
    monkeypatch.setattr(p,'prepare_asset',lambda **kw:SimpleNamespace(signature=signature('source-native'),cache_hit=True,
        asr_cache_hit=True,short_analysis=None,transcript_segments=data['asr']['segments']))
    monkeypatch.setattr(p,'prepare_short_observations',lambda **kw:({},tmp_path/'unused',True))
    monkeypatch.setattr(v,'analyze_visual_grammar',lambda *a,**kw:({'coverage':{'layout_unknown_pct':100,'transform_unknown_pct':100}},[]))
    engine._fast(cid,item)
    assert item['analysis_job_id']=='owned';assert len(created)==1
    assert created[0]['source_provenance']['source_ref']=='dataset_source:source-native'
    assert {name for jid,name in writes if jid=='owned'}=={'ingest','asr','diarize','events'}
    assert old.status=='done';assert item['analysis']['cache_hits']['asr']

def test_isolated_collection_cannot_write_jobs_to_real_db(engine,monkeypatch):
    from ideogen_pipeline.jobs import queue
    monkeypatch.setattr(queue,'create_job',lambda *a,**k:pytest.fail('Must not write an unrelated jobs DB'))
    with pytest.raises(ValueError,match='IDEOGEN_HOME'):
        engine._new_job('file','fixture','{}')

def test_deep_refreshes_cached_visual_audio_and_run_artifacts(engine,tmp_path,monkeypatch):
    from ideogen_pipeline.jobs import queue
    from ideogen_pipeline import analysis_runs
    import ideogen_pipeline.reverse_edit.visual_grammar as visual
    import backend.analyzer_views as analyzer
    cid=create(engine);media=tmp_path/'reference.mp4';media.write_bytes(b'fixture reference')
    item={'item_id':'r','role':'reference','record_id':'ref','state':'MATCHED','duration_s':10,
        'media':engine.assets.put(media,'reference_media'),'deep_requested':True,'analysis_job_id':'owned',
        'artifact_refs':{'transcript':engine.assets.json({'segments':[{'start':0,'end':10,'text':'Measured words'}]},'transcript_v1')},
        'analysis':{'status':'partial'},'match':{'verdict':'EXACT_SOURCE','alignment_coverage':.96}}
    job=SimpleNamespace(id='owned',source_provenance_json=json.dumps({'analysis_collection_id':cid}))
    monkeypatch.setattr(queue,'get_job',lambda _:job)
    final={'source_editing':{'status':'available','cuts':[{'start_ms':3000}]},'audio_intelligence':{'status':'available'}}
    calls=[]
    monkeypatch.setattr(queue,'run_stages',lambda *a,**k:({'source_analysis':final,'events':{}}))
    monkeypatch.setattr(analysis_runs,'create_analysis_run',lambda _: {'analysis_run_id':'run'})
    monkeypatch.setattr(analyzer,'source_video_dna',lambda *a:{'schema_version':'existing_dna'})
    monkeypatch.setattr(analysis_runs,'complete_analysis_run',lambda *a:calls.append(a[1]))
    def grammar(*args,**kw):
        assert kw['cached_analysis']==final;assert kw['cached_cuts']==[3000]
        return {'coverage':{'layout_unknown_pct':25,'transform_unknown_pct':50},
                'provenance':{'scene_method':'cached_scene_boundaries'}},[]
    monkeypatch.setattr(visual,'analyze_visual_grammar',grammar)
    engine._deep(cid,item)
    assert calls==['run'];assert item['analysis_run_id']=='run'
    assert item['deep_analysis_status']=='available'
    assert engine.assets.read(item['artifact_refs']['observations'])==final
    assert item['coverage']['visual_coverage']['ratio']==.75
    assert item['coverage']['source_match_coverage']['status']=='EXACT_SOURCE'

@pytest.mark.parametrize('existing_record',[False,True])
def test_cached_import_binds_actual_native_ids_and_preserves_records(engine,tmp_path,monkeypatch,existing_record):
    from ideogen_pipeline.video_intelligence.automated.migration import import_cached_pair
    from ideogen_pipeline.reverse_edit.preparation import file_fingerprint
    from ideogen_pipeline.dataset_factory.contracts import ShortRecord,ArtifactRef
    import ideogen_pipeline.ingest.normalize as normalize
    monkeypatch.setattr(normalize,'probe',lambda _:SimpleNamespace(duration_sec=10,width=1920,height=1080,fps=30))
    media=tmp_path/'cached.mp4';media.write_bytes(b'cached reference fixture')
    ref=engine.assets.put(media,'reference_media');fingerprint=file_fingerprint(media)
    if existing_record:
        native=ShortRecord('short_record_v1','legacy-short',None,ArtifactRef.from_dict(ref),10,
            'human',None,None,None,None,'partial','2026-01-01',{'preserve':'history'})
        engine.registry.append('shorts',native)
    sig=tmp_path/'signature.json';sig.write_text(json.dumps({'signature':signature('original-short').to_dict(),
        'input_fingerprint':{'media':fingerprint}}))
    observations=tmp_path/'observations.json';observations.write_text(json.dumps({'media_fingerprint':fingerprint,'analysis':{}}))
    reverse=tmp_path/'reverse.json';reverse.write_text('{}')
    cid=create(engine);result=import_cached_pair(engine,cid,{'name':'Cached reference','origin':'human',
        'reference_media':str(media),'reference_sha256':ref['sha256'],'reference_signature':str(sig),
        'observations':str(observations),'reverse_alignment':str(reverse)})
    row=engine.store.items(cid)[0]
    assert engine.assets.read(row['artifact_refs']['signature'])['asset_id']==result['short_id']
    assert engine.assets.read(row['artifact_refs']['reverse_edit'])['identities']['edited_short_id']==result['short_id']
    assert len(engine.registry.read('shorts'))==1
    native=engine.registry.read('shorts')[0]
    if existing_record:
        assert result['short_id']=='legacy-short';assert native['provenance']=={'preserve':'history'}
    else:assert 'reverse_edit' in native['provenance']['artifact_refs']
