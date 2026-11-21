import json

from test_video_intelligence_source_removal_v1 import library, items, remove
from ideogen_pipeline.video_intelligence.identity import SourceEvidence
from ideogen_pipeline.video_intelligence.identity_index import build_index
from ideogen_pipeline.video_intelligence.intake import latest_sources, append_source


def test_archive_restore_protected_source_preserves_evidence_and_learning(library):
    browser, root, intake, index = library
    row = latest_sources(intake)[0]
    media = root / "source.mp4"; media.write_bytes(b"cached media")
    append_source(intake, {**row, "duration_s": 2979, "media_sha256": "a" * 64,
                          "local_media_ref": str(media)}, upgrade_media=True)
    index.write_text(json.dumps(build_index([
        SourceEvidence("library_source", row["source_id"], media_sha256="a" * 64, duration_s=2979, local_media_ref=str(media)),
        SourceEvidence("dataset_source", "dataset", media_sha256="a" * 64, duration_s=2979),
    ])))
    registry = root / "registry"; registry.mkdir()
    (registry / "sources_v1.jsonl").write_text(json.dumps({"source_id": "dataset", "media": {"sha256": "a" * 64}}) + "\n")
    (registry / "shorts_v1.jsonl").write_text(''.join(json.dumps({"short_id": str(i), "source_id": "dataset"}) + '\n' for i in range(3)))
    (registry / "training_examples_v1.jsonl").write_text(json.dumps({"source_id": "dataset"}) + "\n")
    source = next(item for item in items(browser) if item["dataset_source_ids"])
    identity = source["identity_id"]; url = f"/api/video-intelligence/library/{identity}"
    before = {p: p.read_bytes() for p in root.rglob('*') if p.is_file()}
    assert browser.post(url + "/archive").status_code == 200
    assert identity not in {item["identity_id"] for item in items(browser)}
    archived = browser.get('/api/video-intelligence/library?visibility=archived').json()
    assert archived['count'] == 1 and archived['items'][0]['identity_id'] == identity
    detail = browser.get(url).json()
    assert detail['visibility_state'] == 'archived'
    assert detail['short_count'] == 3 and detail['training_example_count'] == 1
    assert detail['local_available'] and detail['dataset_source_ids'] == ['dataset']
    assert remove(browser, identity).status_code == 409
    assert all(path.read_bytes() == contents for path, contents in before.items())
    assert browser.post(url + '/restore').status_code == 200
    assert identity in {item['identity_id'] for item in items(browser)}
    assert remove(browser, identity).status_code == 409
    assert all(path.read_bytes() == contents for path, contents in before.items())


def test_metadata_archive_idempotence_direct_access_and_safe_remove(library):
    browser, root, _, _ = library
    source = items(browser)[0]; identity = source['identity_id']
    url = f'/api/video-intelligence/library/{identity}'
    assert browser.post(url + '/archive').status_code == 200
    log = root / 'library_visibility_v1.jsonl'; contents = log.read_bytes()
    assert browser.post(url + '/archive').status_code == 200
    assert log.read_bytes() == contents
    assert browser.get(url).status_code == 200
    assert browser.get(url + '/analysis-status').status_code == 200
    assert browser.get(url + '/transcript').status_code == 200
    assert remove(browser, identity).status_code == 409
    assert browser.get('/api/video-intelligence/library?visibility=all').json()['count'] == 2
    assert browser.post(url + '/restore').status_code == 200
    contents = log.read_bytes()
    assert browser.post(url + '/restore').status_code == 200 and log.read_bytes() == contents
    assert remove(browser, identity).status_code == 200


def test_probable_creator_counterpart_not_archived_or_unlinked(library):
    browser, _, intake, index = library
    row = latest_sources(intake)[0]
    index.write_text(json.dumps(build_index([SourceEvidence('creator_video', 'catalog',
                     original_url=row['source_url'], platform='youtube', platform_media_id=row['platform_media_id'])])))
    all_items = items(browser)
    target = next(item for item in all_items if row['source_id'] in item['library_source_ids'])
    partner = next(item for item in all_items if item['creator_catalog_ids'])
    assert target['identity_state'] == 'probable'
    browser.post(f"/api/video-intelligence/library/{target['identity_id']}/archive")
    assert browser.get(f"/api/video-intelligence/library/{partner['identity_id']}").json() == partner
    browser.post(f"/api/video-intelligence/library/{partner['identity_id']}/archive")
    detail = browser.get(f"/api/video-intelligence/library/{partner['identity_id']}").json()
    assert detail['creator_catalog_ids'] == ['catalog']
    assert detail['match_evidence'] == partner['match_evidence']
    assert index.read_text() == json.dumps(build_index([SourceEvidence('creator_video', 'catalog',
                     original_url=row['source_url'], platform='youtube', platform_media_id=row['platform_media_id'])]))


def test_invalid_identity_or_visibility_cannot_write_archive(library):
    browser, root, _, _ = library
    assert browser.post('/api/video-intelligence/library/missing/archive').status_code == 404
    assert browser.post('/api/video-intelligence/library/missing/restore').status_code == 404
    assert browser.get('/api/video-intelligence/library?visibility=invalid').status_code == 422
    assert not (root / 'library_visibility_v1.jsonl').exists()


from test_video_intelligence_analyze_handoff_v1 import source, linked_job, complete


def test_archived_analyzed_source_direct_evidence_and_timeline_links_unchanged(source):
    browser, identity, media = source
    job = linked_job(media, identity); complete(job, media)
    clips = job.dir / 'clips'; clips.mkdir()
    (clips / 'clip.edit_timeline_v1.json').write_text(json.dumps({'source_job_id': job.id}))
    url = f'/api/video-intelligence/library/{identity}'
    before = browser.get(url).json()
    bytes_before = {path: path.read_bytes() for path in job.dir.rglob('*') if path.is_file()}
    assert browser.post(url + '/archive').status_code == 200
    after = browser.get(url).json()
    assert after == {**before, 'visibility_state': 'archived'}
    assert after['edit_timeline_refs'] and after['analyzer_job_ids'] == [job.id]
    assert browser.get(url + '/analysis-status').json()['status'] == 'completed'
    assert browser.get(url + '/transcript').json()['segments']
    assert remove(browser, identity).status_code == 409
    assert all(path.read_bytes() == contents for path, contents in bytes_before.items())
    assert browser.post(url + '/restore').status_code == 200
    assert browser.get(url).json() == before
