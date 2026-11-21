"""Read-only local catalog projection; every catalog write is a temporary fixture."""
import sqlite3
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from ideogen_pipeline.creator_sources import SCHEMA
from ideogen_pipeline.video_intelligence.creators import project_creators

@pytest.fixture
def catalog(tmp_path):
    path = tmp_path / 'catalog.sqlite'
    with sqlite3.connect(path) as conn:
        conn.executescript(SCHEMA)
        conn.execute("INSERT INTO creator_sources(id,platform,canonical_channel_url,display_name,handle,first_seen_at,last_refreshed_at) VALUES(1,'youtube','https://youtube.com/@creator','Creator','creator',1,2)")
        conn.execute("INSERT INTO creator_sources(id,platform,canonical_channel_url,first_seen_at,last_refreshed_at) VALUES(2,'youtube','https://youtube.com/@empty',1,1)")
        for i in range(1,5):
            conn.execute("INSERT INTO creator_videos(id,platform,external_video_id,creator_source_id,canonical_url,title,first_seen_at,last_metadata_refresh_at,duration_sec,views,analysis_job_id) VALUES(?,'youtube',?,1,?,?,1,2,?,?,?)",
                         (i, f'video{i}', f'https://youtube.com/watch?v=video{i}', f'Video {i}', 2979 if i == 1 else None, 100*i, 'job1' if i == 1 else None))
    return path


def item(identity='source', **kwargs):
    return {'identity_id': identity, 'creator_catalog_ids': [], 'identity_state': 'unresolved', 'analyzer_job_ids': [],
            'platform': 'youtube', 'platform_media_id': None, 'duration_s': None, 'source_analysis_available': False,
            'local_available': False, 'analysis_status': 'unknown', **kwargs}


def test_creator_list_detail_missing_metadata_and_variable_count(catalog):
    before = catalog.read_bytes()
    rows = project_creators(catalog, [])
    assert len(rows) == 2 and rows[0]['video_count'] == 4
    assert rows[1]['videos'] == [] and rows[1]['display_name'] is None
    assert rows[0]['videos'][1]['duration_sec'] is None and rows[0]['videos'][1]['thumbnail_url'] is None
    assert rows[0]['videos'][1]['local_available'] is None
    assert not rows[0]['videos'][1]['analysis_available']
    assert rows[0]['videos'][1]['identity_state'] == 'unresolved'
    assert len(project_creators(catalog, [], creator_id=1)) == 1
    assert project_creators(catalog, [], creator_id=999) == []
    assert before == catalog.read_bytes()


def test_existing_bridge_verified_link_and_long_form(catalog):
    source = item(creator_catalog_ids=['1'], identity_state='verified', source_analysis_available=True,
                  duration_s=2979, local_available=True, analysis_status='done')
    row = project_creators(catalog, [source])[0]
    first = row['videos'][0]
    assert first['source_identity'] == 'source' and first['identity_state'] == 'verified'
    assert first['duration_sec'] == 2979
    assert row['analyzed_count'] == 1 and row['local_media_count'] == 1


def test_explicit_job_relationship_reuses_bridge_comparison(catalog):
    source = item(analyzer_job_ids=['job1'], local_available=True, analysis_status='done', source_analysis_available=True)
    first = project_creators(catalog, [source])[0]['videos'][0]
    assert first['source_identity'] == 'source' and first['identity_state'] == 'verified'


def test_platform_only_relationship_remains_probable_no_media_borrowed(catalog):
    source = item('possible', platform_media_id='video2', local_available=True, source_analysis_available=True)
    row = project_creators(catalog, [source])[0]['videos'][1]
    assert row['identity_state'] == 'probable' and row['source_identity'] is None
    assert row['possible_sources'][0]['identity_id'] == 'possible'
    assert not row['analysis_available'] and row['local_available'] is None


def test_probable_index_member_remains_distinct_and_unresolved_does_not_match_titles(catalog):
    source = item('own', creator_catalog_ids=['2'], identity_state='probable')
    unrelated = item('other', source_title='Video 3')
    rows = project_creators(catalog, [source, unrelated])[0]['videos']
    assert rows[1]['source_identity'] == 'own' and rows[1]['identity_state'] == 'probable'
    assert rows[2]['source_identity'] is None and rows[2]['identity_state'] == 'unresolved'


def test_conflicting_duration_or_ambiguous_catalog_reference_never_chooses_winner(catalog):
    source = item(platform_media_id='video1', duration_s=4)
    first = project_creators(catalog, [source])[0]['videos'][0]
    assert first['identity_state'] == 'conflict' and first['source_identity'] is None
    first = project_creators(catalog, [item('a', creator_catalog_ids=['1']), item('b', creator_catalog_ids=['1'])])[0]['videos'][0]
    assert first['identity_state'] == 'conflict' and len(first['possible_sources']) == 2


@pytest.mark.parametrize('count', [0, 1, 7, 23])
def test_dynamic_catalog_sizes(catalog, count):
    with sqlite3.connect(catalog) as conn:
        conn.execute('DELETE FROM creator_videos')
        for i in range(count):
            conn.execute("INSERT INTO creator_videos(platform,external_video_id,creator_source_id,canonical_url,first_seen_at,last_metadata_refresh_at) VALUES('youtube',?,1,?,1,2)", (str(i), f'https://youtube.com/watch?v={i}'))
    assert project_creators(catalog, [])[0]['video_count'] == count


def test_missing_store_or_catalog_schema_does_not_initialize_or_write(tmp_path):
    absent = tmp_path / 'absent.sqlite'
    assert project_creators(absent, []) == [] and not absent.exists()
    path = tmp_path / 'jobs.sqlite'
    with sqlite3.connect(path) as conn:
        conn.execute('CREATE TABLE jobs(id TEXT)')
    before = path.read_bytes()
    assert project_creators(path, []) == [] and path.read_bytes() == before


def test_api_list_search_titles_detail_and_missing_creator(catalog, monkeypatch):
    from backend import video_intelligence_api as api
    monkeypatch.setattr(api.config, 'db_path', lambda: catalog)
    monkeypatch.setattr(api, 'library_items', lambda: [])
    app = FastAPI(); app.include_router(api.router); client = TestClient(app)
    response = client.get('/api/video-intelligence/creators')
    assert response.status_code == 200
    creator = response.json()['creators'][0]
    assert creator['search_titles'] == ['Video 1','Video 2','Video 3','Video 4'] and 'videos' not in creator
    assert len(client.get('/api/video-intelligence/creators/1').json()['videos']) == 4
    assert client.get('/api/video-intelligence/creators/999').status_code == 404
    assert client.get('/api/video-intelligence/creators/invalid').status_code == 422


def test_saved_catalog_annotations_preserve_manual_and_derived_semantics(catalog):
    with sqlite3.connect(catalog) as conn:
        conn.execute("UPDATE creator_videos SET manual_performance_label='weak', derived_performance_label='strong', is_reference=1, is_editing_reference=1, selected_for_analysis=1, performance_metric='views_relative' WHERE id=1")
    before = catalog.read_bytes()
    row = project_creators(catalog, [])[0]['videos'][0]
    assert row['performance_label'] == 'weak' and row['derived_performance_label'] == 'strong'
    assert row['manual_performance_label'] == 'weak' and row['performance_metric'] == 'views_relative'
    assert row['is_reference'] and row['is_editing_reference'] and row['selected_for_analysis']
    assert catalog.read_bytes() == before
