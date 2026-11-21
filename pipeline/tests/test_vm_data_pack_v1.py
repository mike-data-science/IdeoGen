"""Migration operations must fail closed without touching existing state."""
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import ideogen_data_pack as pack


def fixture(tmp_path):
    source = tmp_path / 'original'
    source.mkdir()
    (source / 'reviews.jsonl').write_text('')
    db = source / 'state.sqlite3'
    with sqlite3.connect(db) as con:
        con.execute('create table jobs(id text)')
    files = []
    for path in source.iterdir():
        files.append({'source': str(path), 'destination': '01_DATABASE/' + path.name,
                      'restore_path': 'data/ideogen/' + path.name, 'priority': 'P0',
                      'size_bytes': path.stat().st_size, 'sha256': pack.sha256(path),
                      'private': True, 'optional': False})
    manifest = tmp_path / 'plan.json'
    manifest.write_text(json.dumps({'schema_version': 'ideogen_data_pack_v1', 'files': files}))
    return manifest, source


def test_dry_run_no_writes_and_private_is_explicit(tmp_path):
    manifest, source = fixture(tmp_path)
    dest = tmp_path / 'staging'
    result = pack.build(manifest, dest)
    assert not dest.exists() and result['skipped_private'] == 2
    result = pack.build(manifest, dest, include_private=True)
    assert result['selected_count'] == 2 and not dest.exists()
    assert (source / 'reviews.jsonl').read_bytes() == b''


def test_round_trip_and_identical_retry(tmp_path):
    manifest, source = fixture(tmp_path)
    staging = tmp_path / 'staging'
    pack.build(manifest, staging, copy=True, include_private=True)
    assert pack.verify(staging)['status'] == 'PASS'
    target = tmp_path / 'restored'
    assert pack.restore(staging, target)['actions'][0]['action'] == 'WOULD_COPY'
    assert not target.exists()
    pack.restore(staging, target, apply=True)
    assert (target / 'data/ideogen/reviews.jsonl').read_bytes() == b''
    assert all(a['action'] == 'IDENTICAL' for a in pack.restore(staging, target, apply=True)['actions'])
    assert pack.verify_restore(target, staging)['status'] == 'PASS'


def test_no_overwrite_and_integrity_verification(tmp_path):
    manifest, _ = fixture(tmp_path)
    staging = tmp_path / 'staging'
    pack.build(manifest, staging, copy=True, include_private=True)
    with pytest.raises((ValueError, FileExistsError)):
        pack.build(manifest, staging, copy=True, include_private=True)
    target = tmp_path / 'restore'
    existing = target / 'data/ideogen/reviews.jsonl'
    existing.parent.mkdir(parents=True)
    existing.write_text('existing truth')
    with pytest.raises(ValueError, match='overwrite'):
        pack.restore(staging, target, apply=True)
    assert existing.read_text() == 'existing truth'
    (staging / '01_DATABASE/reviews.jsonl').write_text('tampered')
    assert pack.verify(staging)['status'] == 'FAIL'
    with pytest.raises(ValueError):
        pack.restore(staging, tmp_path / 'bad', apply=True)


@pytest.mark.parametrize('field,value', [('destination', '../escape'), ('restore_path', '/etc/passwd'),
    ('restore_path', 'data/../escape'), ('destination', 'manifests/pack_index.json')])
def test_unsafe_paths_rejected(tmp_path, field, value):
    manifest, _ = fixture(tmp_path)
    data = json.loads(manifest.read_text()); data['files'][0][field] = value
    manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        pack.build(manifest, tmp_path / 'staging', include_private=True)


def test_source_and_destination_symlink_escape_rejected(tmp_path):
    manifest, source = fixture(tmp_path)
    path = source / 'reviews.jsonl'; path.unlink(); path.symlink_to(source / 'state.sqlite3')
    with pytest.raises(ValueError, match='symlink'):
        pack.build(manifest, tmp_path / 'staging', include_private=True)


def test_missing_required_and_unknown_hash(tmp_path):
    manifest, source = fixture(tmp_path)
    data = json.loads(manifest.read_text()); data['files'][0]['sha256'] = None
    manifest.write_text(json.dumps(data))
    staging = tmp_path / 'staging'
    pack.build(manifest, staging, copy=True, include_private=True)
    assert pack.verify(staging)['status'] == 'PASS'  # copy-time hashes are always generated
    (staging / data['files'][0]['destination']).unlink()
    assert pack.verify(staging)['status'] == 'FAIL'


def test_duplicate_restore_destinations_and_nested_sources_rejected(tmp_path):
    manifest, source = fixture(tmp_path)
    data = json.loads(manifest.read_text()); data['files'][1]['restore_path'] = data['files'][0]['restore_path']
    manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError): pack.build(manifest, tmp_path / 'staging', include_private=True)
    with pytest.raises(ValueError): pack.build(manifest, source / 'nested', include_private=True)


def test_private_omission_is_incomplete_not_ready(tmp_path):
    manifest, _ = fixture(tmp_path)
    staging = tmp_path / 'staging'
    pack.build(manifest, staging, copy=True)
    assert pack.verify(staging)['status'] == 'FAIL'


def test_restore_symlink_parent_rejected_and_database_read_only(tmp_path):
    manifest, source = fixture(tmp_path)
    staging = tmp_path / 'staging'; pack.build(manifest, staging, copy=True, include_private=True)
    root = tmp_path / 'root'; root.mkdir(); (root / 'data').symlink_to(source, target_is_directory=True)
    with pytest.raises(ValueError): pack.restore(staging, root, apply=True)
    pack.restore(staging, tmp_path / 'good', apply=True)
    db = tmp_path / 'good/data/ideogen/state.sqlite3'
    before = pack.sha256(db)
    report = pack.verify_restore(tmp_path / 'good', staging)
    assert report['status'] == 'PASS' and pack.sha256(db) == before


def test_live_database_guard_detects_stale_snapshot(tmp_path):
    manifest, source = fixture(tmp_path)
    data = json.loads(manifest.read_text())
    live = source / 'live.sqlite3'; live.write_bytes(b'snapshot-version')
    data['freshness_guards'] = [{'source': str(live), 'exists': True, 'sha256': pack.sha256(live)},
        {'source': str(source / 'live.sqlite3-wal'), 'exists': False, 'sha256': None}]
    manifest.write_text(json.dumps(data))
    assert pack.build(manifest, tmp_path / 'staging')['mode'] == 'DRY_RUN'
    live.write_bytes(b'new-application-state')
    with pytest.raises(ValueError, match='Live state changed'):
        pack.build(manifest, tmp_path / 'staging', include_private=True)
    assert not (tmp_path / 'staging').exists()


@pytest.mark.parametrize('field,value', [('size_bytes', -1), ('sha256', 'not-a-hash'), ('private', 'false')])
def test_manifest_metadata_validation(tmp_path, field, value):
    manifest, _ = fixture(tmp_path)
    data = json.loads(manifest.read_text()); data['files'][0][field] = value
    manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        pack.build(manifest, tmp_path / 'staging')


def test_existing_sqlite_journal_prevents_restore(tmp_path):
    manifest, _ = fixture(tmp_path)
    staging = tmp_path / 'staging'; pack.build(manifest, staging, copy=True, include_private=True)
    root = tmp_path / 'restore'; folder = root / 'data/ideogen'; folder.mkdir(parents=True)
    (folder / 'state.sqlite3-wal').write_bytes(b'live-journal')
    with pytest.raises(ValueError, match='journal'):
        pack.restore(staging, root, apply=True)
    assert not (folder / 'state.sqlite3').exists()


def test_unpinned_existing_file_reports_warning(tmp_path):
    manifest, _ = fixture(tmp_path)
    data = json.loads(manifest.read_text()); data['files'][0]['sha256'] = None
    manifest.write_text(json.dumps(data))
    staging = tmp_path / 'staging'; pack.build(manifest, staging, copy=True, include_private=True)
    root = tmp_path / 'restore'; pack.restore(staging, root, apply=True)
    assert pack.verify_restore(root, manifest=manifest)['status'] == 'WARN'
