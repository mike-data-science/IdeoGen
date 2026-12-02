"""One backup coordinator over portability snapshots and the existing ObjectStore.

No collection/analysis writes. Run journals live in the existing backups home;
snapshot staging stays outside the inventoried roots. Cloud credentials remain
owned by DefaultAzureCredential, not by this service or its API projections.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, timezone
from ideogen_pipeline.file_locks import acquire_file_lock
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from uuid import uuid4

from .. import config
from . import portability as portable
from .object_store import AzureBlobObjectStore, LocalObjectStore, artifact_key, azure_configuration
from .registry import COLLECTIONS, sha256_file
from ..video_intelligence.automated.integrity import atomic_json

ACTIVE = {'CREATING_SNAPSHOT', 'VALIDATING', 'UPLOADING', 'VERIFYING_REMOTE', 'VERIFYING_RESTORE'}
DERIVED = {'asr_v1', 'transcript_v1', 'diarize_v1', 'events_v1', 'audio_intelligence_v1', 'source_signature_v1',
           'final_observations_v1', 'visual_editing_grammar_v1', 'reference_dna_v1', 'reference_timeline_v1', 'reverse_edit_analysis_v1'}
MAX_RESTORE_BYTES = 128 * 1024**2


def now(): return datetime.now(timezone.utc).isoformat()


def encoded(value): return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()


def reidentify(manifest):
    manifest.pop('snapshot_id', None)
    manifest['snapshot_id'] = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    portable.validate_manifest(manifest)
    return manifest


def safe_error(error):
    # SDK exceptions may contain signed URLs, headers or environment credentials.
    return {'code': type(error).__name__, 'message': 'Backup operation failed. Check authentication, available storage and snapshot integrity.'}


def facts(manifest, downloaded=None):
    """Recorded artifact kinds + derivation inputs, not an inference from filenames."""
    available = {r['sha256'] for r in manifest['entries'] if not r.get('integrity_issue') and r['size'] > 0}
    db_entry = next((r for r in manifest['entries'] if (r['root'], r['path']) == ('home', 'db.sqlite3')), None)
    kinds = {}; derivable = {}; jobs = {}
    if not db_entry: return kinds, derivable, jobs
    path = (downloaded or {}).get(('home', 'db.sqlite3'), Path(db_entry['local_path']))
    with portable.readonly_db(path) as db:
        if not db.execute("SELECT name FROM sqlite_master WHERE name='analysis_collection_items_v1'").fetchone(): return kinds, derivable, jobs
        for (document,) in db.execute('SELECT document FROM analysis_collection_items_v1'):
            item = json.loads(document); media = item.get('media') or {}; media_hash = media.get('sha256') if isinstance(media, dict) else None
            def walk(value):
                if isinstance(value, dict):
                    digest = value.get('sha256'); kind = value.get('kind')
                    if digest and kind:
                        kinds[digest] = kind
                        if kind in DERIVED and media_hash in available and (item.get('analysis') or kind in {'asr_v1','transcript_v1','diarize_v1','events_v1'} and item.get('analysis_job_id')):
                            derivable[digest] = {'kind': kind, 'input_sha256': media_hash, 'method': 'recorded_analyzer_artifact_with_retained_media'}
                    for child in value.values(): walk(child)
                elif isinstance(value, list):
                    for child in value: walk(child)
            walk(item.get('artifact_refs', {}))
            for key, value in item.items():
                if 'job' in key and isinstance(value, str) and media_hash in available: jobs[value] = {'input_sha256':media_hash}
        if db.execute("SELECT name FROM sqlite_master WHERE name='jobs'").fetchone():
            for job_id, evidence in jobs.items():
                row = db.execute('SELECT settings_json,source_provenance_json FROM jobs WHERE id=?',(job_id,)).fetchone()
                if row:
                    for key,text in zip(('settings_in_db','provenance_in_db'),row):
                        try:evidence[key] = text is not None and json.loads(text) is not None
                        except (ValueError,TypeError):evidence[key] = False
    return kinds, derivable, jobs


def prepare_payload(original):
    """Preserve native metadata; omit invalid bytes and declare recoverable gaps."""
    portable.validate_manifest(original); manifest = deepcopy(original)
    if original.get('backup_policy_version') == 'backup_payload_v2': return manifest
    kinds, derivable, jobs = facts(original)
    entries = []; exclusions = []; pending = []; fatal = []
    for row in manifest['entries']:
        path = Path(row['path']); parts = set(path.parts)
        if path.name.endswith(('.part', '.ytdl', '-wal', '-shm', '.lock')) or '.locks' in parts:
            pending.append({'root': row['root'], 'path': row['path'], 'size': row['size'], 'reason': 'IN_PROGRESS_OR_COORDINATION_FILE'}); continue
        expected = path.name if len(path.name) == 64 and path.parent.name == path.name[:2] and parts & {'objects', 'sha256'} else row['sha256']
        invalid = row.get('integrity_issue') or row['category'] == 'CORRUPT' or expected != row['sha256']
        if not row['size'] and (parts & {'objects', 'sha256'} or row['category'] in {'RAW_MEDIA', 'REFERENCE_DATASET'}): invalid = 'ZERO_BYTE'
        if not invalid:
            entries.append(row); continue
        evidence = derivable.get(expected)
        if evidence is None and 'analysis_work' in parts:
            evidence = {'kind': 'stage_work_cache', 'method': 'non_authoritative_work_copy'}
        if evidence is None and row['root'] == 'home' and len(path.parts) > 2 and path.parts[0] == 'jobs' and path.parts[1] in jobs:
            recorded = jobs[path.parts[1]]
            if path.name in {'asr.json','diarize.json','curves.json','ingest.json','events.json','scenes.json','source_analysis.json','audio16k.wav'}:
                evidence = {'kind':'stage_checkpoint',**recorded,'method':'recorded_job_with_retained_media'}
            if path.name == 'settings.json' and recorded.get('settings_in_db') or path.name == 'source_provenance.json' and recorded.get('provenance_in_db'):
                evidence = {'kind':'duplicate_job_metadata',**recorded,'method':'original_payload_retained_in_sqlite'}
            if path.name == 'clipping_timing_v1.json': evidence = {'kind':'optional_diagnostic','method':'empty_non_authoritative_timing_copy','irrecoverable':True}
        if evidence is None and row['root']=='home' and path.parts[0]=='llm-cache':
            evidence = {'kind':'model_memoization_cache','method':'non_authoritative_cache'}
        if evidence is None and row['root']=='repo' and path.parts[:2]==('artifacts','backup_v2') and path.suffix in {'.json','.txt','.log'}:
            evidence = {'kind':'backup_audit_report','method':'non_authoritative_backup_diagnostic','irrecoverable':True}
        if 'quarantine' in parts: evidence = {'kind': 'corruption_diagnostic', 'method': 'invalid_bytes_are_not_canonical_evidence'}
        item = {'root': row['root'], 'path': row['path'], 'expected_sha256': expected, 'status': 'CORRUPT',
                'classification': 'OPTIONAL' if evidence and evidence.get('irrecoverable') else 'REGENERABLE' if evidence else 'CANONICAL', 'evidence': evidence}
        exclusions.append(item)
        if not evidence: fatal.append(item)
    for problem in original.get('problems', []):
        if problem.get('problem') != 'MISSING_REFERENCED_OBJECT': continue
        digest = problem['sha256']; evidence = derivable.get(digest)
        item = {'expected_sha256': digest, 'status': 'MISSING', 'classification': 'REGENERABLE' if evidence else 'CANONICAL', 'evidence': evidence}
        exclusions.append(item)
        if not evidence: fatal.append(item)
    # Non-artifact failures, such as a missing DB/config, are never silently waived.
    known = {(e.get('root'), e.get('path')) for e in exclusions}
    for problem in original.get('problems', []):
        if problem.get('problem') != 'MISSING_REFERENCED_OBJECT' and (problem.get('root'), problem.get('path')) not in known:
            fatal.append(problem)
    manifest.update(entries=entries, exclusions=exclusions, pending=pending, problems=fatal,
                    backup_policy_version='backup_payload_v2', input_snapshot_id=original['snapshot_id'])
    reidentify(manifest)
    return manifest


def plan(manifest, store=None):
    portable.validate_manifest(manifest)
    unique = {r['sha256']: r for r in manifest['entries']}; existing = []; missing = []
    if store is not None:
        remote_keys = set(store.list_keys('artifacts/sha256/'))
        for row in unique.values(): (existing if row['storage_key'] in remote_keys else missing).append(row)
    return {'snapshot_id': manifest['snapshot_id'], 'object_count': len(unique), 'total_bytes': sum(r['size'] for r in unique.values()),
            'already_remote': len(existing) if store is not None else None, 'missing_remote': len(missing) if store is not None else None,
            'bytes_to_upload': sum(r['size'] for r in missing) if store is not None else None,
            'reused_bytes': sum(r['size'] for r in existing) if store is not None else None,
            'database_count': sum(r['category'] == 'REGISTRY_DB' for r in manifest['entries']),
            'registry_count': sum(r['path'].endswith('.jsonl') and 'dataset_registry' in r['path'] for r in manifest['entries']),
            'excluded_count': len(manifest.get('exclusions', [])), 'excluded_hash_count': len({r['expected_sha256'] for r in manifest.get('exclusions', [])}),
            'pending_count': len(manifest.get('pending', [])), 'fatal_count': len(manifest['problems']), 'ready': not manifest['problems']}


def validate_references(output, manifest):
    output = Path(output)
    recorded = portable.reference_hashes(output / 'repo/data/dataset_registry/ideogen_dataset', output / 'home/db.sqlite3')
    available = {r['sha256'] for r in manifest['entries']}
    excluded = {r['expected_sha256'] for r in manifest.get('exclusions', []) if r.get('classification') == 'REGENERABLE'}
    if recorded - available - excluded: raise ValueError('Canonical reference absent from backup')
    return {'status': 'RESOLVED_OR_EXPLICIT_REGENERATION', 'referenced': len(recorded), 'declared_regeneration': len(recorded & excluded)}


def bounded_restore(store, manifest, output, budget=MAX_RESTORE_BYTES):
    """Restore real metadata and a Gold pair, not the complete media library."""
    output = Path(output); output.mkdir(parents=True, exist_ok=False); output.chmod(0o700)
    remote = store.read_bytes(f"vm-snapshots/{manifest['snapshot_id']}/manifest.json")
    if hashlib.sha256(remote).hexdigest() != hashlib.sha256(encoded(manifest)).hexdigest():
        raise ValueError('Remote manifest differs')
    portable.validate_manifest(json.loads(remote))
    rows = manifest['entries']; by_hash = {r['sha256']: r for r in rows}; downloaded = {}; used = 0
    def fetch(row):
        nonlocal used
        identity = row['root'], row['path']
        if identity in downloaded: return downloaded[identity]
        if used + row['size'] > budget: raise ValueError('Bounded restore budget insufficient')
        path = output / row['root'] / row['path']; store.download(row['storage_key'], path, row['sha256']); path.chmod(0o600)
        if path.stat().st_size != row['size']: raise ValueError('Restored size differs')
        downloaded[identity] = path; used += row['size']; return path
    primary = next((r for r in rows if (r['root'], r['path']) == ('home', 'db.sqlite3')), None)
    if primary is None: raise ValueError('Primary database absent')
    database = fetch(primary)
    with portable.readonly_db(database) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok': raise ValueError('SQLite integrity failed')
    registry_prefix = 'data/dataset_registry/ideogen_dataset/'
    for row in rows:
        if row['root'] == 'repo' and row['path'].startswith(registry_prefix) and '/' not in row['path'][len(registry_prefix):] and row['path'].endswith('.jsonl'):
            path = fetch(row); definition = next((c for c in COLLECTIONS.values() if c[0] == path.name), None)
            for line in path.read_text().splitlines():
                if line.strip():
                    value = json.loads(line)
                    if definition: definition[2].from_dict(value)
    gold_row = next((r for r in rows if r['path'] == registry_prefix + 'reference_datasets/gold_v1.json'), None)
    gold_pair = None
    if gold_row:
        archive = json.loads(fetch(gold_row).read_text()); choices = []
        for dataset in archive['datasets']:
            sources = [a for a in dataset['assets'] if a.get('role') == 'gold_source']
            refs = [a for a in dataset['assets'] if a.get('role') == 'gold_reference' and '/manual/' in a.get('original_path', '')]
            for source in sources:
                for ref in refs:
                    hashes = (source['artifact_ref']['sha256'], ref['artifact_ref']['sha256'])
                    if all(h in by_hash for h in hashes): choices.append((sum(by_hash[h]['size'] for h in hashes), dataset['dataset_id'], hashes))
        if not choices: raise ValueError('Gold source/reference pair unavailable')
        _, dataset, hashes = min(choices)
        for digest in hashes: fetch(by_hash[digest])
        gold_pair = {'dataset': dataset, 'sha256': hashes, 'status': 'HASH_AND_ARCHIVE_BINDING_VERIFIED'}
    references = validate_references(output, manifest)
    kinds, _, _ = facts(manifest, downloaded)
    evidence_samples = {}
    for wanted in ('reference_dna_v1', 'reference_timeline_v1', 'reverse_edit_analysis_v1'):
        candidates = sorted(h for h, kind in kinds.items() if kind == wanted and h in by_hash and by_hash[h]['size'] < 2 * 1024**2)
        if candidates:
            path = fetch(by_hash[candidates[0]]); json.loads(path.read_text()); evidence_samples[wanted] = 'HASH_AND_JSON_VERIFIED'
        else: evidence_samples[wanted] = 'NOT_AVAILABLE'
    collections = portable.collection_summary(database)
    for expected in manifest.get('collections', []):
        actual = next((c for c in collections if c['collection_id'] == expected['collection_id']), None)
        if actual is None or actual['items'] != expected['items']: raise ValueError('Collection restore count differs')
    result = {'status': 'PASSED', 'scope': 'bounded metadata, registered evidence and Gold source/reference assets',
              'bytes_restored': used, 'files_restored': len(downloaded), 'database': 'INTEGRITY_OK', 'registry': 'CONTRACTS_OK',
              'gold_pair': gold_pair, 'collections': collections, 'evidence_samples': evidence_samples,
              'references': references,
              'full_media_restore': False, 'verified_at': now()}
    atomic_json(output / 'verification.json', result)
    return result


class BackupService:
    def __init__(self, repo=None, home=None):
        self.repo = Path(repo or Path(__file__).resolve().parents[3]).resolve()
        self.home = Path(home or config.home_dir()).resolve()
        self.state = self.home / 'backups'; self.runs = self.state / 'runs_v2'
        self.staging = self.home.parent / 'ideogen-portability'

    def load(self, backup_id):
        if not re.fullmatch(r'backup_[0-9T_Za-f-]{20,80}', backup_id): raise ValueError('Invalid backup ID')
        return json.loads((self.runs / (backup_id + '.json')).read_text())

    def save(self, run, **changes):
        run.update(changes, updated_at=now()); atomic_json(self.runs / (run['backup_id'] + '.json'), run)

    def history(self):
        if not self.runs.exists(): return []
        return sorted((json.loads(p.read_text()) for p in self.runs.glob('backup_*.json')), key=lambda r: r['created_at'], reverse=True)

    def new(self, backend='azure', manifest=None):
        if backend not in {'azure', 'local'}: raise ValueError('Invalid backend')
        self.state.mkdir(parents=True, exist_ok=True)
        with (self.state / 'allocate_v2.lock').open('a') as lock:
            acquire_file_lock(lock)
            with (self.state / 'operation_v2.lock').open('a') as operation:
                try: acquire_file_lock(operation, blocking=False)
                except BlockingIOError: raise RuntimeError('Another backup is active') from None
            for old in self.history():
                if old['status'] in ACTIVE and not old.get('requires_upload_approval'):
                    pid = old.get('worker_pid'); age = (datetime.now(timezone.utc) - datetime.fromisoformat(old['updated_at'])).total_seconds()
                    if pid and Path('/proc', str(pid)).exists() or age < 15: raise RuntimeError('Another backup is active')
                    self.save(old, status='FAILED', errors=[{'code': 'INTERRUPTED', 'message': 'Backup interrupted; retry reuses verified objects.'}])
            run = {'schema_version': 'backup_run_v2', 'backup_id': 'backup_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_') + uuid4().hex[:12],
                   'created_at': now(), 'status': 'CREATING_SNAPSHOT', 'backend': backend, 'snapshot_id': None,
                   'source_git_state': None, 'object_count': 0, 'total_bytes': 0, 'uploaded_objects': 0, 'reused_objects': 0,
                   'uploaded_bytes': 0, 'reused_bytes': 0, 'failed_objects': 0, 'database_count': 0, 'registry_count': 0,
                   'manifest_sha256': None, 'remote_verification': {'status': 'NOT_RUN'}, 'restore_verification': {'status': 'NOT_RUN'},
                   'errors': [], 'provenance': {'payload': 'portability_v1', 'coordinator': 'backup_v2', 'collection_writes': False},
                   'requires_upload_approval': False, 'input_manifest': str(manifest) if manifest else None}
            settings = azure_configuration(self.home)
            run.update(azure_account_ref=hashlib.sha256((settings['account'] or '').encode()).hexdigest()[:12] if settings['account'] else None,
                       container_ref=settings['container'])
            self.save(run); return run

    def store(self, backend):
        settings = azure_configuration(self.home)
        if backend == 'azure':
            if not settings['account'] or not settings['container']: raise ValueError('Azure account/container are not configured')
            return AzureBlobObjectStore(settings['account'], settings['container'])
        root = settings.get('local_export_root')
        if not root: raise ValueError('Configure a local export root')
        root = Path(root).resolve()
        if root.is_relative_to(self.repo) or root.is_relative_to(self.home): raise ValueError('Export must be outside source roots')
        return LocalObjectStore(root)

    def snapshot(self, run):
        if run.get('input_manifest'):
            original = json.loads(Path(run['input_manifest']).read_text())
        else:
            cache = self.state / 'inventory_v2.json'
            previous = cache if cache.is_file() else self.repo / 'artifacts/portability_v1/inventory.json'
            inventory = portable.scan({'repo': self.repo, 'home': self.home}, self.repo, json.loads(previous.read_text()) if previous.is_file() else None)
            inventory['files'] = [r for r in inventory['files'] if r['path'] != 'backups/inventory_v2.json' or r['root'] != 'home']
            pending = [r for r in inventory['files'] if r['path'].endswith(('.part', '.ytdl', '.lock')) or '.locks/' in r['path']]
            inventory['files'] = [r for r in inventory['files'] if r not in pending]
            atomic_json(cache, inventory)
            original = portable.prepare(inventory, self.staging / run['backup_id'])
            original['pending'] = [{'root': r['root'], 'path': r['path'], 'size': r.get('size'), 'reason': 'IN_PROGRESS_OR_COORDINATION_FILE'} for r in pending]
            portable.validate_manifest(reidentify(original))
            atomic_json(self.staging / run['backup_id'] / 'source_manifest_v2.json', original)
        manifest = prepare_payload(original)
        if not original.get('backup_policy_version'): manifest['pending'] += original.get('pending', [])
        reidentify(manifest)
        target = self.staging / (run['backup_id'] + '-payload') / 'manifest.json'; atomic_json(target, manifest)
        self.save(run, manifest_path=str(target), snapshot_id=manifest['snapshot_id'], source_git_state=manifest['git'],
                  manifest_sha256=sha256_file(target), **{k: v for k, v in plan(manifest).items() if k != 'snapshot_id'})
        return manifest

    def work(self, backup_id, *, upload=False, verify_only=False):
        run = self.load(backup_id)
        self.state.mkdir(parents=True, exist_ok=True)
        with (self.state / 'operation_v2.lock').open('a') as lock:
            try: acquire_file_lock(lock, blocking=False)
            except BlockingIOError: raise RuntimeError('Another backup is active') from None
            self.save(run, worker_pid=os.getpid(), requires_upload_approval=False)
            try:
                manifest = json.loads(Path(run['manifest_path']).read_text()) if run.get('manifest_path') else self.snapshot(run)
                self.save(run, status='VALIDATING')
                portable.validate_manifest(manifest)
                if manifest['problems']: raise ValueError('Canonical/non-regenerable evidence is missing or corrupt')
                if not upload and not verify_only:
                    try: store = self.store(run['backend'])
                    except Exception: store = None
                    dry = plan(manifest, store)
                    dry['connection_checked'] = store is not None
                    if store is not None and run['backend'] == 'azure':
                        settings = azure_configuration(self.home)
                        self.save(run, azure_account_ref=hashlib.sha256(settings['account'].encode()).hexdigest()[:12], container_ref=settings['container'])
                    self.save(run, dry_run=dry, requires_upload_approval=True); return run
                store = self.store(run['backend'])
                if run['backend'] == 'azure':
                    settings = azure_configuration(self.home)
                    destination = hashlib.sha256(settings['account'].encode()).hexdigest()[:12]
                    if run.get('azure_account_ref') != destination or run.get('container_ref') != settings['container']:
                        raise ValueError('Destination changed; prepare a new backup plan')
                if not verify_only:
                    def progress(stage, counts): self.save(run, status=stage, **counts)
                    result = portable.transfer(run['manifest_path'], store, progress=progress)
                    self.save(run, status='VERIFYING_REMOTE', **{k: result[k] for k in ('uploaded_objects','reused_objects','uploaded_bytes','reused_bytes')},
                              remote_verification={'status': 'PASSED', 'method': 'Full streamed SHA-256 per object and manifest', 'objects': result['objects'], 'verified_at': now()})
                elif run['remote_verification']['status'] != 'PASSED': raise ValueError('No verified remote upload to restore')
                self.save(run, status='VERIFYING_RESTORE')
                directory = self.state / 'restore_checks_v2' / (run['backup_id'] + '-' + uuid4().hex[:6])
                result = bounded_restore(store, manifest, directory)
                self.save(run, restore_verification=result)
                candidate = {**run, 'status': 'VERIFIED', 'verified_at': now(), 'requires_upload_approval': False}
                receipt = self.staging / (run['backup_id'] + '-payload') / ('verified-' + uuid4().hex[:6] + '.json'); atomic_json(receipt, candidate)
                digest = sha256_file(receipt); key = f"backup-runs/v2/{run['backup_id']}/{digest}.json"
                store.put_if_absent(key, receipt, digest)
                self.save(run, **{k: candidate[k] for k in ('status','verified_at','requires_upload_approval')}, receipt_key=key)
            except Exception as error:
                self.save(run, status='FAILED', requires_upload_approval=False, errors=[safe_error(error)], failed_objects=1)
            return run

    def launch(self, run, *, upload=False, verify_only=False):
        args = [sys.executable, '-m', 'ideogen_pipeline.dataset_factory.backup_v2', '--repo', str(self.repo), '--home', str(self.home), 'work', run['backup_id']]
        if upload: args.append('--upload')
        if verify_only: args.append('--verify-only')
        environment = dict(os.environ); environment['PYTHONPATH'] = str(self.repo / 'pipeline') + os.pathsep + environment.get('PYTHONPATH', '')
        subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=environment, start_new_session=True, cwd=self.repo)

    def projection(self):
        runs = self.history(); verified = next((r for r in runs if r['status'] == 'VERIFIED'), None)
        settings = azure_configuration(self.home)
        def compact(run):
            if not run: return None
            allowed = ('backup_id','created_at','status','snapshot_id','object_count','total_bytes','uploaded_objects','reused_objects','uploaded_bytes','reused_bytes','database_count','registry_count','requires_upload_approval','dry_run','errors','excluded_count','pending_count','fatal_count','backend','verified_at')
            value = {k: run.get(k) for k in allowed}
            value['restore_verified'] = run['restore_verification']['status'] == 'PASSED'
            value['restore_checked_at'] = run['restore_verification'].get('verified_at')
            return value
        connection_file = self.state / 'connection_v2.json'
        connection = json.loads(connection_file.read_text()) if connection_file.is_file() else {'status': 'UNKNOWN' if settings['account'] and settings['container'] else 'NOT_CONFIGURED', 'connected': False}
        legacy_path = self.repo / 'data/dataset_registry/ideogen_dataset/manifest_v1.json'
        legacy = json.loads(legacy_path.read_text()) if legacy_path.is_file() else {}
        latest = compact(runs[0]) if runs else None
        return {'schema_version': 'backup_status_v2', 'phase': 'running' if latest and latest['status'] in ACTIVE and not latest['requires_upload_approval'] else 'awaiting_approval' if latest and latest['requires_upload_approval'] else 'finished' if latest and latest['status']=='VERIFIED' else 'failed' if latest and latest['status']=='FAILED' else 'not_started',
                'latest_run': latest, 'latest_verified': compact(verified), 'history': [compact(r) for r in runs[:12]],
                'connection': connection, 'can_create': bool(settings['allow_ui']), 'local_export_configured': bool(settings.get('local_export_root')),
                'legacy': {'status': legacy.get('media_backup_status'), 'scope': 'Dataset only; not a complete VM backup'}}

    def connection(self):
        settings = azure_configuration(self.home)
        result = {'connected': False, 'status': 'NOT_CONFIGURED', 'checked_at': now(), 'container_display': settings['container']}
        if settings['account'] and settings['container']:
            try: self.store('azure'); result.update(connected=True, status='CONNECTED')
            except Exception as error: result.update(status='UNAVAILABLE', error=safe_error(error))
        atomic_json(self.state / 'connection_v2.json', result)
        return result


def latest_verified(store):
    for key in sorted(store.list_keys('backup-runs/v2/'), reverse=True):
        raw = store.read_bytes(key)
        if hashlib.sha256(raw).hexdigest() != Path(key).stem: raise ValueError('Backup receipt hash differs')
        run = json.loads(raw)
        if run['status'] == 'VERIFIED' and run['restore_verification']['status'] == 'PASSED': return run
    raise ValueError('No verified BackupRunV2 exists; legacy Dataset backups use the original restore CLI')


def restore_latest(store, output, *, metadata_only=False):
    run = latest_verified(store); raw = store.read_bytes(f"vm-snapshots/{run['snapshot_id']}/manifest.json")
    if hashlib.sha256(raw).hexdigest() != run['manifest_sha256']: raise ValueError('Manifest hash differs')
    manifest = json.loads(raw); portable.validate_manifest(manifest)
    output = Path(output); output.mkdir(parents=True, exist_ok=False); output.chmod(0o700)
    restored = []; lazy = []
    for row in manifest['entries']:
        metadata = row['category'] in {'REGISTRY_DB','SOURCE_CODE','CONFIG','DOCUMENTATION','SCHEMA','CANONICAL_METADATA'} or row['path'].endswith(('.json','.jsonl','.ass','.srt','.vtt'))
        if metadata_only and not metadata: lazy.append({k:row[k] for k in ('root','path','sha256','size','storage_key')}); continue
        target = output / row['root'] / row['path']; store.download(row['storage_key'],target,row['sha256']); target.chmod(row.get('mode',0o600)&0o777)
        if target.stat().st_size != row['size']: raise ValueError('Restored size differs')
        restored.append(row)
        if row['category']=='REGISTRY_DB':
            with portable.readonly_db(target) as db:
                if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise ValueError('Restored DB invalid')
    references = validate_references(output, manifest)
    registry = output / 'repo/data/dataset_registry/ideogen_dataset'
    if registry.exists():
        with (registry/'local_cache_index_v1.jsonl').open('w') as stream:
            for row in restored: stream.write(json.dumps({'uri':'artifact:sha256:'+row['sha256'],'local_path':str((output/row['root']/row['path']).resolve())})+'\n')
    atomic_json(output/'manifest.json',manifest);atomic_json(output/'lazy_objects_v2.json',lazy)
    return {'status':'METADATA_RESTORED_MEDIA_PENDING' if metadata_only else 'RESTORED_WITH_DECLARED_EXCLUSIONS' if manifest.get('exclusions') else 'RESTORED',
            'snapshot_id':manifest['snapshot_id'],'restored_files':len(restored),'lazy_objects':len(lazy),'exclusions':len(manifest.get('exclusions',[])),'references':references,'services_started':False}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--repo',type=Path);parser.add_argument('--home',type=Path)
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('configure');p.add_argument('--account');p.add_argument('--container');p.add_argument('--allow-ui',action=argparse.BooleanOptionalAction,default=None);p.add_argument('--local-export-root',type=Path)
    sub.add_parser('status');sub.add_parser('connection')
    p=sub.add_parser('dry-run');p.add_argument('--manifest',type=Path,required=True);p.add_argument('--backend',choices=('azure','local'),default='azure')
    p=sub.add_parser('start');p.add_argument('--manifest',type=Path);p.add_argument('--backend',choices=('azure','local'),default='azure');p.add_argument('--prepare-only',action='store_true')
    p=sub.add_parser('work');p.add_argument('backup_id');p.add_argument('--upload',action='store_true');p.add_argument('--verify-only',action='store_true')
    p=sub.add_parser('restore');p.add_argument('--backend',choices=('azure','local'),default='azure');p.add_argument('--latest',action='store_true',required=True);p.add_argument('--mode',choices=('full','metadata-only'),default='metadata-only');p.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(argv);service=BackupService(args.repo,args.home)
    if args.command=='configure':
        if bool(args.account)!=bool(args.container): parser.error('Specify both account and container')
        if args.account and not re.fullmatch('[a-z0-9]{3,24}',args.account):parser.error('Invalid account name')
        if args.container and (not re.fullmatch('[a-z0-9][a-z0-9-]{1,61}[a-z0-9]',args.container) or '--' in args.container):parser.error('Invalid container name')
        saved=service.home/'backup_azure_v2.json'
        settings=json.loads(saved.read_text()) if saved.is_file() else {}
        if args.account: settings.update(account=args.account,container=args.container)
        if args.allow_ui is not None: settings['allow_ui']=args.allow_ui
        if args.local_export_root: settings['local_export_root']=str(args.local_export_root.resolve())
        atomic_json(service.home/'backup_azure_v2.json',settings);result={'configured':True,'authentication':'DefaultAzureCredential','credentials_stored':False}
    elif args.command=='status':result=service.projection()
    elif args.command=='connection':result=service.connection()
    elif args.command=='dry-run':
        manifest=prepare_payload(json.loads(args.manifest.read_text()))
        try:store=service.store(args.backend)
        except Exception:store=None
        result=plan(manifest,store);result['connection_checked']=store is not None
    elif args.command=='restore':result=restore_latest(service.store(args.backend),args.output,metadata_only=args.mode=='metadata-only')
    elif args.command=='start':
        run=service.new(args.backend,args.manifest);result=service.work(run['backup_id'],upload=not args.prepare_only)
    else:result=service.work(args.backup_id,upload=args.upload,verify_only=args.verify_only)
    print(json.dumps(result,indent=2))
    if result.get('status')=='FAILED':raise SystemExit(1)


if __name__=='__main__':main()
