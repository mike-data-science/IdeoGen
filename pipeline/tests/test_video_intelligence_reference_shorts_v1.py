import json
import hashlib
from types import SimpleNamespace

from test_video_intelligence_source_removal_v1 import library
from ideogen_pipeline.video_intelligence.identity import SourceEvidence, SourceIdentity
from ideogen_pipeline.video_intelligence.identity_index import build_index
from ideogen_pipeline.video_intelligence.intake import latest_sources
from ideogen_pipeline.video_intelligence.reference_shorts import project_alignment, project_reference_shorts


def write_rows(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(json.dumps(row) + '\n' for row in rows))


def test_linked_dataset_short_and_exact_mapping_preserved(library):
    browser, root, intake, index = library
    row = latest_sources(intake)[0]
    index.write_text(json.dumps(build_index([SourceEvidence('dataset_source', 'dataset',
                     original_url=row['source_url'], platform='youtube', platform_media_id=row['platform_media_id'])])))
    write_rows(root / 'registry/shorts_v1.jsonl', [
        {'short_id': 'known', 'source_id': 'dataset', 'origin': 'ideogen', 'duration_s': 5.033},
        {'short_id': 'unknown', 'source_id': 'dataset', 'origin': 'human', 'duration_s': 20},
        {'short_id': 'unrelated', 'source_id': 'different', 'origin': 'human'},
    ])
    write_rows(root / 'registry/training_examples_v1.jsonl', [{
        'example_id': 'example', 'source_id': 'dataset', 'short_id': 'known',
        'source_alignment': {'status': 'known_generation', 'method': 'edit_timeline_source_mapping',
        'abstentions': ['independent_reverse_edit_not_run'], 'aligned_spans': [
            {'source_s': [982.817, 986.2], 'output_s': [0, 3.383], 'decision': 'KEEP', 'confidence': 1},
            {'source_s': [989.42, 991.07], 'output_s': [3.383, 5.033], 'decision': 'KEEP', 'confidence': 1},
        ]}}])
    identities = browser.get('/api/video-intelligence/library').json()['items']
    dataset = next(item for item in identities if item['dataset_source_ids'])
    probable = next(item for item in identities if row['source_id'] in item['library_source_ids'])
    assert probable['identity_state'] == 'probable'
    url = '/api/video-intelligence/library/'
    response = browser.get(url + dataset['identity_id'] + '/reference-shorts')
    assert response.status_code == 200
    shorts = response.json()['shorts']
    assert [short['short_id'] for short in shorts] == ['known', 'unknown']
    assert shorts[0]['mapping_state'] == 'exact_known_generation'
    assert shorts[0]['retained_source_spans'][1]['source_start_s'] == 989.42
    assert shorts[0]['retained_source_spans'][1]['short_start_s'] == 3.383
    assert shorts[0]['abstentions'] == ['independent_reverse_edit_not_run']
    assert shorts[1]['mapping_state'] == 'unavailable'
    assert shorts[1]['confidence'] is None
    assert browser.get(url + probable['identity_id'] + '/reference-shorts').json()['shorts'] == []


def test_candidate_gaps_are_not_verified_removals_and_weak_alignment_stays_partial():
    mapped = project_alignment({'status': 'aligned', 'method': 'reverse_edit', 'aligned_spans': [
        {'source_s': [1, 2], 'output_s': [0, 1], 'decision': 'KEEP', 'confidence': .42},
        {'source_s': [2, 3], 'output_s': [1, 2], 'decision': 'UNKNOWN', 'confidence': .3},
    ], 'gaps': [
        {'source_s': [3, 4], 'classification': 'candidate_gap', 'confidence': .6},
        {'source_s': [4, 5], 'classification': 'transcript_conflicted_gap', 'confidence': .5},
        {'source_s': [5, 6], 'classification': 'verified_removed_gap', 'confidence': .9},
    ]})
    assert mapped['mapping_state'] == 'partial_alignment'
    assert mapped['confidence'] == .42 and len(mapped['retained_source_spans']) == 1
    assert len(mapped['candidate_gaps']) == 2
    assert mapped['verified_removed_spans'] == [{'source_start_s': 5, 'source_end_s': 6, 'classification': 'verified_removed_gap', 'confidence': .9, 'evidence_type': 'verified_removal'}]
    assert project_alignment(None)['mapping_state'] == 'unavailable'
    assert project_alignment({'status': 'verified_alignment', 'aligned_spans': [
        {'source_s': [1, 2], 'output_s': [0, 1], 'decision': 'KEEP', 'confidence': .9},
    ]})['mapping_state'] == 'verified_alignment'


def test_generated_timeline_uses_explicit_job_output_and_valid_source_mapping(tmp_path):
    timeline = {'schema_version': '1.0', 'source_job_id': 'job',
                'edit_decisions': {'retained_ranges_ms': [[1000, 3000], [5000, 6000]]}}
    (tmp_path / 'timeline.json').write_text(json.dumps(timeline))
    (tmp_path / 'render.json').write_text(json.dumps({'data': {'outputs': [
        {'clip': 1, 'edit_timeline': str(tmp_path / 'timeline.json'), 'duration': 3},
        {'clip': 2, 'edit_timeline': str(tmp_path / 'missing.json'), 'duration': 5},
    ]}}))
    identity = SourceIdentity(source_id='identity', analyzer_job_ids=['job'])
    shorts = project_reference_shorts(identity, tmp_path / 'missing_registry', [SimpleNamespace(id='job', dir=tmp_path)])
    assert shorts[0]['mapping_state'] == 'exact_known_generation'
    assert shorts[0]['retained_source_spans'][1] == {'source_start_s': 5, 'source_end_s': 6, 'short_start_s': 2, 'short_end_s': 3, 'confidence': 1, 'evidence_type': 'known_generation'}
    assert shorts[1]['mapping_state'] == 'unavailable'
    timeline['source_job_id'] = 'other_job'
    (tmp_path / 'timeline.json').write_text(json.dumps(timeline))
    assert project_reference_shorts(identity, tmp_path / 'missing_registry', [SimpleNamespace(id='job', dir=tmp_path)])[0]['mapping_state'] == 'unavailable'


def cache_document(root, document):
    raw = json.dumps(document).encode()
    digest = hashlib.sha256(raw).hexdigest()
    path = root / digest
    path.write_bytes(raw)
    uri = 'artifact:sha256:' + digest
    with (root / 'local_cache_index_v1.jsonl').open('a') as stream:
        stream.write(json.dumps({'uri': uri, 'local_path': str(path)}) + '\n')
    return uri


def test_cached_timeline_priority_and_learning_metadata(tmp_path):
    ref = cache_document(tmp_path, {'schema_version': '1.0', 'source_job_id': 'job',
        'edit_decisions': {'retained_ranges_ms': [[1000, 2000], [4000, 5000]]}})
    write_rows(tmp_path / 'shorts_v1.jsonl', [{'short_id': 'short', 'source_id': 'source', 'origin': 'ideogen', 'provenance': {'job_id': 'job'}}])
    write_rows(tmp_path / 'training_examples_v1.jsonl', [{'short_id': 'short', 'source_id': 'source', 'example_id': 'example',
        'source_alignment': {'status': 'known_generation', 'aligned_spans': [{'decision': 'KEEP', 'source_s': [9, 10]}]},
        'provenance': {'artifact_refs': {'timeline': ref}}}])
    write_rows(tmp_path / 'human_labels_v1.jsonl', [{'short_id': 'short'}])
    write_rows(tmp_path / 'preferences_v1.jsonl', [{'short_a_id': 'short', 'short_b_id': 'other'}])
    short = project_reference_shorts(SourceIdentity(source_id='identity', dataset_source_ids=['source']), tmp_path, [])[0]
    assert short['alignment_state'] == 'known_generation'
    assert short['source_mapping_method'] == 'edit_timeline'
    assert short['provenance']['artifact_ref'] == ref
    assert [span['source_start_s'] for span in short['retained_source_spans']] == [1, 4]
    assert short['learning'] == {'example': True, 'review': True, 'preference': True, 'performance': False}
    assert short['verified_removed_spans'] == [] and short['candidate_gaps'] == []


def test_cached_generated_mapping_requires_exact_render_hash_and_complete_mapping(tmp_path):
    cache_document(tmp_path, {'provenance': {'render_sha256': 'a' * 64},
        'render': {'retained_source_spans_s': [[1, 2], [4, 6]], 'planned_duration_s': 3}})
    write_rows(tmp_path / 'shorts_v1.jsonl', [
        {'short_id': 'matching', 'source_id': 'source', 'media': {'sha256': 'a' * 64}},
        {'short_id': 'different', 'source_id': 'source', 'media': {'sha256': 'b' * 64}},
    ])
    shorts = {row['short_id']: row for row in project_reference_shorts(SourceIdentity(source_id='identity', dataset_source_ids=['source']), tmp_path, [])}
    assert shorts['matching']['alignment_state'] == 'known_generation'
    assert shorts['matching']['source_mapping_method'] == 'generated_source_mapping'
    assert shorts['matching']['retained_source_spans'][1]['short_start_s'] == 1
    assert shorts['different']['alignment_state'] == 'unavailable'


def test_uncertain_alignment_and_explicit_moves_remain_distinct():
    result = project_alignment({'status': 'weak', 'method': 'imported_alignment', 'aligned_spans': [
        {'decision': 'MOVE', 'source_s': [3, 4], 'output_s': [0, 1], 'confidence': .3},
    ], 'gaps': [{'source_s': [1, 2], 'classification': 'unresolved_gap'}]})
    assert result['alignment_state'] == 'uncertain'
    assert result['source_mapping_method'] == 'imported_alignment'
    assert result['reordered_spans'] == result['retained_source_spans']
    assert result['candidate_gaps'][0]['evidence_type'] == 'unresolved_gap'
    assert not result['verified_removed_spans']
    assert project_alignment({'status': 'uncertain', 'aligned_spans': []})['alignment_state'] == 'uncertain'


def test_corrupt_cached_json_is_not_used_as_generation_evidence(tmp_path):
    ref = cache_document(tmp_path, {'schema_version': '1.0'})
    (tmp_path / ref.rsplit(':', 1)[1]).write_text(json.dumps({'provenance': {'render_sha256': 'a' * 64},
        'render': {'retained_source_spans_s': [[1, 3]], 'planned_duration_s': 2}}))
    write_rows(tmp_path / 'shorts_v1.jsonl', [{'short_id': 'short', 'source_id': 'source', 'media': {'sha256': 'a' * 64}}])
    assert project_reference_shorts(SourceIdentity(source_id='identity', dataset_source_ids=['source']), tmp_path, [])[0]['alignment_state'] == 'unavailable'
