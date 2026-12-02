"""VM inventory and consistent portable snapshots. Never starts analysis or deletes data.

Reuses the Dataset ObjectStore; collection/job tables travel in a SQLite backup,
not a second database/schema. Run with ``python -m ...dataset_factory.portability``.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from ideogen_pipeline.file_locks import acquire_file_lock
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import zipfile

from .object_store import LocalObjectStore, AzureBlobObjectStore, artifact_key
from .registry import COLLECTIONS, DatasetRegistry, sha256_file
from ..video_intelligence.automated.integrity import atomic_json

SCHEMA = 'ideogen_vm_backup_v1'
MEDIA = {'.mp4', '.mov', '.mkv', '.webm', '.m4a', '.mp3', '.wav', '.flac', '.aac', '.ogg'}
MODELS = {'.safetensors', '.pt', '.pth', '.onnx', '.ckpt'}
ROOT_NAMES = {'repo', 'home', 'model_cache'}


def now():
    return datetime.now(timezone.utc).isoformat()


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], stderr=subprocess.DEVNULL)


def classify(root, relative):
    p = PurePosixPath(relative); parts = set(p.parts); suffix = p.suffix.lower()
    if '.git' in parts: return 'CONFIG', 'REGENERABLE'
    if parts & {'.venv', 'node_modules'}: return 'BUILD_OUTPUT', 'REGENERABLE'
    if 'wav2vec2_checkpoints' in parts or suffix in MODELS or root == 'model_cache' or root == 'home' and relative.startswith('models/'):
        return 'MODEL_CACHE', 'REGENERABLE'
    if parts & {'__pycache__', '.pytest_cache', 'dist', 'build', 'dist-ssr'}: return 'BUILD_OUTPUT', 'REGENERABLE'
    if '.locks' in parts: return 'TEMP', 'REGENERABLE'
    if p.name.endswith(('-wal', '-shm')) or p.name.endswith(('.part', '.ytdl')): return 'TEMP', 'SHOULD_BACKUP'
    if suffix in {'.db', '.sqlite', '.sqlite3'}: return 'REGISTRY_DB', 'MUST_BACKUP'
    if relative.startswith('gold/'):
        return ('REFERENCE_DATASET', 'MUST_BACKUP') if not relative.startswith('gold/retention_planner_v1/') else ('EXPERIMENT_OUTPUT', 'SHOULD_BACKUP')
    if parts & {'objects', 'sha256'} and len(p.name) == 64: return 'ANALYSIS_ARTIFACT', 'MUST_BACKUP'
    if parts & {'quarantine', 'integrity_repairs', 'integrity_recovery_inputs'}: return 'CORRUPT' if 'quarantine' in parts else 'CANONICAL_METADATA', 'MUST_BACKUP'
    if 'dataset_registry' in parts or 'video_intelligence' in parts and root == 'home': return 'CANONICAL_METADATA', 'MUST_BACKUP'
    if root == 'repo' and (relative.startswith(('data/', 'examples/')) or p.name in {'package.json', 'package-lock.json'}): return 'CANONICAL_METADATA' if relative.startswith('data/') else 'CONFIG', 'MUST_BACKUP'
    if relative.startswith('graphify-out/'): return 'ANALYSIS_ARTIFACT', 'REGENERABLE'
    if suffix in MEDIA:
        return ('RENDER_OUTPUT', 'SHOULD_BACKUP') if parts & {'renders', 'rendered', 'routed_renders'} else ('RAW_MEDIA', 'MUST_BACKUP')
    if root == 'home' and relative.startswith('dataset_restore'): return 'DUPLICATE', 'SHOULD_BACKUP'
    if suffix in {'.json', '.jsonl', '.ass', '.srt', '.vtt', '.csv', '.npz', '.npy'}:
        category = 'SCHEMA' if 'schemas' in parts or p.name.endswith('.schema.json') else 'DOCUMENTATION' if relative.startswith('docs/') else 'ANALYSIS_ARTIFACT'
        return category, 'MUST_BACKUP'
    if relative.startswith('docs/') or suffix in {'.md', '.rst'}: return 'DOCUMENTATION', 'MUST_BACKUP'
    if suffix in {'.py', '.ts', '.tsx', '.js', '.jsx', '.mjs', '.css', '.html', '.sh', '.ps1', '.bat', '.toml', '.yml', '.yaml'}: return 'SOURCE_CODE', 'MUST_BACKUP'
    if '.env' in p.name or 'pairing' in p.name or suffix in {'.ini', '.cfg'} or p.name.startswith(('.gitignore', 'requirements')): return 'CONFIG', 'MUST_BACKUP'
    if suffix == '.log': return 'TEMP', 'SHOULD_BACKUP'
    if suffix in {'.tmp', '.pyc'} or p.name.startswith('tmp'): return 'TEMP', 'REGENERABLE'
    if relative.startswith('artifacts/'): return 'EXPERIMENT_OUTPUT', 'SHOULD_BACKUP'
    return 'UNKNOWN', 'SHOULD_BACKUP'


def scan(roots, repo, previous=None):
    """Hash stable files once per inode. No follows through symlinks, no writes."""
    tracked = set(git(repo, 'ls-files', '-z').decode().split('\0'))
    ignored = set(git(repo, 'ls-files', '--others', '--ignored', '--exclude-standard', '-z').decode().split('\0'))
    cached = {(r['root'], r['path']): r for r in (previous or {}).get('files', [])}
    rows = []; links = []; inodes = {}; totals = defaultdict(lambda: {'files': 0, 'bytes': 0, 'unique_inode_bytes': 0})
    for label, directory in roots.items():
        for base, dirs, files in os.walk(directory, followlinks=False):
            for name in list(dirs) + files:
                path = Path(base) / name
                if path.is_symlink():
                    links.append({'root': label, 'path': str(path.relative_to(directory)), 'target': os.readlink(path)})
            for name in files:
                path = Path(base) / name
                if path.is_symlink(): continue
                rel = path.relative_to(directory).as_posix()
                if rel.startswith('artifacts/portability_v1/'): continue
                category, priority = classify(label, rel)
                try:
                    st = path.stat(); inode = (st.st_dev, st.st_ino)
                    first = inode not in inodes
                    old = cached.get((label, rel), {})
                    reused = old.get('stable') and (old.get('size'), old.get('mtime_ns')) == (st.st_size, st.st_mtime_ns)
                    if first:
                        digest = old['sha256'] if reused else sha256_file(path)
                        after = path.stat()
                        inodes[inode] = (digest, (st.st_size, st.st_mtime_ns) == (after.st_size, after.st_mtime_ns))
                    digest, stable = inodes[inode]
                    row = {'root': label, 'path': rel, 'size': st.st_size, 'mtime_ns': st.st_mtime_ns,
                           'category': category, 'priority': priority, 'sha256': digest, 'stable': stable,
                           'hash_method': 'UNCHANGED_STAT_CACHE' if reused else 'FULL_SHA256',
                           'tracked': label == 'repo' and rel in tracked, 'ignored': label == 'repo' and rel in ignored}
                    if len(name) == 64 and path.parent.name == name[:2] and set(path.parts) & {'objects', 'sha256'}:
                        row['registered_sha256'] = name
                        row['integrity'] = 'VALID' if name == digest and st.st_size else 'ZERO_BYTE' if not st.st_size else 'HASH_MISMATCH'
                        if row['integrity'] != 'VALID': row['category'] = 'CORRUPT'
                    rows.append(row)
                    total = totals[row['category']]; total['files'] += 1; total['bytes'] += st.st_size
                    if first: total['unique_inode_bytes'] += st.st_size
                except OSError as exc:
                    rows.append({'root': label, 'path': rel, 'category': category, 'priority': priority, 'error': type(exc).__name__})
    by_hash = defaultdict(list)
    for row in rows:
        if row.get('stable') and row['size']: by_hash[row['sha256']].append(row)
    return {'schema_version': 'ideogen_storage_inventory_v1', 'created_at': now(), 'roots': {k: str(v) for k, v in roots.items()},
            'categories': dict(totals), 'files': rows, 'symlinks': links,
            'duplicate_groups': [{'sha256': h, 'size': group[0]['size'], 'paths': [f"{r['root']}/{r['path']}" for r in group]}
                                 for h, group in by_hash.items() if len(group) > 1],
            'largest_100': sorted((r for r in rows if 'size' in r), key=lambda r: r['size'], reverse=True)[:100],
            'zero_byte_files': [f"{r['root']}/{r['path']}" for r in rows if r.get('size') == 0],
            'stale_temps': [f"{r['root']}/{r['path']}" for r in rows if r['category'] == 'TEMP' and time.time_ns() - r.get('mtime_ns', time.time_ns()) > 7 * 86400 * 10**9],
            'git': {'head': git(repo, 'rev-parse', 'HEAD').decode().strip(), 'status': git(repo, 'status', '--porcelain=v1', '--untracked-files=all').decode().splitlines()}}


def readonly_db(path):
    connection = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True, timeout=30)
    connection.execute('PRAGMA query_only=ON')
    return connection


def database_snapshot(source, destination):
    """SQLite online backup includes committed WAL pages without pausing producers."""
    with readonly_db(source) as incoming, sqlite3.connect(destination) as output:
        incoming.backup(output, pages=256, sleep=0.01)
        if output.execute('PRAGMA integrity_check').fetchone()[0] != 'ok': raise ValueError('SQLite backup integrity failed')


def collection_summary(db_path):
    result = []
    with readonly_db(db_path) as db:
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'analysis_collections_v1' not in tables: return []
        for (document,) in db.execute('SELECT document FROM analysis_collections_v1'):
            c = json.loads(document)
            items = [json.loads(r[0]) for r in db.execute('SELECT document FROM analysis_collection_items_v1 WHERE collection_id=?', (c['collection_id'],))]
            result.append({'collection_id': c['collection_id'], 'name': c.get('name'), 'status': c['status'],
                           'items': len(items), 'sources': sum(r['role'] == 'source' for r in items),
                           'downloaded': sum(bool(r.get('media')) for r in items), 'analyzed': sum(bool(r.get('analysis')) for r in items),
                           'match_verdicts': dict(Counter((r.get('match') or {}).get('verdict', 'WAITING') for r in items))})
    return result


def cleanup_plan(inventory):
    rows = []
    for row in inventory['files']:
        if 'size' not in row: continue
        category = row['category']
        parts = set(PurePosixPath(row['path']).parts)
        safe = category == 'BUILD_OUTPUT' and bool(parts & {'__pycache__', '.pytest_cache'}) and not parts & {'.venv', 'node_modules'}
        # Installed environments and deployed dist may still serve the running product.
        group = 'SAFE_NOW' if safe else 'REVIEW_FIRST' if category in {'BUILD_OUTPUT', 'TEMP', 'DUPLICATE', 'MODEL_CACHE', 'EXPERIMENT_OUTPUT', 'RENDER_OUTPUT'} else 'KEEP'
        rows.append({k: row[k] for k in ('root', 'path', 'size', 'category')} | {
            'group': group, 'reason': 'Rebuildable dependency/build output' if group == 'SAFE_NOW' else 'Preserve evidence; verify use and backup before cleanup',
            'safe_to_delete': group == 'SAFE_NOW' and safe,
            'regenerable_from': 'Pinned dependencies and source code' if safe else None, 'confidence': 'high' if safe else 'review_required'})
    return {'schema_version': 'cleanup_candidates_v1', 'automatic_deletion': False, 'candidates': rows,
            'totals': {g: {'files': sum(r['group'] == g for r in rows), 'bytes': sum(r['size'] for r in rows if r['group'] == g)} for g in ('SAFE_NOW', 'REVIEW_FIRST', 'KEEP')}}


def import_gold(repo, registry_root):
    """Archive exact evidence; does not assert approval or create an active campaign."""
    from ..video_intelligence.automated.assets import Assets
    registry = DatasetRegistry(registry_root); assets = Assets(registry)
    datasets = []
    for name in ('Antonv1', 'Boxerv1', 'Lacyv1'):
        files = []
        candidates = list((repo / 'gold' / name).rglob('*'))
        for directory in ('reference_reverse_engineering_v1', 'reference_visual_grammar_v1', 'editor_brain_v2_1'):
            candidates += [p for p in (repo / 'artifacts' / directory).rglob('*') if name[:-2].lower() in p.name.lower() and p.suffix in {'.json', '.md'}]
        for path in sorted(set(candidates)):
            if not path.is_file() or path.is_symlink() or '__pycache__' in path.parts: continue
            rel = path.relative_to(repo).as_posix()
            if path.suffix.lower() in MEDIA and not any(part in {'source', 'manual', 'submagic'} for part in path.parts): continue
            if not path.stat().st_size: continue
            kind = 'gold_source' if '/source/' in rel else 'gold_reference' if '/manual/' in rel or '/submagic/' in rel else 'gold_evidence'
            ref = assets.put(path, kind)
            files.append({'original_path': rel, 'role': kind, 'size': path.stat().st_size, 'artifact_ref': ref})
        datasets.append({'dataset_id': name, 'usage': ['REFERENCE', 'REGRESSION'], 'human_approval_inferred': False,
                         'evidence_classification': 'Preserved verbatim; pairing and review eligibility remain authoritative', 'assets': files})
    index = {'schema_version': 'reference_dataset_archive_v1', 'datasets': datasets,
             'does_not_modify_collections_or_reviews': True,
             'native_review_and_learning_records': ['human_labels_v1.jsonl', 'human_edits_v1.jsonl', 'preferences_v1.jsonl', 'performance_v1.jsonl'],
             'historical_pair_import_manifest': 'artifacts/automated_analyzer_v1/gold_import_manifest.json'}
    target = registry.root / 'reference_datasets' / 'gold_v1.json'
    atomic_json(target, index)
    return index


def recovery_toolkit(destination):
    """Ship these same restore routines: HEAD does not yet contain dirty/untracked code."""
    package = Path(__file__).resolve().parents[1]
    with zipfile.ZipFile(destination, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('__main__.py', 'import sys\nif len(sys.argv)>1 and sys.argv[1]=="backup-v2":\n sys.argv.pop(1)\n from ideogen_pipeline.dataset_factory.backup_v2 import main\nelse:\n if len(sys.argv)<2 or sys.argv[1] not in {"restore","check"}: raise SystemExit("Use restore, check or backup-v2")\n from ideogen_pipeline.dataset_factory.portability import main\nmain()\n')
        for directory in ('', 'dataset_factory/', 'video_intelligence/', 'video_intelligence/automated/'):
            archive.writestr('ideogen_pipeline/' + directory + '__init__.py', '')
        for relative in ('config.py', 'file_hash.py', 'dataset_factory/backup_v2.py', 'dataset_factory/portability.py', 'dataset_factory/object_store.py', 'dataset_factory/registry.py',
                         'dataset_factory/contracts.py', 'dataset_factory/calibration_contracts.py', 'dataset_factory/media_knowledge_contracts.py', 'video_intelligence/automated/integrity.py'):
            archive.write(package / relative, 'ideogen_pipeline/' + relative)


def capture_dependencies(registry, captured_registry, db_path, output, entries):
    """Close the frozen DB's references even when live analysis outpaces inventory."""
    available = {e['sha256'] for e in entries if not e.get('integrity_issue')}
    needed = reference_hashes(captured_registry, db_path) - available
    if not needed: return []
    locators = defaultdict(list)
    index = registry / 'local_cache_index_v1.jsonl'
    if index.is_file():
        with index.open() as stream:
            acquire_file_lock(stream, shared=True)
            for line in stream:
                if line.strip():
                    try:
                        row = json.loads(line); digest = row['uri'].rsplit(':', 1)[-1]
                        artifact_key(digest); locators[digest].append(Path(row['local_path']))
                    except (ValueError, TypeError, KeyError, AttributeError):
                        continue  # Disposable locators cannot invalidate canonical evidence.
    store = LocalObjectStore(output / 'dependency_objects')
    missing = []
    for digest in sorted(needed):
        candidates = [registry / 'objects' / digest[:2] / digest] + locators[digest]
        candidate = None
        for path in candidates:
            try:
                if path.is_file() and path.stat().st_size and sha256_file(path) == digest:
                    candidate = path; break
            except OSError: continue
        if candidate is None:
            missing.append({'problem': 'MISSING_REFERENCED_OBJECT', 'sha256': digest}); continue
        key = artifact_key(digest); store.put_if_absent(key, candidate, digest)
        local = store._path(key)
        relative = 'data/dataset_registry/ideogen_dataset/objects/' + digest[:2] + '/' + digest
        if any(e['root'] == 'repo' and e['path'] == relative for e in entries):
            relative = '.migration/recovered_dependencies/' + digest
        entries.append({'root': 'repo', 'path': relative,
                        'category': 'ANALYSIS_ARTIFACT', 'priority': 'MUST_BACKUP', 'sha256': digest, 'size': local.stat().st_size,
                        'local_path': str(local), 'storage_key': key, 'mode': 0o600, 'provenance': 'verified_snapshot_dependency_closure'})
    return missing


def prepare(inventory, output, *, bundle=True):
    """Freeze small files/DBs; immutable large inputs stay hash-bound until export."""
    output = Path(output).resolve()
    roots = {k: Path(v).resolve() for k, v in inventory['roots'].items()}
    if any(output.is_relative_to(root) for root in roots.values()): raise ValueError('Snapshot must be outside inventoried roots')
    output.mkdir(parents=True, exist_ok=False); output.chmod(0o700)
    entries = []; problems = []
    for row in inventory['files']:
        if row['priority'] not in {'MUST_BACKUP', 'SHOULD_BACKUP'} or '.git' in PurePosixPath(row['path']).parts: continue
        if row['path'].endswith(('-wal', '-shm')): continue
        if row['path'].endswith('local_cache_index_v1.jsonl'): continue
        source = roots[row['root']] / row['path']; target = output / 'files' / row['root'] / row['path']
        if not source.is_file(): problems.append({'path': str(source), 'problem': 'MISSING'}); continue
        entry = {k: row[k] for k in ('root', 'path', 'category', 'priority')}
        entry['mode'] = source.stat().st_mode & 0o777
        try:
            if row['category'] in {'REGISTRY_DB', 'TEMP'} or source.stat().st_size < 8 * 1024**2:
                target.parent.mkdir(parents=True, exist_ok=True)
                if row['category'] == 'REGISTRY_DB':
                    try: database_snapshot(source, target)
                    except sqlite3.Error:
                        shutil.copyfile(source, target)
                        entry['integrity_issue'] = 'SQLITE_INVALID'
                        problems.append({'root': row['root'], 'path': row['path'], 'problem': 'SQLITE_INVALID; raw bytes preserved'})
                else:
                    with source.open('rb') as incoming, target.open('xb') as outgoing:
                        acquire_file_lock(incoming, shared=True)
                        remaining = os.fstat(incoming.fileno()).st_size
                        while remaining:
                            chunk = incoming.read(min(remaining, 1024**2))
                            if not chunk: raise ValueError('File truncated during snapshot')
                            outgoing.write(chunk); remaining -= len(chunk)
                        outgoing.flush(); os.fsync(outgoing.fileno())
                    try:
                        if source.suffix == '.jsonl':
                            raw = target.read_bytes()
                            if raw and not raw.endswith(b'\n'): raise ValueError('Incomplete JSONL record')
                            for line in raw.splitlines():
                                if line.strip(): json.loads(line)
                        if source.suffix == '.json': json.loads(target.read_text())
                    except (ValueError, UnicodeError):
                        entry['integrity_issue'] = 'PARSE_FAILED'
                        problems.append({'root': row['root'], 'path': row['path'], 'problem': 'PARSE_FAILED; raw bytes preserved'})
                target.chmod(0o600); path = target
            else:
                if not row.get('stable'): raise ValueError('Unstable inventory input')
                path = source
            digest = sha256_file(path) if path == target else row['sha256']
            entry.update(sha256=digest, size=path.stat().st_size, local_path=str(path), storage_key=artifact_key(digest))
            if row.get('integrity') not in {None, 'VALID'}:
                problems.append({'root': row['root'], 'path': row['path'], 'problem': row['integrity'], 'expected_sha256': row['registered_sha256']})
                entry['integrity_issue'] = row['integrity']
            entries.append(entry)
        except (OSError, ValueError, sqlite3.Error) as exc:
            problems.append({'root': row['root'], 'path': row['path'], 'problem': str(exc)[:180]})
    if bundle:
        target = output / 'git.bundle'
        # History contains compressed media; don't spend analysis CPU recompressing it.
        subprocess.run(['git', '-C', str(roots['repo']), '-c', 'pack.window=0', '-c', 'pack.compression=0',
                        '-c', 'pack.threads=1', 'bundle', 'create', str(target), '--all'], check=True, capture_output=True)
        target.chmod(0o600); digest = sha256_file(target)
        entries.append({'root': 'repo', 'path': '.migration/git.bundle', 'category': 'SOURCE_CODE', 'priority': 'MUST_BACKUP',
                        'sha256': digest, 'size': target.stat().st_size, 'local_path': str(target), 'storage_key': artifact_key(digest)})
    runtime = {'python': sys.version, 'captured_at': now(), 'commands': {}}
    for name, command in {'pip_freeze': [sys.executable, '-m', 'pip', 'freeze'],
                          'node': ['node', '--version'], 'ffmpeg': ['ffmpeg', '-version'],
                          'system_packages': ['dpkg-query', '-W'], 'fonts': ['fc-list']}.items():
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=30)
            runtime['commands'][name] = {'returncode': result.returncode, 'output': result.stdout}
        except (OSError, subprocess.TimeoutExpired) as exc:
            runtime['commands'][name] = {'unavailable': type(exc).__name__}
    target = output / 'runtime.json'; atomic_json(target, runtime); target.chmod(0o600)
    digest = sha256_file(target)
    entries.append({'root': 'repo', 'path': '.migration/runtime.json', 'category': 'CONFIG', 'priority': 'MUST_BACKUP',
                    'sha256': digest, 'size': target.stat().st_size, 'local_path': str(target), 'storage_key': artifact_key(digest)})
    target = output / 'recovery.pyz'; recovery_toolkit(target); target.chmod(0o600); digest = sha256_file(target)
    entries.append({'root': 'repo', 'path': '.migration/recovery.pyz', 'category': 'SOURCE_CODE', 'priority': 'MUST_BACKUP',
                    'sha256': digest, 'size': target.stat().st_size, 'local_path': str(target), 'storage_key': artifact_key(digest)})
    home_db = next((e['local_path'] for e in entries if e['root'] == 'home' and e['path'] == 'db.sqlite3'), None)
    captured_registry = output / 'files/repo/data/dataset_registry/ideogen_dataset'
    if home_db:
        problems.extend(capture_dependencies(roots['repo'] / 'data/dataset_registry/ideogen_dataset',
                                             captured_registry, Path(home_db), output, entries))
    manifest = {'schema_version': SCHEMA, 'created_at': now(), 'git': inventory['git'], 'roots': inventory['roots'],
                'entries': entries, 'symlinks': inventory.get('symlinks', []), 'problems': problems,
                'collections': collection_summary(home_db) if home_db else [],
                'snapshot_consistency': 'SQLite transactional; JSONL per-file locked. No cross-DB/filesystem transaction; final delta required after acquisition settles.',
                'remote_backup_verified': False, 'private_backup_contains_credentials': True}
    manifest['snapshot_id'] = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    atomic_json(output / 'manifest.json', manifest)
    return manifest


def validate_manifest(manifest):
    body = {k: v for k, v in manifest.items() if k != 'snapshot_id'}
    if manifest.get('schema_version') != SCHEMA or hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() != manifest.get('snapshot_id'):
        raise ValueError('Backup manifest integrity failed')
    seen = set()
    for row in manifest['entries']:
        rel = PurePosixPath(row['path'])
        if row['root'] not in ROOT_NAMES or rel.is_absolute() or '..' in rel.parts or '\\' in row['path']:
            raise ValueError('Unsafe restore path')
        identity = (row['root'], row['path'])
        if identity in seen: raise ValueError('Duplicate restore path')
        seen.add(identity)
        if row['storage_key'] != artifact_key(row['sha256']): raise ValueError('Invalid object key')


def transfer(manifest_path, store, *, dry_run=False, progress=None):
    manifest_path = Path(manifest_path); manifest = json.loads(manifest_path.read_text()); validate_manifest(manifest)
    unique = {r['sha256']: r for r in manifest['entries']}; existing = []; needed = []
    for row in unique.values():
        (existing if store.exists(row['storage_key']) else needed).append(row)
    result = {'snapshot_id': manifest['snapshot_id'], 'objects': len(unique), 'already_present': len(existing),
              'objects_to_upload': len(needed), 'bytes_to_upload': sum(r['size'] for r in needed),
              'total_unique_bytes': sum(r['size'] for r in unique.values()), 'dry_run': dry_run,
              'existing_content_verified': False, 'integrity_problems': len(manifest['problems'])}
    if dry_run: return result
    counts = {'uploaded_objects': 0, 'reused_objects': 0, 'uploaded_bytes': 0, 'reused_bytes': 0}
    for row in unique.values():
        uploaded = store.put_if_absent(row['storage_key'], Path(row['local_path']), row['sha256'])
        prefix = 'uploaded' if uploaded else 'reused'
        counts[prefix + '_objects'] += 1; counts[prefix + '_bytes'] += row['size']
        if progress: progress('UPLOADING', counts)
    if progress: progress('VERIFYING_REMOTE', counts)
    toolkit = next((r for r in manifest['entries'] if r['path'] == '.migration/recovery.pyz'), None)
    if toolkit:
        store.put_if_absent(f"vm-snapshots/{manifest['snapshot_id']}/recovery.pyz", Path(toolkit['local_path']), toolkit['sha256'])
    # Publish last: an interrupted transfer cannot look like a completed backup.
    store.put_if_absent(f"vm-snapshots/{manifest['snapshot_id']}/manifest.json", manifest_path, sha256_file(manifest_path))
    result.update(existing_content_verified=True, transfer_complete=True,
                  restore_ready=not manifest['problems'], requires_restore_test=True)
    result.update(counts)
    return result


def restore(manifest_path, store, output):
    manifest = json.loads(Path(manifest_path).read_text()); validate_manifest(manifest)
    output = Path(output).resolve(); output.mkdir(parents=True, exist_ok=False); output.chmod(0o700)
    for row in manifest['entries']:
        target = output / row['root'] / row['path']
        store.download(row['storage_key'], target, row['sha256'])
        target.chmod(row.get('mode', 0o600) & 0o777)
        if target.stat().st_size != row['size']: raise ValueError('Restored size mismatch')
        if row['category'] == 'REGISTRY_DB' and not row.get('integrity_issue'):
            with readonly_db(target) as db:
                if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok': raise ValueError('Restored database invalid')
        if target.suffix in {'.json', '.jsonl'} and not row.get('integrity_issue'):
            for value in target.read_text().splitlines() if target.suffix == '.jsonl' else [target.read_text()]:
                if value.strip(): json.loads(value)
    atomic_json(output / 'manifest.json', manifest)
    result = check_restored(output)
    registry = output / 'repo/data/dataset_registry/ideogen_dataset'
    if registry.exists():
        expected = reference_hashes(registry, output / 'home/db.sqlite3')
        with (registry / 'local_cache_index_v1.jsonl').open('w') as stream:
            for row in manifest['entries']:
                if row['sha256'] in expected:
                    path = output / row['root'] / row['path']
                    stream.write(json.dumps({'uri': 'artifact:sha256:' + row['sha256'], 'local_path': str(path.resolve())}) + '\n')
        (registry / 'local_cache_index_v1.jsonl').chmod(0o600)
    return result


def reference_hashes(registry, db_path):
    hashes = set()
    def collect(text): hashes.update(re.findall(r'artifact:sha256:([a-f0-9]{64})', text))
    if registry.exists():
        for path in list(registry.glob('*.jsonl')) + list((registry / 'reference_datasets').glob('*.json')):
            if path.name != 'local_cache_index_v1.jsonl': collect(path.read_text())
    if db_path.is_file():
        with readonly_db(db_path) as db:
            if db.execute("SELECT name FROM sqlite_master WHERE name='analysis_collection_items_v1'").fetchone():
                for row in db.execute('SELECT document FROM analysis_collection_items_v1'): collect(row[0])
    return hashes


def check_restored(output):
    output = Path(output); manifest = json.loads((output / 'manifest.json').read_text()); validate_manifest(manifest)
    failures = []
    for row in manifest['entries']:
        path = output / row['root'] / row['path']
        if not path.is_file() or path.stat().st_size != row['size'] or sha256_file(path) != row['sha256']:
            failures.append(f"{row['root']}/{row['path']}")
    registry = output / 'repo/data/dataset_registry/ideogen_dataset'
    registry_errors = []
    for name, _, contract in COLLECTIONS.values():
        path = registry / name
        if not path.is_file(): continue
        try:
            for line in path.read_text().splitlines():
                if line.strip(): contract.from_dict(json.loads(line))
        except (ValueError, TypeError, KeyError) as exc:
            registry_errors.append({'file': name, 'error': type(exc).__name__})
    available = {row['sha256'] for row in manifest['entries'] if not row.get('integrity_issue')}
    missing = sorted(reference_hashes(registry, output / 'home/db.sqlite3') - available)
    gold = registry / 'reference_datasets/gold_v1.json'
    if gold.exists():
        for dataset in json.loads(gold.read_text())['datasets']:
            for asset in dataset['assets']:
                digest = asset['artifact_ref']['sha256']; p = registry / 'objects' / digest[:2] / digest
                if not p.is_file() or sha256_file(p) != digest: failures.append('Gold object missing: ' + digest)
    return {'hash_failures': failures, 'registry_errors': registry_errors, 'missing_referenced_hashes': missing, 'captured_integrity_problems': manifest['problems'],
            'restored_entries': len(manifest['entries']), 'collections': collection_summary(output / 'home/db.sqlite3') if (output / 'home/db.sqlite3').exists() else [],
            'restore_verified': not failures and not registry_errors and not missing and not manifest['problems'], 'services_started': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path.cwd()); parser.add_argument('--home', type=Path, default=Path('/data/ideogen'))
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('inventory'); p.add_argument('--output', type=Path, required=True); p.add_argument('--model-cache', type=Path); p.add_argument('--previous', type=Path)
    p = sub.add_parser('import-gold'); p.add_argument('--registry', type=Path)
    p = sub.add_parser('prepare'); p.add_argument('--inventory', type=Path, required=True); p.add_argument('--output', type=Path, required=True)
    for name in ('transfer', 'restore'):
        p = sub.add_parser(name); p.add_argument('--manifest', type=Path, required=True); p.add_argument('--backend', choices=('local', 'azure'), required=True); p.add_argument('--store-root', type=Path)
        if name == 'transfer': p.add_argument('--dry-run', action='store_true')
        else: p.add_argument('--output', type=Path, required=True)
    p = sub.add_parser('check'); p.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == 'inventory':
        roots = {'repo': args.repo.resolve(), 'home': args.home.resolve()}
        if args.model_cache: roots['model_cache'] = args.model_cache.resolve()
        result = scan(roots, args.repo, json.loads(args.previous.read_text()) if args.previous else None); atomic_json(args.output, result)
        atomic_json(args.output.with_name('cleanup_candidates.json'), cleanup_plan(result))
        result = {'categories': result['categories'], 'files': len(result['files']), 'duplicate_groups': len(result['duplicate_groups']), 'zero_bytes': len(result['zero_byte_files'])}
    elif args.command == 'import-gold':
        result = import_gold(args.repo.resolve(), args.registry or args.repo / 'data/dataset_registry/ideogen_dataset')
        result = {'datasets': [{'name': d['dataset_id'], 'assets': len(d['assets'])} for d in result['datasets']]}
    elif args.command == 'prepare':
        manifest = prepare(json.loads(args.inventory.read_text()), args.output)
        result = {'manifest': str(args.output / 'manifest.json'), 'entries': len(manifest['entries']), 'problems': len(manifest['problems']), 'snapshot_id': manifest['snapshot_id']}
    elif args.command == 'check': result = check_restored(args.output)
    else:
        if args.backend == 'local' and not args.store_root: parser.error('--store-root required for local backend')
        store = AzureBlobObjectStore.from_environment() if args.backend == 'azure' else LocalObjectStore(args.store_root)
        result = transfer(args.manifest, store, dry_run=args.dry_run) if args.command == 'transfer' else restore(args.manifest, store, args.output)
    print(json.dumps(result, indent=2))
    if result.get('hash_failures') or result.get('restore_verified') is False: raise SystemExit(2)


if __name__ == '__main__': main()
