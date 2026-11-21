#!/usr/bin/env python3
"""Freeze the existing36 proposals +13 development controls. No human answers."""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

from run_fixed_candidate_verifier_v1 import ROOT,read,save,sha
from run_graphic_boundary_validation_v1 import publish_image
from ideogen_pipeline.visual_provenance.benchmark import decode
from ideogen_pipeline.visual_provenance.graphic_mask_holdout_v1 import mask_policies
from ideogen_pipeline.visual_provenance.graphic_boundary_truth_v1 import digest
from ideogen_pipeline.visual_provenance.fixed_candidate_verifier_v1 import content_geometry

OUT=ROOT/'artifacts/graphic_boundary_truth_v1'
HOLD=ROOT/'artifacts/graphic_mask_holdout_v1'
BOUND=ROOT/'artifacts/graphic_boundary_validation_v1'
CAT=ROOT/'artifacts/reusable_graphic_identity_v1'
FIXED=ROOT/'artifacts/regional_fixed_candidate_verifier_v1'


def prepare():
    if (OUT/'review_manifest.json').exists():raise ValueError('Review manifest already frozen; never rebuild after labeling')
    for seal_name,hash_key in [('execution_seal.json','hashes'),('diagnostic_seal.json','hashes')]:
        for path,digest_ in read(HOLD/seal_name)[hash_key].items():
            if sha(HOLD/path)!=digest_:raise ValueError('Holdout seal changed: '+path)
    proposals=read(ROOT/'artifacts/graphic_mask_holdout_truth_v1/review_items.json')['items'];assert len(proposals)==36
    frames={r['frame_id']:r for r in read(HOLD/'frame_manifest.json')}
    sources={s['sha256']:s for s in read(HOLD/'holdout_manifest.json')['sources']}
    for source in read(CAT/'discovery_plan.json')['sources']:
        sources[source['media_id']]={'path':source['path'],'duration_ms':source['duration_ms']}
    for key,r in read(BOUND/'machine_inputs.json')['source_frames'].items():
        frames[key]={**r,'path':str((CAT if r['root']=='catalog' else FIXED)/r['path'])}
    for key,r in read(FIXED/'frame_cache_manifest.json').items():frames.setdefault(key,{**r,'path':str(FIXED/r['path'])})
    feature_cases={r['frame_or_view_id']:HOLD/r['path'] for r in read(HOLD/'cases/index.json')['cases']}
    identities={i['graphic_identity_id']:i for i in read(CAT/'sealed_graphic_identities.json')['identities']}
    controls={i['control_id']:i for i in read(BOUND/'machine_inputs.json')['negative_control_proposals']}
    mask_rows=read(BOUND/'sealed_masks.json')['masks'];assets={};new_decodes=0
    def frame(key):
        nonlocal new_decodes
        if key not in frames:
            media,t=key.rsplit(':',1);source=sources.get(media)
            if not source or not 0<=int(t)<source['duration_ms']:return None
            image=decode(source['path'],int(t));filename=hashlib.sha256(key.encode()).hexdigest()[:24]+'.png'
            r=publish_image(OUT/'context_frames'/filename,image);frames[key]=r;new_decodes+=1
        r=frames[key];path=Path(r['path']);digest_=sha(path)
        if r.get('sha256') and r['sha256']!=digest_:raise ValueError('Pinned frame changed')
        image=cv2.imread(str(path))
        if image is None:raise ValueError('Unreadable frame')
        assets[digest_]={'path':str(path.resolve()),'sha256':digest_,'kind':'FRAME'}
        return digest_,image
    items=[]
    for index,p in enumerate(proposals):
        path=HOLD/'projected_masks'/(hashlib.sha256(p['frame_id'].encode()).hexdigest()[:20]+'.png')
        items.append({'candidate_id':p['item_id'],'source_family':p['source_family'],'frame_id':p['frame_id'],'bbox':p['bbox'],
             'split':'HOLDOUT','title':f'Holdout {index+1:02d} · highlighted window','control_role':None,'mask_path':str(path),
             'predicted_semantic':'UNKNOWN','source_proposal_id':p['item_id']})
    for index,m in enumerate(mask_rows):
        original=identities.get(m['graphic_identity_id']) or controls[m['graphic_identity_id']]
        role=controls.get(m['graphic_identity_id'],{}).get('proposed_role')
        if m['graphic_identity_id']=='graphic_957ad1ec872db584d8f2':role='plant'
        items.append({'candidate_id':f'development_{index+1:02d}','source_family':m['anchor_frame_id'].split(':')[0],
            'frame_id':m['anchor_frame_id'],'bbox':m['bbox'],'split':'DEVELOPMENT_CONTROL','title':f'Development control {index+1:02d}',
            'control_role':role or 'recurrence_candidate','mask_path':str(BOUND/m['active_path']),
            'predicted_semantic':m['semantic_state'],'template_identity':m['graphic_identity_id']})
    assert len(items)==49
    pinned={str(HOLD/'preregistered_policy.json'):sha(HOLD/'preregistered_policy.json'),str(HOLD/'execution_seal.json'):sha(HOLD/'execution_seal.json'),
            str(BOUND/'sealed_masks.json'):sha(BOUND/'sealed_masks.json')}
    for item in items:
        target_id,image=frame(item['frame_id']);media,t=item['frame_id'].rsplit(':',1);t=int(t)
        item.update(timestamp_ms=t,shape=list(image.shape),frames=[])
        for delta in [-500,-250,0,250,500]:
            record=frame(media+':'+str(t+delta))
            item['frames'].append({'image_id':record[0] if record else None,'timestamp_ms':t+delta,'delta_ms':delta,
                'guide':'Same normalized screen coordinates; guide only, not a tracked boundary','decoded_pts_ms':None})
        mask=cv2.imread(item.pop('mask_path'),cv2.IMREAD_GRAYSCALE)>0
        machine={'semantic':item.pop('predicted_semantic'),'masks':{},'orb':None,'geometry':None,
                 'mask_semantics':'Operational prediction, not human truth. Empty support is an abstention, not proof of scene content.'}
        for policy,m in mask_policies(mask).items():
            # Publish once per identical mask. Image bytes remain independent of future reviews.
            _,encoded=cv2.imencode('.png',m.astype(np.uint8)*255);asset=hashlib.sha256(encoded.tobytes()).hexdigest();path=OUT/'frozen_masks'/(asset+'.png')
            if not path.exists():publish_image(path,m.astype(np.uint8)*255)
            actual=sha(path);assets[actual]={'path':str(path.resolve()),'sha256':actual,'kind':'MACHINE_MASK'}
            machine['masks'][policy]={'asset_id':actual,'area_pixels':int(m.sum())}
        if item['frame_id'] in feature_cases:
            path=feature_cases[item['frame_id']];pinned[str(path)]=sha(path);groups={}
            with np.load(path,allow_pickle=False) as f:
                offset,extent=content_geometry(image.shape)
                for policy in ['unmasked','current','eroded','expanded']:
                    points=f[policy+'_points'];sizes=f[policy+'_size']
                    groups[policy]={'points':((points-offset)/extent).tolist(),'nominal_radii':(sizes[:,None]/np.sqrt(2)/extent).tolist(),
                        'keypoints':len(points),'recording':'Frozen ORB900; nominal patch disk, not exact BRIEF dependencies'}
            machine['orb']={'groups':groups,'raw_path':str(path),'raw_sha256':sha(path),'footprint_state':'NOMINAL_PROXY'}
        elif item.get('template_identity') in identities:
            identity=identities[item['template_identity']];offset,extent=content_geometry(image.shape)
            machine['orb']={'groups':{'unmasked':{'points':((np.array(identity['template_points'])-offset)/extent).tolist(),
                         'nominal_radii':None,'keypoints':len(identity['template_points']),'recording':'Recorded template subset only; size/angle/octave unavailable'}},'footprint_state':'UNKNOWN'}
        item['machine']=machine
        for f in item['frames']:
            if f['image_id']:pinned[assets[f['image_id']]['path']]=assets[f['image_id']]['sha256']
        for m in machine['masks'].values():pinned[assets[m['asset_id']]['path']]=assets[m['asset_id']]['sha256']
    sealed_at=datetime.now(timezone.utc).isoformat()
    save(OUT/'prediction_seal.json',{'sealed_at':sealed_at,'hashes':pinned,'review_items_digest':digest(items),
         'thresholds_changed':False,'human_labels_read':False,'prediction_sources':['graphic_mask_holdout_v1','graphic_boundary_validation_v1'],
         'new_model_or_ORB_execution':False})
    save(OUT/'review_manifest.json',{'version':'graphic_boundary_human_truth_v1','items':items,'assets':assets,
         'holdout_items':36,'development_controls':13,'prediction_sealed_at':sealed_at,
         'prediction_seal':{'path':str(OUT/'prediction_seal.json'),'sha256':sha(OUT/'prediction_seal.json')},
         'new_bounded_context_decodes':new_decodes,'ledger_root':str(ROOT/'data/human_reviews/graphic_boundary_truth_v1'),
         'truth_policy':'Human labels are evaluation evidence, never detector input. Development controls never enter holdout metrics.'})
    save(OUT/'blind_protocol.json',{'steps':['Seal object identity without machine data','Choose mask/no-mask/partial/unknown independently','Optional conservative boundary + temporal judgment','Save human truth; then inspect frozen machine evidence'],
         'boundary_rule':'When uncertain, keep real scene pixels OUT of the mask. Unknown edges are valid.',
         'semantic_choices':['GRAPHIC','PHYSICAL_OBJECT','SCENE_TEXT','PERSON','BACKGROUND','MIXED','CANNOT_TELL'],
         'truth_quality':['exact_polygon','approximate_polygon','box_only','semantic_only','unknown'],
         'machine_reveal':'Only after final completion; no predicted mask, scores or semantic state in blind API responses.'})
    save(OUT/'evaluation_schema.json',{'semantic':'Graphic vs physical on explicit semantic labels; UNKNOWN/MIXED separate, machine abstention not negative proof.',
         'pixel':'Exact/approximate polygons only, reported separately. Precision/IoU require explicit outside-outline scene check. Box/semantic truth never yields pixel IoU.',
         'controls':'Region-level false mask contact, not manufactured physical pixel truth. Development results separate from holdout.',
         'descriptor':'Recorded ORB metadata only; nominal patch footprints, not exact BRIEF pixel dependencies. Unavailable recordings stay UNKNOWN.',
         'execution':'Explicit CLI freeze, then explicit evaluation. No save-triggered ORB, inference or policy tuning.'})
    print('Prepared49 items:36 holdout +13 development controls;',new_decodes,'bounded context frames; no human reviews created')


if __name__=='__main__':prepare()
