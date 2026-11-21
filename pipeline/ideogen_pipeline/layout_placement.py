"""Semantic overlay placement against the renderer's actual media rectangles."""
import json
import math
from pathlib import Path

PLACEMENTS=json.loads(Path(__file__).with_name('layout_placements_v1.json').read_text())


def media_rect(viewport, layout='full_subject'):
    region=PLACEMENTS['regions'].get(layout,{})
    if region:return region.get('primary') or region['secondary']
    return [viewport['position']['x']-viewport['width']/2,viewport['position']['y']-viewport['height']/2,viewport['width'],viewport['height']]


def caption_position(placement, viewport, layout='full_subject', height=.09):
    if placement not in {'center','near_end','end'}:raise ValueError('Unsupported caption placement')
    x,y,w,h=media_rect(viewport,layout)
    bottom=y+h
    target=y+h/2+height/2 if placement=='center' else bottom-.025
    limit=1-PLACEMENTS['safe']['bottom']
    if placement=='end' and bottom+height+.04<=1-PLACEMENTS['safe']['footer_bottom']:
        limit=1-PLACEMENTS['safe']['footer_bottom']
        target=bottom+height+.025
    return {'x':x+w/2,'y':max(PLACEMENTS['safe']['top']+height,min(limit,target))}


def logo_position(alignment, scale=1, aspect=1):
    if not math.isfinite(float(scale)) or not math.isfinite(float(aspect)) or aspect<=0:raise ValueError('Invalid logo geometry')
    size=min(min(2,max(.15,float(scale)))*.16,.3*aspect*16/9)
    height=min(.3,size/aspect*9/16)
    result={}
    for axis,key,extent in [('x','horizontal',size),('y','vertical',height)]:
        value=alignment.get(key,'end' if axis=='x' else 'start')
        if value not in {'start','center','end'}:raise ValueError('Unsupported logo alignment')
        low=(.04 if axis=='x' else PLACEMENTS['safe']['top'])+extent/2
        high=1-(.04 if axis=='x' else PLACEMENTS['safe']['bottom'])-extent/2
        result[axis]=low if value=='start' else high if value=='end' else .5
    return result
