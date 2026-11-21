"""Experimental point-support diagnostics; no semantic logo detector or review I/O."""
import math

import cv2
import numpy as np

from .fixed_candidate_verifier_v1 import content_geometry, support, validate_bbox


def normalized(points, shape):
    offset,extent=content_geometry(shape)
    return np.clip((points-offset)/extent,0,1)


def grid_support(points, shape, config):
    n=config['support']['grid'];counts=np.zeros((n,n),int)
    p=normalized(points,shape)
    for x,y in np.minimum(n-1,(p*n).astype(int)):
        counts[y,x]+=1
    occupied=counts>=config['support']['cell_min_inliers']
    seen=set();largest=0;largest_mass=0
    for y,x in zip(*np.where(occupied)):
        if (y,x) in seen:continue
        stack=[(y,x)];component=[];seen.add((y,x))
        while stack:
            yy,xx=stack.pop();component.append((yy,xx))
            for dy,dx in [(0,1),(0,-1),(1,0),(-1,0)]:
                next_cell=(yy+dy,xx+dx)
                if 0<=next_cell[0]<n and 0<=next_cell[1]<n and occupied[next_cell] and next_cell not in seen:
                    seen.add(next_cell);stack.append(next_cell)
        largest=max(largest,len(component));largest_mass=max(largest_mass,sum(counts[c] for c in component))
    total=len(points);prob=counts[counts>0]/total if total else np.array([])
    cells=list(zip(*np.where(occupied)))
    separation=max((max(abs(y-yy),abs(x-xx)) for y,x in cells for yy,xx in cells),default=0)
    spatial=support(points,shape)
    return {'content_support_ratio':float(occupied.sum()/n**2),
        'support_entropy':float(-np.sum(prob*np.log(prob))/np.log(n**2)),
        'largest_supported_component_ratio':largest/n**2,
        'largest_component_inlier_ratio':float(largest_mass/total) if total else None,
        'supported_grid_cells':int(occupied.sum()),'supported_rows':int(occupied.any(axis=1).sum()),
        'supported_columns':int(occupied.any(axis=0).sum()),'max_cell_separation':int(separation),
        'support_bbox_area_ratio':spatial['area'],'axis_coverage':spatial['axis'],
        'support_hull_area_ratio':spatial['hull_area'],
        'cells':[{'bbox':[x/n,y/n,1/n,1/n],'area':1/n**2,'inliers':int(counts[y,x]),
                  'normalized_support':float(counts[y,x]/total) if total else 0.,'supported':bool(occupied[y,x])}
                 for y in range(n) for x in range(n)],
        'semantics':'Geometric point/grid support only, NOT video-content segmentation or pixel coverage'}


def distribution(errors):
    return {'count':len(errors),'median':float(np.median(errors)) if len(errors) else None,
            'p90':float(np.percentile(errors,90)) if len(errors) else None,
            'max':float(np.max(errors)) if len(errors) else None}


def geometry(points_query,points_source,mask,shape_query,shape_source,scale,match_count,config):
    g=config['geometry'];q=points_query[mask];s=points_source[mask]
    qs,ss=support(q,shape_query),support(s,shape_source)
    reasons=[]
    if len(q)<g['min_inliers']:reasons.append('insufficient_inliers')
    if not match_count or len(q)/match_count<g['min_inlier_ratio']:reasons.append('low_inlier_ratio')
    if min(qs['axis'])<g['query_axis'] or qs['area']<g['query_area']:reasons.append('poor_query_support')
    span=np.ptp(s,axis=0) if len(s) else np.zeros(2)
    if any(a<b for a,b in zip(span,g['source_span_px'])):reasons.append('poor_source_support')
    if scale is None or not g['scale'][0]<=scale<=g['scale'][1]:reasons.append('implausible_transform')
    return {'accepted':not reasons,'reasons':reasons,'inliers':len(q),
        'inlier_ratio':len(q)/match_count if match_count else None,
        'query_axis_coverage':qs['axis'],'query_bbox_area':qs['area'],
        'source_axis_coverage':ss['axis'],'source_bbox_area':ss['area'],'source_span_px':span.tolist()}


def analyze_pair(evidence,query_shape,source_shape,recorded_boxes,config):
    q=np.asarray(evidence['query_match_points'],dtype=np.float32).reshape(-1,2)
    s=np.asarray(evidence['source_match_points'],dtype=np.float32).reshape(-1,2)
    if q.shape!=s.shape or not np.isfinite(q).all() or not np.isfinite(s).all():
        raise ValueError('Invalid correspondence coordinates')
    raw_count=evidence['ratio_test_matches'];g=config['geometry']
    matrix=None;returned=np.zeros(len(q),bool)
    if len(q)>=g['min_matches']:
        cv2.setRNGSeed(g['seed'])
        matrix,mask=cv2.estimateAffinePartial2D(s,q,method=cv2.RANSAC,
            ransacReprojThreshold=g['residual_px'],maxIters=g['ransac_max_iters'],confidence=g['ransac_confidence'])
        if matrix is None or mask is None or not np.isfinite(matrix).all():matrix=None
        else:returned=mask.ravel().astype(bool)
    errors=np.linalg.norm(s@matrix[:,:2].T+matrix[:,2]-q,axis=1) if matrix is not None else np.full(len(q),np.inf)
    residual=(errors<=g['residual_px'])
    scale=float(np.hypot(matrix[0,0],matrix[0,1])) if matrix is not None else None
    boxes=[]
    for box in recorded_boxes:
        validate_bbox(box['bbox']);boxes.append(dict(box))
    grid=grid_support(q[residual],query_shape,config)
    if len(q[residual])>=config['overlay']['localized_min_inliers'] and grid['support_bbox_area_ratio']<=config['overlay']['localized_bbox_area_max']:
        cells=grid['cells'];n=config['support']['grid'];best=0
        for y in range(n):
            for x in range(n):
                for yy,xx in [(y+1,x),(y,x+1)]:
                    if yy<n and xx<n:
                        best=max(best,cells[y*n+x]['normalized_support']+cells[yy*n+xx]['normalized_support'])
        if best>=config['overlay']['localized_mass_min']:
            points=normalized(q[residual],query_shape);low,high=points.min(axis=0),points.max(axis=0)
            pad=config['overlay']['bbox_padding'];low=np.maximum(0,low-pad);high=np.minimum(1,high+pad)
            boxes.append({'bbox':[*low.tolist(),*(high-low).tolist()], 'state':'SUSPECTED',
                'basis':'compact_geometric_support; NOT semantic logo identity','evidence_ref':'this_pair_residual_support'})
    membership=np.zeros(len(q),bool);points=normalized(q,query_shape)
    for box in boxes:
        x,y,w,h=box['bbox'];membership|=(points[:,0]>=x)&(points[:,0]<=x+w)&(points[:,1]>=y)&(points[:,1]<=y+h)
    state='KNOWN' if any(b['state']=='KNOWN' for b in boxes) else 'SUSPECTED' if boxes else 'UNKNOWN'
    unmasked=residual&~membership
    residual_gate=geometry(q,s,residual,query_shape,source_shape,scale,raw_count,config)
    unmasked_gate=geometry(q,s,unmasked,query_shape,source_shape,scale,raw_count,config)
    errors_finite=errors[np.isfinite(errors)]
    return {'raw_matches':raw_count,'available_correspondences':len(q),
        'previous_opencv_mask':evidence.get('inlier_mask'),
        'opencv_inlier_mask':returned.tolist(),'opencv_inliers':int(returned.sum()),
        'residual_mask':residual.tolist(),'residual_inliers':int(residual.sum()),
        'removed_after_refinement':int((returned&~residual).sum()),'added_after_refinement':int((residual&~returned).sum()),
        'residuals_px':[float(x) if np.isfinite(x) else None for x in errors],
        'residual_distribution':{'all':distribution(errors_finite),'opencv':distribution(errors[returned]),'residual':distribution(errors[residual])},
        'transform':matrix.tolist() if matrix is not None else None,'scale':scale,
        'translation':matrix[:,2].tolist() if matrix is not None else None,
        'rotation_degrees':float(np.degrees(np.arctan2(matrix[1,0],matrix[0,0]))) if matrix is not None else None,
        'transform_plausible':scale is not None and g['scale'][0]<=scale<=g['scale'][1],
        'transform_direction':'SOURCE_VIEW_512_TO_EDITED_TARGET_512',
        'query_shape':list(query_shape),'source_shape':list(source_shape),
        'query_points':q.tolist(),'source_points':s.tolist(),
        'residual_gate':residual_gate,'grid':grid,
        'overlay_support':state,'overlay_boxes':boxes,
        'overlay_membership':['INSIDE_RECORDED_OR_SUSPECTED_MASK' if m else 'OUTSIDE_RECORDED_OR_SUSPECTED_MASK' if boxes else 'UNKNOWN' for m in membership],
        'overlay_inlier_ratio':int((residual&membership).sum())/int(residual.sum()) if boxes and residual.any() else None,
        'content_area_inlier_ratio':int(unmasked.sum())/int(residual.sum()) if boxes and residual.any() else None,
        'non_overlay_inliers':int(unmasked.sum()) if boxes else None,
        'unmasked_inliers':int(unmasked.sum()),'non_overlay_mask':unmasked.tolist(),
        'non_overlay_spatial_coverage':support(q[unmasked],query_shape) if boxes else None,
        'unmasked_gate':unmasked_gate,'unmasked_grid':grid_support(q[unmasked],query_shape,config),
        'uncertainty':['Outside masks is not proven video content; source-side semantic overlays unrecorded.',
                       'Compact support may be real content, not a logo; suspicion is not semantic detection.',
                       'Nearby source frames and static transforms cannot prove timestamp identity.']}


def temporal_consistency(center,neighbors,config):
    rules=config['temporal'];values=[];coherent=0;extent=content_geometry(center['query_shape'])[1]
    base_cells={i for i,c in enumerate(center['grid']['cells']) if c['supported']}
    for offset in rules['offsets_ms']:
        other=neighbors.get(offset)
        if other is None or other['transform'] is None or center['transform'] is None:
            values.append({'offset_ms':offset,'available':False});continue
        log_scale=abs(math.log(other['scale']/center['scale']))
        angle=abs((other['rotation_degrees']-center['rotation_degrees']+180)%360-180)
        translation=float(np.linalg.norm((np.asarray(other['translation'])-center['translation'])/extent))
        cells={i for i,c in enumerate(other['grid']['cells']) if c['supported']}
        jaccard=len(cells&base_cells)/len(cells|base_cells) if cells|base_cells else 0
        good=(other['residual_gate']['accepted'] and log_scale<=rules['scale_log_delta_max']
            and angle<=rules['rotation_delta_max_degrees'] and translation<=rules['normalized_translation_delta_max']
            and jaccard>=rules['support_grid_jaccard_min'])
        coherent+=good
        values.append({'offset_ms':offset,'available':True,'coherent':bool(good),
            'scale_log_delta':log_scale,'rotation_delta_degrees':angle,'normalized_translation_delta':translation,
            'support_jaccard':jaccard,'residual_inliers':other['residual_inliers'],
            'unmasked_inliers':other['non_overlay_inliers']})
    counts=[v['residual_inliers'] for v in values if v['available']]
    content=[(v['offset_ms'],v['unmasked_inliers']) for v in values if v['available'] and v['unmasked_inliers'] is not None]
    return {'samples':values,'coherent_samples':int(coherent),
        'accepted':coherent>=rules['min_coherent_samples'],
        'support_flatness':min(counts)/max(counts) if counts and max(counts) else None,
        'content_peak_offset_ms':max(content,key=lambda v:(v[1],-abs(v[0]),-v[0]))[0] if content else None,
        'semantic_overlay_proof':False,'interpretation':'Local persistence only; static footage and shared graphics can both persist.'}


def decisions(pair,baseline,temporal,config):
    b=pair['residual_gate'];u=pair['unmasked_gate'];grid=pair['unmasked_grid'];d=config['distribution']
    has_mask=pair['overlay_support'] in {'KNOWN','SUSPECTED'}
    c=bool(b['accepted'] and has_mask and u['accepted'])
    distributed=(grid['supported_grid_cells']>=d['min_cells'] and grid['supported_rows']>=d['min_rows']
        and grid['supported_columns']>=d['min_columns'] and grid['support_entropy']>=d['min_entropy']
        and grid['max_cell_separation']>=d['min_separation'])
    t=bool(temporal and temporal['accepted'])
    entries={
        'baseline_crop_strict':(baseline,[] if baseline else ['unchanged_previous_strict_gate_rejected'],False),
        'residual_consistent_gate':(b['accepted'],b['reasons'],pair['transform'] is None),
        'non_overlay_support_gate':(c, b['reasons']+(['overlay_evidence_unavailable'] if not has_mask else u['reasons']),not has_mask),
        'distributed_content_support_gate':(c and distributed,b['reasons']+(['overlay_evidence_unavailable'] if not has_mask else u['reasons'])+([] if distributed else ['insufficient_distributed_support']),not has_mask),
        'temporal_content_consistency_gate':(b['accepted'] and t,b['reasons']+([] if t else ['insufficient_temporal_support']),temporal is None),
        'combined_content_verifier':(c and distributed and t,b['reasons']+(['overlay_evidence_unavailable'] if not has_mask else u['reasons'])+([] if distributed else ['insufficient_distributed_support'])+([] if t else ['insufficient_temporal_support']),not has_mask or temporal is None)}
    return {name:{'accepted':bool(accepted),
        'classification':'PARTIAL_SOURCE_CORRESPONDENCE' if accepted else 'UNKNOWN' if missing else 'NO_VERIFIED_SOURCE',
        'whole_region_provenance':'UNKNOWN','confidence':None,
        'reasons':[] if accepted else list(dict.fromkeys(reasons))} for name,(accepted,reasons,missing) in entries.items()}
