#!/usr/bin/env python3
"""Evaluate frozen policies against an explicitly frozen private human snapshot only."""
import argparse
from collections import defaultdict
from datetime import datetime
import json
from pathlib import Path

import cv2
import numpy as np

from ideogen_pipeline.visual_provenance.graphic_boundary_truth_v1 import file_hash,verify_predictions,pixel_scores,polygon_mask,immutable_json
from ideogen_pipeline.visual_provenance.graphic_boundary_validation_v1 import rectangle
from ideogen_pipeline.visual_provenance.pre_extraction_mask_v1 import canvas_mask


def semantic_scores(rows):
    valid=[r for r in rows if r['human'] not in {'CANNOT_TELL','MIXED'}]
    positives=[r for r in valid if r['human']=='GRAPHIC'];claims=[r for r in valid if r['machine']=='CONFIRMED_GRAPHIC_OVERLAY']
    tp=sum(r['human']=='GRAPHIC' for r in claims);fp=len(claims)-tp
    return {'labeled':len(valid),'TP':tp,'FP':fp,'FN':len(positives)-tp,
        'precision':tp/len(claims) if claims else None,'recall':tp/len(positives) if positives else None,
        'abstentions':sum(r['machine']=='UNKNOWN' for r in valid),'excluded_mixed_or_unknown':len(rows)-len(valid)}


def descriptor_scores(path,boundary,target,shape):
    unknown={'graphic_descriptor_suppression':None,'scene_descriptor_loss':None,'reason':'No compatible frozen footprint/pixel truth.'}
    if not path or boundary['boundary_type'] not in {'exact_polygon','approximate_polygon'}:return unknown
    graphic=canvas_mask(polygon_mask(shape,boundary['polygon']),shape);domain=canvas_mask(rectangle(shape,target),shape)
    inside=cv2.distanceTransform(graphic.astype(np.uint8),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    outside=cv2.distanceTransform((~graphic).astype(np.uint8),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    scope=cv2.distanceTransform(domain.astype(np.uint8),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    with np.load(path,allow_pickle=False) as data:
        result={};sets={};scene_keys={}
        for policy in ['unmasked','current','eroded','expanded']:
            if policy+'_size' not in data:return unknown
            pts=data[policy+'_points'];sizes=data[policy+'_size'];radii=sizes/np.sqrt(2);xy=np.clip(np.rint(pts).astype(int),0,511)
            contained=np.array([scope[y,x]>=r for (x,y),r in zip(xy,radii)])
            full=np.array([inside[y,x]>=r for (x,y),r in zip(xy,radii)])&contained
            clear=np.array([outside[y,x]>r for (x,y),r in zip(xy,radii)])&contained
            overlap=contained&~full&~clear
            keys=[(tuple(p),float(s),float(a),int(o),d.tobytes()) for p,s,a,o,d in zip(pts,sizes,data[policy+'_angle'],data[policy+'_octave'],data[policy+'_descriptors'])]
            sets[policy]=set(keys);scene_keys[policy]={k for k,c in zip(keys,clear) if c}
            result[policy]={'inside_graphic':int(full.sum()),'partially_overlapping_graphic':int(overlap.sum()),'outside_graphic':int(clear.sum()),'outside_reviewed_domain_or_crossing_edge':int((~contained).sum())}
        before=result['unmasked']['inside_graphic']+result['unmasked']['partially_overlapping_graphic']
        for policy in ['current','eroded','expanded']:
            after=result[policy]['inside_graphic']+result[policy]['partially_overlapping_graphic']
            result[policy]['graphic_descriptor_suppression']=1-after/before if before else None
            result[policy]['scene_descriptor_loss']=len(scene_keys['unmasked']-sets[policy]) if boundary.get('outside_polygon')=='SCENE_CHECKED' else None
        return {'policies':result,'truth_quality':boundary['boundary_type'],'footprint':'Nominal enclosing patch disk; not exact BRIEF/pyramid dependencies. Only fully reviewed-domain footprints classified.'}


def evaluate(snapshot):
    cv2.setNumThreads(2)
    snapshot=Path(snapshot);seal=json.loads((snapshot.parent/'manifest.json').read_text())
    manifest_path=Path(seal['review_manifest_path'])
    if file_hash(manifest_path)!=seal['manifest_sha256']:raise ValueError('Frozen review manifest changed')
    manifest=json.loads(manifest_path.read_text());verify_predictions(manifest)
    # Only after prediction verification may the evaluator hash/open the private answers.
    if file_hash(snapshot)!=seal['truth_sha256']:raise ValueError('Frozen human snapshot hash changed')
    frozen=json.loads(snapshot.read_text())
    if frozen['manifest_sha256']!=seal['manifest_sha256'] or Path(frozen['manifest_path'])!=manifest_path:raise ValueError('Human snapshot points to another manifest')
    if any(datetime.fromisoformat(r['blind_phase']['sealed_at'])<=datetime.fromisoformat(manifest['prediction_sealed_at']) for r in frozen['reviews']):raise ValueError('Human truth predates prediction seal')
    items={i['candidate_id']:i for i in manifest['items']};rows=[];semantic=defaultdict(list)
    for review in frozen['reviews']:
        if review['state']!='COMPLETE':continue
        item=items[review['candidate_id']];machine=item['machine'];split=item['split']
        semantic[split].append({'human':review['semantic_class'],'machine':machine['semantic']})
        boundary=review['boundary'];compatible=review['semantic_class'] in {'GRAPHIC','MIXED'} and review['mask_decision'] in {'MASK','PARTIAL'}
        metrics={}
        for policy,record in machine['masks'].items():
            asset=manifest['assets'][record['asset_id']];predicted=cv2.imread(asset['path'],cv2.IMREAD_GRAYSCALE)>0
            value=pixel_scores(predicted,boundary,item['bbox']) if compatible else {'precision':None,'recall':None,'iou':None,'truth_quality':boundary['boundary_type'],'reason':'Semantic/box/unknown or non-graphic truth is not graphic pixel truth.'}
            domain=rectangle(predicted.shape,item['bbox'])
            value['mask_contact_in_review_window_pixels']=int((predicted&domain).sum())
            value['false_mask_contact_region']=bool((predicted&domain).any()) if review['mask_decision']=='DO_NOT_MASK' and review['semantic_class'] in {'PHYSICAL_OBJECT','SCENE_TEXT','PERSON','BACKGROUND'} else None
            metrics[policy]=value
        descriptor=descriptor_scores(machine.get('orb',{}).get('raw_path') if machine.get('orb') else None,boundary,item['bbox'],item['shape']) if compatible else {'graphic_descriptor_suppression':None,'scene_descriptor_loss':None}
        rows.append({'candidate_id':review['candidate_id'],'source_family':item['source_family'],'split':split,'control_role':item.get('control_role'),'semantic_class':review['semantic_class'],
            'mask_decision':review['mask_decision'],'confidence':review['confidence'],'metrics':metrics,'descriptors':descriptor,
            'temporal_identity_correctness':machine['temporal_identity']==review['temporal_identity'] if machine.get('temporal_identity') in {'SAME','DIFFERENT','PARTIAL'} and review['temporal_identity']!='UNKNOWN' else None,
            'temporal_reason':'Only explicit frozen identity predictions can be scored; mask IoU/stationary support does not supply one.'})
    groups={}
    for split in sorted({r['split'] for r in rows}):
        group=[r for r in rows if r['split']==split];policies={}
        for policy in ['current','eroded','expanded']:
            qualities={}
            for quality in ['exact_polygon','approximate_polygon']:
                values=[r['metrics'][policy] for r in group if r['metrics'][policy].get('truth_quality')==quality and r['metrics'][policy].get('iou') is not None]
                tp=sum(v['graphic_pixels_masked'] for v in values);fp=sum(v['overreach_pixels'] for v in values);fn=sum(v['underreach_pixels'] for v in values)
                qualities[quality]={'compatible_items':len(values),'precision':tp/(tp+fp) if tp+fp else None,'recall':tp/(tp+fn) if tp+fn else None,'iou':tp/(tp+fp+fn) if tp+fp+fn else None,'graphic_pixels_masked':tp,'scene_pixels_masked':fp,'overreach_pixels':fp,'underreach_pixels':fn}
            controls={}
            for role in sorted({r['control_role'] for r in group if r['control_role']}):
                valid=[r['metrics'][policy]['false_mask_contact_region'] for r in group if r['control_role']==role and r['metrics'][policy].get('false_mask_contact_region') is not None]
                controls[role]={'reviewed_do_not_mask_controls':len(valid),'false_mask_contact_rate':sum(valid)/len(valid) if valid else None,'scope':'Object/region contact only, not pixel precision.'}
            policies[policy]={'pixel_quality_groups':qualities,'negative_controls':controls}
        groups[split]={'reviews':len(group),'semantic':semantic_scores(semantic[split]),'policies':policies,
            'source_families':{family:{'reviews':sum(r['source_family']==family for r in group)} for family in sorted({r['source_family'] for r in group})},
            'unknown_semantic_rate':sum(r['semantic_class']=='CANNOT_TELL' for r in group)/len(group),
            'unknown_mask_rate':sum(r['mask_decision']=='UNKNOWN' for r in group)/len(group)}
    return {'schema':'graphic_boundary_truth_evaluation_v1','snapshot_sha256':file_hash(snapshot),'prediction_sealed_at':manifest['prediction_sealed_at'],
        'reviewed_items':len(rows),'groups':groups,'per_item_private':rows,'policies_tuned':False,'models_or_ORB_executed':False,
        'source_geometry':'Original75 source-geometry regression remains frozen in artifacts/graphic_mask_holdout_v1/source_geometry_metrics.json; no pair-aligned geometry prediction exists for these49 targets. UNKNOWN, not recomputed.',
        'truth_warning':'Human evaluation only. Do not pass these outputs to a detector worker. Approximate polygons and region contacts must not be reported as exact pixel truth.'}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--snapshot',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    from ideogen_pipeline.visual_provenance.graphic_boundary_truth_v1 import LEDGER
    parser.add_argument('--ledger-root',type=Path,default=LEDGER)
    args=parser.parse_args()
    from ideogen_pipeline.visual_provenance.graphic_boundary_truth_v1 import ROOT
    if args.output.resolve().is_relative_to(ROOT/'artifacts'):raise ValueError('Per-item human evaluation stays private, outside Git artifacts')
    from ideogen_pipeline.visual_provenance.graphic_boundary_evaluation_v1 import validate_snapshot
    validate_snapshot(args.snapshot,args.ledger_root)
    result=evaluate(args.snapshot);immutable_json(args.output,result);print('Evaluated',result['reviewed_items'],'frozen reviews; no inference; result:',args.output)
