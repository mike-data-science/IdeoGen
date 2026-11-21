"""Discovery and preview operate on metadata only; all writes use isolated fixtures."""
import copy
import json
import hashlib
from pathlib import Path
import pytest
from ideogen_pipeline.video_intelligence.automated import adapters as a
from ideogen_pipeline.video_intelligence.automated.contracts import collection_config
from ideogen_pipeline.video_intelligence.automated.engine import CollectionEngine
from ideogen_pipeline.video_intelligence.automated.store import CollectionStore
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry

@pytest.fixture
def engine(tmp_path):
    return CollectionEngine(CollectionStore(tmp_path/'jobs.db'),DatasetRegistry(tmp_path/'registry'))

def create(engine,inputs=None,policy=None):
    return engine.store.create({'name':'Discovery fixture','inputs':inputs or [{'kind':'creator','role':'reference','value':'https://www.youtube.com/@creator'}], 'policy':policy or {}})['collection_id']

def flat(count=60,creator='channel1'):
    return {'channel_id':creator,'uploader_id':'@creator','entries':[{'id':f'video{i}','title':f'Clip {i}','url':f'https://www.youtube.com/watch?v=video{i}'} for i in range(count)]}

def files(root):
    return {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}

def test_profile_pagination_is_delegated_without_silent_limit(monkeypatch,tmp_path):
    from ideogen_pipeline.ingest import ytdlp
    seen=[]
    monkeypatch.setattr(ytdlp,'ensure_ytdlp',lambda _:Path('/fixture/tool'))
    monkeypatch.setattr(ytdlp,'_run',lambda binary,args:(seen.extend(args),json.dumps(flat(80)))[1])
    rows=a.PublicPlatformAdapter(tmp_path/'db').discover({'kind':'creator','role':'reference','value':'https://www.youtube.com/@creator'},refresh=True)
    assert len(rows)==80
    assert '--flat-playlist' in seen and '--skip-download' in seen and '--ignore-config' in seen
    assert '--playlist-end' not in seen and not any('cookies' in s for s in seen)
    assert all(r['content_class']=='SHORT_FORM' for r in rows)

def test_default_collects_all_and_explicit_limits_preserved(engine,monkeypatch):
    monkeypatch.setattr(a,'public_catalog',lambda *args,**kwargs:flat(80))
    cid=create(engine);engine.discover(cid,refresh=True)
    assert len(engine.store.items(cid))==80
    limited=create(engine,policy={'max_items':5});engine.discover(limited,refresh=True)
    assert len(engine.store.items(limited))==5
    assert collection_config(engine.store.get(cid))['policy']['max_items'] is None

def test_duplicate_posts_and_metadata_snapshots(engine,monkeypatch):
    raw=flat(2);raw['entries']+=copy.deepcopy(raw['entries'])
    monkeypatch.setattr(a,'public_catalog',lambda *args,**kwargs:raw)
    cid=create(engine);engine.discover(cid,refresh=True)
    assert len(engine.store.items(cid))==2
    before=next(r for r in engine.store.items(cid) if r['platform_item_id']=='video0')['artifact_refs']['metadata']
    raw['entries'][0]['view_count']=42
    engine.discover(cid,refresh=True)
    row=next(r for r in engine.store.items(cid) if r['platform_item_id']=='video0')
    assert row['engagement_snapshot']['views']==42 and before in row['metadata_snapshots']
    assert engine.assets.read(before).get('view_count') is None

def test_creator_identity_conflict_is_not_merged(engine,monkeypatch):
    raw=flat(1);monkeypatch.setattr(a,'public_catalog',lambda *args,**kwargs:raw)
    cid=create(engine);engine.discover(cid,refresh=True);raw['channel_id']='different'
    engine.discover(cid,refresh=True)
    assert engine.store.items(cid)[0]['creator_id']=='channel1'
    assert any(d['status']=='CONFLICT' for d in engine.store.get(cid)['discovery'])

@pytest.mark.parametrize('raw,prov,expected',[
    ({'url':'https://www.youtube.com/shorts/id'},{},'SHORT_FORM'),
    ({},{'tab':'shorts'},'SHORT_FORM'),({},{'tab':'videos'},'LONG_FORM_SOURCE'),
    ({'duration':100},{},'UNKNOWN'),({'duration':1000},{},'UNKNOWN'),
    ({'duration':1000,'width':1920,'height':1080},{},'LONG_FORM_SOURCE')])
def test_youtube_classification(raw,prov,expected):
    assert a.youtube_classification(raw,prov)[0]==expected

@pytest.mark.parametrize('message,state',[('HTTP Error 429: Too Many Requests','RATE_LIMITED'),
    ('Sign in to confirm you’re not a bot','AUTH_REQUIRED'),('Unsupported URL','UNSUPPORTED'),('timed out','FAILED')])
def test_platform_denials(message,state,engine,monkeypatch):
    def fail(*args,**kwargs):raise RuntimeError(message)
    monkeypatch.setattr(a,'public_catalog',fail)
    cid=create(engine);engine.discover(cid,refresh=True)
    assert engine.store.get(cid)['discovery'][0]['status']==state
    assert engine.dry_run(cid)['platforms']['youtube']['discovered'] is None

@pytest.mark.parametrize('profile,normalized',[
    ('https://www.instagram.com/doublecoverage/reels/','https://www.instagram.com/doublecoverage/'),
    ('https://www.tiktok.com/@example','https://www.tiktok.com/@example')])
def test_public_profile_discovery_uses_existing_tool(profile,normalized,engine,monkeypatch):
    seen=[]
    monkeypatch.setattr(a,'public_catalog',lambda url,**kwargs:(seen.append(url),{'entries':[]})[1])
    cid=create(engine,[{'kind':'creator','role':'reference','value':profile}]);engine.discover(cid,refresh=True)
    assert seen==[normalized]

def test_preview_counts_and_dry_run_no_analysis_or_dataset_mutation(engine,monkeypatch):
    raw=flat(3);monkeypatch.setattr(a,'public_catalog',lambda *args,**kwargs:raw)
    cid=create(engine);engine.discover(cid,refresh=True)
    for name in ['download_media','inspect_url']:
        monkeypatch.setattr(engine.adapter,name,lambda *args,**kwargs:pytest.fail('dry run cannot acquire'))
    before=files(engine.registry.root)
    p=engine.dry_run(cid)
    assert p['youtube_shorts_discovered']==3 and p['need_download']==3 and p['analysis_work']['need_asr']==3
    assert p['platforms']['instagram']['status']=='NOT_CONFIGURED' and p['platforms']['instagram']['discovered'] is None
    assert files(engine.registry.root)==before

def test_restart_and_cached_asr_preview(engine,tmp_path,monkeypatch):
    monkeypatch.setattr(a,'public_catalog',lambda *args,**kwargs:flat(1))
    cid=create(engine);engine.discover(cid,refresh=True)
    media=tmp_path/'media.mp4';media.write_bytes(b'fixture')
    directory=tmp_path/'job';directory.mkdir()
    (directory/'asr.json').write_text(json.dumps({'schema_version':1,'data':{'segments':[{'text':'hello'}]}}))
    row=engine.store.items(cid)[0];row['cache']={'media_path':str(media),'job_dir':str(directory)};engine.store.save_item(cid,row)
    second=CollectionEngine(CollectionStore(engine.store.path),engine.registry)
    p=second.dry_run(cid)
    assert p['already_cached']==1 and p['already_transcribed']==1 and p['analysis_work']['need_asr']==0
    (directory/'asr.json').write_text(json.dumps({'schema_version':999,'data':{'segments':[{}]}}))
    assert second.dry_run(cid)['already_transcribed']==0

def test_source_retrieval_is_bounded_and_timed(monkeypatch):
    from ideogen_pipeline.video_intelligence.automated import matching as m
    from ideogen_pipeline.reverse_edit.signatures import AssetSignature
    monkeypatch.setattr(m,'rank_candidates',lambda *args,**kwargs:[{'source_id':str(i),'score':.1} for i in range(50)])
    monkeypatch.setattr(m,'analyze',lambda **kwargs:{'mode':'source_unavailable'})
    result,_=m.source_match(AssetSignature(asset_id='short',duration_ms=1000,media_kind='video'),[],top_k=3)
    assert len(result['candidates'])==3 and result['timing']['candidate_count']==3
    assert result['timing']['alignment_count']==0 and result['timing']['retrieval_ms']>=0

def test_portability_includes_identity_and_learning_records(engine,tmp_path,monkeypatch):
    from ideogen_pipeline.video_intelligence.automated.portability import snapshot,restore_metadata
    identity=tmp_path/'identity.json';identity.write_text('{"source_identities":[]}')
    monkeypatch.setenv('IDEOGEN_SOURCE_IDENTITY_INDEX',str(identity))
    cid=create(engine);before=files(engine.registry.root);manifest=snapshot(engine)
    assert manifest['supplementary'][0]['records']=={'source_identities':[]}
    assert manifest['readiness']['remote_backup_verified'] is False
    assert 'review/performance registry checksums' in manifest['included_evidence']
    second=CollectionEngine(CollectionStore(tmp_path/'restored.db'),engine.registry)
    restore_metadata(second,manifest)
    assert second.store.get(cid)==engine.store.get(cid) and files(engine.registry.root)==before

def test_since_and_platform_filters_do_not_drop_unknown_dates(engine,monkeypatch):
    raw=flat(3);raw['entries'][0]['upload_date']='20200101';raw['entries'][1]['upload_date']='20260101'
    monkeypatch.setattr(a,'public_catalog',lambda *args,**kwargs:raw)
    cid=create(engine,policy={'since':'2025-01-01','platform':'youtube'});engine.discover(cid,refresh=True)
    assert len(engine.store.items(cid))==2

def test_public_metadata_ignores_local_credentials_config(monkeypatch,tmp_path):
    from ideogen_pipeline.ingest import ytdlp
    seen=[]
    monkeypatch.setattr(ytdlp,'ensure_ytdlp',lambda _:Path('/fixture/tool'))
    monkeypatch.setattr(ytdlp,'_with_self_update_retry',lambda binary,progress,fn:fn())
    monkeypatch.setattr(ytdlp,'_run',lambda binary,args,**kwargs:(seen.extend(args),json.dumps({'id':'id','duration':1}))[1])
    monkeypatch.setattr(ytdlp,'_cookie_args',lambda:pytest.fail('Public discovery cannot access credentials'))
    ytdlp.fetch_meta('https://www.youtube.com/watch?v=id',lambda *_:None,allow_cookies=False)
    assert '--ignore-config' in seen


def test_same_platform_id_in_another_platform_is_not_cached(engine,tmp_path,monkeypatch):
    import sqlite3
    from ideogen_pipeline import config
    path=tmp_path/'media.mp4';path.write_bytes(b'fixture')
    with sqlite3.connect(engine.store.path) as db:
        db.execute('CREATE TABLE jobs(id TEXT,source TEXT,source_provenance_json TEXT,created_at REAL)')
        db.execute('INSERT INTO jobs VALUES (?,?,?,?)',('job',str(path),json.dumps({'external_video_id':'same','canonical_url':'https://www.youtube.com/watch?v=same'}),1))
    item={'platform':'tiktok','platform_item_id':'same','canonical_url':'https://www.tiktok.com/@example/video/same'}
    assert engine.adapter.cached_item(item) is None

def test_missing_analysis_artifacts_are_not_counted_as_cached_analysis(engine):
    from ideogen_pipeline.video_intelligence.automated.contracts import PROFILE
    cid=create(engine)
    missing={'uri':'artifact:sha256:'+'f'*64,'sha256':'f'*64,'kind':'signature_v1','object_uri':None}
    engine.store.save_item(cid,{'item_id':'missing','role':'source','state':'DISCOVERED',
        'artifact_refs':{'signature':missing,'source_analysis':missing},'analysis':{'profile':PROFILE['profile_id']}})
    p=engine.dry_run(cid)
    assert p['already_analyzed']==0 and p['already_deep_analyzed']==0
