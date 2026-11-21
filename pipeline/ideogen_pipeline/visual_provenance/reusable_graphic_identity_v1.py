"""Independent source-patch recurrence; no review, retrieval or semantic logo model.

LIKELY recurrence may also be a set object or garment. Cross-asset confirmation is
stronger evidence of reusable appearance, still not a semantic pixel/overlay label.
"""
from collections import Counter
import hashlib

import cv2
import numpy as np

from ..reverse_edit.visual_alignment import FrameFeatures
from .fixed_candidate_verifier_v1 import content_geometry
from .local_verify import tentative


def independent_frames(rows, separation):
    selected = []
    for row in sorted(rows, key=lambda r:(r['media_id'],r['timestamp_ms'],r['frame_id'])):
        if all(row['media_id'] != old['media_id'] or abs(row['timestamp_ms']-old['timestamp_ms']) >= separation for old in selected):
            selected.append(row)
    return selected


def confidence(rows, config):
    d = config['discovery']; rows = independent_frames(rows, d['minimum_separation_ms'])
    assets = {r['media_id'] for r in rows}
    span = max((max(r['timestamp_ms'] for r in rows if r['media_id']==a) -
                min(r['timestamp_ms'] for r in rows if r['media_id']==a) for a in assets),default=0)
    contexts = len({r['context_group'] for r in rows})
    if len(rows) < d['minimum_independent_frames'] or span < d['minimum_span_ms'] or contexts < d['minimum_context_groups']:
        return 'INSUFFICIENT_EVIDENCE'
    if (len(rows) >= d['confirmed_minimum_frames'] and len(assets) >= d['confirmed_minimum_source_assets']
            and contexts >= d['confirmed_minimum_context_groups']):
        return 'CONFIRMED_REUSABLE_GRAPHIC'
    return 'LIKELY_REUSABLE_GRAPHIC'


def pair_confidence(identity, source_id, candidate_ms, edited_id, config):
    window = config['independence']['exclude_current_source_window_ms']
    rows = [r for r in identity['supporting_frames'] if r['media_id'] != edited_id and
            not (r['media_id']==source_id and abs(r['timestamp_ms']-candidate_ms) < window)]
    if not any(r['frame_id']==identity['anchor_frame_id'] for r in rows):
        return 'INSUFFICIENT_EVIDENCE'
    return confidence(rows,config)


def normalized(points, shape):
    offset, extent = content_geometry(shape)
    return (np.asarray(points).reshape(-1,2)-offset)/extent


def bbox_of(points):
    points = np.clip(points,0,1); lo,hi = points.min(axis=0),points.max(axis=0)
    return np.r_[lo,hi-lo].tolist()


def within(points, bbox):
    p = np.asarray(points); x,y,w,h = bbox
    return (p[:,0]>=x)&(p[:,0]<=x+w)&(p[:,1]>=y)&(p[:,1]<=y+h)


def subset(features, indices):
    return FrameFeatures(0,features.points[indices],features.descriptors[indices])


def locate(template, features, template_bbox, template_shape, shape, config):
    """Localize an already independent template. This never creates an identity."""
    c = config['localization']; matches = tentative(template, features)
    if len(matches) < c['minimum_inliers']:
        return None
    src = np.float32([template.points[m.queryIdx] for m in matches])
    dst = np.float32([features.points[m.trainIdx] for m in matches])
    cv2.setRNGSeed(0)
    matrix, _ = cv2.estimateAffinePartial2D(src,dst,method=cv2.RANSAC,
        ransacReprojThreshold=c['residual_px'],maxIters=1000,confidence=.995)
    if matrix is None or not np.isfinite(matrix).all():
        return None
    errors = np.linalg.norm(src@matrix[:,:2].T+matrix[:,2]-dst,axis=1)
    keep = errors <= c['residual_px']; scale = float(np.hypot(matrix[0,0],matrix[0,1]))
    if keep.sum() < c['minimum_inliers'] or keep.mean() < c['minimum_fraction'] or not c['scale_range'][0]<=scale<=c['scale_range'][1]:
        return None
    x,y,w,h = template_bbox; offset,extent = content_geometry(template_shape)
    corners = np.float32([[x,y],[x+w,y],[x+w,y+h],[x,y+h]])*extent+offset
    polygon = np.clip(normalized(corners@matrix[:,:2].T+matrix[:,2],shape),0,1)
    bbox = bbox_of(polygon)
    if min(bbox[2:]) < c['minimum_mask_axis'] or bbox[2]*bbox[3] > c['maximum_mask_area']:
        return None
    return {'polygon':polygon.tolist(),'bbox':bbox,'inliers':int(keep.sum()),
            'fraction':float(keep.mean()),'scale':scale,'transform':matrix.tolist(),
            'template_indices':[matches[i].queryIdx for i in np.where(keep)[0]],
            'median_residual':float(np.median(errors[keep]))}


def context(frame, bbox):
    """Appearance outside the recurrent patch; proxy context, not recorded shot IDs."""
    value = cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
    value = cv2.resize(value,(32,32),interpolation=cv2.INTER_AREA)
    x,y,w,h = bbox; value[round(y*32):round((y+h)*32),round(x*32):round((x+w)*32)] = 128
    dct = cv2.dct(value.astype(np.float32))[:8,:8].ravel()[1:]
    return (dct > np.median(dct)),value.astype(float)/255


def iou(a,b):
    x=max(a[0],b[0]);y=max(a[1],b[1]);right=min(a[0]+a[2],b[0]+b[2]);bottom=min(a[1]+a[3],b[1]+b[3])
    overlap=max(0,right-x)*max(0,bottom-y)
    return overlap/max(1e-12,a[2]*a[3]+b[2]*b[3]-overlap)


def discover(frames, config):
    """Bounded nine-window proposals. Recurrence is required; window size proves nothing."""
    d=config['discovery']; candidates=[]; work=Counter()
    by_id={f['frame_id']:f for f in frames}
    for seed in frames:
        features=seed['features']
        if features.descriptors is None:continue
        p=normalized(features.points,seed['image'].shape)
        for y in d['proposals']['starts']:
            for x in d['proposals']['starts']:
                box=[x,y,d['proposals']['side'],d['proposals']['side']]
                indices=np.where(within(p,box))[0]
                if len(indices)<d['minimum_template_inliers']:continue
                trial=subset(features,indices); recurring=Counter(); preliminary=[]
                for other in frames:
                    if other['frame_id']==seed['frame_id'] or (other['media_id']==seed['media_id'] and abs(other['timestamp_ms']-seed['timestamp_ms'])<d['minimum_separation_ms']):continue
                    work['proposal_localizations']+=1
                    found=locate(trial,other['features'],box,seed['image'].shape,other['image'].shape,config)
                    if found:
                        recurring.update(found['template_indices']);preliminary.append(other)
                stable=[indices[i] for i,count in recurring.items() if count>=d['minimum_independent_frames']-1]
                if len(stable)<d['minimum_template_inliers']:continue
                lo=p[stable].min(axis=0)-d['padding_normalized'];hi=p[stable].max(axis=0)+d['padding_normalized']
                box=bbox_of(np.array([lo,hi])); area=box[2]*box[3]
                if area>d['maximum_template_area']:continue
                trial=subset(features,np.asarray(stable)); rows=[];contexts=[]
                for other in [seed]+preliminary:
                    found=locate(trial,other['features'],box,seed['image'].shape,other['image'].shape,config)
                    if not found:continue
                    bits,pixels=context(other['image'],found['bbox'])
                    group=next((i for i,(oldbits,oldpixels) in enumerate(contexts)
                        if not (np.count_nonzero(bits!=oldbits)>=d['context_phash_distance'] and
                                np.mean(np.abs(pixels-oldpixels))>=d['context_mean_absolute_difference'])),None)
                    if group is None:group=len(contexts);contexts.append((bits,pixels))
                    rows.append({'frame_id':other['frame_id'],'media_id':other['media_id'],
                        'timestamp_ms':other['timestamp_ms'],'bbox':found['bbox'],'context_group':group,
                        'inliers':found['inliers'],'fraction':found['fraction'],
                        'median_residual':found['median_residual']})
                state=confidence(rows,config)
                if state=='INSUFFICIENT_EVIDENCE':continue
                if not any(r['frame_id']==seed['frame_id'] for r in rows):continue
                identity='graphic_'+hashlib.sha256(trial.descriptors.tobytes()+str(box).encode()).hexdigest()[:20]
                candidates.append({'graphic_identity_id':identity,'asset_family':seed['media_id'],
                    'anchor_frame_id':seed['frame_id'],'bbox':box,'template_shape':list(seed['image'].shape),
                    'appearance_fingerprint':hashlib.sha256(trial.descriptors.tobytes()).hexdigest(),
                    'template_points':trial.points.tolist(),'template_descriptors':trial.descriptors.tolist(),
                    'sample_count':len(rows),'distinct_timestamp_count':len({(r['media_id'],r['timestamp_ms']) for r in rows}),
                    'temporal_span_ms':max((max(r['timestamp_ms'] for r in rows if r['media_id']==a)-min(r['timestamp_ms'] for r in rows if r['media_id']==a) for a in {r['media_id'] for r in rows}),default=0),
                    'cross_scene_count':None,'context_group_proxy_count':len(contexts),
                    'cross_clip_count':len({r['media_id'] for r in rows}),
                    'bbox_stability_std':np.std([r['bbox'] for r in rows],axis=0).tolist(),
                    'ocr_text_evidence':None,'confidence_state':state,'supporting_frames':rows,
                    'semantic_identity':'UNKNOWN: repeated appearance can include scene objects; no semantic logo classifier'})
    selected=[];counts=Counter()
    for candidate in sorted(candidates,key=lambda r:(r['confidence_state']!='CONFIRMED_REUSABLE_GRAPHIC',-r['cross_clip_count'],-r['sample_count'],r['graphic_identity_id'])):
        if counts[candidate['asset_family']]>=d['maximum_identities_per_seed_asset']:continue
        boxes={r['frame_id']:r['bbox'] for r in candidate['supporting_frames']}
        if any(sum(frame in boxes and iou(boxes[frame],box)>=d['duplicate_iou'] for frame,box in
                   ((r['frame_id'],r['bbox']) for r in old['supporting_frames']))>=d['duplicate_shared_frames'] for old in selected):continue
        selected.append(candidate);counts[candidate['asset_family']]+=1
    return selected,{'proposals_retained_before_dedup':len(candidates),'identities':len(selected),**work}


def template_features(identity):
    return FrameFeatures(0,np.float32(identity['template_points']),np.uint8(identity['template_descriptors']))


def mask_points(points, shape, masks, states):
    points=normalized(points,shape); result=np.zeros(len(points),bool)
    for mask in masks:
        if mask['state'] not in states:continue
        polygon=np.float32(mask['polygon'])
        if polygon.shape!=(4,2) or not np.isfinite(polygon).all():raise ValueError('Invalid graphic polygon')
        result |= np.array([cv2.pointPolygonTest(polygon,(float(x),float(y)),False)>=0 for x,y in points],bool)
    return result
