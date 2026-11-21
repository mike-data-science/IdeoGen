import hashlib
import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from backend import dataset_api, video_intelligence_api as api
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
from ideogen_pipeline.video_intelligence.identity import SourceIdentity
from ideogen_pipeline.video_intelligence.review import filter_reviews, project_reviews


def write(root, name, rows):
    (root / name).write_text(''.join(json.dumps(row) + '\n' for row in rows))


@pytest.fixture
def records(tmp_path):
    from types import SimpleNamespace
    root = tmp_path
    source = {'source_id': 'source', 'duration_s': 2979, 'provenance': {'title': 'Real source'}}
    write(root, 'sources_v1.jsonl', [source])
    local = root / 'short.mp4'; local.write_bytes(b'fixture media')
    digest = hashlib.sha256(local.read_bytes()).hexdigest()
    media = {'uri': f'artifact:sha256:{digest}', 'sha256': digest, 'kind': 'short'}
    write(root, 'local_cache_index_v1.jsonl', [{'uri': media['uri'], 'local_path': str(local)}])
    short = {'schema_version': 'short_record_v1', 'short_id': 'short', 'source_id': 'source', 'media': media,
             'duration_s': 14, 'short_url': None, 'uploaded_at': None, 'platform': None, 'origin': 'human', 'source_match_confidence': None,
             'analysis_status': 'unknown', 'created_at': '2026-10-10T00:00:00Z', 'provenance': {}}
    write(root, 'shorts_v1.jsonl', [short])
    item = SimpleNamespace(identity_id='identity', dataset_source_ids=['source'], source_title='Real source',
                           thumbnail_url=None, visibility_state='active')
    identity = SourceIdentity('identity', dataset_source_ids=['source'])
    return root, item, identity, short


def project(records):
    root, item, identity, _ = records
    return project_reviews(root, [item], [identity])


def label(status, timestamp='2026-10-10T00:00:00Z'):
    return {'status': status, 'reason_tags': ['caption_error'], 'issues': [{'category': 'captions'}],
            'evidence_ref': None, 'created_at': timestamp, 'note': 'Listen to this phrase'}


def test_unreviewed_unknown_evidence_and_explicit_source(records):
    row = project(records)[0]
    assert row.current_status == 'unreviewed' and row.review_count == 0
    assert row.source_identity == 'identity' and row.source_id == 'source'
    assert row.can_review and row.alignment_state == 'unavailable'
    assert set(row.evidence_availability.values()) == {'unknown'}
    assert row.current_review is None and row.performance_available is False


def test_append_precedence_history_and_needs_fix_preserve_records(records):
    root = records[0]
    write(root, 'training_examples_v1.jsonl', [{'example_id': 'example', 'short_id': 'short', 'source_id': 'source',
        'human_labels': [label('rejected')]}])
    write(root, 'human_labels_v1.jsonl', [
        {'label_id': 'first', 'short_id': 'short', 'label': label('approved', '2026-10-11T00:00:00Z')},
        {'label_id': 'last', 'short_id': 'short', 'label': label('needs_fix', '2026-10-01T00:00:00Z')}])
    before = {p.name: p.read_bytes() for p in root.glob('*.jsonl')}
    row = project(records)[0]
    assert row.current_status == 'needs_fix' and row.correction_required
    assert row.current_review['label_id'] == 'last'  # Append order, not timestamp.
    assert row.review_count == 3 and row.previous_review_count == 2
    assert row.history[0]['example_id'] == 'example' and row.history[0]['label_id'] is None
    assert row.current_review['label']['note'] == 'Listen to this phrase'
    assert before == {p.name: p.read_bytes() for p in root.glob('*.jsonl')}


def test_last_example_empty_labels_does_not_borrow_earlier_current(records):
    root = records[0]
    write(root, 'training_examples_v1.jsonl', [
        {'example_id': 'earlier', 'short_id': 'short', 'source_id': 'source', 'human_labels': [label('approved')]},
        {'example_id': 'last', 'short_id': 'short', 'source_id': 'source', 'human_labels': []}])
    row = project(records)[0]
    assert row.current_status == 'unreviewed' and row.review_count == 1 and row.previous_review_count == 1


@pytest.mark.parametrize('count', [0, 1, 7, 23])
def test_dynamic_counts_filters_and_archived_access(records, count):
    root, item, identity, short = records
    write(root, 'shorts_v1.jsonl', [{**short, 'short_id': f'short-{i}'} for i in range(count)])
    rows = project(records)
    assert len(rows) == count
    assert len(filter_reviews(rows)) == count
    assert not filter_reviews(rows, status='approved')
    assert not filter_reviews(rows, source_identity='probable-other')
    item.visibility_state = 'archived'
    assert not filter_reviews(project(records))
    assert len(filter_reviews(project(records), visibility='all')) == count


def test_missing_media_disables_judgment_without_inventing_failure(records):
    records[0].joinpath('short.mp4').unlink()
    row = project(records)[0]
    assert not row.can_review and row.media_url is None
    assert row.review_block_reason == 'Short media unavailable'
    assert row.current_status == 'unreviewed'


def test_endpoint_filters_error_and_existing_append_writer(records, monkeypatch):
    root = records[0]
    monkeypatch.setattr(api, '_review_items', lambda: project(records))
    monkeypatch.setattr(dataset_api, 'registry', lambda: DatasetRegistry(root))
    app = FastAPI(); app.include_router(api.router); app.include_router(dataset_api.router)
    client = TestClient(app)
    assert client.get('/api/video-intelligence/review').json()['count'] == 1
    for status in ('needs_fix', 'approved'):
        response = client.post('/api/dataset/reviews', json={'short_id': 'short', 'status': status, 'reason_tags': ['caption_error'], 'note': 'fixture only'})
        assert response.status_code == 200, response.text
    detail = client.get('/api/video-intelligence/review/short').json()
    assert detail['current_status'] == 'approved' and detail['review_count'] == 2
    assert detail['current_review']['label_id'] and 'caption_error' in detail['review_options']['reason_tags']
    assert client.get('/api/video-intelligence/review').json()['count'] == 0
    assert client.get('/api/video-intelligence/review?status=all').json()['count'] == 1
    assert len(DatasetRegistry(root).read('human_labels')) == 2
    assert client.get('/api/video-intelligence/review/missing').status_code == 404
    assert client.get('/api/video-intelligence/review?status=bogus').status_code == 422


def test_corrupt_read_is_error_not_empty_unreviewed(records, monkeypatch):
    records[0].joinpath('human_labels_v1.jsonl').write_text('{bad json}\n')
    monkeypatch.setattr(api, '_project_index', lambda: {'source_identities': []})
    monkeypatch.setattr(api, 'library_items', lambda: [records[1]])
    monkeypatch.setattr(api, '_paths', lambda: (Path('unused'), records[0], Path('unused')))
    app = FastAPI(); app.include_router(api.router)
    response = TestClient(app).get('/api/video-intelligence/review')
    assert response.status_code == 503


def test_attention_order_filters_and_probable_counterpart_not_borrowed(records):
    from types import SimpleNamespace
    root, item, identity, short = records
    write(root, 'shorts_v1.jsonl', [short, {**short, 'short_id': 'second'}])
    write(root, 'human_labels_v1.jsonl', [{'label_id': 'fix', 'short_id': 'second', 'label': label('needs_fix')}])
    counterpart = SimpleNamespace(identity_id='probable', dataset_source_ids=[], source_title='Other media',
                                  thumbnail_url=None, visibility_state='archived')
    rows = project_reviews(root, [item, counterpart], [identity, SourceIdentity('probable')])
    assert [r.short_id for r in filter_reviews(rows)] == ['second', 'short']
    assert all(r.source_identity == 'identity' and r.source_visibility == 'active' for r in rows)
    assert len(filter_reviews(rows, origin='human', alignment='unavailable', evidence='unknown')) == 2
    assert not filter_reviews(rows, evidence='available')
    assert not filter_reviews(rows, short_type='published')


def test_missing_identity_and_ambiguous_membership_remain_explicit(records):
    root, item, identity, _ = records
    row = project_reviews(root, [], [])[0]
    assert row.source_identity is None and not row.can_review
    assert row.review_block_reason == 'Source relationship unresolved'
    row = project_reviews(root, [item, item], [identity])[0]
    assert row.source_identity is None and not row.can_review


def test_uncertainty_notes_and_unresolved_refs_do_not_claim_available(records):
    root = records[0]
    write(root, 'training_examples_v1.jsonl', [{'example_id': 'unknown', 'short_id': 'short', 'source_id': 'source',
        'audio_dna': {'unknown': ['music_not_analyzed'], 'speech': [], 'evidence_refs': ['missing-artifact']},
        'visual_dna': {'unknown': ['no detector run'], 'framing': []},
        'caption_dna': {'font_class': 'unknown', 'timing_ref': {'uri': 'missing'}}}])
    row = project(records)[0]
    assert row.evidence_availability['audio'] == row.evidence_availability['visual'] == row.evidence_availability['caption'] == 'unknown'
