"""Existing ORB900 preprocessing with a conservative detection-validity exclusion mask.

Pixel values stay unchanged: painting black would add artificial boundary features.
No exclusion halo: descriptors near a mask may still contain unmasked graphic pixels.
"""
import cv2
import numpy as np

from ..reverse_edit.visual_alignment import FrameFeatures


def preview(image,mask):
    mask=np.asarray(mask,bool)
    if mask.shape!=image.shape[:2]:raise ValueError('Mask/image shape mismatch')
    result=image.copy();result[mask]=0
    return result


def canvas_mask(mask,shape):
    h,w=shape[:2];ratio=512/max(1,w,h);width=max(1,round(w*ratio));height=max(1,round(h*ratio))
    resized=cv2.resize(np.asarray(mask,np.uint8),(width,height),interpolation=cv2.INTER_NEAREST)>0
    canvas=np.zeros((512,512),bool);top=(512-height)//2;left=(512-width)//2
    canvas[top:top+height,left:left+width]=resized
    return canvas


def describe(frame,excluded,time_ms=0):
    excluded=np.asarray(excluded,bool)
    if excluded.shape!=frame.shape[:2]:raise ValueError('Mask/image shape mismatch')
    gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY) if frame.ndim==3 else frame
    h,w=gray.shape;ratio=min(512/max(1,w),512/max(1,h))
    scaled=cv2.resize(gray,(max(1,round(w*ratio)),max(1,round(h*ratio))),interpolation=cv2.INTER_AREA if ratio<1 else cv2.INTER_LINEAR)
    canvas=np.zeros((512,512),np.uint8);valid=np.zeros_like(canvas);top=(512-scaled.shape[0])//2;left=(512-scaled.shape[1])//2
    canvas[top:top+scaled.shape[0],left:left+scaled.shape[1]]=scaled
    valid[top:top+scaled.shape[0],left:left+scaled.shape[1]]=255
    exclusion=canvas_mask(excluded,frame.shape);valid[exclusion]=0
    detector=cv2.ORB_create(nfeatures=900,edgeThreshold=12,fastThreshold=8)
    keypoints,descriptors=detector.detectAndCompute(canvas,valid)
    points=np.float32([point.pt for point in keypoints]).reshape(-1,2)
    return FrameFeatures(time_ms,points,descriptors),{'feature_budget':900,'keypoints':len(points),
        'exclusion_pixels':int(excluded.sum()),'excluded_canvas_pixels':int(exclusion.sum()),
        'inside_exclusion':count_inside(points,excluded,frame.shape),'image_pixels_modified':0,
        'semantics':'Feature center exclusion only; outside mask is not proven scene content'}


def count_inside(points,mask,shape):
    if not len(points):return 0
    canvas=canvas_mask(mask,shape);xy=np.clip(np.rint(points).astype(int),0,511)
    return int(canvas[xy[:,1],xy[:,0]].sum())
