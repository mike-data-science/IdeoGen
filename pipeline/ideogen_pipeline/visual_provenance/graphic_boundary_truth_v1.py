"""Isolated append-only human truth. Detector workers never import this module."""
import copy
from datetime import datetime,timezone
from ideogen_pipeline.file_locks import acquire_file_lock
import hashlib
import json
import math
import os
from pathlib import Path

import cv2
import numpy as np

VERSION='graphic_boundary_human_truth_v1'
ROOT=Path(__file__).resolve().parents[3]
MANIFEST=ROOT/'artifacts/graphic_boundary_truth_v1/review_manifest.json'
LEDGER=ROOT/'data/human_reviews/graphic_boundary_truth_v1'
SEMANTICS={'GRAPHIC','PHYSICAL_OBJECT','SCENE_TEXT','PERSON','BACKGROUND','MIXED','CANNOT_TELL'}
MASK_DECISIONS={'MASK','DO_NOT_MASK','PARTIAL','UNKNOWN'}
BOUNDARIES={'exact_polygon','approximate_polygon','box_only','semantic_only','unknown'}
FLAGS={'disappears','moves_with_scene','stays_screen_fixed','changes_shape_content','occluded','uncertain'}


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def digest(value):return hashlib.sha256(canonical(value).encode()).hexdigest()
def file_hash(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def now():return datetime.now(timezone.utc).isoformat()


def choice(value,allowed,name):
    if not isinstance(value,str) or value not in allowed:raise ValueError('Choose '+name)
    return value


def reviewer_id(value):
    if not isinstance(value,str) or not value.strip() or len(value)>80:raise ValueError('Reviewer name is required (max80 characters)')
    return value.strip()


def validate_boundary(value,target_bbox):
    kind=choice(value.get('boundary_type'),BOUNDARIES,'boundary quality')
    polygon=value.get('polygon');bbox=value.get('bbox')
    if polygon is not None:
        if not isinstance(polygon,list) or not 3<=len(polygon)<=64:raise ValueError('Polygon needs3–64 points')
        try:
            if any(len(p)!=2 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<=v<=1 for v in p) for p in polygon):raise ValueError()
        except (TypeError,ValueError):raise ValueError('Polygon coordinates must be finite normalized pairs') from None
        polygon=[[round(float(x),6),round(float(y),6)] for x,y in polygon]
        if len({tuple(p) for p in polygon})!=len(polygon):raise ValueError('Polygon has duplicate points')
        area=abs(sum(polygon[i][0]*polygon[(i+1)%len(polygon)][1]-polygon[(i+1)%len(polygon)][0]*polygon[i][1] for i in range(len(polygon))))/2
        if area<1e-7:raise ValueError('Polygon has no area')
        def cross(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        for i,a in enumerate(polygon):
            b=polygon[(i+1)%len(polygon)]
            for j in range(i+2,len(polygon)):
                if i==0 and j==len(polygon)-1:continue
                c=polygon[j];d=polygon[(j+1)%len(polygon)]
                if cross(a,b,c)*cross(a,b,d)<=0 and cross(c,d,a)*cross(c,d,b)<=0 and max(min(a[0],b[0]),min(c[0],d[0]))<=min(max(a[0],b[0]),max(c[0],d[0])) and max(min(a[1],b[1]),min(c[1],d[1]))<=min(max(a[1],b[1]),max(c[1],d[1])):raise ValueError('Polygon edges cross or overlap')
    if bbox is not None:
        if not isinstance(bbox,list) or len(bbox)!=4 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in bbox):raise ValueError('Invalid bbox')
        x,y,w,h=bbox
        if min(x,y)<0 or min(w,h)<=0 or x+w>1.000001 or y+h>1.000001:raise ValueError('BBox outside frame')
        bbox=[round(float(v),6) for v in bbox]
    if kind in {'exact_polygon','approximate_polygon'} and polygon is None:raise ValueError('Draw a polygon, or choose box/unknown quality')
    if kind=='box_only' and bbox is None:raise ValueError('Box annotation needs a bbox')
    if kind in {'semantic_only','unknown'} and (polygon is not None or bbox is not None):raise ValueError('Semantic/unknown truth cannot contain a pixel boundary')
    return {'boundary_type':kind,'polygon':polygon,'bbox':bbox,
            'outside_polygon':choice(value.get('outside_polygon','UNKNOWN'),{'UNKNOWN','SCENE_CHECKED'},'outside-boundary evidence'),
            'boundary_action':choice(value.get('boundary_action','UNKNOWN'),{'ACCEPT','SHRINK','EXPAND','REDRAW','UNKNOWN'},'boundary action')}


class Store:
    def __init__(self,manifest=MANIFEST,root=LEDGER):
        self.manifest_path=Path(manifest);self.root=Path(root)
        if self.root.resolve().is_relative_to(ROOT/'artifacts'):raise ValueError('Human answers must live outside Git artifacts')
        raw=self.manifest_path.read_text();self.manifest_sha256=hashlib.sha256(raw.encode()).hexdigest()
        self.manifest=json.loads(raw);self.items={i['candidate_id']:i for i in self.manifest['items']}
        if self.manifest.get('version')!=VERSION:raise ValueError('Unsupported graphic truth contract')
        if len(self.items)!=len(self.manifest['items']):raise ValueError('Duplicate review candidates')
        seal=self.manifest.get('prediction_seal')
        if seal and (file_hash(seal['path'])!=seal['sha256'] or json.loads(Path(seal['path']).read_text())['review_items_digest']!=digest(self.manifest['items'])):raise ValueError('Frozen review items/predictions changed')

    def decode(self,raw):
        rows=[];previous=None
        for line in raw.splitlines():
            if not line.strip():continue
            row=json.loads(line)
            if row.get('schema')!=VERSION:raise ValueError('Human ledger has an incompatible schema')
            if row['previous_review_id']!=previous or row['review_id']!='gbt_'+digest({k:v for k,v in row.items() if k!='review_id'}):raise ValueError('Human ledger integrity failed')
            if row['manifest_sha256']!=self.manifest_sha256:raise ValueError('Review manifest changed')
            previous=row['review_id'];rows.append(row)
        return rows

    def rows(self):
        path=self.root/'reviews.jsonl'
        return self.decode(path.read_text()) if path.exists() else []

    def latest(self,item,reviewer,rows=None):
        return next((copy.deepcopy(r) for r in reversed(self.rows() if rows is None else rows) if r['candidate_id']==item and r['reviewer']==reviewer),None)

    def queue(self,reviewer):
        reviewer=reviewer_id(reviewer);rows=self.rows();items=[]
        for i in self.items.values():
            row=self.latest(i['candidate_id'],reviewer,rows)
            items.append({'candidate_id':i['candidate_id'],'title':i['title'],'split':i['split'],
                'scene_control':bool(i.get('control_role') and i['control_role']!='recurrence_candidate'),
                'state':row['state'] if row else 'UNREVIEWED','semantic_class':row['semantic_class'] if row else None,
                'confidence':row['confidence'] if row else None,'mask_decision':row['mask_decision'] if row else None,
                'boundary_unknown':bool(row and row['boundary'] and row['boundary']['boundary_type']=='unknown')})
        return {'items':items,'total':len(items),'completed':sum(i['state']=='COMPLETE' for i in items),'skipped':sum(i['state']=='SKIPPED' for i in items)}

    def public(self,item_id,reviewer):
        item=self.items[item_id];row=self.latest(item_id,reviewer_id(reviewer))
        result={k:copy.deepcopy(item[k]) for k in ['candidate_id','title','source_family','split','frame_id','timestamp_ms','bbox','shape','frames']}
        # Public frame records contain only pinned image identities, never filenames/roles/predictions.
        result['frames']=[{k:v for k,v in frame.items() if k not in {'path','source_path'}} for frame in result['frames']]
        result['review']=row
        if row and row['state']=='COMPLETE':result['machine']=copy.deepcopy(item.get('machine',{}))
        return result

    def submit(self,item_id,reviewer,action,revision,payload):
        item=self.items[item_id];reviewer=reviewer_id(reviewer)
        if not isinstance(payload,dict):raise ValueError('Review payload must be an object')
        self.root.mkdir(parents=True,exist_ok=True)
        with (self.root/'reviews.jsonl').open('a+',encoding='utf-8') as stream:
            acquire_file_lock(stream);stream.seek(0);rows=self.decode(stream.read());prior=self.latest(item_id,reviewer,rows)
            expected=prior['revision'] if prior else 0
            if revision!=expected:raise ValueError('Review changed in another tab; reload')
            row=copy.deepcopy(prior) if prior else {'schema':VERSION,'reviewer':reviewer,'candidate_id':item_id,
                'source_family':item['source_family'],'frame_id':item['frame_id'],'timestamp_ms':item['timestamp_ms'],'target_bbox':item['bbox'],
                'semantic_class':None,'mask_decision':None,'confidence':None,'boundary':None,'temporal_identity':None,'screen_locked':None,
                'temporal_flags':[],'notes':'','blind_phase':None,'created_at':now(),'manifest_sha256':self.manifest_sha256}
            if action=='SEMANTIC':
                if set(payload)!={'semantic_class'}:raise ValueError('Blind phase accepts only semantic_class, never machine data')
                if row['blind_phase'] is not None:raise ValueError('The blind semantic answer is sealed')
                value=choice(payload['semantic_class'],SEMANTICS,'visible object')
                row.update(semantic_class=value,blind_phase={'semantic_class':value,'sealed_at':now(),'machine_visible':False},state='SEMANTIC_SEALED')
            elif action=='SKIP':
                if payload:raise ValueError('Skip does not accept answers')
                if row.get('state')=='COMPLETE':raise ValueError('Completed truth cannot be skipped; preserve the revision')
                row['state']='SKIPPED'
            elif action=='COMPLETE':
                if row.get('state')=='COMPLETE':raise ValueError('Completed human truth is sealed before machine evidence is revealed')
                allowed={'mask_decision','boundary_type','polygon','bbox','outside_polygon','boundary_action','temporal_identity','screen_locked','temporal_flags','confidence','notes'}
                if set(payload)-allowed:raise ValueError('Completion cannot rewrite blind or machine data')
                if row['blind_phase'] is None:raise ValueError('Seal the blind object decision first')
                mask=choice(payload.get('mask_decision'),MASK_DECISIONS,'mask decision')
                boundary=validate_boundary(payload,item['bbox'])
                if mask in {'DO_NOT_MASK','UNKNOWN'} and boundary['boundary_type'] not in {'semantic_only','unknown'}:raise ValueError('No pixel boundary for a no-mask/unknown decision')
                if mask in {'MASK','PARTIAL'} and boundary['boundary_type']=='semantic_only':raise ValueError('Mark boundary unknown or annotate it')
                if mask in {'MASK','PARTIAL'} and boundary['boundary_type']!='unknown' and boundary['boundary_action']=='UNKNOWN':raise ValueError('Explicitly accept,adjust or redraw the boundary; proposals are not human answers')
                flags=payload.get('temporal_flags',[])
                if not isinstance(flags,list) or any(not isinstance(f,str) or f not in FLAGS for f in flags):raise ValueError('Invalid temporal flags')
                notes=payload.get('notes','')
                if not isinstance(notes,str) or len(notes)>2000:raise ValueError('Notes must be text (max2000 characters)')
                row.update(mask_decision=mask,boundary=boundary,
                    temporal_identity=choice(payload.get('temporal_identity'),{'SAME','DIFFERENT','PARTIAL','UNKNOWN'},'temporal identity'),
                    screen_locked=choice(payload.get('screen_locked'),{'YES','NO','UNKNOWN'},'screen-space behavior'),
                    temporal_flags=sorted(set(flags)),confidence=choice(payload.get('confidence'),{'HIGH','MEDIUM','LOW'},'confidence'),notes=notes,state='COMPLETE')
            else:raise ValueError('Unknown review action')
            row.update(revision=expected+1,updated_at=now(),previous_review_id=rows[-1]['review_id'] if rows else None)
            row.pop('review_id',None);row['review_id']='gbt_'+digest(row)
            stream.seek(0,2);stream.write(canonical(row)+'\n');stream.flush();os.fsync(stream.fileno())
        return row


def immutable_json(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as stream:stream.write(canonical(value)+'\n')
    path.chmod(0o444)


def verify_predictions(manifest):
    seal=manifest.get('prediction_seal')
    if not seal:return
    if file_hash(seal['path'])!=seal['sha256']:raise ValueError('Prediction seal changed')
    for path,digest_ in json.loads(Path(seal['path']).read_text())['hashes'].items():
        if file_hash(path)!=digest_:raise ValueError('Frozen prediction/input changed: '+path)


def freeze(store,reviewer,destination,allow_partial=False):
    verify_predictions(store.manifest)
    reviewer=reviewer_id(reviewer);path=store.root/'reviews.jsonl'
    if path.exists():
        with path.open() as stream:
            acquire_file_lock(stream, shared=True);raw=stream.read();rows=store.decode(raw)
    else:raw='';rows=[]
    latest=[store.latest(i,reviewer,rows) for i in store.items]
    complete=[r for r in latest if r and r['state']=='COMPLETE']
    if not complete or (len(complete)!=len(store.items) and not allow_partial):raise ValueError('Complete the queue first, or explicitly freeze a nonempty partial review')
    sealed=datetime.fromisoformat(store.manifest['prediction_sealed_at'])
    if any(datetime.fromisoformat(r['blind_phase']['sealed_at'])<=sealed for r in complete):raise ValueError('Prediction seal must predate human decisions')
    value={'schema':VERSION,'frozen_at':now(),'reviewer':reviewer,'manifest_path':str(store.manifest_path.resolve()),
        'manifest_sha256':file_hash(store.manifest_path),'ledger_sha256':hashlib.sha256(raw.encode()).hexdigest(),
        'prediction_sealed_at':store.manifest['prediction_sealed_at'],'items_expected':len(store.items),'completed':len(complete),
        'partial':len(complete)!=len(store.items),'reviews':complete,'rule':'Evaluation truth only; never detector input.'}
    destination=Path(destination)
    if destination.resolve().is_relative_to(ROOT/'artifacts'):raise ValueError('Human snapshots must stay outside Git artifacts')
    immutable_json(destination/'truth.json',value)
    immutable_json(destination/'manifest.json',{'truth_sha256':file_hash(destination/'truth.json'),'manifest_sha256':value['manifest_sha256'],
        'review_manifest_path':str(store.manifest_path.resolve()),'completed':len(complete),'prediction_sealed_at':value['prediction_sealed_at']})
    return value


def polygon_mask(shape,polygon):
    h,w=shape[:2];result=np.zeros((h,w),np.uint8)
    if polygon:cv2.fillPoly(result,[np.rint(np.array(polygon)*[w-1,h-1]).astype(np.int32)],1)
    return result>0


def pixel_scores(predicted,boundary,target_bbox):
    result={'precision':None,'recall':None,'iou':None,'graphic_pixels_masked':None,'scene_pixels_masked':None,
        'overreach_pixels':None,'underreach_pixels':None,'truth_quality':boundary.get('boundary_type','unknown'),
        'uncertainty':'Semantic/box truth is not pixel truth; outside a conservative outline remains UNKNOWN unless explicitly checked.'}
    if boundary.get('boundary_type') not in {'exact_polygon','approximate_polygon'}:return result
    from .graphic_boundary_validation_v1 import rectangle
    domain=rectangle(predicted.shape,target_bbox);graphic=polygon_mask(predicted.shape,boundary['polygon'])&domain
    result['graphic_pixels_masked']=int((predicted&graphic).sum())
    if boundary.get('outside_polygon')!='SCENE_CHECKED':return result
    scene=domain&~graphic;tp=int((predicted&graphic).sum());fp=int((predicted&scene).sum());fn=int((~predicted&graphic).sum())
    result.update(precision=tp/(tp+fp) if tp+fp else None,recall=tp/(tp+fn) if tp+fn else None,
        iou=tp/(tp+fp+fn) if tp+fp+fn else None,scene_pixels_masked=fp,overreach_pixels=fp,underreach_pixels=fn,
        uncertainty='Target-scoped polygon metrics; approximate outlines reported separately from exact outlines.')
    return result
