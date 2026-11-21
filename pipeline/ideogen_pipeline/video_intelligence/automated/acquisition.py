"""Authenticated acquisition coordination in the existing collection jobs database."""
from __future__ import annotations
import hashlib
import json
import re
import secrets
import time
from pathlib import Path
from urllib.parse import urlparse
from .store import CollectionStore, now
from .contracts import collection_config
from .adapters import item_metadata

VERSION = 'laptop_worker_v2'
CAPABILITIES = {f'{p}_{op}' for p in ('youtube', 'instagram', 'tiktok') for op in ('discovery', 'download')}
BLOCKED = {'AUTH_REQUIRED', 'RATE_LIMITED', 'PLATFORM_BLOCKED', 'USER_INTERACTION_REQUIRED'}
TERMINAL = {'COMPLETE', 'FAILED', 'USER_INTERACTION_REQUIRED', 'AUTH_REQUIRED', 'RATE_LIMITED', 'UNAVAILABLE', 'UNSUPPORTED'}
MAX_MEDIA = 20 * 1024**3
CHUNK_SIZE = 8 * 1024**2
LEASE_SECONDS = 180


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


from .acquisition_contract import public_metadata, acquisition_result


class AcquisitionCoordinator:
    def __init__(self, store: CollectionStore):
        self.store = store
        with store.connect() as db:
            db.executescript('''
CREATE TABLE IF NOT EXISTS acquisition_pairings_v2(hash TEXT PRIMARY KEY,expires REAL NOT NULL,document TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS acquisition_workers_v2(id TEXT PRIMARY KEY,token_hash TEXT NOT NULL,document TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS acquisition_jobs_v2(id TEXT PRIMARY KEY,collection_id TEXT NOT NULL,task_key TEXT NOT NULL,
 document TEXT NOT NULL,UNIQUE(collection_id,task_key));
''')

    def pairing(self, name, collection_ids):
        if not name.strip() or len(name) > 100 or not collection_ids: raise ValueError('Name and collection scope required')
        for cid in collection_ids: self.store.get(cid)
        code = secrets.token_urlsafe(32)
        with self.store.connect() as db:
            db.execute('DELETE FROM acquisition_pairings_v2 WHERE expires<?', (time.time(),))
            db.execute('INSERT INTO acquisition_pairings_v2 VALUES (?,?,?)', (digest(code), time.time()+600,
                       json.dumps({'name': name, 'collection_ids': sorted(set(collection_ids))})))
        return code

    def pair(self, code, device, version, capabilities):
        if not set(capabilities) <= CAPABILITIES or not capabilities: raise ValueError('Invalid capabilities')
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            r = db.execute('SELECT document FROM acquisition_pairings_v2 WHERE hash=? AND expires>?', (digest(code), time.time())).fetchone()
            if not r: raise PermissionError('Pairing code invalid or expired')
            db.execute('DELETE FROM acquisition_pairings_v2 WHERE hash=?', (digest(code),))
            worker_id, token = 'worker_'+secrets.token_hex(8), secrets.token_urlsafe(40)
            worker = {**json.loads(r[0]), 'worker_id': worker_id, 'device': device[:120], 'version': version[:40],
                      'capabilities': sorted(set(capabilities)), 'connected_at': now(), 'last_seen': time.time(), 'status': 'CONNECTED'}
            db.execute('INSERT INTO acquisition_workers_v2 VALUES (?,?,?)', (worker_id, digest(token), json.dumps(worker)))
        return {**worker, 'token': token}

    def authenticate(self, token):
        with self.store.connect() as db:
            row = db.execute('SELECT document FROM acquisition_workers_v2 WHERE token_hash=?', (digest(token),)).fetchone()
        if not row: raise PermissionError('Worker authentication required')
        worker = json.loads(row[0])
        if worker['status'] == 'REVOKED': raise PermissionError('Worker revoked')
        return worker

    def worker_action(self, worker_id, action, **info):
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            r = db.execute('SELECT document FROM acquisition_workers_v2 WHERE id=?', (worker_id,)).fetchone()
            if not r: raise KeyError(worker_id)
            w = json.loads(r[0]); token = None
            if action == 'revoke': w['status'] = 'REVOKED'
            elif w['status'] == 'REVOKED': raise PermissionError('Worker revoked')
            elif action == 'rotate':
                token = secrets.token_urlsafe(40)
                db.execute('UPDATE acquisition_workers_v2 SET token_hash=? WHERE id=?', (digest(token), worker_id))
            elif action in {'pause', 'resume'}:
                w['status'] = 'PAUSED' if action == 'pause' else 'CONNECTED'
                if action=='resume':w['blocked_platforms']={}
            elif action == 'heartbeat':
                w['last_seen'] = time.time()
                w['auth'] = {p: s for p, s in info.get('auth', {}).items() if p in {'youtube','instagram','tiktok'} and s in {'CONFIGURED','AUTHENTICATED','UNKNOWN','AUTH_REQUIRED','USER_INTERACTION_REQUIRED','RATE_LIMITED'}}
            else: raise ValueError('Unknown worker action')
            db.execute('UPDATE acquisition_workers_v2 SET document=? WHERE id=?', (json.dumps(w), worker_id))
        return {**w, **({'token': token} if token else {})}

    def workers(self, cid):
        with self.store.connect() as db: rows = db.execute('SELECT document FROM acquisition_workers_v2').fetchall()
        result = []
        for row in rows:
            w = json.loads(row[0])
            if cid not in w['collection_ids']: continue
            w['connected'] = w['status'] == 'CONNECTED' and time.time()-w['last_seen'] < 90
            result.append(w)
        return sorted(result, key=lambda w: w['worker_id'])

    def jobs(self, cid):
        with self.store.connect() as db: rows = db.execute('SELECT document FROM acquisition_jobs_v2 WHERE collection_id=?', (cid,)).fetchall()
        return [json.loads(r[0]) for r in rows]

    def enqueue(self, cid, *, item=None, input=None):
        self.store.get(cid)
        if item:
            task_key = item['item_id']; platform = item['platform']; operation = 'DOWNLOAD_ITEM'
            payload = {'url': item['canonical_url'], 'role': item['role']}
            collection_config({'name': 'worker input', 'inputs': [{'value': payload['url'], 'kind': 'url', 'role': item['role']}]})
            priority = 30 if item['role'] == 'reference' else 20 if item.get('matching_candidate') else 10
        else:
            collection_config({'name': 'worker input', 'inputs': [input]})
            platform = input.get('platform') or next(p for p in ('youtube','instagram','tiktok') if p in input['value'])
            operation = 'INSPECT_URL' if input['kind'] == 'url' else 'DISCOVER_PLAYLIST' if input['kind'] == 'youtube_playlist' else 'DISCOVER_CHANNEL' if platform == 'youtube' else 'DISCOVER_CREATOR'
            task_key = digest(json.dumps(input, sort_keys=True)); payload = {'input': input}; priority = 40
        job = {'schema_version': VERSION, 'job_id': 'acquire_'+secrets.token_hex(8), 'collection_id': cid,
               'task_key': task_key, 'platform': platform, 'operation': operation, 'input': payload, 'priority': priority,
               'created_at': now(), 'status': 'QUEUED', 'retry_count': 0, 'lease_until': 0, 'worker_id': None,
               'item_id': item['item_id'] if item else None}
        with self.store.connect() as db:
            db.execute('INSERT OR IGNORE INTO acquisition_jobs_v2 VALUES (?,?,?,?)', (job['job_id'], cid, task_key, json.dumps(job)))
            job = json.loads(db.execute('SELECT document FROM acquisition_jobs_v2 WHERE collection_id=? AND task_key=?', (cid, task_key)).fetchone()[0])
        return job

    def route(self, cid, *, item_ids=None, platform=None, retry=False, preview=False):
        collection = self.store.get(cid)
        if collection['status'] in {'RUNNING','QUEUED'}: raise ValueError('Pause collection before routing acquisition')
        selected = set(item_ids or [])
        rows = [r for r in self.store.items(cid) if not r.get('media') and not r.get('cache',{}).get('media_path')
                and (not selected or r['item_id'] in selected) and (not platform or r.get('platform') == platform)
                and ((r.get('error') or {}).get('code') in BLOCKED or selected)]
        discoveries = [d['input'] for d in collection.get('discovery',[]) if d['status'] in BLOCKED and not selected
                       and (not platform or (d['input'].get('platform') or next((p for p in ('youtube','instagram','tiktok') if p in d['input']['value']),None))==platform)]
        if preview: return {'need_download': len(rows), 'discovery_tasks': len(discoveries), 'already_cached': sum(bool(r.get('media') or r.get('cache')) for r in self.store.items(cid)),
                            'estimated_media_gb': None, 'requires_explicit_start': True}
        jobs = [self.enqueue(cid, item=r) for r in rows] + [self.enqueue(cid, input=i) for i in discoveries]
        if retry:
            with self.store.connect() as db:
                for j in jobs:
                    if j['status'] in TERMINAL - {'COMPLETE'}:
                        j.update(status='QUEUED', error=None, lease_until=0, worker_id=None,retry_count=0)
                        self._write(db, j)
        return {'queued': len(jobs), 'jobs': [{k:j.get(k) for k in ('job_id','platform','operation','status')} for j in jobs]}

    @staticmethod
    def _write(db, j): db.execute('UPDATE acquisition_jobs_v2 SET document=? WHERE id=?', (json.dumps(j), j['job_id']))

    def lease(self, worker):
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            w = json.loads(db.execute('SELECT document FROM acquisition_workers_v2 WHERE id=?', (worker['worker_id'],)).fetchone()[0])
            if w['status'] != 'CONNECTED': return None
            rows = [json.loads(r[0]) for r in db.execute('SELECT document FROM acquisition_jobs_v2').fetchall()]
            owned = [j for j in rows if j['worker_id'] == w['worker_id'] and j['status'] not in TERMINAL and j['status'] != 'QUEUED' and j['lease_until'] > time.time()]
            if owned: return owned[0]  # Restart reconnects to the same lease/local cache.
            available = [j for j in rows if j['collection_id'] in w['collection_ids'] and j['status'] not in TERMINAL
                         and (j['status']=='QUEUED' or j['lease_until']<=time.time())
                         and j['platform'] not in w.get('blocked_platforms',{})
                         and j['platform']+('_download' if j['operation']=='DOWNLOAD_ITEM' else '_discovery') in w['capabilities']]
            if not available: return None
            j = sorted(available, key=lambda j: (-j['priority'], j['created_at'], j['job_id']))[0]
            if j['retry_count'] >= 3:
                j.update(status='FAILED',error='LEASE_EXHAUSTED'); self._write(db,j); return None
            j.update(status='LEASED', worker_id=w['worker_id'], lease_token=secrets.token_urlsafe(24), lease_until=time.time()+LEASE_SECONDS, retry_count=j['retry_count']+1)
            self._write(db,j)
        return j

    def owned(self, db, worker, jid, lease_token):
        row = db.execute('SELECT document FROM acquisition_jobs_v2 WHERE id=?', (jid,)).fetchone()
        if not row: raise KeyError(jid)
        j = json.loads(row[0])
        if j['collection_id'] not in worker['collection_ids'] or j['worker_id'] != worker['worker_id'] or not secrets.compare_digest(j.get('lease_token',''), lease_token):
            raise PermissionError('Job does not belong to worker/lease')
        if j['status'] != 'COMPLETE' and j['lease_until'] <= time.time(): raise ValueError('Lease expired')
        return j

    def progress(self, worker, jid, lease_token, status, progress=None):
        if status not in {'DISCOVERING','DOWNLOADING','UPLOADING', *TERMINAL - {'COMPLETE'}}: raise ValueError('Invalid job state')
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE'); j = self.owned(db,worker,jid,lease_token)
            if j['status'] in TERMINAL: return j
            j.update(status=status, lease_until=time.time()+LEASE_SECONDS, progress=max(0,min(1,progress)) if progress is not None else None,
                     error=status if status in TERMINAL else None)
            if status in BLOCKED:
                current=json.loads(db.execute('SELECT document FROM acquisition_workers_v2 WHERE id=?',(worker['worker_id'],)).fetchone()[0])
                current.setdefault('blocked_platforms',{})[j['platform']]=status
                db.execute('UPDATE acquisition_workers_v2 SET document=? WHERE id=?',(json.dumps(current),worker['worker_id']))
            self._write(db,j)
        return j

    def retry_owned(self, worker):
        count=0
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            jobs=[json.loads(r[0]) for r in db.execute('SELECT document FROM acquisition_jobs_v2').fetchall()]
            for j in jobs:
                if j['worker_id']==worker['worker_id'] and j['collection_id'] in worker['collection_ids'] and j['status'] in TERMINAL-{'COMPLETE'}:
                    j.update(status='QUEUED',error=None,lease_until=0,retry_count=0);self._write(db,j);count+=1
            current=json.loads(db.execute('SELECT document FROM acquisition_workers_v2 WHERE id=?',(worker['worker_id'],)).fetchone()[0]);current['blocked_platforms']={}
            db.execute('UPDATE acquisition_workers_v2 SET document=? WHERE id=?',(json.dumps(current),worker['worker_id']))
        return {'retried':count}

    def status(self, cid):
        collection=self.store.get(cid); jobs = self.jobs(cid);items=self.store.items(cid)
        analysis={'status':collection['status'],'stage':collection.get('current_stage'),'queued':len(self.store.pending_acquisitions(cid)),
                  'transcribed':sum(bool(r.get('artifact_refs',{}).get('asr') or r.get('artifact_refs',{}).get('transcript')) for r in items),
                  'analyzed':sum(bool(r.get('analysis')) for r in items),'sources_ready':sum(r['role']=='source' and bool(r.get('artifact_refs',{}).get('signature')) for r in items),
                  'sources_total':sum(r['role']=='source' for r in items)}
        return {'analysis':analysis,'schema_version': VERSION, 'workers': self.workers(cid), 'counts': {s:sum(j['status']==s for j in jobs) for s in ['QUEUED','LEASED','DISCOVERING','DOWNLOADING','UPLOADING',*sorted(TERMINAL)]},
                'platform_counts': {p:{s:sum(j['platform']==p and j['status']==s for j in jobs) for s in ['QUEUED','LEASED','DISCOVERING','DOWNLOADING','UPLOADING',*sorted(TERMINAL)]} for p in ('youtube','instagram','tiktok')},
                'tasks': [{k:j.get(k) for k in ('job_id','item_id','platform','operation','status','progress','worker_id','error')} for j in jobs[:100]],
                'preview': self.route(cid, preview=True) if self.store.get(cid)['status'] not in {'RUNNING','QUEUED'} else None}

    def begin_upload(self, engine, worker, jid, token, sha256, size):
        if not re.fullmatch('[a-f0-9]{64}',sha256) or type(size) is not int or not 1 <= size <= MAX_MEDIA: raise ValueError('Invalid media hash/size')
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE'); j = self.owned(db,worker,jid,token)
            if j['operation'] != 'DOWNLOAD_ITEM': raise ValueError('Not a media job')
            old=j.get('upload')
            if old and (old['sha256'] != sha256 or old['size'] != size): raise ValueError('Upload identity changed')
            existing = engine.assets.root/sha256[:2]/sha256
            cached = existing.is_file() and existing.stat().st_size == size
            j['upload'] = old or {'sha256': sha256, 'size': size, 'offset': 0}
            j.update(lease_until=time.time()+LEASE_SECONDS)
            self._write(db,j)
        return {**j['upload'], 'already_present':cached}

    @staticmethod
    def upload_path(engine, jid):
        if not re.fullmatch('acquire_[a-f0-9]{16}',jid): raise ValueError('Invalid job ID')
        folder = engine.work/'worker_uploads'; folder.mkdir(exist_ok=True)
        return folder/(jid+'.part')

    def append_upload(self, engine, worker, jid, token, offset, data):
        if not data or len(data)>CHUNK_SIZE: raise ValueError('Chunk must contain 1–8 MiB')
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE'); j = self.owned(db,worker,jid,token)
            if j['status'] in TERMINAL:raise ValueError('Upload job is terminal')
            u=j.get('upload')
            if not u or offset != u['offset'] or offset+len(data)>u['size']: raise ValueError('Upload offset/size mismatch; resume from server offset')
            path=self.upload_path(engine,jid)
            # A crash after fsync but before commit leaves an unacknowledged tail; truncate it on retry.
            with path.open('r+b' if path.exists() else 'w+b') as f:
                f.truncate(offset);f.seek(offset);f.write(data);f.flush()
                import os
                os.fsync(f.fileno())
            u['offset']+=len(data);j.update(status='UPLOADING',lease_until=time.time()+LEASE_SECONDS);self._write(db,j)
        return u

    def finish(self, engine, worker, jid, token, result):
        from ...dataset_factory.registry import sha256_file
        with self.store.connect() as db: j=self.owned(db,worker,jid,token)
        if j['status']=='COMPLETE': return j
        if j['status'] in TERMINAL: raise ValueError('Retry failed job before completing')
        raw=public_metadata(result.get('metadata') or {})
        rows={r['item_id']:r for r in self.store.items(j['collection_id'])}
        if j['operation']=='DOWNLOAD_ITEM':
            row=rows[j['item_id']];u=j.get('upload')
            if not u: raise ValueError('Upload not initialized')
            existing=engine.assets.root/u['sha256'][:2]/u['sha256']
            path=existing if existing.is_file() else self.upload_path(engine,jid)
            if not path.is_file() or path.stat().st_size!=u['size'] or sha256_file(path)!=u['sha256']: raise ValueError('SHA-256 or size mismatch')
            normalized=acquisition_result(raw,worker_id=worker['worker_id'],tool_version=result.get('tool_version'))
            if normalized['platform']!=row['platform'] or normalized['platform_item_id']!=row['platform_item_id']: raise ValueError('Metadata item identity mismatch')
            incoming_creator=normalized['creator'].get('creator_id')
            if row.get('creator_id') and incoming_creator and row['creator_id']!=incoming_creator:raise ValueError('Creator identity conflict')
            if not row.get('media'):
                # Keep existing acquisition/registration ownership; do not promote source identity or review truth.
                row['artifact_refs']['metadata']=engine.assets.json(raw,'platform_metadata_v1')
                fresh=item_metadata(raw,row['role'],normalized['provenance'])
                for key in ('title','description','creator','creator_handle','creator_id','duration_s','thumbnail','engagement_snapshot','audio_metadata','publish_time','hashtags','dimensions'):
                    if fresh.get(key) is not None:row[key]=fresh[key]
                row['collection_id']=j['collection_id'];engine._acquired(row,path)
                normalized['media']=row['media'];normalized['content_hash']=row['media']['sha256']
                row['acquisition']=normalized
                row['acquisition_analysis_pending']=True
                engine._save(j['collection_id'],row,'DOWNLOADED')
                self.store.update(j['collection_id'],analyzer_acquired_pending=True)
            item_ids=[row['item_id']]
            self.upload_path(engine,jid).unlink(missing_ok=True)
        else:
            item_ids=[]
            entries=result.get('items')
            if not isinstance(entries,list) or len(entries)>1000: raise ValueError('Discovery page must contain 0–1000 items')
            for raw_entry in entries:
                raw_entry=public_metadata(raw_entry)
                row=item_metadata(raw_entry,j['input']['input']['role'],{'mode':'local_worker','worker_id':worker['worker_id'],'method':'authenticated_discovery','input':j['input']['input']})
                if row['platform']!=j['platform']:raise ValueError('Discovery platform mismatch')
                if row['item_id'] in rows:
                    old=rows[row['item_id']]
                    if old['role']!=row['role']:raise ValueError('Source/reference role conflict')
                    if old.get('creator_id') and row.get('creator_id') and old['creator_id']!=row['creator_id']:raise ValueError('Creator identity conflict')
                    if not old.get('media'):self.enqueue(j['collection_id'],item=old)
                    continue
                row['artifact_refs']['metadata']=engine.assets.json(raw_entry,'platform_metadata_v1');row.pop('raw_metadata',None)
                rows[row['item_id']]=self.store.save_item(j['collection_id'],row)
                # Discovery authorization includes its public results; this queue remains scoped to the collection.
                self.enqueue(j['collection_id'],item=row);item_ids.append(row['item_id'])
            if result.get('more'): return {**j,'discovered_page':len(entries)}
        with self.store.connect() as db:
            db.execute('BEGIN IMMEDIATE');j=self.owned(db,worker,jid,token)
            j.update(status='COMPLETE',completed_at=now(),result={'item_ids':item_ids});self._write(db,j)
        return j
