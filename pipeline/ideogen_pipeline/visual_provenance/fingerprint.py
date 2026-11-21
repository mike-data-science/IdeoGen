"""Compact deterministic copy prefilter; signatures are not semantic embeddings."""
import hashlib
import cv2
import numpy as np
from .schema import REGIONS


def crop(frame,bbox):
    h,w=frame.shape[:2];x,y,bw,bh=bbox
    return frame[round(y*h):max(round(y*h)+1,round((y+bh)*h)),round(x*w):max(round(x*w)+1,round((x+bw)*w))]


def signature(frame):
    gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY) if frame.ndim==3 else frame
    small=cv2.resize(gray,(32,32),interpolation=cv2.INTER_AREA).astype(np.float32)
    dct=cv2.dct(small)[:8,:8].ravel();bits=dct>np.median(dct[1:]);bits[0]=False
    return {'phash':format(int(''.join('1' if b else '0' for b in bits),2),'016x'),
            'pixel_sha256':hashlib.sha256(np.ascontiguousarray(frame).tobytes()).hexdigest(),
            'shape':list(frame.shape),'texture':round(float(gray.std()),4)}


def distance(a,b):return (int(a['phash'],16)^int(b['phash'],16)).bit_count()


def views(frame):return {name:signature(crop(frame,box)) for name,box in REGIONS.items()}
