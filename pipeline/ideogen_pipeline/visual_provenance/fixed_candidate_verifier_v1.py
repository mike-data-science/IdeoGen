"""Isolated offline experiment. No retrieval, review access, or production callers.

Correspondence is evidence about matched points, not a whole-region provenance label.
All policy values are supplied by the preregistered experiment artifact.
"""
import math

import cv2
import numpy as np

from ..reverse_edit.visual_alignment import describe_frame
from .local_verify import tentative, verify


def validate_bbox(bbox):
    if (len(bbox) != 4 or not all(isinstance(v, (float, int)) and math.isfinite(v) for v in bbox)
            or min(bbox) < 0 or min(bbox[2:]) <= 0
            or bbox[0] + bbox[2] > 1 or bbox[1] + bbox[3] > 1):
        raise ValueError('Invalid normalized target bbox')


def prepare_requests(items, candidate_cap):
    """Explicit allowlist: the execution worker never receives human answers."""
    requests, excluded = [], []
    methods = ['C_prior_orb_ransac', 'C_no_prior_orb_ransac', 'B_prior_orb',
               'B_no_prior_orb', 'A_prior_phash', 'A_no_prior_phash']
    for item in items:
        if set(item) & {'human','normalized','assisted_review','blind_review','ground_truth','labels'}:
            raise ValueError('Human label fields forbidden in machine inputs')
        validate_bbox(item['region']['bbox'])
        machine = item.get('machine', {})
        values = [('candidate_ms', machine.get('candidate_ms')), ('prior_ms', machine.get('prior_ms'))]
        values += [(m, (machine.get('methods', {}).get(m) or {}).get('source_ms')) for m in methods]
        candidates = {}
        for origin, timestamp in values:
            if timestamp is None:
                continue
            if not isinstance(timestamp, int) or timestamp < 0:
                raise ValueError('Invalid pre-review candidate time')
            candidates.setdefault(timestamp, []).append(origin)
        if not item.get('source_path') or not item.get('source_media_hash'):
            reason = 'no_source_candidate'
        elif not candidates:
            reason = 'no_source_candidate'
        else:
            reason = None
        if reason:
            excluded.append({'item_id':item['item_id'], 'reason':reason})
            continue
        keys = ['item_id','edited_media_id','edited_timestamp_ms','edited_media_hash',
                'source_media_hash','edited_path','source_path','region']
        requests.append({**{key:item[key] for key in keys},
                         'candidates':[{'timestamp_ms':t,'origins':origins}
                                       for t,origins in list(candidates.items())[:candidate_cap]]})
    return requests, excluded


def content_geometry(shape):
    h, w = shape[:2]
    extent = np.array([round(w * 512 / max(w,h)), round(h * 512 / max(w,h))], dtype=float)
    return (512 - extent) // 2, extent


def support(points, shape):
    offset, extent = content_geometry(shape)
    if len(points) < 2:
        return {'axis':[0.,0.], 'area':0., 'hull_area':0., 'cells':0,'rows':0,'columns':0}
    normal = np.clip((points - offset) / extent, 0, 1)
    axis = np.minimum(1, np.ptp(normal, axis=0))
    cells = np.minimum(2, (normal * 3).astype(int))
    return {'axis':axis.tolist(), 'area':float(np.prod(axis)),
            'hull_area':float(cv2.contourArea(cv2.convexHull(normal.astype(np.float32)))),
            'cells':len(set(map(tuple, cells.tolist()))),
            'rows':len(set(cells[:,1].tolist())), 'columns':len(set(cells[:,0].tolist()))}


def measure(query, source, query_features=None, source_features=None):
    """Expose raw geometry even when the existing nested gates would discard it."""
    q = query_features if query_features is not None else describe_frame(query)
    s = source_features if source_features is not None else describe_frame(source)
    matches = tentative(q, s)
    strict = verify(q, s, matches, query.shape)
    result = {'query_keypoints':len(q.points), 'source_keypoints':len(s.points),
              'query_descriptors':0 if q.descriptors is None else len(q.descriptors),
              'source_descriptors':0 if s.descriptors is None else len(s.descriptors),
              'raw_knn_queries':len(q.points) if s.descriptors is not None and len(s.points) >= 2 else 0,
              'ratio_test_matches':len(matches), 'mutual_matches':0,
              'inliers':0, 'inlier_ratio':None, 'transform_model':None,'transform':None,
              'scale':None,'translation':None,'rotation_degrees':None,
              'median_reprojection_error_px':None,'query_axis_coverage':[0.,0.],
              'source_axis_coverage':[0.,0.], 'query_support_area':0.,'source_support_area':0.,
              'query_hull_area':0.,'source_hull_area':0.,
              'query_grid_cells':0,'query_grid_rows':0,'query_grid_columns':0,
              'source_inlier_span_px':[0.,0.], 'query_match_points':[], 'source_match_points':[],
              'inlier_mask':[], 'current_gate':strict, 'early_rejection':None,
              'confidence':None, 'coordinate_space':'512 letterboxes; source-view to edited-target',
              'coverage_semantics':'Inlier bounding support / content extent; NOT segmentation, pixel coverage or IoU'}
    if len(q.points) < 10:
        result['early_rejection'] = 'insufficient_query_features'
        return result
    if len(s.points) < 10:
        result['early_rejection'] = 'insufficient_source_features'
        return result
    if len(matches) < 10:
        result['early_rejection'] = 'insufficient_matches'
        return result
    reverse = cv2.BFMatcher(cv2.NORM_HAMMING).match(s.descriptors, q.descriptors)
    reverse_pairs = {(m.queryIdx,m.trainIdx) for m in reverse}
    result['mutual_matches'] = sum((m.trainIdx,m.queryIdx) in reverse_pairs for m in matches)
    src = np.float32([s.points[m.trainIdx] for m in matches])
    dst = np.float32([q.points[m.queryIdx] for m in matches])
    cv2.setRNGSeed(0)
    matrix, mask = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC,
        ransacReprojThreshold=4, maxIters=1000, confidence=.995)
    if matrix is None or mask is None or not np.isfinite(matrix).all():
        result['early_rejection'] = 'unstable_geometry'
        return result
    keep = mask.ravel().astype(bool)
    errors = np.linalg.norm(src @ matrix[:,:2].T + matrix[:,2] - dst, axis=1)
    qs, ss = support(dst[keep], query.shape), support(src[keep], source.shape)
    result.update(inliers=int(keep.sum()), inlier_ratio=float(keep.mean()),
        transform_model='SIMILARITY_AFFINE',transform=matrix.tolist(),
        scale=float(np.hypot(matrix[0,0],matrix[0,1])),translation=matrix[:,2].tolist(),
        rotation_degrees=float(np.degrees(np.arctan2(matrix[1,0],matrix[0,0]))),
        median_reprojection_error_px=float(np.median(errors[keep])) if keep.any() else None,
        query_axis_coverage=qs['axis'], source_axis_coverage=ss['axis'],
        query_support_area=qs['area'], source_support_area=ss['area'],
        query_hull_area=qs['hull_area'], source_hull_area=ss['hull_area'],
        query_grid_cells=qs['cells'],query_grid_rows=qs['rows'],query_grid_columns=qs['columns'],
        source_inlier_span_px=np.ptp(src[keep],axis=0).tolist() if keep.any() else [0.,0.],
        query_match_points=dst.tolist(),source_match_points=src.tolist(),inlier_mask=keep.tolist())
    return result


def decide(evidence, policy):
    reasons = []
    if evidence['early_rejection']:
        reasons.append(evidence['early_rejection'])
    else:
        tests = [
            (evidence['inliers'] < policy['min_inliers'], 'insufficient_inliers'),
            (evidence['inlier_ratio'] < policy['min_fraction'], 'low_inlier_ratio'),
            (min(evidence['query_axis_coverage']) < policy['min_query_axis'] or
             evidence['query_support_area'] < policy['min_query_area'], 'poor_spatial_coverage'),
            (not policy['scale_range'][0] <= evidence['scale'] <= policy['scale_range'][1], 'implausible_scale')]
        if 'inner_min_source_span_px' in policy:
            tests += [(any(a < b for a,b in zip(evidence['source_inlier_span_px'],policy['inner_min_source_span_px'])), 'poor_source_spatial_coverage')]
        if 'max_rotation_degrees' in policy:
            tests += [(abs(evidence['rotation_degrees']) > policy['max_rotation_degrees'], 'implausible_transform'),
                      (evidence['median_reprojection_error_px'] > policy['max_median_reprojection_px'], 'excessive_reprojection_error'),
                      (min(evidence['source_axis_coverage']) < policy['min_source_axis'], 'poor_source_spatial_coverage')]
        if 'min_query_cells' in policy:
            tests += [(evidence['query_grid_cells'] < policy['min_query_cells'] or
                       evidence['query_grid_rows'] < policy['min_query_rows'] or
                       evidence['query_grid_columns'] < policy['min_query_columns'], 'poor_spatial_coverage')]
        reasons += [reason for failed,reason in tests if failed]
    if 'inner_min_source_span_px' in policy:
        accepted = bool(evidence['current_gate']['accepted'])
        if not accepted and not reasons:
            reasons.append('current_gate_rejected')
    else:
        accepted = not reasons
    return {'accepted':accepted, 'classification':'SOURCE_CORRESPONDENCE' if accepted else 'UNKNOWN',
            'whole_region_provenance':'UNKNOWN', 'confidence':None,
            'rejection_reasons':[] if accepted else list(dict.fromkeys(reasons)),
            'reason':'matched_point_correspondence' if accepted else reasons[0]}


def rate(numerator, denominator):
    return {'numerator':numerator,'denominator':denominator,
            'value':numerator / denominator if denominator else None}


def binary_metrics(rows):
    positives = [r for r in rows if r['human']['provenance'] in {'EXACT_SOURCE','TRANSFORMED_SOURCE'}]
    negatives = [r for r in rows if r['human']['provenance'] == 'INSERTED']
    mixed = [r for r in rows if r['human']['provenance'] == 'MIXED_SOURCE_AND_INSERT']
    unknown = [r for r in rows if r['human']['provenance'] == 'UNKNOWN']
    tp, fp = sum(r['accepted'] for r in positives), sum(r['accepted'] for r in negatives)
    return {'items':len(rows),'positive_truth':len(positives),'negative_truth':len(negatives),
            'TP':tp,'FP':fp,'TN':0,'FN':len(positives)-tp,
            'abstentions':sum(not r['accepted'] for r in rows),
            'positive_abstentions':len(positives)-tp,'negative_abstentions':len(negatives)-fp,
            'precision':rate(tp,tp+fp),'precision_conditional_on_non_abstention':rate(tp,tp+fp),
            'recall':rate(tp,len(positives)),'specificity':rate(0,0),
            'specificity_reason':'No explicit non-source prediction: negative abstention is not a true negative.',
            'false_source_rate':rate(fp,len(negatives)),
            'coverage':rate(sum(r['accepted'] for r in rows),len(rows)),
            'mixed_items':len(mixed),'mixed_correspondence_claims':sum(r['accepted'] for r in mixed),
            'unknown_truth_items':len(unknown),'unverifiable_claims':sum(r['accepted'] for r in unknown)}
