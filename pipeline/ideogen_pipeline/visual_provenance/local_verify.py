"""Reuse existing ratio-test/affine primitives; publish spatial support and gate failures."""
import cv2
import numpy as np
from ..reverse_edit.visual_alignment import match_features
from .schema import POLICY


def tentative(query,source):
    if query.descriptors is None or source.descriptors is None or min(len(query.points),len(source.points))<2:return []
    pairs=cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(query.descriptors,source.descriptors,k=2)
    return [a for pair in pairs if len(pair)==2 for a,b in [pair] if a.distance<.77*b.distance and a.distance<=72]


def verify(query,source,matches,query_shape):
    cv2.setRNGSeed(0);fit=match_features(query,source)
    if not fit:return {'accepted':False,'reason':'insufficient_features_or_geometry','keypoint_matches':len(matches),'inliers':None,'inlier_ratio':None,'transform_type':None,'reprojection_error':None,'crop_overlap':None,'confidence':None}
    affine=np.asarray(fit['affine']);src=np.float32([source.points[m.trainIdx] for m in matches]);dst=np.float32([query.points[m.queryIdx] for m in matches]);mapped=src@affine[:,:2].T+affine[:,2]
    errors=np.linalg.norm(mapped-dst,axis=1);mask=errors<=4;inlier=dst[mask];h,w=query_shape[:2];extent=np.array([w,h])*512/max(w,h)
    coverage=np.minimum(1,np.ptp(inlier,axis=0)/extent) if len(inlier)>1 else np.zeros(2)
    accepted=fit['inliers']>=POLICY['ransac_min_inliers'] and fit['inlier_fraction']>=POLICY['ransac_min_fraction'] and min(coverage)>=POLICY['reference_axis_coverage'] and np.prod(coverage)>=POLICY['reference_area_coverage']
    bounds=[float(x) for x in np.r_[inlier.min(axis=0),inlier.max(axis=0)]] if len(inlier) else None
    return {'accepted':bool(accepted),'reason':'geometric_support' if accepted else 'frozen_spatial_or_inlier_gate',
            'method':'existing_ORB_affine_RANSAC','keypoint_matches':fit['matches'],'inliers':fit['inliers'],'inlier_ratio':fit['inlier_fraction'],
            'transform_type':'SIMILARITY_AFFINE','transform':fit['affine'],'scale':fit['scale'],'reprojection_error':float(np.median(errors[mask])) if mask.any() else None,
            'crop_overlap':float(np.prod(coverage)),'crop_overlap_semantics':'Axis-aligned inlier support fraction proxy, not a segmentation IoU',
            'query_axis_coverage':coverage.tolist(),'support_bbox_canvas512':bounds,'confidence':None}
