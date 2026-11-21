"""Downloads and writes are fixtures. Real registry/catalog are never changed."""
import hashlib
import json
from pathlib import Path
import pytest
from fastapi import BackgroundTasks
from backend import video_intelligence_api as api
from ideogen_pipeline.video_intelligence.identity import SourceEvidence
from ideogen_pipeline.video_intelligence.identity_index import build_index
from ideogen_pipeline.video_intelligence.intake import latest_sources, append_source, url_record
from test_video_intelligence_intake_v1 import client, download


def setup_source(root, *, catalog=True, probable=False, duration=245):
    source = SourceEvidence('creator_video' if catalog else 'dataset_source', '1',
        original_url='https://youtube.com/watch?v=fixture001', platform='youtube',platform_media_id='fixture001',duration_s=duration)
    records=[source]
    if probable: records.append(SourceEvidence('dataset_source','other',original_url=source.original_url,platform='youtube',platform_media_id='fixture001',duration_s=duration))
    index=build_index(records); (root/'index.json').write_text(json.dumps(index))
    return next(row['source_id'] for row in index['source_identities'] if 'creator_video:1' in row['provenance']['linked_record_refs']) if catalog else index['source_identities'][0]['source_id']


def acquire(browser, identity):
    result=browser.post(f'/api/video-intelligence/library/{identity}/acquire')
    assert result.status_code==202,result.text
    started=result.json()
    return started if started['status']=='already' else browser.get('/api/video-intelligence/sources/intakes/'+started['intake_id']).json()


def test_catalog_identity_acquisition_and_hash_do_not_create_another_source(client,monkeypatch):
    browser,root=client; identity=setup_source(root)
    download(monkeypatch)
    before=browser.get('/api/video-intelligence/library?visibility=all').json()['items']
    state=acquire(browser,identity)
    assert state['status']=='saved' and state['identity_id']==identity
    item=browser.get('/api/video-intelligence/library/'+identity).json()
    assert item['local_available'] and item['duration_s']==245
    assert item['media_sha256']==hashlib.sha256(b'downloaded video bytes').hexdigest()
    assert item['creator_catalog_ids']==['1']
    index=api._project_index()
    own=next(row for row in index['source_identities'] if row['source_id']==identity)
    assert 'full_media_sha256' not in own['missing_evidence'] and 'available_local_media' not in own['missing_evidence']
    assert not item['analyzer_job_ids'] and not item['project_ids']
    assert len(browser.get('/api/video-intelligence/library?visibility=all').json()['items'])==len(before)
    record=latest_sources(root/'intake.jsonl')[0]
    assert record['source_identity_id']==identity and record['provenance']['creator_catalog_ids']==['1']
    assert acquire(browser,identity)['status']=='already'
    assert len(latest_sources(root/'intake.jsonl'))==1
    assert not (root/'missing.db').exists() and not (root/'jobs').exists()


def test_library_metadata_upgrade_preserves_identity_and_provenance(client,monkeypatch):
    browser,root=client
    row=url_record({'normalized_url':'https://youtube.com/watch?v=fixture001','platform':'youtube','platform_media_id':'fixture001','metadata_status':'catalog','duration_s':245})
    row['provenance']={'creator_video_id':1,'creator_source_id':7}
    append_source(root/'intake.jsonl',row)
    identity=browser.get('/api/video-intelligence/library').json()['items'][0]['identity_id']
    download(monkeypatch)
    assert acquire(browser,identity)['identity_id']==identity
    saved=latest_sources(root/'intake.jsonl')[0]
    assert saved['source_id']==row['source_id'] and saved['provenance']['creator_source_id']==7
    assert len((root/'intake.jsonl').read_text().splitlines())==2


def test_probable_counterpart_stays_separate(client,monkeypatch):
    browser,root=client; identity=setup_source(root,probable=True);download(monkeypatch)
    before=browser.get('/api/video-intelligence/library?visibility=all').json()['items']
    assert acquire(browser,identity)['status']=='saved'
    after=browser.get('/api/video-intelligence/library?visibility=all').json()['items']
    assert {item['identity_id'] for item in after}=={item['identity_id'] for item in before}
    assert len(after)==2 and all(item['identity_state']=='probable' for item in after)
    assert sum(item['local_available'] for item in after)==1


@pytest.mark.parametrize('error,expected',[('Sign in to confirm your age','authentication_required'),('Private video','authentication_required'),('Video removed','media_unavailable'),('Network failure','download_failed')])
def test_failure_categories_never_save_media(client,monkeypatch,error,expected):
    from ideogen_pipeline.ingest import ytdlp
    browser,root=client;identity=setup_source(root)
    def fail(*args,**kwargs): raise ytdlp.YtDlpError(error)
    monkeypatch.setattr(ytdlp,'download',fail)
    state=acquire(browser,identity)
    assert state['status']=='failed' and state['error']==expected
    assert not browser.get('/api/video-intelligence/library/'+identity).json()['local_available']
    assert not latest_sources(root/'intake.jsonl')


@pytest.mark.parametrize('library_only',[False,True])
def test_long_form_and_hash_equivalence_reuse_media_not_identity(client,monkeypatch,library_only):
    from ideogen_pipeline.ingest.normalize import Probe
    browser,root=client;identity=setup_source(root,duration=2979);download(monkeypatch)
    if library_only:
        (root/'index.json').write_text(json.dumps(build_index([])))
        append_source(root/'intake.jsonl',url_record({'normalized_url':'https://youtube.com/watch?v=fixture001','platform':'youtube','platform_media_id':'fixture001','metadata_status':'catalog','duration_s':2979}))
        identity=browser.get('/api/video-intelligence/library').json()['items'][0]['identity_id']
    media=root/'other.mkv';media.write_bytes(b'downloaded video bytes')
    index=json.loads((root/'index.json').read_text())
    other=build_index([SourceEvidence('analyzer_job','other',media_sha256=hashlib.sha256(media.read_bytes()).hexdigest(),local_media_ref=str(media),duration_s=2979)])
    index['source_identities']+=other['source_identities']; index['counts']['identities']+=1
    (root/'index.json').write_text(json.dumps(index))
    monkeypatch.setattr('ideogen_pipeline.ingest.normalize.probe',lambda _:Probe(2979,1920,1080,30,False,0,'h264',True))
    assert acquire(browser,identity)['identity_id']==identity
    item=browser.get('/api/video-intelligence/library/'+identity).json()
    assert item['duration_s']==2979 and str(media) in item['local_media_refs']
    assert len(browser.get('/api/video-intelligence/library?visibility=all').json()['items'])==2
    assert not list((root/'home/video_intelligence/library_media').glob('*.mkv'))


def test_active_double_submit_reuses_background_task(client):
    _,root=client;identity=setup_source(root)
    first,second=BackgroundTasks(),BackgroundTasks()
    result=api.acquire_library_source(identity,first)
    repeated=api.acquire_library_source(identity,second)
    assert result['intake_id']==repeated['intake_id'] and len(first.tasks)==1 and len(second.tasks)==0
    with api._intake_lock: api._intakes.pop(result['intake_id'])


def test_missing_or_unsupported_source_rejected(client):
    browser,root=client
    assert browser.post('/api/video-intelligence/library/nope/acquire').status_code==404
    index=build_index([SourceEvidence('creator_video','1',original_url='https://example.com/unknown')])
    (root/'index.json').write_text(json.dumps(index))
    identity=index['source_identities'][0]['source_id']
    assert browser.post('/api/video-intelligence/library/'+identity+'/acquire').status_code==400


def test_conflicting_recorded_hash_blocks_save(client,monkeypatch):
    browser,root=client;identity=setup_source(root);download(monkeypatch)
    index=json.loads((root/'index.json').read_text());index['source_identities'][0]['media_sha256']='a'*64
    (root/'index.json').write_text(json.dumps(index))
    state=acquire(browser,identity)
    assert state['status']=='failed' and 'conflict' in state['message']
    assert not latest_sources(root/'intake.jsonl')
    assert not browser.get('/api/video-intelligence/library/'+identity).json()['local_available']


def test_incompatible_duration_blocks_identity_attachment(client,monkeypatch):
    browser,root=client;identity=setup_source(root,duration=2979);download(monkeypatch)
    state=acquire(browser,identity)
    assert state['status']=='failed' and 'conflict' in state['message']
    assert not latest_sources(root/'intake.jsonl')
    assert browser.get('/api/video-intelligence/library/'+identity).json()['duration_s']==2979
