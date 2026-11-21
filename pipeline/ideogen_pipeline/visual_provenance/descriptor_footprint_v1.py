"""Offline ORB900 centers and nominal patch footprints; not semantic pixel truth."""
import math

import cv2
import numpy as np

from ..reverse_edit.visual_alignment import FrameFeatures
from .pre_extraction_mask_v1 import canvas_mask


def extract(frame,excluded):
    excluded=np.asarray(excluded,bool)
    if excluded.shape!=frame.shape[:2]:raise ValueError('Mask/image shape mismatch')
    gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY) if frame.ndim==3 else frame
    h,w=gray.shape;ratio=512/max(h,w)
    scaled=cv2.resize(gray,(max(1,round(w*ratio)),max(1,round(h*ratio))),interpolation=cv2.INTER_AREA if ratio<1 else cv2.INTER_LINEAR)
    canvas=np.zeros((512,512),np.uint8);valid=np.zeros_like(canvas)
    top=(512-scaled.shape[0])//2;left=(512-scaled.shape[1])//2
    canvas[top:top+scaled.shape[0],left:left+scaled.shape[1]]=scaled
    valid[top:top+scaled.shape[0],left:left+scaled.shape[1]]=255
    valid[canvas_mask(excluded,frame.shape)]=0
    cv2.setRNGSeed(0)
    points,descriptors=cv2.ORB_create(nfeatures=900,edgeThreshold=12,fastThreshold=8).detectAndCompute(canvas,valid)
    # OpenCV may exceed nfeatures on tied responses. Fail rather than change the frozen extractor.
    if len(points)>900:raise ValueError('ORB exceeded frozen 900 cap; no hidden truncation')
    return {'features':FrameFeatures(0,np.float32([p.pt for p in points]).reshape(-1,2),descriptors),
            'size':np.array([p.size for p in points]),'angle':np.array([p.angle for p in points]),
            'octave':np.array([p.octave for p in points]),'budget':900}


def footprints(points,sizes,mask):
    """Center membership plus enclosing disk of nominal rotated KeyPoint.size square.

    This is a patch-overlap proxy, not the exact BRIEF pattern or pyramid/filter dependency.
    """
    mask=np.asarray(mask,bool);h,w=mask.shape
    xy=np.clip(np.rint(points).astype(int),[0,0],[w-1,h-1])
    centers=mask[xy[:,1],xy[:,0]] if len(xy) else np.empty(0,bool)
    distance=cv2.distanceTransform((~mask).astype(np.uint8),cv2.DIST_L2,cv2.DIST_MASK_PRECISE) if mask.any() else np.full(mask.shape,np.inf)
    touches=np.array([distance[y,x]<=size/math.sqrt(2) for (x,y),size in zip(xy,sizes)])
    return centers,touches


def identities(extraction):
    f=extraction['features']
    if f.descriptors is None:return []
    return [(tuple(p),float(s),float(a),int(o),v.tobytes()) for p,s,a,o,v in
            zip(f.points,extraction['size'],extraction['angle'],extraction['octave'],f.descriptors)]


def compare(before,after,reference_mask,shape):
    mask=canvas_mask(reference_mask,shape)
    bc,bt=footprints(before['features'].points,before['size'],mask)
    ac,at=footprints(after['features'].points,after['size'],mask)
    bi=identities(before);ai=identities(after);bs=set(bi);aset=set(ai)
    new=[i for i,k in enumerate(ai) if k not in bs and not ac[i]]
    lost=[i for i,k in enumerate(bi) if k not in aset and not bc[i]]
    grid=lambda points:np.histogram2d(points[:,1],points[:,0],bins=4,range=[[0,512],[0,512]])[0].astype(int).tolist()
    return {'before_keypoints':len(bi),'after_keypoints':len(ai),
            'before_centers_inside_reference_mask':int(bc.sum()),'after_centers_inside_reference_mask':int(ac.sum()),
            'before_nominal_footprints_touching_reference_mask':int(bt.sum()),
            'after_nominal_footprints_touching_reference_mask':int(at.sum()),
            'before_centers_outside_reference_mask':int((~bc).sum()),'after_centers_outside_reference_mask':int((~ac).sum()),
            'outside_new_descriptor_identities':len(new),'outside_lost_descriptor_identities':len(lost),
            'outside_net_descriptor_change':len(new)-len(lost),
            'center_suppression_ratio':float(1-ac.sum()/bc.sum()) if bc.any() else None,
            'footprint_suppression_ratio':float(1-at.sum()/bt.sum()) if bt.any() else None,
            'grid_before':grid(before['features'].points),'grid_after':grid(after['features'].points),
            'graphic_descriptor_suppression':None,'real_scene_descriptor_loss':None,
            'descriptor_safety_score':None,'uncertainty':'Reference mask is predicted support, not independent graphic/scene truth; identity churn is not semantic quality.'}


def repeatability(first,second):
    from .local_verify import tentative
    matches=tentative(first['features'],second['features'])
    return {'ratio_test_matches':len(matches),'query_keypoints':len(first['features'].points),
            'fraction':len(matches)/len(first['features'].points) if len(first['features'].points) else None,
            'semantics':'Adjacent-frame descriptor repeatability proxy, not proven object correspondence'}
