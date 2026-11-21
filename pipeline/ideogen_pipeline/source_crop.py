"""Source-space rectangles, independent of output canvas and media frame."""
import math

RATIOS = {'1:1':1, '3:4':3/4, '4:3':4/3, '9:16':9/16, '16:9':16/9, '4:5':4/5}


def centered_crop(width, height, preset='free'):
    if width<=0 or height<=0 or preset not in {'free',*RATIOS}:raise ValueError('Invalid source crop geometry')
    w,h=float(width),float(height)
    if preset!='free':
        w=min(w,h*RATIOS[preset]);h=min(h,w/RATIOS[preset])
    return {'crop_version':1,'preset':preset,'x':(width-w)/2/width,'y':(height-h)/2/height,'width':w/width,'height':h/height,'rotation_deg':0}


def validate_crop(crop):
    if not isinstance(crop,dict) or crop.get('crop_version')!=1 or crop.get('preset') not in {'free',*RATIOS}:raise ValueError('Unsupported source crop')
    values=[crop.get(k) for k in ('x','y','width','height','rotation_deg')]
    if any(not isinstance(v,(int,float)) or isinstance(v,bool) or not math.isfinite(v) for v in values):raise ValueError('Source crop needs finite normalized coordinates')
    x,y,w,h,rotation=values
    if x<0 or y<0 or w<=0 or h<=0 or x+w>1.000001 or y+h>1.000001:raise ValueError('Source crop exceeds original frame')
    if rotation!=0:raise ValueError('Source crop rotation is not supported yet')
    return dict(crop)


def crop_pixels(crop, width, height, *, even=False):
    c=validate_crop(crop)
    values=[c['x']*width,c['y']*height,c['width']*width,c['height']*height]
    if even:
        values=[int(v)//2*2 for v in values]
        values[2]=max(2,values[2]);values[3]=max(2,values[3])
    return values
