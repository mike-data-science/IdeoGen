import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from ideogen_pipeline.dataset_factory import portability as p
from ideogen_pipeline.dataset_factory.object_store import LocalObjectStore
from ideogen_pipeline.dataset_factory.contracts import SourceRecord, ArtifactRef


@pytest.fixture
def workspace(tmp_path):
    repo = tmp_path / 'repo'; repo.mkdir()
    home = tmp_path / 'home'; home.mkdir()
    subprocess.run(['git', 'init', '-q', str(repo)], check=True)
    (repo / 'code.py').write_text('original = True\n')
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), '-c', 'user.email=test@example.com', '-c', 'user.name=Test', 'commit', '-qm', 'fixture'], check=True)
    (repo / 'code.py').write_text('dirty = True\n')
    (repo / 'new.py').write_text('untracked = True\n')
    registry = repo / 'data/dataset_registry/ideogen_dataset'
    registry.mkdir(parents=True)
    media = b'fixture gold media'; h = hashlib.sha256(media).hexdigest()
    obj = registry / 'objects' / h[:2] / h; obj.parent.mkdir(parents=True); obj.write_bytes(media)
    source = SourceRecord('source_record_v1', 'source_fixture', ArtifactRef('artifact:sha256:' + h, h, 'media'),
                          40, 30, [1920, 1080], 'en', None, {}, '2026-10-15T00:00:00Z')
    (registry / 'sources_v1.jsonl').write_text(json.dumps(source.to_dict()) + '\n')
    archive = registry / 'reference_datasets/gold_v1.json'; archive.parent.mkdir()
    archive.write_text(json.dumps({'datasets': [{'assets': [{'artifact_ref': {'sha256': h}}]}]}))
    (registry / 'local_cache_index_v1.jsonl').write_text('not portable\n')
    with sqlite3.connect(home / 'db.sqlite3') as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.executescript('CREATE TABLE analysis_collections_v1(id TEXT,document TEXT); CREATE TABLE analysis_collection_items_v1(collection_id TEXT,document TEXT);')
        c = {'collection_id': 'live', 'name': 'fixture', 'status': 'RUNNING'}
        db.execute('INSERT INTO analysis_collections_v1 VALUES (?,?)', ('live', json.dumps(c)))
        db.execute('INSERT INTO analysis_collection_items_v1 VALUES (?,?)', ('live', json.dumps({'role': 'source', 'state': 'COMPLETE'})))
    return repo, home


def test_snapshot_export_restore_preserves_dirty_code_gold_db_and_live_state(workspace, tmp_path):
    repo, home = workspace
    before = (home / 'db.sqlite3').read_bytes()
    inventory = p.scan({'repo': repo, 'home': home}, repo)
    manifest = p.prepare(inventory, tmp_path / 'snapshot')
    assert not manifest['problems']
    assert (home / 'db.sqlite3').read_bytes() == before
    assert manifest['collections'][0]['status'] == 'RUNNING'
    store = LocalObjectStore(tmp_path / 'ssd')
    dry = p.transfer(tmp_path / 'snapshot/manifest.json', store, dry_run=True)
    assert not store.root.exists() and dry['objects_to_upload'] > 0
    p.transfer(tmp_path / 'snapshot/manifest.json', store)
    assert p.transfer(tmp_path / 'snapshot/manifest.json', store, dry_run=True)['objects_to_upload'] == 0
    result = p.restore(tmp_path / 'snapshot/manifest.json', store, tmp_path / 'restored')
    assert result['restore_verified']
    assert (tmp_path / 'restored/repo/code.py').read_text() == 'dirty = True\n'
    assert (tmp_path / 'restored/repo/new.py').exists()
    assert p.check_restored(tmp_path / 'restored')['restore_verified']
    bootstrap = subprocess.run([sys.executable, '-I', str(tmp_path / 'snapshot/recovery.pyz'), 'restore',
                               '--manifest', str(tmp_path / 'snapshot/manifest.json'), '--backend', 'local',
                               '--store-root', str(store.root), '--output', str(tmp_path / 'bootstrap-restored')],
                              cwd=tmp_path, capture_output=True, text=True)
    assert bootstrap.returncode == 0, bootstrap.stderr
    assert json.loads(bootstrap.stdout)['restore_verified']
    subprocess.run(['git', 'bundle', 'verify', str(tmp_path / 'restored/repo/.migration/git.bundle')], cwd=repo, check=True, capture_output=True)
    with pytest.raises(FileExistsError): p.restore(tmp_path / 'snapshot/manifest.json', store, tmp_path / 'restored')


@pytest.mark.parametrize('path', ['../escape', '/etc/passwd', 'dir\\evil'])
def test_unsafe_restore_path_rejected(path):
    body = {'schema_version': p.SCHEMA, 'entries': [{'root': 'repo', 'path': path, 'sha256': 'a' * 64, 'storage_key': p.artifact_key('a' * 64)}]}
    body['snapshot_id'] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    with pytest.raises(ValueError): p.validate_manifest(body)


def test_sqlite_backup_sees_committed_wal_and_does_not_modify_source(tmp_path):
    db = tmp_path / 'live.db'
    with sqlite3.connect(db) as writer:
        writer.execute('PRAGMA journal_mode=WAL'); writer.execute('CREATE TABLE values_v1(value TEXT)')
        writer.execute("INSERT INTO values_v1 VALUES ('committed')"); writer.commit()
        p.database_snapshot(db, tmp_path / 'copy.db')
        assert writer.execute('SELECT count(*) FROM values_v1').fetchone()[0] == 1
    with p.readonly_db(tmp_path / 'copy.db') as copy:
        assert copy.execute('SELECT value FROM values_v1').fetchone()[0] == 'committed'


def test_hash_mismatch_blocks_transfer_without_overwrite(tmp_path):
    store = LocalObjectStore(tmp_path / 'ssd'); source = tmp_path / 'file'; source.write_bytes(b'one')
    digest = p.sha256_file(source); key = p.artifact_key(digest)
    store.put_if_absent(key, source, digest)
    source.write_bytes(b'two')
    with pytest.raises(ValueError): store.put_if_absent(key, source, digest)
    assert store._path(key).read_bytes() == b'one'


def test_corrupt_registered_object_not_marked_valid(workspace):
    repo, home = workspace
    corrupt = repo / 'data/dataset_registry/ideogen_dataset/objects/aa' / ('a' * 64)
    corrupt.parent.mkdir(); corrupt.touch()
    inventory = p.scan({'repo': repo, 'home': home}, repo)
    row = next(r for r in inventory['files'] if r['path'].endswith('a' * 64))
    assert row['integrity'] == 'ZERO_BYTE' and row['category'] == 'CORRUPT'
    assert next(r for r in p.cleanup_plan(inventory)['candidates'] if r['path'] == row['path'])['group'] == 'KEEP'


def test_gold_archival_is_idempotent_and_does_not_infer_review(tmp_path):
    repo = tmp_path / 'repo'; media = repo / 'gold/Antonv1/manual/ref.mp4'
    media.parent.mkdir(parents=True); media.write_bytes(b'gold')
    annotation = media.parent.parent / 'review.json'; annotation.write_text('{"review":"unchanged"}')
    registry = tmp_path / 'registry'
    first = p.import_gold(repo, registry); second = p.import_gold(repo, registry)
    assert first == second and annotation.read_text() == '{"review":"unchanged"}'
    assert not first['datasets'][0]['human_approval_inferred']
    assert not (registry / 'human_labels_v1.jsonl').exists()
    assert not (registry / 'shorts_v1.jsonl').exists()
    assert len([p for p in (registry / 'objects').glob('*/*') if p.parent.name == p.name[:2]]) == 2


def test_no_gold_evidence_is_cleanup_safe():
    for path in ('gold/Antonv1/manual/ref.mp4', 'gold/Lacyv1/results/labels.json'):
        assert p.classify('repo', path) == ('REFERENCE_DATASET', 'MUST_BACKUP')


def test_models_module_is_source_code_not_discardable_cache():
    assert p.classify('repo', 'pipeline/ideogen_pipeline/models/registry.py') == ('SOURCE_CODE', 'MUST_BACKUP')


def test_unparseable_evidence_is_preserved_and_blocks_readiness(workspace, tmp_path):
    repo, home = workspace
    (repo / 'bad.json').write_text('{broken evidence')
    manifest = p.prepare(p.scan({'repo': repo, 'home': home}, repo), tmp_path / 'snapshot', bundle=False)
    entry = next(r for r in manifest['entries'] if r['path'] == 'bad.json')
    assert entry['integrity_issue'] == 'PARSE_FAILED'
    assert Path(entry['local_path']).read_text() == '{broken evidence'
    assert manifest['problems']


def test_incremental_inventory_rehashes_changed_files(workspace):
    repo, home = workspace
    old = p.scan({'repo': repo, 'home': home}, repo)
    (repo / 'new.py').write_text('changed = True\n')
    new = p.scan({'repo': repo, 'home': home}, repo, previous=old)
    by_name = {r['path']: r for r in new['files'] if r['root'] == 'repo'}
    assert by_name['code.py']['hash_method'] == 'UNCHANGED_STAT_CACHE'
    assert by_name['new.py']['hash_method'] == 'FULL_SHA256'


def test_missing_native_reference_blocks_restore_verification(workspace, tmp_path):
    repo, home = workspace
    sources = repo / 'data/dataset_registry/ideogen_dataset/sources_v1.jsonl'
    row = json.loads(sources.read_text()); row['artifact_refs']['missing'] = ArtifactRef('artifact:sha256:' + 'b' * 64, 'b' * 64, 'analysis').to_dict()
    sources.write_text(json.dumps(row) + '\n')
    manifest = p.prepare(p.scan({'repo': repo, 'home': home}, repo), tmp_path / 'snapshot', bundle=False)
    store = LocalObjectStore(tmp_path / 'store')
    p.transfer(tmp_path / 'snapshot/manifest.json', store)
    result = p.restore(tmp_path / 'snapshot/manifest.json', store, tmp_path / 'restored')
    assert result['missing_referenced_hashes'] == ['b' * 64]
    assert not result['restore_verified']


def test_corrupt_db_bytes_are_archived_without_claiming_readiness(workspace, tmp_path):
    repo, home = workspace
    (repo / 'invalid.db').write_bytes(b'bad sqlite evidence')
    manifest = p.prepare(p.scan({'repo': repo, 'home': home}, repo), tmp_path / 'snapshot', bundle=False)
    row = next(r for r in manifest['entries'] if r['path'] == 'invalid.db')
    assert row['integrity_issue'] == 'SQLITE_INVALID'
    assert Path(row['local_path']).read_bytes() == b'bad sqlite evidence'


def test_cleanup_does_not_call_live_dependencies_or_deployed_build_safe():
    paths = ['.venv/bin/python', 'app/node_modules/lib/index.js', 'app/dist/index.html', 'pipeline/__pycache__/cached.pyc']
    inventory = {'files': [{'root': 'repo', 'path': path, 'size': 1, 'category': p.classify('repo', path)[0]} for path in paths]}
    rows = p.cleanup_plan(inventory)['candidates']
    assert [r['safe_to_delete'] for r in rows] == [False, False, False, True]


def test_large_partial_upload_is_copied_without_moving_live_input(workspace, tmp_path):
    repo, home = workspace
    upload = home / 'upload.part'; upload.write_bytes(b'x' * (9 * 1024**2))
    inventory = p.scan({'repo': repo, 'home': home}, repo)
    with upload.open('ab') as stream: stream.write(b'continued')
    manifest = p.prepare(inventory, tmp_path / 'snapshot', bundle=False)
    entry = next(r for r in manifest['entries'] if r['path'] == 'upload.part')
    assert Path(entry['local_path']) != upload
    assert p.sha256_file(upload) == entry['sha256']
    assert upload.read_bytes().endswith(b'continued')


def test_new_completed_artifact_after_inventory_is_captured(workspace, tmp_path):
    repo, home = workspace
    inventory = p.scan({'repo': repo, 'home': home}, repo)
    registry = repo / 'data/dataset_registry/ideogen_dataset'
    value = b'new completed analysis'; digest = hashlib.sha256(value).hexdigest()
    new = registry / 'objects' / digest[:2] / digest; new.parent.mkdir(exist_ok=True); new.write_bytes(value)
    path = registry / 'sources_v1.jsonl'; source = json.loads(path.read_text())
    source['artifact_refs']['new_analysis'] = ArtifactRef('artifact:sha256:' + digest, digest, 'analysis').to_dict()
    path.write_text(json.dumps(source) + '\n')
    manifest = p.prepare(inventory, tmp_path / 'snapshot', bundle=False)
    assert not manifest['problems']
    row = next(r for r in manifest['entries'] if r['sha256'] == digest)
    assert row['provenance'] == 'verified_snapshot_dependency_closure'
    assert new.read_bytes() == value
