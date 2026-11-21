"""Offline pre-fit match exclusion. Frozen production geometry, no feature extraction."""
import cv2
import numpy as np

from .fixed_candidate_verifier_v1 import support


def refit(query, source, query_shape, source_shape, keep, matrix=None, original_mask=None):
    """No matrix means a fresh fit; supplied matrix/mask is the subtract-only control.

    The fraction denominator is remaining ratio-test matches, not new descriptors.
    Inner and outer gates reproduce match_features/local_verify, including rounding.
    """
    q = np.asarray(query, np.float32).reshape(-1, 2)
    s = np.asarray(source, np.float32).reshape(-1, 2)
    keep = np.asarray(keep, bool)
    if q.shape != s.shape or keep.shape != (len(q),) or not np.isfinite(q).all() or not np.isfinite(s).all():
        raise ValueError('Invalid fixed correspondences or exclusion mask')
    raw = len(q); q, s = q[keep], s[keep]
    result = {'raw_matches':raw, 'remaining_matches':len(q), 'accepted':False,
              'classification':'NO_VERIFIED_SOURCE', 'whole_region_provenance':'UNKNOWN',
              'reason':'insufficient_remaining_matches', 'rejection_reasons':[],
              'transform':None, 'inliers':0, 'residual_inliers':0,
              'opencv_mask':[], 'residual_mask':[], 'residuals_px':[],
              'query_coverage':None, 'source_coverage':None, 'grid_support':None,
              'scale':None, 'translation':None, 'rotation_degrees':None,
              'median_residual':None, 'p90_residual':None, 'transform_plausible':None}
    if len(q) < 10:
        result['rejection_reasons'] = [result['reason']]
        return result
    if matrix is None and original_mask is not None:
        result.update(reason='no_baseline_transform', rejection_reasons=['no_baseline_transform'])
        return result
    if matrix is None:
        cv2.setRNGSeed(0)
        matrix, mask = cv2.estimateAffinePartial2D(s, q, method=cv2.RANSAC,
            ransacReprojThreshold=4, maxIters=1000, confidence=.995)
    else:
        matrix = np.asarray(matrix, float)
        if original_mask is None or len(original_mask) != raw:
            raise ValueError('Subtract-only requires original inlier mask')
        mask = np.asarray(original_mask, bool)[keep]
    if matrix is None or mask is None or not np.isfinite(matrix).all():
        result.update(reason='unstable_geometry', rejection_reasons=['unstable_geometry'])
        return result
    mask = mask.ravel().astype(bool)
    errors = np.linalg.norm(s @ matrix[:,:2].T + matrix[:,2] - q, axis=1)
    residual = errors <= 4
    scale = float(np.hypot(matrix[0,0], matrix[0,1]))
    span = np.ptp(s[mask], axis=0) if mask.any() else np.zeros(2)
    coverage = support(q[residual], query_shape)
    # local_verify uses unrounded content extent for this outer support test.
    extent = np.array([query_shape[1], query_shape[0]]) * 512 / max(query_shape[:2])
    axes = np.minimum(1, np.ptp(q[residual], axis=0) / extent) if residual.sum() > 1 else np.zeros(2)
    fraction = round(float(mask.mean()), 4)
    tests = [(int(mask.sum()) < 8, 'inner_insufficient_inliers'),
             (float(mask.mean()) < .5, 'inner_low_inlier_ratio'),
             (span[0] < 45 or span[1] < 35, 'poor_source_support'),
             (not .25 <= scale <= 6, 'implausible_transform'),
             (int(mask.sum()) < 16, 'insufficient_inliers'),
             (fraction < .6, 'low_inlier_ratio'),
             (min(axes) < .18 or float(np.prod(axes)) < .06, 'poor_query_support')]
    reasons = [reason for failed,reason in tests if failed]
    result.update(accepted=not reasons, reason=reasons[0] if reasons else 'geometric_support',
        rejection_reasons=reasons, transform=matrix.tolist(), inliers=int(mask.sum()),
        inlier_ratio=fraction, residual_inliers=int(residual.sum()),
        opencv_mask=mask.tolist(), residual_mask=residual.tolist(), residuals_px=errors.tolist(),
        query_coverage=coverage, source_coverage=support(s[residual],source_shape),
        grid_support={'cells':coverage['cells'],'rows':coverage['rows'],'columns':coverage['columns'],
                      'semantics':'3x3 point support, not content segmentation'},
        query_axis_coverage=axes.tolist(), source_span_px=span.tolist(),
        scale=scale, translation=matrix[:,2].tolist(),
        rotation_degrees=float(np.degrees(np.arctan2(matrix[1,0],matrix[0,0]))),
        median_residual=float(np.median(errors[residual])) if residual.any() else None,
        p90_residual=float(np.percentile(errors[residual],90)) if residual.any() else None,
        transform_plausible=bool(.25 <= scale <= 6))
    if result['accepted']:
        result['classification'] = 'PARTIAL_SOURCE_CORRESPONDENCE'
    return result
