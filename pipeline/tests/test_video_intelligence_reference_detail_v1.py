import json
from ideogen_pipeline.video_intelligence.reference_shorts import project_reference_detail

def write(root, name, rows):
    root.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(''.join(json.dumps(row) + '\n' for row in rows))

def test_detail_does_not_borrow_evidence_from_another_short_or_probable_source(tmp_path):
    write(tmp_path, 'training_examples_v1.jsonl', [
        {'example_id': 'real', 'source_id': 'source', 'short_id': 'recut', 'story_dna': {'opening_type': 'paired_question'}},
        {'example_id': 'probable', 'source_id': 'other', 'short_id': 'diagnostic', 'story_dna': {'opening_type': 'claim'}}])
    write(tmp_path, 'human_labels_v1.jsonl', [{'short_id': 'diagnostic', 'label': {'status': 'rejected', 'note': 'Framing'}}])
    detail = project_reference_detail(tmp_path, 'diagnostic', ['source'])
    assert detail['example_id'] is None
    assert all(value is None for value in detail['evidence'].values())
    assert detail['reviews'] == [{'status': 'rejected', 'note': 'Framing'}]
    assert detail['caption_words'] == []

def test_existing_reviews_preserved_in_order_and_records_unchanged(tmp_path):
    write(tmp_path, 'human_labels_v1.jsonl', [
        {'short_id': 'short', 'label': {'status': 'needs_fix', 'issues': [{'category': 'framing'}]}},
        {'short_id': 'short', 'label': {'status': 'approved'}},
        {'short_id': 'different', 'label': {'status': 'rejected'}}])
    before = (tmp_path / 'human_labels_v1.jsonl').read_bytes()
    detail = project_reference_detail(tmp_path, 'short', ['source'])
    assert [label['status'] for label in detail['reviews']] == ['needs_fix', 'approved']
    assert (tmp_path / 'human_labels_v1.jsonl').read_bytes() == before

from test_video_intelligence_source_removal_v1 import library
from ideogen_pipeline.video_intelligence.identity import SourceEvidence
from ideogen_pipeline.video_intelligence.identity_index import build_index
from ideogen_pipeline.video_intelligence.intake import latest_sources

def test_detail_endpoint_requires_explicit_source_short_relationship(library):
    browser, root, intake, index = library
    row = latest_sources(intake)[0]
    index.write_text(json.dumps(build_index([SourceEvidence('dataset_source', 'dataset',
        original_url=row['source_url'], platform='youtube', platform_media_id=row['platform_media_id'])])))
    write(root / 'registry', 'shorts_v1.jsonl', [
        {'short_id': 'linked', 'source_id': 'dataset', 'origin': 'human', 'duration_s': 10},
        {'short_id': 'other', 'source_id': 'different', 'origin': 'human', 'duration_s': 10}])
    items = browser.get('/api/video-intelligence/library').json()['items']
    identity = next(item['identity_id'] for item in items if item['dataset_source_ids'])
    route = f'/api/video-intelligence/library/{identity}/reference-shorts/'
    assert browser.get(route + 'linked').json()['short_id'] == 'linked'
    assert browser.get(route + 'other').status_code == 404
