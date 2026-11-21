import json
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend import dataset_api, video_intelligence_api as api
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
from ideogen_pipeline.video_intelligence.compare import project_compare


def write(root, name, rows):
    (root / name).write_text(''.join(json.dumps(row) + '\n' for row in rows))


@pytest.fixture
def records(tmp_path):
    shorts = [{'schema_version': 'short_record_v1', 'short_id': sid, 'source_id': 'source',
               'media': {'uri': 'artifact:sha256:' + 'a' * 64, 'sha256': 'a' * 64, 'kind': 'short'}, 'duration_s': 14,
               'short_url': None, 'uploaded_at': None, 'platform': None, 'origin': 'ideogen',
               'source_match_confidence': None, 'analysis_status': 'unknown', 'created_at': '2026-10-10T00:00:00Z', 'provenance': {}}
              for sid in ['a', 'b', 'baseline']]
    write(tmp_path, 'shorts_v1.jsonl', shorts)
    overlays = [{'short_id': row['short_id'], 'display_title': row['short_id'], 'media_url': '/fixture',
                 'retained_source_spans': [{'source_start_s': 982.817, 'source_end_s': 986.2}] if row['short_id'] != 'baseline' else [],
                 'alignment_state': 'known_generation' if row['short_id'] != 'baseline' else 'unavailable',
                 'verified_removed_spans': [], 'candidate_gaps': []} for row in shorts]
    return tmp_path, overlays


def project(records, a='a', b='b'):
    root, overlays = records
    reviews = [SimpleNamespace(short_id='a', source_identity='identity', short_type='generated', current_status='needs_fix',
                               evidence_availability={'edit': 'available'}, performance_available=False)]
    return project_compare(root, 'identity', ['source'], overlays, reviews, a, b)


def test_same_source_unknown_story_and_review(records):
    value = project(records)
    assert value['pair']['can_save'] and value['pair']['story_compatibility'] == 'unknown'
    assert value['pair']['a']['current_status'] == 'needs_fix'
    assert value['pair']['a']['retained_source_spans'][0]['source_start_s'] == 982.817
    assert set(value['options']['outcomes']) == {'A>B', 'B>A', 'tie', 'reject_both'}


def test_source_mismatch_probable_counterpart_and_same_short(records):
    with pytest.raises(ValueError, match='not linked'):
        project(records, 'a', 'counterpart-short')
    with pytest.raises(ValueError, match='different shorts'):
        project(records, 'a', 'a')
    root, _ = records
    rows = [json.loads(line) for line in (root / 'shorts_v1.jsonl').read_text().splitlines()]
    rows[1]['source_id'] = 'other-source'
    write(root, 'shorts_v1.jsonl', rows)
    assert not project(records)['pair']['can_save']


def test_known_different_story_blocks_saving_but_preserves_inspection(records):
    write(records[0], 'training_examples_v1.jsonl', [{'example_id': sid, 'short_id': sid, 'source_id': 'source', 'story_id': sid} for sid in ['a', 'b']])
    value = project(records)['pair']
    assert value['story_compatibility'] == 'different' and not value['can_save']
    assert value['a']['short_id'] == 'a'


def test_preference_append_order_orientation_and_history(records):
    prefs = [{'preference_id': 'first', 'short_a_id': 'a', 'short_b_id': 'b', 'outcome': 'A>B', 'created_at': 'later'},
             {'preference_id': 'last', 'short_a_id': 'b', 'short_b_id': 'a', 'outcome': 'A>B', 'created_at': 'earlier'}]
    write(records[0], 'preferences_v1.jsonl', prefs)
    value = project(records)['pair']
    assert value['preference_count'] == 2
    assert value['latest_preference']['preference_id'] == 'last'
    assert value['latest_preference']['outcome'] == 'A>B'
    assert value['latest_preference']['display_outcome'] == 'B>A'
    assert [row['outcome'] for row in value['history']] == ['A>B', 'A>B']


def test_unavailable_mapping_never_invents_removals_or_evidence(records):
    value = project(records, 'a', 'baseline')['pair']['b']
    assert value['alignment_state'] == 'unavailable'
    assert not value['retained_source_spans'] and not value['verified_removed_spans']
    assert value['evidence']['visual_dna'] is None
    assert not value['performance']


@pytest.mark.parametrize('count', [0, 1, 3, 7, 14, 31])
def test_dynamic_candidate_count(records, count):
    root, overlays = records
    values = [{**overlays[0], 'short_id': f'short_{i}'} for i in range(count)]
    assert len(project_compare(root, 'identity', ['source'], values, [])['candidates']) == count


def test_endpoint_and_existing_append_writer_fixture_only(records, monkeypatch):
    root, overlays = records
    monkeypatch.setattr(api, '_evidence_identity', lambda _: SimpleNamespace(dataset_source_ids=['source']))
    monkeypatch.setattr(api, '_paths', lambda: (root, root, root))
    monkeypatch.setattr(api, 'library_reference_shorts', lambda _: {'shorts': overlays})
    monkeypatch.setattr(api, '_review_items', lambda: [])
    monkeypatch.setattr(dataset_api, 'registry', lambda: DatasetRegistry(root))
    app = FastAPI(); app.include_router(api.router); app.include_router(dataset_api.router)
    client = TestClient(app)
    assert client.get('/api/video-intelligence/library/identity/compare?short_a=a&short_b=b').status_code == 200
    assert client.get('/api/video-intelligence/library/identity/compare?short_a=a&short_b=other').status_code == 400
    for choice in ['tie', 'B>A']:
        response = client.post('/api/dataset/preferences', json={'short_a_id': 'a', 'short_b_id': 'b', 'outcome': choice, 'reason_tags': ['better_framing']})
        assert response.status_code == 200, response.text
    assert len(DatasetRegistry(root).read('preferences')) == 2
    assert client.post('/api/dataset/preferences', json={'short_a_id': 'a', 'short_b_id': 'b', 'outcome': 'abstain'}).status_code == 400
    from ideogen_pipeline.dataset_factory.contracts import (TrainingExample, VERSION, SourceAlignment, StoryDNA, VisualDNA, AudioDNA, CaptionDNA)
    examples = [TrainingExample(VERSION, sid, 'source', sid, sid, SourceAlignment(), StoryDNA(), [],
                                VisualDNA(), AudioDNA(), CaptionDNA(), [], [], [], {}, {}, '2026-10-10T00:00:00Z').to_dict()
                for sid in ['a', 'b']]
    write(root, 'training_examples_v1.jsonl', examples)
    assert client.post('/api/dataset/preferences', json={'short_a_id': 'a', 'short_b_id': 'b', 'outcome': 'tie'}).status_code == 400
    assert len(DatasetRegistry(root).read('preferences')) == 2


def test_same_known_story_and_unresolved_gap_stay_literal(records):
    write(records[0], 'training_examples_v1.jsonl', [{'example_id': sid, 'short_id': sid, 'source_id': 'source', 'story_id': 'same_story'} for sid in ['a', 'b']])
    records[1][0]['candidate_gaps'] = [{'source_start_s': 986.2, 'source_end_s': 989.42, 'classification': 'unresolved_gap'}]
    pair = project(records)['pair']
    assert pair['story_compatibility'] == 'compatible'
    assert pair['can_save']
    assert pair['a']['candidate_gaps'][0]['classification'] == 'unresolved_gap'
    assert not pair['a']['verified_removed_spans']
