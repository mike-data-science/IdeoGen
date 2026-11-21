"""Offline layer evidence on a frozen patch catalog, not a semantic object model."""
import cv2
import numpy as np

from ..reverse_edit.visual_alignment import FrameFeatures
from . import reusable_graphic_identity_v1 as g
from .fixed_candidate_verifier_v1 import content_geometry
from .local_verify import tentative


def rectangle(shape,bbox):
    h,w=shape[:2];x,y,bw,bh=bbox;mask=np.zeros((h,w),bool)
    mask[max(0,round(y*h)):min(h,round((y+bh)*h)),max(0,round(x*w)):min(w,round((x+bw)*w))]=True
    return mask


def expanded(bbox,margin):
    x,y,w,h=bbox;left=max(0,x-margin);top=max(0,y-margin)
    return [left,top,min(1,x+w+margin)-left,min(1,y+h+margin)-top]


def pixel_support(stack,bbox,config):
    """Only independently stable, edge-supported pixels inside the original bbox."""
    c=config['pixel_support'];stack=np.asarray(stack)
    if stack.ndim!=4 or stack.shape[-1]!=3 or len(stack)<1:raise ValueError('Expected RGB/BGR frame stack')
    gray=np.array([cv2.cvtColor(f,cv2.COLOR_BGR2GRAY) for f in stack])
    stable=(np.ptp(stack.astype(np.int16),axis=0).max(axis=2)<=c['max_rgb_range']) & (gray.astype(float).std(axis=0)<=c['max_gray_std'])
    edges=np.array([cv2.Canny(f,c['canny_low'],c['canny_high'])>0 for f in gray])
    radius=c['edge_neighborhood_px'];kernel=np.ones((radius*2+1,radius*2+1),np.uint8)
    near=np.array([cv2.dilate(e.astype(np.uint8),kernel)>0 for e in edges])
    persistent=near.mean(axis=0)>=c['edge_persistence'];bbox_mask=rectangle(stack.shape[1:],bbox)
    candidate=stable & persistent & bbox_mask
    count,labels,stats,_=cv2.connectedComponentsWithStats(candidate.astype(np.uint8),8)
    keep=np.zeros(count,bool)
    if count>1:keep[1:]=stats[1:,cv2.CC_STAT_AREA]>=c['minimum_component_pixels']
    refined=keep[labels] & candidate
    ring=rectangle(stack.shape[1:],expanded(bbox,c['ring_margin_normalized'])) & ~bbox_mask
    changes=[];edge_disagreements=[];core_changes=[]
    for i in range(1,len(stack)):
        changes.append(float(np.mean(np.abs(gray[i].astype(float)-gray[0])[ring]))/255 if ring.any() else None)
        union=(edges[i]|edges[0]) & ring;intersection=(edges[i]&edges[0]) & ring
        edge_disagreements.append(float(1-intersection.sum()/union.sum()) if union.any() else None)
        core_changes.append(float(np.mean(np.abs(gray[i].astype(float)-gray[0])[refined]))/255 if refined.any() else None)
    mean_ring=float(np.mean([v for v in changes if v is not None])) if any(v is not None for v in changes) else None
    mean_core=float(np.mean([v for v in core_changes if v is not None])) if any(v is not None for v in core_changes) else None
    ratio=mean_ring/max(1/255,mean_core) if mean_ring is not None and mean_core is not None else None
    return refined,{'stable_pixel_mask':stable & bbox_mask,'persistent_edge_mask':persistent & bbox_mask,
        'ring_mask':ring,'bbox_mask':bbox_mask,'rgb_range_median':float(np.median(np.ptp(stack.astype(np.int16),axis=0).max(axis=2)[bbox_mask])) if bbox_mask.any() else None,
        'gray_std_median':float(np.median(gray.astype(float).std(axis=0)[bbox_mask])) if bbox_mask.any() else None,
        'stable_pixel_fraction':float(stable[bbox_mask].mean()) if bbox_mask.any() else None,
        'persistent_edge_fraction':float(persistent[bbox_mask].mean()) if bbox_mask.any() else None,
        'ring_changes':changes,'ring_edge_disagreements':edge_disagreements,'core_changes':core_changes,
        'ring_core_change_ratio':ratio,'original_bbox_pixels':int(bbox_mask.sum()),
        'refined_mask_pixels':int(refined.sum()),'refined_bbox_ratio':float(refined.sum()/bbox_mask.sum()) if bbox_mask.any() else 0,
        'changed_rings':sum(v is not None and e is not None and v>=c['ring_mean_change_min'] and e>=c['ring_edge_disagreement_min'] for v,e in zip(changes,edge_disagreements))}


def classify(m,config):
    c=config['screen_lock'];i=config['inputs'];r=config['ring_geometry'];s=config['semantics'];p=config['pixel_support']
    independent=m['independent_frames']>=i['minimum_frames'] and m['temporal_span_ms']>=i['minimum_span_ms'] and m['context_groups']>=i['minimum_context_groups']
    screen=all(m[k] is not None and m[k]<=v for k,v in [('position_std',c['position_std_max']),('scale_cv',c['scale_cv_max']),('rotation_std_degrees',c['rotation_std_degrees_max'])])
    moves=(m['position_std'] is not None and m['position_std']>=s['scene_position_std_min']) or (m['scale_cv'] is not None and m['scale_cv']>=s['scene_scale_cv_min'])
    scene=m['ring_models']>=r['minimum_models_for_scene'] and m['agreeing_ring_models']/m['ring_models']>=r['scene_agreement_fraction_min'] and moves
    lock='SCREEN_LOCKED' if screen else 'SCENE_LOCKED' if scene else 'MIXED_BEHAVIOR' if m['agreeing_ring_models'] and m['disagreeing_ring_models'] else 'UNKNOWN'
    tests=[(independent,'insufficient_independent_context'),(screen,'not_screen_locked'),
           (m['refined_mask_pixels']>=p['minimum_mask_pixels'] and m['refined_bbox_ratio']>=p['minimum_mask_bbox_ratio'],'insufficient_stable_edge_core'),
           (m['changed_rings']>=p['minimum_changed_rings'],'surrounding_scene_change_not_established'),
           (m['ring_core_change_ratio'] is not None and m['ring_core_change_ratio']>=p['ring_to_core_change_ratio_min'],'no_core_ring_separation'),
           (m['disagreeing_ring_models']>=r['minimum_disagreements_for_graphic'] or m['source_assets']>=2,'no_independent_layer_witness')]
    overlay=all(passed for passed,_ in tests)
    state='CONFIRMED_GRAPHIC_OVERLAY' if overlay else 'CONFIRMED_SCENE_CONTENT' if independent and scene and not screen else 'UNKNOWN'
    return {'semantic_state':state,'lock_state':lock,'uncertainty_reasons':[] if overlay else [reason for passed,reason in tests if not passed],
            'semantic_scope':'Validated stable edge-supported core only, never the entire recurrence bbox',
            'boundary_confidence':'VALIDATED_PIXEL_CORE' if overlay else 'UNKNOWN',
            'limitation':'Operational layer evidence, not independent semantic ground truth or proof of alpha compositing'}


def ring_geometry(anchor,other,bbox,candidate,config):
    c=config['ring_geometry'];points=g.normalized(anchor['features'].points,anchor['image'].shape)
    selection=g.within(points,expanded(bbox,config['pixel_support']['ring_margin_normalized'])) & ~g.within(points,bbox)
    indices=np.where(selection)[0]
    if len(indices)<c['minimum_inliers'] or anchor['features'].descriptors is None:return {'valid':False,'reason':'insufficient_ring_features'}
    features=g.subset(anchor['features'],indices);matches=tentative(features,other['features'])
    if len(matches)<c['minimum_inliers']:return {'valid':False,'reason':'insufficient_ring_matches','matches':len(matches)}
    source=np.float32([features.points[m.queryIdx] for m in matches]);target=np.float32([other['features'].points[m.trainIdx] for m in matches])
    cv2.setRNGSeed(0);matrix,_=cv2.estimateAffinePartial2D(source,target,method=cv2.RANSAC,ransacReprojThreshold=c['residual_px'],maxIters=1000,confidence=.995)
    if matrix is None or not np.isfinite(matrix).all():return {'valid':False,'reason':'unstable_ring_geometry'}
    errors=np.linalg.norm(source@matrix[:,:2].T+matrix[:,2]-target,axis=1);keep=errors<=c['residual_px']
    normalized=g.normalized(source[keep],anchor['image'].shape)
    span=np.ptp(normalized,axis=0) if len(normalized)>1 else [0,0]
    if keep.sum()<c['minimum_inliers'] or keep.mean()<c['minimum_fraction'] or min(span)<c['minimum_axis_span_normalized']:
        return {'valid':False,'reason':'insufficient_ring_geometry','matches':len(matches),'inliers':int(keep.sum())}
    offset,extent=content_geometry(anchor['image'].shape);x,y,w,h=bbox
    center=np.array([x+w/2,y+h/2])*extent+offset
    scene_center=g.normalized([center@matrix[:,:2].T+matrix[:,2]],other['image'].shape)[0]
    candidate_matrix=np.array(candidate['transform']);patch_center=g.normalized([center@candidate_matrix[:,:2].T+candidate_matrix[:,2]],other['image'].shape)[0]
    distance=float(np.linalg.norm(scene_center-patch_center))
    return {'valid':True,'matches':len(matches),'inliers':int(keep.sum()),'fraction':float(keep.mean()),
        'transform':matrix.tolist(),'median_residual':float(np.median(errors[keep])),
        'scene_candidate_center_distance':distance,'agrees':distance<=c['agreement_center_distance_max'],
        'disagrees':distance>=c['disagreement_center_distance_min'],
        'semantics':'Far-frame local geometry, not optical flow or a continuous camera track'}


def measure_identity(identity,frames,config,recurrence_config):
    anchor=frames[identity['anchor_frame_id']];template=g.template_features(identity)
    supports=g.independent_frames(identity['supporting_frames'],config['inputs']['minimum_separation_ms'])
    rows=[];stack=[];ring=[]
    ordered=sorted(supports,key=lambda row:(row['frame_id']!=identity['anchor_frame_id'],row['frame_id']))
    for support in ordered:
        frame=frames[support['frame_id']]
        located=g.locate(template,frame['features'],identity['bbox'],identity['template_shape'],frame['image'].shape,recurrence_config)
        if located is None:continue
        ring_fit=ring_geometry(anchor,frame,identity['bbox'],located,config) if support['frame_id']!=identity['anchor_frame_id'] else {'valid':False,'reason':'anchor_self_comparison'}
        matrix=np.array(located['transform']);rows.append({**support,'localization':located,'ring_geometry':ring_fit})
        ring.append(ring_fit);stack.append(cv2.resize(frame['image'],(anchor['image'].shape[1],anchor['image'].shape[0]),interpolation=cv2.INTER_AREA))
    valid=[r for r in ring if r['valid']];centers=np.array([[r['localization']['bbox'][0]+r['localization']['bbox'][2]/2,r['localization']['bbox'][1]+r['localization']['bbox'][3]/2] for r in rows])
    scales=np.array([r['localization']['scale'] for r in rows]);angles=[np.degrees(np.arctan2(r['localization']['transform'][1][0],r['localization']['transform'][0][0])) for r in rows]
    if stack:
        refined,pixels=pixel_support(np.array(stack),identity['bbox'],config)
    else:
        refined=np.zeros(anchor['image'].shape[:2],bool)
        pixels={'refined_mask_pixels':0,'refined_bbox_ratio':0,'changed_rings':0,'ring_core_change_ratio':None,'original_bbox_pixels':int(rectangle(anchor['image'].shape,identity['bbox']).sum())}
    assets={r['media_id'] for r in rows}
    measurements={'independent_frames':len(rows),'temporal_span_ms':max((max(r['timestamp_ms'] for r in rows if r['media_id']==a)-min(r['timestamp_ms'] for r in rows if r['media_id']==a) for a in assets),default=0),
        'context_groups':len({r['context_group'] for r in rows}),'source_assets':len(assets),
        'position_std':float(centers.std(axis=0).max()) if len(rows) else None,
        'scale_cv':float(scales.std()/scales.mean()) if len(rows) else None,
        'rotation_std_degrees':float(np.std(angles)) if len(rows) else None,
        'ring_models':len(valid),'agreeing_ring_models':sum(r['agrees'] for r in valid),'disagreeing_ring_models':sum(r['disagrees'] for r in valid),
        **{k:v for k,v in pixels.items() if not isinstance(v,np.ndarray)},
        'ocr_evidence':None,'ocr_uncertainty':'No timed OCR for these independent original-source samples. Edited-video OCR cannot establish this patch identity.',
        'opacity_or_alpha_evidence':None,'alpha_uncertainty':'Flattened RGB frames; no alpha channel or compositing record.',
        'observed_frames':rows}
    decision=classify(measurements,config)
    if not rows or rows[0]['frame_id']!=identity['anchor_frame_id']:
        decision.update(semantic_state='UNKNOWN',boundary_confidence='UNKNOWN')
        decision['uncertainty_reasons'].append('anchor_localization_missing')
        refined[:]=False
    return measurements,decision,refined


def active_mask(refined,state):
    return np.asarray(refined,bool).copy() if state=='CONFIRMED_GRAPHIC_OVERLAY' else np.zeros_like(refined,dtype=bool)


def project(mask,anchor_shape,target_shape,matrix,polygon):
    """Nearest-neighbor support projection, intersected with the localized original box."""
    ao,ae=content_geometry(anchor_shape);to,te=content_geometry(target_shape)
    a=np.array([[ae[0]/anchor_shape[1],0,ao[0]],[0,ae[1]/anchor_shape[0],ao[1]],[0,0,1]])
    t=np.array([[target_shape[1]/te[0],0,-to[0]*target_shape[1]/te[0]],[0,target_shape[0]/te[1],-to[1]*target_shape[0]/te[1]],[0,0,1]])
    transform=t@np.vstack([matrix,[0,0,1]])@a
    warped=cv2.warpAffine(mask.astype(np.uint8),transform[:2],(target_shape[1],target_shape[0]),flags=cv2.INTER_NEAREST)>0
    bounds=np.zeros(warped.shape,np.uint8);points=np.int32(np.array(polygon)*[target_shape[1],target_shape[0]])
    cv2.fillConvexPoly(bounds,points,1)
    return warped & bounds.astype(bool)
