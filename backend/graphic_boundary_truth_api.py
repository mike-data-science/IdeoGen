"""Review-only endpoints. No production store, model, worker or pipeline imports."""
import os
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter,FastAPI,HTTPException,Request
from fastapi.responses import FileResponse
from pydantic import BaseModel,ConfigDict,Field

from ideogen_pipeline.visual_provenance.graphic_boundary_truth_v1 import Store,MANIFEST,LEDGER,file_hash

router=APIRouter(prefix='/api/system-lab/graphic-boundary-truth-v1',tags=['isolated-graphic-human-truth'])


@lru_cache(maxsize=4)
def cached_store(path,root,size,mtime_ns):
    # Frozen metadata is shared; ledger reads remain live and append-only.
    return Store(Path(path),Path(root))


def store():
    try:
        path=Path(os.environ.get('IDEOGEN_GRAPHIC_TRUTH_MANIFEST',str(MANIFEST)))
        stat=path.stat()
        return cached_store(str(path),os.environ.get('IDEOGEN_GRAPHIC_TRUTH_ROOT',str(LEDGER)),stat.st_size,stat.st_mtime_ns)
    except FileNotFoundError:raise HTTPException(503,'Prepare the frozen graphic-boundary queue first') from None
    except ValueError as e:raise HTTPException(409,str(e)) from None


@router.get('/queue')
def queue(reviewer:str='Mike'):
    try:
        s=store()
        return {**s.queue(reviewer),'temporary_fixture':s.root.resolve().is_relative_to(Path('/tmp'))}
    except ValueError as e:raise HTTPException(422,str(e)) from None


@router.get('/items/{item_id}')
def item(item_id:str,reviewer:str='Mike'):
    try:
        result=store().public(item_id,reviewer)
        if result.get('machine',{}).get('orb'):
            result['machine']['orb'].pop('raw_path',None)
        return result
    except KeyError:raise HTTPException(404,'Unknown frozen candidate') from None
    except ValueError as e:raise HTTPException(422,str(e)) from None


@router.get('/items/{item_id}/assets/{asset_id}')
def asset(item_id:str,asset_id:str,reviewer:str='Mike'):
    s=store();candidate=s.items.get(item_id)
    if not candidate:raise HTTPException(404,'Unknown frozen candidate')
    permitted={f['image_id'] for f in candidate['frames'] if f['image_id']}
    row=s.latest(item_id,reviewer)
    if row and row['state']=='COMPLETE':
        permitted.update(m['asset_id'] for m in candidate.get('machine',{}).get('masks',{}).values())
        geometry=candidate.get('machine',{}).get('geometry') or {}
        permitted.update(g['matches_asset_id'] for g in geometry.values() if isinstance(g,dict) and g.get('matches_asset_id'))
    if asset_id not in permitted:raise HTTPException(403,'Machine masks stay hidden until the human review is complete')
    record=s.manifest.get('assets',{}).get(asset_id)
    if not record:raise HTTPException(404,'No recorded image')
    if file_hash(record['path'])!=record['sha256']:raise HTTPException(409,'Frozen image changed')
    return FileResponse(record['path'],media_type='image/png',headers={'Cache-Control':'private, max-age=31536000, immutable'})


class ReviewInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    reviewer:str=Field(min_length=1,max_length=80)
    action:str
    revision:int=Field(ge=0)
    payload:dict=Field(default_factory=dict)


@router.post('/items/{item_id}/reviews',status_code=201)
def submit(item_id:str,body:ReviewInput,request:Request):
    origin=request.headers.get('origin')
    if origin and urlsplit(origin).netloc!=request.headers.get('host') and request.headers.get('sec-fetch-site')!='same-origin':raise HTTPException(403,'Cross-origin review writes denied')
    if request.headers.get('content-type','').split(';')[0]!='application/json':raise HTTPException(415,'Use JSON')
    try:return store().submit(item_id,body.reviewer,body.action,body.revision,body.payload)
    except KeyError:raise HTTPException(404,'Unknown frozen candidate') from None
    except ValueError as e:raise HTTPException(409 if 'another tab' in str(e) else 422,str(e)) from None


# Standalone review service: safe browser validation without production startup hooks.
app=FastAPI(title='IDEOGEN isolated graphic boundary reviews')


@router.get('/evaluation/status')
def evaluation_status(reviewer:str='Mike'):
    """Read-only. GET never freezes, evaluates or executes a detector."""
    from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_v1 import OUTPUT
    s=store();q=s.queue(reviewer)
    progress={'completed':q['completed'],'total':q['total'],
              'holdout_complete':sum(i['state']=='COMPLETE' and i['split']=='HOLDOUT' for i in q['items']),
              'holdout_required':sum(i['split']=='HOLDOUT' for i in q['items'])}
    root=Path(os.environ.get('IDEOGEN_GRAPHIC_EVALUATION_ROOT',str(OUTPUT)))
    if not (root/'result_seal.json').is_file():
        return {'status':'WAITING_FOR_HUMAN_REVIEW' if progress['holdout_complete']<progress['holdout_required'] else 'WAITING_FOR_EXPLICIT_FREEZE_AND_EVALUATION',
                'progress':progress,'evaluation':None}
    evaluation,_,_=read_evaluation(root,s,reviewer)
    return {'status':'EVALUATED','progress':progress,'evaluation':evaluation}


def read_evaluation(root,s,reviewer):
    """Authenticate saved results before exposing frozen human overlays."""
    import json
    from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_v1 import validate_snapshot,GATE,digest
    try:
        seal=json.loads((root/'result_seal.json').read_text())
        if seal['data_kind']=='SYNTHETIC TEST DATA':
            raise ValueError('Synthetic CLI output is not a real review evaluation')
        if seal['gate_sha256']!=digest(GATE):raise ValueError('Decision protocol changed; result is stale')
        for name,expected in seal['hashes'].items():
            if Path(name).name!=name or file_hash(root/name)!=expected:raise ValueError('Saved evaluation hash mismatch')
        snapshot=Path(seal['snapshot_path'])
        if file_hash(snapshot)!=seal['snapshot_sha256']:raise ValueError('Saved evaluation truth hash mismatch')
        if file_hash(snapshot.parent/'workbench_private.json')!=seal['private_evaluation_sha256']:raise ValueError('Private evaluation changed')
        if Path(seal['ledger_root']).resolve()!=s.root.resolve():raise ValueError('Evaluation belongs to another ledger')
        manifest,frozen,_=validate_snapshot(snapshot,s.root)
        if frozen['reviewer']!=reviewer:raise ValueError('Evaluation is for a different reviewer')
        if file_hash(s.manifest_path)!=frozen['manifest_sha256']:raise ValueError('Evaluation belongs to another review queue')
        evaluation=json.loads((root/'evaluation.json').read_text())
        if evaluation['data_kind']!='FROZEN HUMAN EVALUATION':raise ValueError('Not a real frozen evaluation')
        return evaluation,manifest,frozen
    except (ValueError,KeyError,OSError) as e:raise HTTPException(409,'Evaluation unavailable: '+str(e)) from None


@router.get('/evaluation/items/{item_id}')
def evaluation_item(item_id:str,reviewer:str='Mike'):
    import copy
    from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_v1 import OUTPUT
    s=store();root=Path(os.environ.get('IDEOGEN_GRAPHIC_EVALUATION_ROOT',str(OUTPUT)))
    if not (root/'result_seal.json').is_file():raise HTTPException(409,'Waiting for explicit freeze and evaluation')
    result,manifest,frozen=read_evaluation(root,s,reviewer)
    review=next((r for r in frozen['reviews'] if r['candidate_id']==item_id),None)
    if review is None:raise HTTPException(404,'Item is not in this frozen evaluation')
    candidate=copy.deepcopy(next(i for i in manifest['items'] if i['candidate_id']==item_id))
    if candidate['machine'].get('orb'):candidate['machine']['orb'].pop('raw_path',None)
    return {'item':candidate,'review':review,
            'failure':next(r for r in result['failure_cases'] if r['candidate_id']==item_id)}


# Register after all read-only evaluation routes have been defined.
app.include_router(router)

# Read-only experimental definitions; no production startup hooks.
if __package__:
    from backend.visual_retrieval_benchmark_api import router as retrieval_foundation_router
else:
    from visual_retrieval_benchmark_api import router as retrieval_foundation_router
app.include_router(retrieval_foundation_router)
