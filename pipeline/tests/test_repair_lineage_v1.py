"""All writes/media are tiny local fixtures; real dataset is never opened here."""
import json
from dataclasses import replace
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ideogen_pipeline.dataset_factory.contracts import (HumanLabel, HumanLabelRecord, RepairChange,
                                                         RepairRequest, SourceRecord, ShortRecord)
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry, artifact_ref
from ideogen_pipeline.dataset_factory.repair import (create_repair_request, register_successor, cancel_request,
                                                      project_lineage, current_requests)

NOW = '2026-10-10T00:00:00Z'

@pytest.fixture
def registry(tmp_path):
    registry = DatasetRegistry(tmp_path / 'registry')
    for sid in ('source', 'other'):
        media = tmp_path / sid; media.write_bytes(sid.encode())
        ref = artifact_ref(media, 'source_video')
        registry.append('sources', SourceRecord('source_record_v1', sid, ref, 2979, None, None, None, None, {}, NOW))
        registry.register_local_asset(ref, media)
    for sid in ('a', 'b', 'c', 'd', 'other-short'):
        media = tmp_path / sid; media.write_bytes(sid.encode())
        ref = artifact_ref(media, 'short_video')
        registry.append('shorts', ShortRecord('short_record_v1', sid, 'other' if sid == 'other-short' else 'source',
                        ref, 10, 'ideogen', None, None, None, None, 'unknown', NOW, {'title': f'Short {sid}'}))
        registry.register_local_asset(ref, media)
        registry.append('human_labels', HumanLabelRecord('human_label_record_v1', f'fix-{sid}', sid,
                        HumanLabel('needs_fix', ['caption_error'], [], None, NOW, 'Fixture review')))
    return registry


def request(registry, parent='a', rid=None, **kwargs):
    return create_repair_request(registry, source_identity='identity', source_ids=['source'], parent_short_id=parent,
                                triggering_review_id=f'fix-{parent}', requested_changes=[RepairChange('caption_text')],
                                repair_request_id=rid, **kwargs)


def test_create_explicit_structured_request_roundtrip_and_no_automatic_records(registry):
    assert not registry.read('repair_requests')  # Needs Fix alone did not create anything.
    assert project_lineage(registry, 'a')['lineage'] is None
    record = request(registry, rid='repair-a', reason_tags=['caption_error'], note='Correct this word')
    assert RepairRequest.from_dict(record.to_dict()) == record
    assert record.status == 'requested' and record.successor_short_id is None
    assert project_lineage(registry, 'a')['requests'][0]['triggering_review']['label']['status'] == 'needs_fix'
    assert request(registry, rid='repair-a', reason_tags=['caption_error'], note='Correct this word') == record
    assert len(registry.read('repair_requests')) == 1
    with pytest.raises(ValueError, match='different intent'):
        request(registry, rid='repair-a', note='Changed intent')


def test_missing_parent_and_unrelated_or_non_needs_fix_review_rejected(registry):
    with pytest.raises(ValueError, match='parent short'):
        request(registry, parent='missing')
    for trigger in ('missing', 'fix-b', 'approved'):
        if trigger == 'approved':
            registry.append('human_labels', HumanLabelRecord('human_label_record_v1', trigger, 'a', HumanLabel('approved', [], [], None, NOW)))
        with pytest.raises(ValueError, match='Needs Fix'):
            create_repair_request(registry, source_identity='identity', source_ids=['source'], parent_short_id='a',
                                  triggering_review_id=trigger, requested_changes=[RepairChange('hook')])
    assert not registry.read('repair_requests')


def test_structural_intent_and_existing_reason_vocabulary(registry):
    for changes, note in (([], None), ([RepairChange('hook'), RepairChange('hook')], None), ([RepairChange('other')], '  ')):
        with pytest.raises(ValueError):
            create_repair_request(registry, source_identity='identity', source_ids=['source'], parent_short_id='a',
                                  triggering_review_id='fix-a', requested_changes=changes, note=note)
    with pytest.raises(ValueError):
        request(registry, reason_tags=['new_unsupported_tag'])
    with pytest.raises(ValueError):
        RepairChange('quality')


def test_fulfilled_root_depth_and_original_bytes_unchanged(registry):
    before = {name: registry.path(name).read_bytes() for name in ('sources', 'shorts', 'human_labels')}
    first = request(registry, rid='first')
    fulfilled = register_successor(registry, first.repair_request_id, 'b', source_identity='identity')
    assert fulfilled.lineage_root_short_id == 'a' and fulfilled.lineage_depth == 1
    assert register_successor(registry, first.repair_request_id, 'b', source_identity='identity') == fulfilled
    second = request(registry, parent='b', rid='second')
    register_successor(registry, second.repair_request_id, 'c', source_identity='identity')
    projection = project_lineage(registry, 'c')
    assert projection['lineage']['root']['short_id'] == 'a'
    assert projection['lineage']['parent']['short_id'] == 'b' and projection['lineage']['depth'] == 2
    assert projection['incoming_request']['current']['triggering_review_id'] == 'fix-b'
    assert len(registry.read('repair_requests')) == 4
    assert before == {name: registry.path(name).read_bytes() for name in before}
    assert current_requests(registry.read('repair_requests'))['first']['status'] == 'fulfilled'


def test_successor_guards_same_native_source_distinct_identity_and_short(registry):
    row = request(registry)
    for successor, identity in [('a', 'identity'), ('missing', 'identity'), ('other-short', 'identity'), ('b', 'probable-counterpart')]:
        with pytest.raises(ValueError):
            register_successor(registry, row.repair_request_id, successor, source_identity=identity)
    with pytest.raises(ValueError, match='parent short'):
        create_repair_request(registry, source_identity='probable', source_ids=[], parent_short_id='a',
                              triggering_review_id='fix-a', requested_changes=[RepairChange('hook')])
    assert len(registry.read('repair_requests')) == 1


def test_cycle_rejected(registry):
    first = request(registry)
    register_successor(registry, first.repair_request_id, 'b', source_identity='identity')
    second = request(registry, 'b')
    with pytest.raises(ValueError, match='cycle'):
        register_successor(registry, second.repair_request_id, 'a', source_identity='identity')


def test_branching_distinct_requests_one_direct_parent(registry):
    first, second = request(registry), request(registry)
    register_successor(registry, first.repair_request_id, 'b', source_identity='identity')
    register_successor(registry, second.repair_request_id, 'c', source_identity='identity')
    children = project_lineage(registry, 'a')['lineage']['children']
    assert {child['short']['short_id'] for child in children} == {'b', 'c'}
    third = request(registry, 'd')
    with pytest.raises(ValueError, match='direct parent'):
        register_successor(registry, third.repair_request_id, 'b', source_identity='identity')


def test_retroactive_reparenting_cannot_change_recorded_descendant_root(registry):
    request(registry, 'b')
    first = request(registry, 'a')
    with pytest.raises(ValueError, match='reparent'):
        register_successor(registry, first.repair_request_id, 'b', source_identity='identity')


def test_cancel_is_terminal_and_history_never_overwritten(registry):
    row = request(registry)
    first_bytes = registry.path('repair_requests').read_bytes()
    cancelled = cancel_request(registry, row.repair_request_id)
    assert cancel_request(registry, row.repair_request_id) == cancelled
    assert registry.path('repair_requests').read_bytes().startswith(first_bytes)
    assert cancelled.previous_record_id == row.repair_record_id
    with pytest.raises(ValueError):
        register_successor(registry, row.repair_request_id, 'b', source_identity='identity')
    with pytest.raises(ValueError):
        registry.append('repair_requests', replace(cancelled, repair_record_id='bad', revision=2, previous_record_id=cancelled.repair_record_id))


def test_registry_rejects_changed_intent_or_inconsistent_revision(registry):
    row = request(registry)
    for values in ({'note': 'rewrite intent'}, {'previous_record_id': 'missing'}, {'revision': 7}):
        with pytest.raises(ValueError):
            registry.append('repair_requests', replace(row, **{'repair_record_id': 'invalid', 'revision': 1,
                                                       'previous_record_id': row.repair_record_id, 'status': 'cancelled', **values}))
    assert len(registry.read('repair_requests')) == 1


def test_edit_log_reference_must_resolve(registry):
    row = request(registry)
    with pytest.raises(ValueError, match='edit log'):
        register_successor(registry, row.repair_request_id, 'b', source_identity='identity', edit_log_id='missing')
    assert len(registry.read('repair_requests')) == 1


def test_api_explicit_creation_projection_and_probable_context_rejected(registry, monkeypatch):
    from backend import video_intelligence_api as api
    monkeypatch.setattr(api, '_paths', lambda: (None, registry.root, None))
    monkeypatch.setattr(api, '_evidence_identity', lambda identity: SimpleNamespace(dataset_source_ids=['source'] if identity == 'identity' else []))
    current = SimpleNamespace(short_id='a', source_identity='identity', source_id='source', current_status='needs_fix', current_review={'label_id': 'fix-a'})
    monkeypatch.setattr(api, '_review_items', lambda: [current])
    app = FastAPI(); app.include_router(api.router); client = TestClient(app)
    path = '/api/video-intelligence/library/identity/reference-shorts/a'
    data = client.get(path + '/lineage').json()
    assert data['lineage'] is None and data['can_request'] and data['triggering_review_id'] == 'fix-a'
    assert not registry.read('repair_requests')
    body = {'repair_request_id': 'from-form', 'triggering_review_id': 'fix-a', 'requested_changes': [{'dimension': 'hook'}], 'reason_tags': ['weaker_hook']}
    for _ in range(2):
        response = client.post(path + '/repair-requests', json=body)
        assert response.status_code == 201, response.text
    assert len(registry.read('repair_requests')) == 1
    assert client.get(path + '/lineage').json()['requests'][0]['current']['status'] == 'requested'
    assert client.get(path.replace('identity/', 'probable/') + '/lineage').status_code == 404
    assert client.post(path.replace('identity/', 'probable/') + '/repair-requests', json=body).status_code == 404
    assert client.post(path + '/repair-requests', json={**body, 'repair_request_id': 'other', 'triggering_review_id': 'fix-b'}).status_code == 400
    current.current_status = 'approved'
    assert client.get(path + '/lineage').json()['can_request'] is False


def test_backup_snapshot_includes_repair_revisions_and_restore_hashes(registry, tmp_path):
    from ideogen_pipeline.dataset_factory.registry import COLLECTIONS
    from ideogen_pipeline.dataset_factory.backup import backup, restore, prepare_snapshot
    from ideogen_pipeline.dataset_factory.object_store import LocalObjectStore
    for collection in COLLECTIONS:
        registry.path(collection).touch(exist_ok=True)
    for name, body in {'splits_v1.jsonl': '', 'manifest_v1.json': json.dumps({'created_at': NOW}),
                       'dataset_summary_v1.json': '{}', 'dataset_summary_v1.md': '# Fixture', 'snapshot_manifest_v1.json': '{}'}.items():
        (registry.root / name).write_text(body)
    before = prepare_snapshot(registry)
    row = request(registry, evidence_refs=[artifact_ref(tmp_path / 'a', 'short_video')])
    register_successor(registry, row.repair_request_id, 'b', source_identity='identity')
    store = LocalObjectStore(tmp_path / 'objects')
    uploaded = backup(registry, store)
    manifest = prepare_snapshot(registry)
    assert manifest['counts']['repair_requests'] == 1 and manifest['counts']['repair_records'] == 2
    assert manifest['registry_schema_versions']['repair_requests'] == ['repair_request_v1']
    assert 'repair_requests_v1.jsonl' in manifest['files'] and manifest['snapshot_id'] != before['snapshot_id']
    restore(store, uploaded['snapshot_id'], tmp_path / 'restored')
    restored = DatasetRegistry(tmp_path / 'restored/registry')
    assert restored.read('repair_requests') == registry.read('repair_requests')
    assert project_lineage(restored, 'b')['lineage']['depth'] == 1
    assert restored.path('repair_requests').read_bytes() == registry.path('repair_requests').read_bytes()


def test_legacy_registry_without_repair_collection_remains_snapshotable(tmp_path):
    from test_dataset_factory_backup_v1 import _registry
    from ideogen_pipeline.dataset_factory.backup import prepare_snapshot, backup, restore
    from ideogen_pipeline.dataset_factory.object_store import LocalObjectStore
    registry, _ = _registry(tmp_path)
    registry.path('repair_requests').unlink()
    snapshot = prepare_snapshot(registry)
    assert 'repair_requests_v1.jsonl' not in snapshot['files']
    assert snapshot['counts']['repair_requests'] == 0
    store = LocalObjectStore(tmp_path / 'objects')
    uploaded = backup(registry, store)
    restore(store, uploaded['snapshot_id'], tmp_path / 'restored')
    restored = DatasetRegistry(tmp_path / 'restored/registry')
    assert not restored.read('repair_requests') and not restored.path('repair_requests').exists()


def test_embedded_needs_fix_trigger_uses_exact_immutable_locator(registry):
    from ideogen_pipeline.dataset_factory.contracts import (TrainingExample, SourceAlignment, StoryDNA,
                                                              VisualDNA, AudioDNA, CaptionDNA)
    example = TrainingExample('training_example_v1', 'embedded-example', 'source', 'a', None,
                              SourceAlignment(), StoryDNA(), [], VisualDNA(), AudioDNA(), CaptionDNA(), [], [],
                              [HumanLabel('needs_fix', [], [], None, NOW)], {}, {}, NOW)
    registry.append('examples', example)
    row = create_repair_request(registry, source_identity='identity', source_ids=['source'], parent_short_id='a',
                                triggering_review_id='embedded:embedded-example:human_labels:0',
                                requested_changes=[RepairChange('ending')])
    trigger = project_lineage(registry, 'a')['requests'][0]['triggering_review']
    assert trigger['example_id'] == 'embedded-example' and trigger['label_id'] is None
    assert row.triggering_review_id.endswith(':0')


def test_legacy_identical_bytes_cannot_claim_corrected_successor(registry):
    rows = registry.read('shorts')
    rows[1]['media'] = rows[0]['media']  # Simulate older import with duplicate bytes, fixture only.
    registry.path('shorts').write_text(''.join(json.dumps(row) + '\n' for row in rows))
    row = request(registry)
    with pytest.raises(ValueError, match='identical media'):
        register_successor(registry, row.repair_request_id, 'b', source_identity='identity')
    assert len(registry.read('repair_requests')) == 1
