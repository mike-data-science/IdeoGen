"""Retirement gates, native route resolution and operator CLI; fixture writes only."""
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend import video_intelligence_retirement_api as api
from ideogen_pipeline.dataset_factory import batches
from ideogen_pipeline.video_intelligence.legacy import resolve_legacy
from ideogen_pipeline.video_intelligence.learning import project_learning
from ideogen_pipeline.video_intelligence.intelligence import dna_summary
from pipeline.tests.test_video_intelligence_learning_v1 import records, add


def library(records):
    return [vars(records[1]) | {'analyzer_job_ids': ['job'], 'identity_confidence': 'verified', 'visibility_state': 'archived'}]


def test_final_parity_gate():
    matrix = json.loads(Path('docs/video_intelligence_legacy_ui_retirement_v1.json').read_text())
    for system in ('analyzer', 'dataset'):
        rows = [row for row in matrix['capabilities'] if row['system'] == system]
        assert len(rows) >= 15
        assert all(row['status'] in {'REPLACED', 'INFRASTRUCTURE_ONLY', 'OPERATOR_ONLY', 'DEPRECATED'} for row in rows)
        assert all(row['infrastructure_retained'] for row in rows)
    assert not matrix['blockers']


def test_native_job_creator_source_and_archived_routes(records):
    reg = records[0]; items = library(records)
    assert resolve_legacy('job', 'job', items, reg)['destination'] == '#video-intelligence/source/identity/analyze'
    assert resolve_legacy('source', 'source', items, reg)['destination'] == '#video-intelligence/source/identity/learning'
    assert resolve_legacy('creator', '1', items, reg, [{'id': 1}])['destination'] == '#video-intelligence/creator/1'
    assert resolve_legacy('creator', '2', items, reg, [{'id': 1}])['state'] == 'unresolved'


def test_short_context_and_probable_do_not_redirect_wrong_source(records):
    add(records, 2); reg = records[0]; items = library(records)
    items.append({'identity_id': 'probable', 'dataset_source_ids': [], 'analyzer_job_ids': [], 'platform_media_id': 'same'})
    assert resolve_legacy('short', 'short-0', items, reg)['destination'].endswith('/identity/short/short-0')
    assert resolve_legacy('short', 'short-0', items, reg, context_id='different')['state'] == 'context_mismatch'
    assert resolve_legacy('job', 'unknown', items, reg)['destination'] is None
    conflict = items + [items[0] | {'identity_id': 'other'}]
    assert resolve_legacy('short', 'short-0', conflict, reg)['state'] == 'unresolved'
    ambiguous_job = items + [items[0] | {'identity_id': 'other', 'source_job_ids': ['job'], 'identity_state': 'conflict'}]
    assert resolve_legacy('job', 'job', ambiguous_job, reg)['state'] == 'unresolved'
    assert resolve_legacy('short', 'short-0', [items[0] | {'identity_state': 'conflict', 'identity_confidence': 'low'}], reg)['state'] == 'unresolved'
    assert resolve_legacy('compare', '', items, reg, a='short-0', b='short-1')['destination'].endswith('compare?a=short-0&b=short-1')
    assert resolve_legacy('compare', '', items, reg, a='short-0', b='short-0')['state'] == 'context_mismatch'


def test_saved_draft_remains_addressable_without_source_mutation(records):
    reg = records[0]; items = library(records)
    before = batches._path(reg, 'collection_fixture').read_bytes()
    result = resolve_legacy('batch', 'collection_fixture', items, reg)
    assert result['destination'].endswith('learning?intake=collection_fixture')
    batches.create_batch(reg, batch_id='collection_unresolved', source_id='unresolved', source_url='https://youtu.be/abc12345678')
    original = batches._path(reg, 'collection_unresolved').read_bytes()
    result = resolve_legacy('batch', 'collection_unresolved', items, reg)
    assert result['state'] == 'unresolved_draft'
    assert result['destination'] == '#video-intelligence/intake/collection_unresolved'
    rows = project_learning(reg, [], [records[1]], section='intakes', batch_id='collection_unresolved')['items']
    assert len(rows) == 1 and rows[0]['identity_id'] is None
    assert batches._path(reg, 'collection_unresolved').read_bytes() == original
    assert batches._path(reg, 'collection_fixture').read_bytes() == before
    assert resolve_legacy('batch', '../escape', items, reg)['state'] == 'unresolved'


def test_incompatible_recorded_draft_context_stays_unresolved(records):
    from ideogen_pipeline.video_intelligence.legacy import batch_identity
    reg = records[0]
    batch = batches.load_batch(reg, 'collection_fixture')
    items = library(records) + [{'identity_id': 'other', 'dataset_source_ids': [], 'identity_confidence': 'probable'}]
    batch['source_identity_id'] = 'other'
    assert batch_identity(batch, items) is None
    batches._save(batches._path(reg, batch['batch_id']), batch)
    assert resolve_legacy('batch', batch['batch_id'], items, reg)['state'] == 'unresolved_draft'


def test_read_api_and_research_activity_have_no_storage_side_effects(records, tmp_path, monkeypatch):
    reg = records[0]; db = tmp_path / 'queue.sqlite'
    with sqlite3.connect(db) as conn:
        conn.executescript('CREATE TABLE research_queue_items(id INTEGER PRIMARY KEY,job_id TEXT,status TEXT,created_at REAL,catalog_title TEXT,creator_display_name TEXT,creator_handle TEXT);CREATE TABLE stage_runs(job_id TEXT,stage TEXT,status TEXT,started_at REAL);')
        conn.execute("INSERT INTO research_queue_items VALUES(1,'job','failed',1,'Fixture','Creator','handle')")
        conn.execute("INSERT INTO research_queue_items VALUES(2,'pending','analyzing',2,'Running','Creator','handle')")
    monkeypatch.setattr(api.config, 'db_path', lambda: db)
    monkeypatch.setattr(api, 'read_catalog', lambda _: [{'id': 1}])
    monkeypatch.setattr(api, 'vi_api', lambda: SimpleNamespace(library_items=lambda: library(records), _paths=lambda: (None, reg.root, None)))
    before = hashlib.sha256(db.read_bytes()).hexdigest()
    app = FastAPI(); app.include_router(api.router, prefix='/api/video-intelligence'); client = TestClient(app)
    response = client.get('/api/video-intelligence/research-activity?limit=1').json()
    assert response['active_count'] == 1 and response['total'] == 2 and len(response['items']) == 1
    assert not response['items'][0]['can_retry']
    failed = client.get('/api/video-intelligence/research-activity?offset=1').json()['items'][0]
    assert failed['can_retry'] and failed['source_route'].endswith('/analyze')
    assert client.get('/api/video-intelligence/legacy/resolve?kind=job&record_id=job').json()['state'] == 'resolved'
    assert client.get('/api/video-intelligence/legacy/resolve?kind=job&record_id=missing').status_code == 200
    assert hashlib.sha256(db.read_bytes()).hexdigest() == before


def test_source_dna_summary_preserves_omitted_fields_metrics_relationships():
    dna = {'speech_story': {'speech_signals': {'value': [{'label': 'Cached signal'}], 'status': 'raw', 'source': 'detector'}, 'structural_metrics': {f'metric_{i}': i for i in range(9)}},
           'source_editing': {'shots': {'value': [], 'status': 'raw'}, 'cross_modal_relationships': [{'relation': 'recorded'}]}}
    rows = [item for group in dna_summary(dna) for item in group['items']]
    assert any(row['label'] == 'Speech signals' and row['evidence_class'] == 'observed' for row in rows)
    assert len([row for row in rows if row['label'].startswith('Metric ')]) == 9
    assert any(row['label'] == 'Shots' for row in rows)
    assert any(row['label'] == 'Cross-modal relationships' for row in rows)


def test_operator_backup_verify_fresh_restore_cli(tmp_path):
    from pipeline.tests.test_dataset_factory_backup_v1 import _registry
    reg, _ = _registry(tmp_path)
    store = tmp_path / 'store'; destination = tmp_path / 'fresh-restore'
    cmd = [sys.executable, '-m', 'ideogen_pipeline.dataset_factory.cli', '--registry', str(reg.root)]
    def run(args):
        return json.loads(subprocess.check_output(cmd + args, text=True))
    backup = run(['backup', '--backend', 'local', '--store-root', str(store)])
    snapshot = backup['snapshot_id']
    assert run(['verify-backup', '--backend', 'local', '--store-root', str(store), '--snapshot-id', snapshot])['verified']
    restored = run(['restore', '--backend', 'local', '--store-root', str(store), '--snapshot-id', snapshot, '--output', str(destination)])
    assert Path(restored['registry']).is_dir()
    assert 'backup' in subprocess.check_output(cmd + ['--help'], text=True)
    assert 'verify-backup' in subprocess.check_output(cmd + ['--help'], text=True)


def test_cached_artifact_never_reads_probable_jobs(records, monkeypatch):
    from ideogen_pipeline.jobs import queue
    fake = SimpleNamespace(_evidence_identity=lambda _: SimpleNamespace(analyzer_job_ids=['job']),
                           _read_cached_envelope=lambda _, name: ({'recorded': name}, None))
    monkeypatch.setattr(api, 'vi_api', lambda: fake)
    calls = []
    monkeypatch.setattr(queue, 'get_job', lambda job: calls.append(job) or SimpleNamespace(dir=Path('/fixture')))
    assert api.cached_source_artifact('identity', 'source_analysis')['data'] == {'recorded': 'source_analysis'}
    assert calls == ['job']
