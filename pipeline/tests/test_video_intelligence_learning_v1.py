"""Fixture-only learning/intake checks; no platform, ASR, detector or renderer calls."""
from ideogen_pipeline.file_locks import acquire_file_lock
import json
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend import video_intelligence_api as api, video_intelligence_learning_api as learning_api
from ideogen_pipeline.dataset_factory import batches, reference_intake
from ideogen_pipeline.dataset_factory.contracts import HumanLabelRecord, PerformanceRecord, Preference
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry, sha256_file
from ideogen_pipeline.video_intelligence.identity import SourceIdentity
from ideogen_pipeline.video_intelligence.identity_index import overlay_dataset_sources
from ideogen_pipeline.video_intelligence.learning import project_learning, dataset_health
from ideogen_pipeline.video_intelligence.review import project_reviews
from pipeline.tests.test_dataset_batch_explorer_v1 import _fake_compare


@pytest.fixture
def records(tmp_path, monkeypatch):
    reg = DatasetRegistry(tmp_path / 'registry')
    media = tmp_path / 'source.mp4'; media.write_bytes(b'fixture source')
    monkeypatch.setattr('ideogen_pipeline.reverse_edit.media.probe_media', lambda _: {'duration_ms': 2979000, 'has_video': True})
    monkeypatch.setattr('ideogen_pipeline.reverse_edit.compare.run_compare', _fake_compare)
    manifest = batches.create_batch(reg, batch_id='collection_fixture', source_id='source', source_media=media)
    batches._source_record(reg, manifest)
    item = SimpleNamespace(identity_id='identity', dataset_source_ids=['source'], source_title='Fixture source',
                           thumbnail_url=None, visibility_state='active', duration_s=2979, local_media_refs=[str(media)], normalized_url=None)
    identity = SourceIdentity('identity', dataset_source_ids=['source'])
    return reg, item, identity


def add(records, count=1):
    reg = records[0]
    for i in range(count):
        media = reg.root / f'short-{i}.mp4'; media.write_bytes(f'short-{i}'.encode())
        batches.add_short(reg, batch_id='collection_fixture', short_id=f'short-{i}', media=media, title=f'Reference {i}', origin='human')
    batches.build_batch(reg, 'collection_fixture')


def project(records, **kw):
    reg, item, identity = records
    reviews = project_reviews(reg.root, [item], [identity])
    return project_learning(reg, reviews, [item], **kw)


@pytest.mark.parametrize('count', [0, 1, 3, 27])
def test_global_and_source_counts_paging(records, count):
    if count: add(records, count)
    global_view = project(records, section='shorts', limit=10)
    scoped = project(records, identity_id='identity', section='examples', limit=10)
    assert global_view['counts']['reference_shorts'] == count
    assert scoped['counts']['training_examples'] == count
    assert global_view['total'] == count and len(global_view['items']) == min(10, count)
    assert scoped['counts']['sources'] == 1
    assert not project(records, identity_id='probable', section='shorts')['items']
    assert len(project(records, section='shorts', offset=10, limit=10)['items']) == min(10, max(0, count-10))


def test_reviews_append_order_and_needs_fix_not_automatic_request(records):
    add(records)
    reg = records[0]
    for i, state in enumerate(['approved', 'needs_fix']):
        reg.append('human_labels', HumanLabelRecord.from_dict({'schema_version': 'human_label_record_v1', 'label_id': f'label-{i}', 'short_id': 'short-0',
            'label': {'status': state, 'reason_tags': ['caption_error'], 'issues': [{'category': 'captions', 'severity': 'major', 'timestamp_s': 1}],
                      'created_at': f'2026-10-0{2-i}T00:00:00Z', 'evidence_ref': None, 'note': 'Original note'}}))
    result = project(records, identity_id='identity', section='reviews')
    assert result['counts']['reviews'] == 2 and result['counts']['needs_fix'] == 1
    assert result['items'][0]['current'] and result['items'][0]['label']['status'] == 'needs_fix'
    assert result['items'][1]['label']['status'] == 'approved'
    assert result['items'][0]['label']['note'] == 'Original note'
    assert not reg.read('repair_requests')


def test_preferences_history_performance_and_example_availability(records):
    add(records, 2); reg = records[0]
    for i, outcome in enumerate(['A>B', 'tie']):
        reg.append('preferences', Preference('preference_v1', f'pair-{i}', 'short-0', 'short-1', outcome, ['stronger_hook'], [], 'recorded time', {'actor': 'fixture'}))
    value = project(records, section='preferences')
    assert value['counts']['preferences'] == 2 and value['items'][0]['current'] and value['items'][0]['outcome'] == 'tie'
    assert not value['items'][1]['current']
    assert not project(records, section='performance')['items']
    reg.append('performance', PerformanceRecord('performance_record_v1', 'performance', 'short-0', 'youtube_shorts', 'recorded', None,
                None, 123, 7, None, None, None, 900, None, None, None, {'source': 'fixture'}))
    perf = project(records, section='performance')
    assert perf['items'][0]['views'] == 123 and perf['items'][0]['comments'] is None
    assert perf['counts']['missing_performance'] == 1
    example = project(records, section='examples')['items'][0]
    assert example['evidence']['edit'] == 'available'
    assert example['evidence']['caption'] == 'unknown'
    assert 'quality_score' not in str(value)


def test_health_missing_snapshot_does_not_claim_protection(records):
    health = dataset_health(records[0])
    assert health['recorded_backup_status'] == 'unknown' and health['snapshot_id'] is None
    assert all(row['matches_snapshot'] is None for row in health['coverage'])


def test_existing_url_and_cross_source_probable_not_merged(records):
    add(records)
    reg = records[0]
    row = reg.read('shorts')[0]
    assert reference_intake.existing_reference(reg, 'source', digest=row['media']['sha256'])['status'] == 'existing'
    assert reference_intake.existing_reference(reg, 'probable', digest=row['media']['sha256'])['status'] == 'possible_match'
    prior = reference_intake.prepare_intake(reg, records[1], [{'url': 'https://www.youtube.com/watch?v=abc12345678'}], {})
    duplicate = reference_intake.prepare_intake(reg, records[1], [{'url': 'https://youtu.be/abc12345678'}], {})
    assert list(duplicate['shorts'].values())[0]['status'] == 'existing'
    assert len(batches.load_batch(reg, prior['batch_id'])['shorts']) == 1


def test_bulk_url_partial_failure_reuses_dataset_builder(records, monkeypatch):
    reg, item, _ = records
    calls = []
    def download(url, output, progress, **kwargs):
        calls.append((url, kwargs))
        if 'bad12345678' in url:
            from ideogen_pipeline.ingest.ytdlp import YtDlpError
            raise YtDlpError('Sign in required')
        output.write_bytes(url.encode())
    monkeypatch.setattr('ideogen_pipeline.ingest.ytdlp.download', download)
    entries = [{'url': f'https://youtube.com/watch?v=good{i:07d}'} for i in range(11)]
    entries += [{'url': 'https://youtube.com/watch?v=bad12345678'}, {'url': 'file:///etc/passwd'}]
    result = reference_intake.prepare_intake(reg, item, entries, {})
    lock = (reg.root / 'batches' / result['batch_id'] / 'analysis_status_v1.lock').open('a+')
    acquire_file_lock(lock)
    reference_intake.run_intake(reg, result['batch_id'], lock)
    value = reference_intake.intake_status(reg, result['batch_id'])
    assert value['phase'] == 'partial'
    states = [entry['status'] for entry in value['shorts'].values()]
    assert states.count('partial') == 11 and states.count('failed') == 2
    assert len(reg.read('shorts')) == 11 and len(reg.read('examples')) == 11
    assert all(options == {'allow_cookies': False} for _, options in calls)
    assert not any('file:' in url for url, _ in calls)


def test_dynamic_overlay_preserves_canonical_and_probable_identities(records):
    reg, item, _ = records
    source = reg.read('sources')[0]
    # Hash is verified; counterpart with a different hash never inherits Dataset membership.
    one = SourceIdentity('identity', media_sha256=source['media']['sha256'], provenance={'linked_record_refs': ['library_source:one']})
    other = SourceIdentity('probable', media_sha256='b'*64, provenance={'linked_record_refs': ['library_source:two']})
    index = {'source_identities': [one.to_dict(), other.to_dict()], 'match_links': []}
    result = overlay_dataset_sources(index, reg.root)
    assert result['source_identities'][0]['source_id'] == 'identity'
    assert result['source_identities'][0]['dataset_source_ids'] == ['source']
    assert result['source_identities'][1]['dataset_source_ids'] == []
    assert index['source_identities'][0]['dataset_source_ids'] == []


def test_read_endpoints_validate_context_and_local_paths(records, monkeypatch):
    reg, item, identity = records; add(records)
    monkeypatch.setattr(api, '_paths', lambda: (reg.root/'unused', reg.root, reg.root/'intake'))
    monkeypatch.setattr(api, '_review_items', lambda *args: project_reviews(reg.root, [item], [identity]))
    monkeypatch.setattr(api, 'library_items', lambda: [item])
    def resolve(value):
        if value != 'identity':
            from fastapi import HTTPException
            raise HTTPException(404, 'Not found')
        return identity
    monkeypatch.setattr(api, '_evidence_identity', resolve)
    app = FastAPI(); app.include_router(api.router); client = TestClient(app)
    assert client.get('/api/video-intelligence/learning').json()['counts']['reference_shorts'] == 1
    assert client.get('/api/video-intelligence/library/identity/learning').status_code == 200
    assert client.get('/api/video-intelligence/library/mismatch/learning').status_code == 404
    assert client.post('/api/video-intelligence/library/identity/reference-intakes', json={'items': [{'media': '/etc/passwd'}]}).status_code == 400
    assert client.get('/api/video-intelligence/learning?offset=-1').status_code == 422


def test_protection_snapshot_and_new_review_coverage(tmp_path):
    from pipeline.tests.test_dataset_factory_backup_v1 import _registry
    from ideogen_pipeline.dataset_factory.backup import backup
    from ideogen_pipeline.dataset_factory.object_store import LocalObjectStore
    reg, _ = _registry(tmp_path)
    result = backup(reg, LocalObjectStore(tmp_path / 'objects'))
    manifest = json.loads((reg.root/'manifest_v1.json').read_text())
    manifest.update(backup_snapshot_id=result['snapshot_id'], media_backup_status='fixture_verified')
    (reg.root/'manifest_v1.json').write_text(json.dumps(manifest))
    assert dataset_health(reg)['changed_collections'] == 0
    reg.append('human_labels', HumanLabelRecord.from_dict({'schema_version': 'human_label_record_v1', 'label_id': 'new', 'short_id': 'short_one',
        'label': {'status': 'approved', 'created_at': '2026-01-02', 'reason_tags': [], 'issues': [], 'evidence_ref': None, 'note': None}}))
    health = dataset_health(reg)
    assert health['changed_collections'] == 1
    assert not next(row for row in health['coverage'] if row['collection'] == 'human_labels')['matches_snapshot']


def test_launch_single_worker_and_interrupted_restart(records, monkeypatch):
    reg, item, _ = records
    status = reference_intake.prepare_intake(reg, item, [{'url': 'https://youtu.be/abc12345678'}], {})
    assert reference_intake.intake_status(reg, status['batch_id'])['phase'] == 'interrupted'
    started = []
    class Thread:
        def __init__(self, **kwargs): self.kwargs = kwargs
        def start(self): started.append(self.kwargs)
    monkeypatch.setattr(learning_api.threading, 'Thread', Thread)
    learning_api.launch(reg, status['batch_id'])
    assert reference_intake.intake_status(reg, status['batch_id'])['phase'] == 'running'
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as caught:
        learning_api.launch(reg, status['batch_id'])
    assert caught.value.status_code == 409 and len(started) == 1
    started[0]['args'][2].close()
    assert reference_intake.intake_status(reg, status['batch_id'])['phase'] == 'interrupted'


def test_new_intake_is_portable_and_original_records_unchanged(records, monkeypatch):
    from ideogen_pipeline.dataset_factory.backup import prepare_snapshot
    reg, item, _ = records; add(records)
    original = {name: reg.path(name).read_bytes() for name in ('sources', 'shorts', 'examples')}
    result = reference_intake.prepare_intake(reg, item, [{'url': 'https://youtu.be/new12345678'}], {})
    from ideogen_pipeline.dataset_factory.registry import COLLECTIONS
    from ideogen_pipeline.dataset_factory.backup import PORTABLE_EXTRA
    for key in COLLECTIONS:
        if key != 'repair_requests': reg.path(key).touch(exist_ok=True)
    for name in PORTABLE_EXTRA:
        (reg.root/name).write_text('{}\n' if name.endswith('.json') else '')
    snapshot = prepare_snapshot(reg)
    assert f"batches/{result['batch_id']}/manifest_v1.json" in snapshot['files']
    assert f"batches/{result['batch_id']}/analysis_status_v1.json" in snapshot['files']
    assert all(reg.path(name).read_bytes() == value for name, value in original.items())
    monkeypatch.setattr('ideogen_pipeline.ingest.ytdlp.download', lambda url, path, *a, **kw: path.write_bytes(b'fixture new'))
    lock = (reg.root/'batches'/result['batch_id']/'analysis_status_v1.lock').open('a+')
    acquire_file_lock(lock)
    reference_intake.run_intake(reg, result['batch_id'], lock)
    assert reg.read('sources')[0]['media']['sha256'] == sha256_file(item.local_media_refs[0])
    assert reg.path('shorts').read_bytes().startswith(original['shorts'])
    assert reg.path('examples').read_bytes().startswith(original['examples'])
    assert len(reg.read('shorts')) == 2


def test_read_projection_reports_recorded_short_performance(records):
    from ideogen_pipeline.video_intelligence.reference_shorts import project_reference_detail
    reg, _, identity = records; add(records)
    reg.append('performance', PerformanceRecord('performance_record_v1', 'perf', 'short-0', 'youtube_shorts', 'recorded', None,
        None, 100, None, None, None, None, None, None, None, None, {}))
    detail = project_reference_detail(reg.root, 'short-0', identity.dataset_source_ids)
    assert detail['performance'][0]['views'] == 100


def test_metadata_validation_before_upload_or_worker(monkeypatch):
    from pydantic import ValidationError
    with pytest.raises(ValidationError): learning_api.ReferenceInput(items=[{'views': -1}])
    with pytest.raises(ValidationError): learning_api.ReferenceInput(items=[{'title': {'untrusted': True}}])
    with pytest.raises(ValidationError): learning_api.ReferenceInput(items=[], source_job_dir='/etc')


def test_saved_draft_explicit_attach_preserves_registered_records(records, monkeypatch):
    reg, item, _ = records
    item.normalized_url = 'https://youtube.com/watch?v=source12345'
    batches.create_batch(reg, batch_id='saved', source_id='draft-only-source', source_url=item.normalized_url)
    batches.add_short(reg, batch_id='saved', short_id='saved-reference', url='https://youtu.be/short123456', title='Saved title')
    monkeypatch.setattr(api, '_library_item', lambda _: item)
    monkeypatch.setattr(api, '_paths', lambda: (reg.root/'index', reg.root, reg.root/'intake'))
    launched = []; monkeypatch.setattr(learning_api, 'launch', lambda _, bid: launched.append(bid))
    original = reg.path('sources').read_bytes()
    result = learning_api.attach_saved_intake('identity', 'saved')
    manifest = batches.load_batch(reg, 'saved')
    assert result['phase'] == 'running' and launched == ['saved']
    assert manifest['source_identity_id'] == 'identity' and manifest['source_id'] == 'source'
    assert manifest['shorts'][0]['short_id'] == 'saved-reference'
    assert reg.path('sources').read_bytes() == original
    assert not reg.read('shorts') and not reg.read('human_labels')


def test_saved_draft_different_source_and_registered_relationship_blocked(records, monkeypatch):
    from fastapi import HTTPException
    reg, item, _ = records
    monkeypatch.setattr(api, '_library_item', lambda _: item)
    monkeypatch.setattr(api, '_paths', lambda: (reg.root/'index', reg.root, reg.root/'intake'))
    batches.create_batch(reg, batch_id='unrelated', source_id='draft-other', source_url='https://youtu.be/other123456')
    original = batches._path(reg, 'unrelated').read_bytes()
    with pytest.raises(HTTPException) as error: learning_api.attach_saved_intake('identity', 'unrelated')
    assert error.value.status_code == 409 and batches._path(reg, 'unrelated').read_bytes() == original
    item.dataset_source_ids = []
    with pytest.raises(HTTPException) as error: learning_api.attach_saved_intake('probable', 'collection_fixture')
    assert error.value.status_code == 409
