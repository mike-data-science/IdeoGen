"""Exact-byte recovery from already cached evidence; never runs an analyzer."""
import hashlib
import json
from pathlib import Path
from .integrity import atomic_json
from ... import config


def recover_item(assets,item,work):
    repairs=[];failures=[]
    directory=Path(work)/item.get('record_id','')
    envelopes=[]
    for path in (directory/'reverse_edit/signatures').glob('*.json'):
        try:envelopes.append(json.loads(path.read_text())['signature'])
        except (ValueError,OSError,KeyError):continue
    job_id=item.get('analysis_job_id') or ''
    job=config.jobs_dir()/job_id if job_id and Path(job_id).name==job_id else None
    cache_index=assets.registry.root/'local_cache_index_v1.jsonl'
    locators=[]
    if cache_index.is_file():
        for line in cache_index.read_text().splitlines():
            try:locators.append(json.loads(line))
            except ValueError:continue
    for key,ref in item.get('artifact_refs',{}).items():
        status=assets.integrity(ref)
        if status['status']=='VALID':
            if ref['sha256'] in str(item.get('error')):
                assets.recover(ref,[],method='verified_canonical_locator')
            continue
        candidates=[Path(r['local_path']) for r in locators if r.get('uri')==ref['uri']]
        values=list(envelopes) if key=='signature' else []
        if job:
            checkpoint=job/({'transcript':'asr','observations':'source_analysis'}.get(key,key)+'.json')
            try:
                value=json.loads(checkpoint.read_text())
                if isinstance(value,dict) and isinstance(value.get('data'),dict):values.append(value['data'])
            except (OSError,ValueError):pass
        for value in values:
            encoded=json.dumps(value,sort_keys=True,allow_nan=False,ensure_ascii=False).encode()
            if hashlib.sha256(encoded).hexdigest()!=ref['sha256']:continue
            path=assets.root.parent/'integrity_recovery_inputs'/(ref['sha256']+'.json')
            atomic_json(path,value);candidates.append(path)
        receipt=assets.recover(ref,candidates,method='exact_hash_cached_checkpoint_or_signature')
        if receipt:repairs.append({'artifact':key,**receipt})
        else:failures.append({'artifact':key,'status':status['status'],'sha256':ref['sha256']})
    return {'schema_version':'artifact_integrity_v1','repairs':repairs,'failures':failures,
            'status':'NEEDS_ATTENTION' if failures else 'VALID'}
