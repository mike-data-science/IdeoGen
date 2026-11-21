"""Supported-font shape shortlist, not arbitrary font recognition."""
from functools import lru_cache
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_ROOT=Path(__file__).resolve().parents[1]/'captions/fonts'


def inventory():
    return [{'family':p.stem,'path':str(p),'availability':'BUNDLED'} for p in sorted(FONT_ROOT.glob('*.ttf'))]


def normalize(mask):
    ys,xs=np.where(mask>0)
    if len(xs)<10:return None
    return cv2.resize(mask[ys.min():ys.max()+1,xs.min():xs.max()+1],(160,40),interpolation=cv2.INTER_AREA)>100


@lru_cache(maxsize=256)
def synthetic(text, family):
    path=FONT_ROOT/(family+'.ttf')
    if not path.is_file() or len(text)>100:raise ValueError('Unsupported font/sample')
    font=ImageFont.truetype(str(path),60);box=font.getbbox(text)
    image=Image.new('L',(max(1,box[2]-box[0]+8),max(1,box[3]-box[1]+8)))
    ImageDraw.Draw(image).text((4-box[0],4-box[1]),text,font=font,fill=255)
    return normalize(np.array(image))


def shortlist(crop,text):
    if not text or len(text)>100 or crop.size==0:return {'font_exact':'UNKNOWN','font_family_candidate':None,'confidence':None}
    gray=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
    # Bright or saturated glyphs; busy scene backgrounds remain a known limitation.
    hsv=cv2.cvtColor(crop,cv2.COLOR_BGR2HSV)
    mask=((gray>190)|((hsv[:,:,1]>110)&(hsv[:,:,2]>170))).astype(np.uint8)*255
    observed=normalize(mask)
    if observed is None:return {'font_exact':'UNKNOWN','font_family_candidate':None,'confidence':None}
    scores=[]
    for font in inventory():
        rendered=synthetic(text,font['family'])
        if rendered is not None:
            score=float(np.logical_and(observed,rendered).sum()/max(1,np.logical_or(observed,rendered).sum()))
            scores.append({'family':font['family'],'shape_iou':round(score,4)})
    scores.sort(key=lambda r:(-r['shape_iou'],r['family']))
    return {'font_exact':'UNKNOWN','font_family_candidate':scores[0]['family'] if scores and scores[0]['shape_iou']>=.45 else None,
            'similarity':scores[0]['shape_iou'] if scores else None,'confidence':None,'candidates':scores,
            'weight_class':'UNKNOWN','width_class':'UNKNOWN',
            'warning':'Shape similarity is an uncalibrated shortlist; OCR errors, stroke and crop background affect it'}
