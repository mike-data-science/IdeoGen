"""Read-only source operations projection; no engines, artifact resolution or analyzers."""
from collections import Counter
from contextlib import closing
from datetime import datetime,timezone
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlparse

if __package__:
    from .analyzer_quality import config,registry_root
else:
    from analyzer_quality import config,registry_root

STATES=('DISCOVERED','QUEUED','DOWNLOADING','DOWNLOADED','INDEXING','INDEXED','ANALYZING','READY','WAITING_FOR_WORKER','FAILED')
ACTIVE={'asr','diarize','events','fast_analysis','deep_analysis','source_analysis','visual_observations','story_semantics','indexing_sources','source_index','signature'}


def availability(row,root):
    facts={};issue=False
    for key,ref in {**row.get('artifact_refs',{}),'media':row.get('media')}.items():
        if not isinstance(ref,dict):continue
        sha=ref.get('sha256','')
        if not isinstance(sha,str) or not re.fullmatch('[a-f0-9]{64}',sha):
            facts[key]=None;issue=True;continue
        path=Path(root)/'objects'/sha[:2]/sha
        try:
            present=path.is_file() and path.stat().st_size>0
            facts[key]=present
            issue=issue or not present
        except OSError:facts[key]=None
    facts['integrity_issue']=issue
    return facts


def project(row,collection,tasks,*,availability=None):
    a=availability or {};refs=row.get('artifact_refs') or {};error=row.get('error') or {}
    own=[t for t in tasks if t.get('item_id')==row['item_id']]
    task=max(own,key=lambda t:(t.get('updated_at') or t.get('created_at') or '',t.get('job_id') or ''),default={})
    media=a.get('media',bool(row.get('media')));signature=a.get('signature',False)
    analysis=row.get('analysis')
    coverage=row.get('coverage') or (analysis.get('coverage') if isinstance(analysis,dict) else {}) or {}
    def modality(name,key):
        present=a.get(key,False)
        if not present:return False if present is False else None
        state=(coverage.get(name+'_coverage') or {}).get('status')
        return True if state in {'AVAILABLE','COMPLETE'} else False if state in {'FAILED','UNAVAILABLE','NOT_AVAILABLE'} else None
    issue=bool(a.get('integrity_issue') or row.get('integrity',{}).get('failures') or re.search(r'verified local copy|hash mismatch|integrity|JSONDecodeError',error.get('message',''),re.I))
    transcript=bool(a.get('transcript') or a.get('asr'))
    signature_hash=(refs.get('signature') or {}).get('sha256')
    signature_bad=any(f.get('artifact')=='signature' for f in row.get('integrity',{}).get('failures',[])) or bool(signature_hash and signature_hash in error.get('message',''))
    audio=modality('audio','audio')
    if audio is False and a.get('events') is True:audio=True
    flags={'media_available':media,'transcript_ready':transcript,'audio_ready':audio,
           'visual_ready':modality('visual','visual_grammar'),'story_ready':modality('story','observations'),
           'match_ready':bool(signature) and not signature_bad,'integrity_issue':issue}
    active=collection.get('current_item_id')==row['item_id'] and collection.get('current_stage') in ACTIVE
    stage=collection.get('current_stage') if active else None
    lease=task.get('lease_until')
    expired=type(lease) in {int,float} and type(collection.get('observed_at_epoch')) in {int,float} and lease<collection['observed_at_epoch']
    current_local=task.get('status') in {'DOWNLOADING','UPLOADING'} and not media and not expired
    local_failed=task.get('status') in {'FAILED','UNAVAILABLE','UNSUPPORTED'} and not media
    waiting_local=not media and not local_failed and (expired or task.get('status') in {'QUEUED','LEASED','USER_INTERACTION_REQUIRED','AUTH_REQUIRED','RATE_LIMITED'} or error.get('code') in {'AUTH_REQUIRED','RATE_LIMITED','LOCAL_WORKER_PENDING','PLATFORM_BLOCKED'})
    cloud_download=collection.get('current_item_id')==row['item_id'] and collection.get('current_stage')=='downloading' and not media
    deep=bool(a.get('source_analysis')) and row.get('deep_analysis_status')=='available'
    if current_local:state='DOWNLOADING'
    elif waiting_local:state='WAITING_FOR_WORKER'
    elif row['state']=='FAILED' or local_failed:state='FAILED'
    elif cloud_download:state='DOWNLOADING'
    elif active:state='INDEXING' if stage in {'indexing_sources','source_index','signature'} else 'ANALYZING'
    elif flags['match_ready']:state='READY' if deep else 'INDEXED'
    elif media:state='DOWNLOADED'
    elif row['state']=='QUEUED' or collection.get('status')=='QUEUED' or row.get('acquisition_analysis_pending'):state='QUEUED'
    else:state='DISCOVERED'
    if state not in {'ANALYZING','INDEXING'}:active=False;stage=None
    progress=task.get('progress') if current_local else None
    if type(progress) not in {int,float} or not 0<=progress<=1:progress=None
    current_label={'asr':'Transcribing','diarize':'Speaker analysis','events':'Audio evidence','visual_observations':'Visual / story evidence','source_analysis':'Deep source analysis','deep_analysis':'Deep source analysis'}.get(stage,'Indexing source' if state=='INDEXING' else 'Source analysis' if active else None)
    if state in {'READY','INDEXED'}:reason='Ready for matching'
    elif current_local:reason='Uploading from laptop' if task.get('status')=='UPLOADING' else 'Downloading from laptop'
    elif waiting_local:reason='Laptop needs browser sign-in' if task.get('status')=='USER_INTERACTION_REQUIRED' else 'Waiting for laptop'
    elif cloud_download:reason='Downloading'
    elif active:reason=current_label
    elif local_failed:reason='Laptop acquisition failed'
    elif state=='FAILED':reason='Artifact integrity problem' if issue else 'Analysis failed' if media else 'Acquisition failed'
    elif media:reason='Waiting for analysis' if transcript else 'Waiting for transcription'
    else:reason='Waiting for media'
    analysis_complete=deep or all(flags[k] is True for k in ['audio_ready','visual_ready','story_ready'])
    def step(complete,running=False,failed=False):return {'state':'FAILED' if failed else 'RUNNING' if running else 'COMPLETE' if complete else 'WAITING'}
    stages={'media':step(media,current_local or cloud_download,state=='FAILED' and not media),
            'transcript':step(transcript,active and stage=='asr',state=='FAILED' and error.get('phase')=='asr'),
            'analysis':step(analysis_complete,active and state=='ANALYZING',state=='FAILED' and media and error.get('phase')!='asr'),
            'index':step(flags['match_ready'],state=='INDEXING',signature_bad or a.get('signature') is False and bool(refs.get('signature')))}
    modality_stages={}
    running={'media':current_local or cloud_download,'transcript':active and stage=='asr','audio':active and stage=='events',
        'visual':active and stage=='visual_observations','story':active and stage=='story_semantics','index':state=='INDEXING'}
    for name,key in [('media','media_available'),('transcript','transcript_ready'),('audio','audio_ready'),('visual','visual_ready'),('story','story_ready'),('index','match_ready')]:
        modality_stages[name]='RUNNING' if running[name] else 'COMPLETE' if flags[key] is True else 'UNKNOWN' if flags[key] is None else 'WAITING'
    return {'schema_version':'source_status_v1',**{k:row.get(k) for k in ['item_id','role','state','title','platform','thumbnail','duration_s','updated_at','source_identity_id']},
        'thumbnail':row.get('thumbnail') if urlparse(row.get('thumbnail') or '').scheme in {'http','https'} else None,
        'primary_state':state,'flags':flags,'stages':stages,'modality_stages':modality_stages,'reason':reason,'progress':progress,
        'current_task':current_label or reason,'worker_name':task.get('worker_name'),
        'acquisition_mode':(row.get('acquisition') or {}).get('provenance',{}).get('mode'),
        'basis':'Recorded checkpoints and local nonzero artifact availability; no full evidence read or new integrity hash audit'}


def load(cid,*,item_id=None,db_path=None,root=None):
    path=Path(db_path or config.db_path());root=Path(root or registry_root())
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        db.execute('PRAGMA query_only=ON');db.execute('BEGIN')
        found=db.execute('SELECT document FROM analysis_collections_v1 WHERE id=?',(cid,)).fetchone()
        if not found:raise KeyError(cid)
        collection=json.loads(found[0]);collection['observed_at_epoch']=datetime.now(timezone.utc).timestamp()
        rows=[json.loads(r[0]) for r in db.execute('SELECT document FROM analysis_collection_items_v1 WHERE collection_id=? ORDER BY item_id',(cid,))]
        names={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        tasks=[json.loads(r[0]) for r in db.execute('SELECT document FROM acquisition_jobs_v2 WHERE collection_id=?',(cid,))] if 'acquisition_jobs_v2' in names else []
        workers={}
        if 'acquisition_workers_v2' in names:
            for record in db.execute('SELECT document FROM acquisition_workers_v2'):
                worker=json.loads(record[0]);workers[worker['worker_id']]=worker.get('name')
    for task in tasks:task['worker_name']=workers.get(task.get('worker_id'))
    sources=[r for r in rows if r['role']=='source']
    projected=[project(r,collection,tasks,availability=availability(r,root)) for r in sources]
    if item_id:
        item=next((r for r in projected if r['item_id']==item_id),None)
        if not item:raise KeyError(item_id)
        raw=next(r for r in sources if r['item_id']==item_id)
        return {'item':item,'technical':{'item_id':item_id,'record_id':raw.get('record_id'),'analysis_job_id':raw.get('analysis_job_id'),
            'error':raw.get('error'),'artifact_refs':{k:{'sha256':v.get('sha256'),'kind':v.get('kind')} for k,v in raw.get('artifact_refs',{}).items() if isinstance(v,dict)},'canonical_url':raw.get('canonical_url')}}
    counts=Counter(r['primary_state'] for r in projected)
    metadata={key:collection.get(key) for key in ['collection_id','name','created_at','status','inputs']}
    metadata['collection_id']=cid
    metadata['inputs']=metadata.get('inputs') or []
    metadata['statistics']={'discovered':len(rows),'downloaded':sum(bool(r.get('media')) for r in rows)}
    metadata['summary']={
        'sources':len(sources),'references':len(rows)-len(sources),
        'matched_pairs':sum((r.get('match') or {}).get('verdict')=='EXACT_SOURCE' for r in rows),
        'probable':sum((r.get('match') or {}).get('verdict')=='PROBABLE_SOURCE' for r in rows),
        'platforms':sorted({r.get('platform') for r in sources if r.get('platform')}),
        'covers':projected[:1],'issues':[],'progress':[]}
    return {'schema_version':'source_operations_v1','as_of':datetime.now(timezone.utc).isoformat(),'collection_status':collection['status'],
            'collection':metadata,'items':projected,'total':len(projected),'summary':{s:counts[s] for s in STATES}}
