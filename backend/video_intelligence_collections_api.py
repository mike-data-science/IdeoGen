"""Collection views/actions inside Video Intelligence; durable worker state stays in jobs DB."""
from pathlib import Path
import json
import os
import subprocess
import sys
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from ideogen_pipeline.video_intelligence.automated.cli import runtime
from ideogen_pipeline.video_intelligence.automated.contracts import collection_config

router=APIRouter(prefix='/api/video-intelligence/collections',tags=['video-intelligence'])
class CollectionInput(BaseModel):
    name:str=Field(min_length=1,max_length=160)
    inputs:list[dict]=Field(min_length=1,max_length=100)
    policy:dict=Field(default_factory=dict)


if __package__:from . import video_intelligence_collection_views as views
else:import video_intelligence_collection_views as views

def engine():return runtime()

def required(cid):
    e=engine()
    try:e.store.get(cid)
    except KeyError:raise HTTPException(404,'Analysis collection not found')
    return e

@router.get('')
def collections():
    e=engine()
    return {'schema_version':'analysis_collection_list_v1','items':[views.collection_view(e,r['collection_id']) for r in e.store.list()]}

@router.post('/preview')
def preview(body:CollectionInput):
    try:return views.preview_inputs(engine(),body.model_dump())
    except ValueError as error:raise HTTPException(422,str(error))

@router.post('',status_code=201)
def create(body:CollectionInput):
    try:return engine().store.create(collection_config(body.model_dump()))
    except ValueError as error:raise HTTPException(422,str(error))

@router.get('/{cid}')
def detail(cid:str):
    e=required(cid)
    if __package__:from .analyzer_quality import load_summary
    else:from analyzer_quality import load_summary
    return {**views.collection_view(e,cid),'preview':views.collection_preview(e,cid,lightweight=True),'quality':load_summary(cid,e.store.path,e.registry.root)}

def source_operations_projection(cid, item_id=None):
    if __package__:from .source_operations import load
    else:from source_operations import load
    try:return load(cid,item_id=item_id)
    except KeyError:raise HTTPException(404,'Source or collection not found')

@router.get('/{cid}/sources/operations')
def source_operations(cid:str):return source_operations_projection(cid)

@router.get('/{cid}/sources/operations/{item_id}')
def source_operation_detail(cid:str,item_id:str):return source_operations_projection(cid,item_id)

@router.get('/{cid}/items')
def items(cid:str,offset:int=0,limit:int=30,platform:str|None=None,state:str|None=None,match:str|None=None,view:str|None=None,
          creator:str|None=None,trust:str|None=None,media:str|None=None):
    if offset<0 or not 1<=limit<=100:raise HTTPException(422,'Invalid page bounds')
    e=required(cid);rows=e.store.items(cid)
    by_source={r.get('record_id'):r for r in rows if r['role']=='source'}
    for row in rows:
        if row['role']=='source':
            linked=[r for r in rows if row.get('record_id') and r.get('matched_source_id')==row['record_id'] and (r.get('match') or {}).get('verdict')=='EXACT_SOURCE']
            row['linked_reference_count']=len(linked);row['linked_references']=[views.item_view(e,r) for r in linked[:6]]
        elif row.get('matched_source_id'):
            parent=by_source.get(row['matched_source_id'],{})
            row['matched_source_title']=parent.get('title');row['matched_source_identity_id']=parent.get('source_identity_id');row['matched_source']={k:parent.get(k) for k in ['item_id','title','duration_s','source_identity_id']};row['matched_source']['thumbnail']=views.thumbnail(e,parent)
    try:
        if __package__:from .video_intelligence_api import _project_index
        else:from video_intelligence_api import _project_index
        identities=_project_index()['source_identities']
        for row in rows:
            owner=next((i for i in identities if row.get('record_id') in i.get('dataset_source_ids',[])),None)
            if owner:row['source_identity_id']=owner['source_id']
        for row in rows:
            if row.get('matched_source'):
                row['matched_source']['source_identity_id']=by_source.get(row.get('matched_source_id'),{}).get('source_identity_id')
    except HTTPException:
        pass  # Collection inspection remains available when the optional Library index is offline.
    if view not in {None,'Sources','Social references','Source matches','Unmatched','Probable matches'}:
        raise HTTPException(422,'Unknown collection view')
    def in_view(row):
        verdict=(row.get('match') or {}).get('verdict')
        if not view:return True
        if view=='Sources':return row['role']=='source'
        if view=='Social references':return row['role']=='reference'
        if view=='Source matches':return verdict=='EXACT_SOURCE'
        if view=='Probable matches':return verdict in {'PROBABLE_SOURCE','AMBIGUOUS'}
        return row['role']=='reference' and verdict in {None,'NO_MATCH'}
    rows=[r for r in rows if in_view(r) and (not platform or r.get('platform')==platform) and (not state or r['state']==state)
        and (not match or (r.get('match') or {}).get('verdict')==match) and (not creator or creator.lower() in str(r.get('creator') or '').lower())
        and (not trust or r.get('trust_tier')==trust) and (not media or bool(r.get('media'))==(media=='available'))]
    page=[]
    for row in rows[offset:offset+limit]:
        projected=views.item_view(e,row)
        if row['role']=='source':
            projected['source_spans']=[span for r in row.get('linked_references',[]) for span in views.alignment_view(e,r)['retained']][:120]
        elif view in {'Source matches','Probable matches'}:projected['alignment']=views.alignment_view(e,row)
        page.append(projected)
    return {'schema_version':'analysis_collection_items_v1','items':page,'total':len(rows),'offset':offset}

@router.get('/{cid}/insights')
def insights(cid:str):return views.insights_view(required(cid),cid)

@router.get('/{cid}/dry-run')
def dry_run(cid:str):return required(cid).dry_run(cid)

@router.post('/{cid}/discover')
def discover(cid:str,refresh:bool=False):return required(cid).discover(cid,refresh=refresh)

@router.post('/{cid}/actions/{action}',status_code=202)
def action(cid:str,action:str):
    e=required(cid)
    if action not in {'start','pause','resume','retry'}:raise HTTPException(422,'Unknown collection action')
    result=e.store.command(cid,action)
    if action!='pause':launch_worker(e)
    return result

@router.get('/{cid}/items/{item_id}/evidence')
def evidence(cid:str,item_id:str):
    e=required(cid);item=next((r for r in e.store.items(cid) if r['item_id']==item_id),None)
    if not item:raise HTTPException(404,'Collection item not found')
    return {'schema_version':'analysis_collection_evidence_v1','item':views.item_view(e,item),
            'evidence':views.cached_evidence(e,item),'alignment':views.alignment_view(e,item)}

@router.get('/{cid}/items/{item_id}/media')
def media(cid:str,item_id:str):
    e=required(cid);row=next((r for r in e.store.items(cid) if r['item_id']==item_id),None)
    if not row:raise HTTPException(404,'Cached media unavailable')
    path=e.assets.path(row['media']) if row.get('media') else Path(row.get('cache',{}).get('media_path',''))
    if not path.is_file():raise HTTPException(404,'Cached media unavailable')
    return FileResponse(path)


def launch_worker(e=None):
    e=e or engine()
    root=Path(__file__).resolve().parents[1]
    env={**os.environ,'PYTHONPATH':str(root/'pipeline')+os.pathsep+str(root)}
    with (e.work/'collection_worker.log').open('ab') as output:
        subprocess.Popen([sys.executable,'-m','ideogen_pipeline.video_intelligence.automated.cli',
            '--db',str(e.store.path),'--registry',str(e.registry.root),'work'],cwd=root,env=env,
            stdout=output,stderr=output,start_new_session=True)


def recover_collections():
    e=engine()
    if any(c['status'] in {'QUEUED','RUNNING'} or e.store.pending_acquisitions(c['collection_id']) and c['status']!='PAUSED' for c in e.store.list()):launch_worker(e)


@router.post('/{cid}/items/{item_id}/deep',status_code=202)
def request_deep(cid:str,item_id:str):
    e=required(cid)
    if e.store.get(cid)['status'] in {'QUEUED','RUNNING'}:raise HTTPException(409,'Collection is active; wait before requesting deeper analysis')
    row=next((r for r in e.store.items(cid) if r['item_id']==item_id),None)
    if not row or not row.get('media'):raise HTTPException(409,'Download this item before deep analysis')
    if row.get('reference_dna'):row.setdefault('previous_reference_dna',[]).append(row['reference_dna'])
    row.update(deep_requested=True,deep_analysis_status=None,reference_dna=None,state='FAST_ANALYZED' if row.get('analysis') else 'DOWNLOADED')
    e.store.save_item(cid,row);result=e.store.update(cid,status='QUEUED');launch_worker(e)
    return result


@router.get('/{cid}/worker-status')
def worker_status(cid:str):
    from ideogen_pipeline.video_intelligence.automated.acquisition import AcquisitionCoordinator
    return AcquisitionCoordinator(required(cid).store).status(cid)

class RouteWorker(BaseModel):
    item_ids:list[str]|None=Field(default=None,max_length=12)
    platform:str|None=None
    retry:bool=False
    preview:bool=False

@router.post('/{cid}/route-to-worker')
def route_to_worker(cid:str,body:RouteWorker):
    from ideogen_pipeline.video_intelligence.automated.acquisition import AcquisitionCoordinator
    if body.platform not in {None,'youtube','instagram','tiktok'}:raise HTTPException(422,'Unknown platform')
    try:return AcquisitionCoordinator(required(cid).store).route(cid,**body.model_dump())
    except ValueError as error:raise HTTPException(409,str(error))


def quality_projection(call):
    try:return call()
    except KeyError:raise HTTPException(404,'Collection/reference not found')
    except ValueError:raise HTTPException(422,'Invalid diagnostic filter')

@router.get('/{cid}/quality')
def analyzer_quality(cid:str):
    if __package__:from .analyzer_quality import load_summary
    else:from analyzer_quality import load_summary
    return quality_projection(lambda:load_summary(cid))

@router.get('/{cid}/quality/references')
def match_diagnostics(cid:str,stage:str='references',diagnostic:str|None=None,offset:int=0,limit:int=12):
    if __package__:from .analyzer_quality import reference_list
    else:from analyzer_quality import reference_list
    return quality_projection(lambda:reference_list(cid,stage=stage,diagnostic=diagnostic,offset=offset,limit=limit))

@router.get('/{cid}/quality/references/{item_id}')
def match_diagnostic_detail(cid:str,item_id:str):
    if __package__:from .analyzer_quality import reference_detail
    else:from analyzer_quality import reference_detail
    return quality_projection(lambda:reference_detail(cid,item_id))
