"""Explicit discovery writes use isolated fixtures, never real platforms or media."""
import json
import sqlite3
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from ideogen_pipeline import creator_sources as cs
from ideogen_pipeline.video_intelligence.discovery import lookup_creator, add_catalog_sources
from ideogen_pipeline.video_intelligence.identity_index import build_index, overlay_intake, overlay_catalog_links
from ideogen_pipeline.video_intelligence.intake import latest_sources
from test_video_intelligence_creators_v1 import catalog

@pytest.fixture
def client(catalog, tmp_path, monkeypatch):
    from backend import video_intelligence_api as api
    monkeypatch.setattr(api.config, 'db_path', lambda: catalog)
    monkeypatch.setattr(api.config, 'jobs_dir', lambda: tmp_path / 'jobs')
    monkeypatch.setattr(api.config, 'home_dir', lambda: tmp_path / 'home')
    monkeypatch.setenv('IDEOGEN_SOURCE_IDENTITY_INDEX', str(tmp_path / 'index.json'))
    monkeypatch.setenv('IDEOGEN_DATASET_REGISTRY', str(tmp_path / 'registry'))
    monkeypatch.setenv('IDEOGEN_VIDEO_INTELLIGENCE_INTAKE', str(tmp_path / 'intake.jsonl'))
    (tmp_path / 'index.json').write_text(json.dumps(build_index([])))
    app = FastAPI(); app.include_router(api.router)
    return TestClient(app)


def test_lookup_is_local_existing_or_unknown(catalog):
    before = catalog.read_bytes()
    assert lookup_creator(catalog, '@CREATOR')['creator']['id'] == 1
    assert lookup_creator(catalog, 'https://youtube.com/@creator/videos')['state'] == 'existing'
    assert lookup_creator(catalog, '@new_creator')['state'] == 'not_in_catalog'
    assert before == catalog.read_bytes()

@pytest.mark.parametrize('source', ['https://tiktok.com/@creator', 'https://instagram.com/creator', 'https://youtube.com/watch?v=x', 'file:///tmp/a'])
def test_lookup_unsupported(client, source):
    assert client.post('/api/video-intelligence/creators/lookup', json={'source':source}).status_code == 400


def test_existing_creator_does_not_fetch_or_duplicate(client, monkeypatch):
    monkeypatch.setattr(cs, 'refresh_creator', lambda *a, **k: pytest.fail('must not fetch'))
    response = client.post('/api/video-intelligence/creators', json={'source':'@creator'})
    assert response.json() == {'state':'existing', 'creator_id':1}


def test_explicit_refresh_reuses_catalog_only_and_preserves_selections(client, catalog, monkeypatch):
    calls = []
    def refresh(source):
        calls.append(source)
        with sqlite3.connect(catalog) as conn:
            conn.row_factory = sqlite3.Row
            cs.ensure_schema(conn)
            conn.execute('CREATE TABLE IF NOT EXISTS jobs(id TEXT, source TEXT, source_type TEXT, status TEXT)')
            from ideogen_pipeline import research_queue
            conn.executescript(research_queue.SCHEMA)
            # Same real refresh function, with its existing queue connection isolated.
        return original(source, fetcher=lambda url, progress: {'channel_id':'UCfixture', 'uploader_id':'creator',
            'channel':'Creator', 'channel_url':'https://youtube.com/@creator',
            'entries':[{'id':'new00000001','title':'New video','duration':2979,'view_count':100}]})
    original = cs.refresh_creator
    queue = cs.queue
    def connect():
        conn = sqlite3.connect(catalog); conn.row_factory = sqlite3.Row; return conn
    monkeypatch.setattr(queue, '_connect', connect)
    monkeypatch.setattr(cs, 'refresh_creator', refresh)
    with sqlite3.connect(catalog) as conn:
        conn.execute('UPDATE creator_videos SET selected_for_analysis=1 WHERE id=1')
    result = client.post('/api/video-intelligence/creators/1/refresh')
    assert result.status_code == 200 and result.json()['video_count'] == 5
    assert len(calls) == 1
    with sqlite3.connect(catalog) as conn:
        assert conn.execute('SELECT selected_for_analysis FROM creator_videos WHERE id=1').fetchone()[0] == 1
        assert conn.execute('SELECT COUNT(*) FROM research_queue_items').fetchone()[0] == 0
        assert conn.execute('SELECT COUNT(*) FROM jobs').fetchone()[0] == 0
    assert client.post('/api/video-intelligence/creators', json={'source':'@creator'}).json()['state'] == 'existing'
    assert len(calls) == 1


def test_refresh_failure_keeps_catalog(client, catalog, monkeypatch):
    before = catalog.read_bytes()
    def fail(*args): raise cs.CreatorSourceError('technical detail')
    monkeypatch.setattr(cs, 'refresh_creator', fail)
    response = client.post('/api/video-intelligence/creators/1/refresh')
    assert response.status_code == 400 and 'technical detail' not in response.text
    assert before == catalog.read_bytes()
    assert client.post('/api/video-intelligence/creators/999/refresh').status_code == 404


def video(i, **changes):
    return {'id':i, 'title':f'Video {i}', 'identity_state':'unresolved', 'possible_sources':[],
        'source_identity':None, 'canonical_url':f'https://youtube.com/watch?v=video{i:06d}', **changes}


def test_bulk_independent_results_and_probable_not_merged(tmp_path):
    creator = {'id':1, 'display_name':'Creator', 'videos':[
        video(1, source_identity='known', identity_state='verified'),
        video(2, possible_sources=[{'identity_id':'possible','state':'probable'}]),
        video(3, identity_state='conflict'), video(4, canonical_url='file:///bad'), video(5)]}
    path = tmp_path / 'intake.jsonl'
    results = add_catalog_sources(creator, [1,2,3,4,5,999,5], [], path)
    assert [r['state'] for r in results] == ['already_in_library','possible_match','could_not_resolve','could_not_resolve','added','could_not_resolve']
    rows = latest_sources(path)
    assert len(rows) == 1 and rows[0]['provenance']['creator_video_id'] == 5
    assert not rows[0].get('local_media_path') and not rows[0].get('media_sha256')
    assert add_catalog_sources(creator, [5], [], path)[0]['state'] == 'already_in_library'

@pytest.mark.parametrize('size',[3,20,101])
def test_bulk_variable_size_and_immediate_identity(tmp_path, size):
    creator = {'id':1, 'display_name':'Creator', 'videos':[video(i) for i in range(size)]}
    path = tmp_path / 'intake.jsonl'
    assert len(add_catalog_sources(creator, list(range(size)), [], path)) == size
    rows = latest_sources(path); base = overlay_intake(build_index([]), rows)
    projected = overlay_catalog_links(base, rows)
    assert len(projected['source_identities']) == size
    assert all(row['creator_research_ids'] for row in projected['source_identities'])
    assert [row['source_id'] for row in projected['source_identities']] == [row['source_id'] for row in base['source_identities']]
    assert overlay_catalog_links(projected, rows) == projected


def test_api_add_refreshes_library_without_jobs(client, catalog):
    before = catalog.read_bytes()
    result = client.post('/api/video-intelligence/creators/1/library', json={'video_ids':[1,2]})
    assert result.status_code == 200
    ids = [row['identity_id'] for row in result.json()['results']]
    assert all(ids)
    for identity in ids:
        assert client.get('/api/video-intelligence/library/' + identity).status_code == 200
    rows = client.get('/api/video-intelligence/creators/1').json()['videos']
    assert {row['source_identity'] for row in rows[:2]} == set(ids)
    second = client.post('/api/video-intelligence/creators/1/library', json={'video_ids':[1,2]})
    assert all(row['state']=='already_in_library' for row in second.json()['results'])
    assert before == catalog.read_bytes()
    assert client.post('/api/video-intelligence/creators/1/library', json={'video_ids':[]}).status_code == 400


def test_new_creator_fetch_uses_existing_store_and_alias_does_not_duplicate(client, catalog, monkeypatch):
    calls = []
    original = cs.refresh_creator
    def connect():
        conn = sqlite3.connect(catalog); conn.row_factory = sqlite3.Row; return conn
    monkeypatch.setattr(cs.queue, '_connect', connect)
    with connect() as conn:
        conn.execute('CREATE TABLE jobs(id TEXT, source TEXT, source_type TEXT, status TEXT)')
    def refresh(source):
        calls.append(source)
        return original(source, fetcher=lambda *_: {'channel_id':'UCnewfixture','uploader_id':'newfixture',
            'channel':'New fixture','channel_url':'https://youtube.com/@newfixture','entries':[]})
    monkeypatch.setattr(cs, 'refresh_creator', refresh)
    assert client.post('/api/video-intelligence/creators/lookup', json={'source':'@newfixture'}).json()['state'] == 'not_in_catalog'
    assert not calls
    added = client.post('/api/video-intelligence/creators', json={'source':'@newfixture'})
    assert added.status_code == 200 and added.json()['state'] == 'updated'
    repeated = client.post('/api/video-intelligence/creators', json={'source':'https://youtube.com/channel/UCnewfixture'})
    assert repeated.json()['creator_id'] == added.json()['creator_id']
    assert repeated.json()['state'] == 'existing' and len(calls) == 1
    with connect() as conn:
        assert conn.execute('SELECT COUNT(*) FROM creator_sources').fetchone()[0] == 3
        assert conn.execute('SELECT COUNT(*) FROM jobs').fetchone()[0] == 0


def test_explicit_catalog_link_keeps_probable_counterpart_separate(tmp_path):
    from ideogen_pipeline.video_intelligence.identity import SourceEvidence
    path = tmp_path / 'intake.jsonl'
    creator = {'id':1, 'videos':[video(1)]}
    add_catalog_sources(creator, [1], [], path)
    rows = latest_sources(path)
    base = build_index([SourceEvidence('dataset_source','other', original_url=rows[0]['source_url'])])
    base = overlay_intake(base, rows)
    projected = overlay_catalog_links(base, rows)
    assert len(projected['source_identities']) == len(base['source_identities']) == 2
    assert [row['source_id'] for row in projected['source_identities']] == [row['source_id'] for row in base['source_identities']]
    from ideogen_pipeline.video_intelligence.library import build_library
    items = build_library(index=projected, registry_root=tmp_path/'registry', jobs_db=tmp_path/'db', jobs_root=tmp_path/'jobs', intake_path=path)
    assert all(row.identity_state=='probable' for row in items)
    assert any(link['status']=='probable' for link in projected['match_links'])
    assert sum(bool(row['creator_research_ids']) for row in projected['source_identities']) == 1
