"""Sandbox-only writes, read-only production evidence. Standalone app starts no workers."""
from functools import lru_cache
import hashlib
from pathlib import Path
import re
import threading
from urllib.parse import urlsplit
from fastapi import APIRouter, FastAPI, HTTPException, Request
from ideogen_pipeline.system_lab_sandbox.registry import ROOT, catalog, read
from ideogen_pipeline.system_lab_sandbox.runner import run_experiment
from ideogen_pipeline.system_lab_sandbox.contracts import OUTPUT, digest
from ideogen_pipeline.run_evidence_manifest import system_lab_states

router=APIRouter(prefix='/api/system-lab/sandbox-v1',tags=['isolated-system-lab-experiments'])
lock=threading.Lock()


@lru_cache(maxsize=1)
def registered():return catalog()


@router.get('/catalog')
def get_catalog():return registered()


@router.get('/execution/{asset_id}')
def execution(asset_id: str):
    index=read(ROOT/'artifacts/run_evidence_manifest_v1/case_index.json')
    item=next((v for v in index['active_cases'] if v['asset_id']==asset_id),None)
    if not item:return {'state':'UNKNOWN','stages':{},'reason':'No pinned E1 manifest for this asset; artifact presence is not execution proof.'}
    path=ROOT/'artifacts/run_evidence_manifest_v1/manifests'/Path(item['path']).name
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=item['file_sha256']:raise HTTPException(409,'E1 manifest hash mismatch')
    return {'state':'RECORDED_MANIFEST','manifest_id':item['manifest_id'],'stages':system_lab_states(read(path))}


def resolve_run(run_id):
    if not re.fullmatch(r'run_[a-f0-9]{12}_[a-f0-9]{32}',run_id):raise HTTPException(404,'Unknown sandbox run')
    folder=ROOT/OUTPUT/run_id
    if folder.is_symlink() or not (folder/'manifest.json').is_file():raise HTTPException(404,'Unknown sandbox run')
    return folder


@router.get('/runs')
def runs():
    base=ROOT/OUTPUT
    if not base.exists():return {'runs':[]}
    items=[]
    for p in sorted(base.glob('run_*/manifest.json'),reverse=True):
        if p.parent.is_symlink():continue
        m=read(p);s=read(p.parent/'spec.json')
        items.append({'run_id':m['run_id'],'name':s['name'],'exit_status':m['exit_status'],'decision':m['decision'],'runtime_ms':m['runtime_ms'],'started_at':m['started_at']})
    return {'runs':items[:100]}


@router.get('/runs/{run_id}')
def result(run_id: str):
    folder=resolve_run(run_id)
    m=read(folder/'manifest.json')
    if m.get('manifest_sha256')!=digest({k:v for k,v in m.items() if k!='manifest_sha256'}):raise HTTPException(409,'Experiment manifest integrity mismatch')
    for record in m['output_artifacts']:
        p=(folder/record['path']).resolve()
        try:p.relative_to(folder.resolve())
        except ValueError:raise HTTPException(409,'Invalid output artifact') from None
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=record['sha256']:raise HTTPException(409,'Immutable run artifact changed')
    return {'manifest':m,'spec':read(folder/'spec.json'),'outputs':read(folder/'work/outputs.json') if (folder/'work/outputs.json').is_file() else None}


@router.post('/runs',status_code=201)
def execute(body: dict, request: Request):
    origin=request.headers.get('origin')
    if origin and urlsplit(origin).netloc!=request.headers.get('host') and request.headers.get('sec-fetch-site')!='same-origin':raise HTTPException(403,'Cross-origin experiment writes forbidden')
    if request.headers.get('content-type','').split(';')[0]!='application/json':raise HTTPException(415,'JSON required')
    if not lock.acquire(blocking=False):raise HTTPException(409,'Another sandbox run is active')
    try:
        manifest=run_experiment(body)
        return result(manifest['run_id'])
    except (ValueError,FileNotFoundError) as exc:raise HTTPException(422,str(exc)) from None
    finally:lock.release()


app=FastAPI(title='IDEOGEN isolated System Lab experiments')
app.include_router(router)
