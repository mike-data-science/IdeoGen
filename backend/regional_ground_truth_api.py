"""E3 review-only API. Reads frozen media; writes only its isolated append-only ledger."""
from functools import lru_cache
import os
from pathlib import Path
import re
from urllib.parse import urlsplit
from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from ideogen_pipeline.regional_ground_truth.dataset import DEFAULT, decode
from ideogen_pipeline.regional_ground_truth.store import ReviewStore
from ideogen_pipeline.regional_ground_truth.evaluation import coverage

router = APIRouter(prefix='/api/system-lab/ground-truth-v1', tags=['isolated-human-ground-truth'])


def store():
    root=Path(os.environ.get('IDEOGEN_E3_REVIEW_ROOT',str(DEFAULT)))
    try:return ReviewStore(root)
    except FileNotFoundError:raise HTTPException(503,'Ground truth queue is not prepared; run the E3 preparation script') from None


@router.get('/queue')
def queue(reviewer: str = ''):
    s=store();rows=s.rows();latest={r['item_id']:r for r in rows if r['reviewer']['id']==reviewer};done={key for key,row in latest.items() if row['completed']}
    return {'benchmark_version':s.manifest['benchmark_version'],'items':[{'item_id':i['item_id'],'title':i['title'],'timestamp_ms':i['edited_timestamp_ms'],'region':i['region']['name'],'completed':i['item_id'] in done} for i in s.manifest['items']],
      'completed':len(done),'coverage':coverage(s.manifest,rows),'production_read_only':True}


@router.get('/items/{item_id}')
def detail(item_id: str, reviewer: str = 'viewer'):
    s=store()
    try:return s.public_item(item_id,reviewer)
    except KeyError:raise HTTPException(404,'Unknown frozen review item') from None
    except ValueError as e:raise HTTPException(422,str(e)) from None


@router.get('/images/{image_hash}')
def image(image_hash: str):
    s=store()
    if not re.fullmatch('[a-f0-9]{64}',image_hash):raise HTTPException(404,'Unknown image')
    known={h for item in s.items.values() for h in [item['query_image_hash'],*[f['image_hash'] for f in item['preview_frames']]]}
    if image_hash not in known:raise HTTPException(404,'Image is not pinned to this benchmark')
    path=s.root/'images'/(image_hash+'.jpg')
    return FileResponse(path,media_type='image/jpeg',headers={'Cache-Control':'private, max-age=31536000, immutable'})


@lru_cache(maxsize=96)
def preview(path, at_ms, size, mtime_ns):
    # Existing bounded one-frame decoder; cache identity changes when the underlying file changes.
    import cv2
    frame=decode(path,at_ms);ok,data=cv2.imencode('.jpg',frame,[cv2.IMWRITE_JPEG_QUALITY,86])
    if not ok:raise ValueError('No preview image')
    return data.tobytes()


@router.get('/items/{item_id}/preview')
def seek_frame(item_id: str, reviewer: str, kind: str, at_ms: int = Query(ge=0)):
    s=store();item=s.items.get(item_id)
    if not item:raise HTTPException(404,'Unknown review item')
    if kind=='source':
        prior=s.latest(item_id,reviewer)
        if not prior or not prior['machine_evidence_revealed']:raise HTTPException(403,'Save a blind decision and reveal evidence first')
        path=item['source_path'];allowed=any(a<=at_ms<=b for a,b in item['machine']['windows'])
    elif kind=='edited':
        path=item['edited_path'];allowed=0<=at_ms<item['edited_duration_ms'] and abs(at_ms-item['edited_timestamp_ms'])<=5000
    else:raise HTTPException(422,'Preview kind must be source or edited')
    if not path or not allowed:raise HTTPException(422,'Preview is outside the bounded inspection window')
    try:
        stat=Path(path).stat();body=preview(path,at_ms,stat.st_size,stat.st_mtime_ns)
    except Exception:raise HTTPException(404,'Cached media frame unavailable') from None
    return Response(body,media_type='image/jpeg',headers={'Cache-Control':'private, max-age=3600'})


class ReviewInput(BaseModel):
    reviewer: str = Field(min_length=1,max_length=80)
    action: str
    expected_revision: int = Field(ge=0)
    payload: dict = Field(default_factory=dict)


@router.post('/items/{item_id}/reviews',status_code=201)
def submit(item_id: str, body: ReviewInput, request: Request):
    origin=request.headers.get('origin')
    # Same-origin JSON writes; no broad production CORS/config changes.
    if origin and urlsplit(origin).netloc!=request.headers.get('host') and request.headers.get('sec-fetch-site')!='same-origin':raise HTTPException(403,'Cross-origin review writes are not allowed')
    if request.headers.get('content-type','').split(';')[0]!='application/json':raise HTTPException(415,'Review writes require JSON')
    try:
        s=store();return s.submit(item_id,body.reviewer,body.action,body.expected_revision,body.payload)
    except KeyError:raise HTTPException(404,'Unknown frozen review item') from None
    except ValueError as e:raise HTTPException(409 if 'another tab' in str(e) else 422,str(e)) from None


# Standalone development/fixture server: no workers or production startup imports.
app=FastAPI(title='IDEOGEN isolated E3 reviews')
app.include_router(router)
