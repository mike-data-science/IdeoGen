"""External validation helpers. UNKNOWN semantic truth is never promoted to pixels."""
import cv2
import numpy as np

from .graphic_boundary_validation_v1 import active_mask as eligible_mask


def mask_policies(mask):
    mask=np.asarray(mask,bool);kernel=np.ones((3,3),np.uint8)
    return {'current':mask.copy(),
            'eroded':cv2.erode(mask.astype(np.uint8),kernel,borderType=cv2.BORDER_CONSTANT,borderValue=0)>0,
            'expanded':cv2.dilate(mask.astype(np.uint8),kernel,borderType=cv2.BORDER_CONSTANT,borderValue=0)>0}


def separation(record,development_hashes,development_shows):
    if record['sha256'] in development_hashes:return 'DEVELOPMENT'
    return 'SAME_SHOW_NEW_SOURCE' if record['show'] in development_shows else 'EXTERNAL_SHOW'


def mask_stability(a,b):
    a=np.asarray(a,bool);b=np.asarray(b,bool)
    if a.shape!=b.shape:raise ValueError('Temporal mask shapes differ')
    union=(a|b).sum()
    return {'iou':float((a&b).sum()/union) if union else None,
            'centroid_drift_px':float(np.linalg.norm(np.argwhere(a).mean(axis=0)-np.argwhere(b).mean(axis=0))) if a.any() and b.any() else None,
            'area_drift_pixels':int(b.sum())-int(a.sum()),
            'boundary_jitter_px':float(cv2.distanceTransform((~a).astype(np.uint8),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)[b].mean()) if a.any() and b.any() else None,
            'uncertainty':'Symmetric support displacement proxy, not physical motion or independently tracked boundary truth'}


def pixel_metrics(mask,truth):
    result={'masked_pixels':int(np.asarray(mask,bool).sum()),'graphic_pixels_inside_mask':None,
            'physical_scene_pixels_inside_mask':None,'unknown_pixels_inside_mask':int(np.asarray(mask,bool).sum()),
            'precision':None,'recall':None,'iou':None,'truth_state':'UNLABELED'}
    if truth is None:return result
    truth=np.asarray(truth)
    if truth.shape!=mask.shape or not np.isin(truth,[0,1,2]).all():raise ValueError('Truth requires per-pixel 0 scene / 1 graphic / 2 unknown')
    graphic=truth==1;scene=truth==0;unknown=truth==2;tp=int((mask&graphic).sum());fp=int((mask&scene).sum())
    result.update(graphic_pixels_inside_mask=tp,physical_scene_pixels_inside_mask=fp,
                  unknown_pixels_inside_mask=int((mask&unknown).sum()),truth_state='PARTIAL' if unknown.any() else 'PIXEL_TRUTH')
    # Unknown masked or unmasked pixels prevent a full precision/recall/IoU estimate.
    if not (mask&unknown).any():result['precision']=tp/(tp+fp) if tp+fp else None
    if not unknown.any():
        result['recall']=tp/int(graphic.sum()) if graphic.any() else None
        result['iou']=tp/int((mask|graphic).sum()) if (mask|graphic).any() else None
    return result
