"""Semantic trajectories over existing robust transforms. Origin requires source evidence."""
from copy import deepcopy
import math
import numpy as np
from ..video_intelligence.calibration import digest

VERSION='motion_intelligence_v1.1'
TAXONOMY={
 'EDIT_TRANSITION':['CUT','DISSOLVE','FADE_IN','FADE_OUT','WIPE','FLASH_TRANSITION','BLUR_TRANSITION','ZOOM_TRANSITION','OTHER_TRANSITION'],
 'CAMERA_OR_EDITORIAL_MOTION':['PUNCH_IN','PUNCH_OUT','ZOOM_IN','ZOOM_OUT','REFRAME_LEFT','REFRAME_RIGHT','REFRAME_UP','REFRAME_DOWN','PAN_LEFT','PAN_RIGHT','PAN_UP','PAN_DOWN','SUBJECT_TRACK','CAMERA_SHAKE','SPEED_RAMP_VISUAL','UNKNOWN_MOTION'],
 'GRAPHIC_MOTION':['TEXT_POP','TEXT_SCALE','TEXT_SLIDE','IMAGE_POP','IMAGE_SCALE','CALLOUT_ENTER','CALLOUT_EXIT','OVERLAY_ANIMATION','UNKNOWN_GRAPHIC_MOTION'],
 'SOUND_DESIGN':['IMPACT_HIT','BASS_HIT','WHOOSH','SWISH','RISER','DOWNER','CLICK','POP','UI_SOUND','GLITCH_SOUND','TRANSITION_SOUND','MUSIC_STING','OTHER_SFX']}


def event(kind,a,b,refs,**extra):
    family=next((k for k,v in TAXONOMY.items() if kind in v),'UNKNOWN')
    value={'schema_version':'motion_event_v1','start_ms':a,'end_ms':b,'type':kind,'event_family':family,
        'motion_origin':'UNKNOWN','verification_state':'CANDIDATE','confidence':.7,'evidence_refs':sorted(set(refs)),**extra}
    value['event_id']='motion_event_v1_'+digest(value)[:20];return value


def transforms(pairs):
    output=[]
    for p in sorted(pairs,key=lambda p:(p['start_ms'],p['end_ms'])):
        m=p.get('metrics') or {};span=m.get('spatial_span_px') or [0,0]
        good=(m.get('inliers',0)>=24 and m.get('inlier_fraction',0)>=.75 and min(span)>=80
            and max(span)>=120 and p['end_ms']>p['start_ms'] and .7<=m.get('scale',0)<=1.4)
        if not good:continue
        dx,dy=m.get('center_delta',[0,0]);scale=m['scale'];angle=math.atan2(m['affine'][1][0],m['affine'][0][0]) if m.get('affine') else m.get('rotation_rad',0)
        output.append({'schema_version':'motion_transform_v1','start_ms':p['start_ms'],'end_ms':p['end_ms'],
            'scale_start':1.0,'scale_end':scale,'scale_delta':scale-1,'translation_x':dx,'translation_y':dy,'rotation_delta':angle,
            'inlier_ratio':m['inlier_fraction'],'confidence':min(.9,m['inlier_fraction']),
            'transform_stability':None,'evidence_refs':[p.get('event_id') or 'cached_orb:'+digest(p)[:20]]})
    return output


def attribute_motion(reference,source,*,verified_pair=False,visual_correspondence=False):
    if not verified_pair or not visual_correspondence or not source:return 'UNKNOWN'
    values=lambda r:np.array([r.get('scale_delta',0),r.get('translation_x',0),r.get('translation_y',0)])
    a,b=values(reference),values(source)
    if np.max(np.abs(a-b))<=.025 and np.max(np.abs(b))>=.035:return 'SOURCE_NATIVE'
    if np.max(np.abs(b))<=.015 and np.max(np.abs(a))>=.06:return 'EDITORIAL_ADDED'
    return 'UNKNOWN'


def tracking_event(rows):
    if len(rows)<4 or len({r.get('subject_id') for r in rows})!=1 or rows[0].get('subject_id') is None:return None
    if not all(all(k in r for k in ['source_x','source_y','viewport_x','viewport_y','screen_x','screen_y']) for r in rows):return None
    source=np.array([[r['source_x'],r['source_y']] for r in rows]);viewport=np.array([[r['viewport_x'],r['viewport_y']] for r in rows]);screen=np.array([[r['screen_x'],r['screen_y']] for r in rows])
    if np.max(np.ptp(source,axis=0))<.08 or np.max(np.ptp(screen,axis=0))>.04:return None
    if np.max(np.abs(np.diff(source,axis=0)-np.diff(viewport,axis=0)))>.025:return None
    return event('SUBJECT_TRACK',rows[0]['start_ms'],rows[-1]['start_ms'],[r.get('evidence_ref','cached_subject_viewport_trajectory') for r in rows],subject_id=rows[0]['subject_id'])


def analyze_motion(pairs,*,cuts=(),subject_tracks=(),source_evidence=()):
    measured=transforms(pairs);groups=[]
    def direction(r):
        if abs(r['rotation_delta'])>.06:return 'ROTATION'
        if abs(r['scale_delta'])>=.008:return 'SCALE_'+str(int(r['scale_delta']>0))
        xy=[r['translation_x'],r['translation_y']];axis=int(abs(xy[1])>abs(xy[0]));return 'MOVE_'+str(axis)+'_'+str(int(xy[axis]>0)) if max(map(abs,xy))>=.008 else 'STATIC'
    for row in measured:
        key=direction(row)
        if key=='STATIC':continue
        if (groups and direction(groups[-1][-1])==key and 0<=row['start_ms']-groups[-1][-1]['end_ms']<=150
            and not any(groups[-1][-1]['start_ms']<t<=row['start_ms'] for t in cuts)):groups[-1].append(row)
        else:groups.append([row])
    events=[]
    for group in groups:
        a,b=group[0]['start_ms'],group[-1]['end_ms'];scale=math.prod(1+r['scale_delta'] for r in group);dx=sum(r['translation_x'] for r in group);dy=sum(r['translation_y'] for r in group)
        refs=[x for r in group for x in r['evidence_refs']];kind=None
        magnitudes=[abs(math.log(1+r['scale_delta'])) for r in group];concentration=max(magnitudes)/max(1e-9,sum(magnitudes));smooth=len(group)>=3 and concentration<.6
        if abs(scale-1)>=.055 and max(abs(dx),abs(dy))<.05:
            abrupt=concentration>=.65 and any(abs(r['scale_delta'])>=.075 and r['end_ms']-r['start_ms']<=750 for r in group)
            if abrupt:kind='PUNCH_IN' if scale>1 else 'PUNCH_OUT'
            elif smooth:kind='ZOOM_IN' if scale>1 else 'ZOOM_OUT'
        elif abs(scale-1)<=.035 and max(abs(dx),abs(dy))>=.06:
            axis=int(abs(dy)>abs(dx));d=[dx,dy][axis];steps=[r['translation_y' if axis else 'translation_x'] for r in group]
            continuous=len(group)>=3 and np.std(steps)/max(1e-6,abs(np.mean(steps)))<.5
            prefix='PAN_' if continuous else 'REFRAME_' if len(group)<=2 and b-a<=750 else None
            if prefix:kind=prefix+('DOWN' if d>0 else 'UP') if axis else prefix+('RIGHT' if d>0 else 'LEFT')
        if kind:
            values=[r['scale_delta'] for r in group] if 'SCALE' in direction(group[0]) else [r['translation_x'] for r in group]
            e=event(kind,a,b,refs,scale_delta=scale-1,translation_x=dx,translation_y=dy,rotation_delta=sum(r['rotation_delta'] for r in group),
                trajectory_samples=len(group),scale_concentration=concentration,transform_stability=float(1/(1+np.std(values))),
                timing_uncertainty_ms=max(r['end_ms']-r['start_ms'] for r in group),uncertainty=['Physical versus editorial origin requires verified local source correspondence'])
            evidence=next((s for s in source_evidence if s.get('start_ms')==a and s.get('end_ms')==b),{})
            e['motion_origin']=attribute_motion(e,evidence.get('source_transform'),verified_pair=evidence.get('verified_pair',False),visual_correspondence=evidence.get('visual_correspondence',False))
            e['event_id']='motion_event_v1_'+digest({k:v for k,v in e.items() if k!='event_id'})[:20];events.append(e)
    # Alternating robust global translations over >=1s support shake, never its physical/editorial cause.
    for i in range(max(0,len(measured)-5)):
        g=measured[i:i+6];d=np.array([[r['translation_x'],r['translation_y']] for r in g]);times=[r['start_ms'] for r in g]
        if (g[-1]['end_ms']-g[0]['start_ms']<=2000 and all(0<=q['start_ms']-p['end_ms']<=50 for p,q in zip(g,g[1:]))
            and not any(times[0]<t<g[-1]['end_ms'] for t in cuts) and np.sum(np.sum(d[1:]*d[:-1],axis=1)<0)>=4 and np.mean(np.linalg.norm(d,axis=1))>=.012):
            if not any(e['type']=='CAMERA_SHAKE' and e['end_ms']>=g[0]['start_ms'] for e in events):events.append(event('CAMERA_SHAKE',g[0]['start_ms'],g[-1]['end_ms'],[x for r in g for x in r['evidence_refs']]))
    for track in subject_tracks:
        e=tracking_event(track)
        if e:events.append(e)
    return {'transforms':measured,'events':sorted(events,key=lambda e:(e['start_ms'],e['type'])),'experimental_speed_ramp':'UNKNOWN without verified timing/flow trajectory'}


def transition_effects(samples,cuts):
    """Brightness/blur trajectories corroborate candidates; pixel difference never implies motion."""
    output=[]
    for i in range(1,len(samples)-1):
        p,r,n=samples[i-1:i+2];a,b=p['start_ms'],n['start_ms'];kind=None
        if b-a>600 or not any(abs(t-r['start_ms'])<=500 for t in cuts):continue
        if r['mean_luma']>225 and min(p['mean_luma'],n['mean_luma'])<170 and r['mean_luma']-max(p['mean_luma'],n['mean_luma'])>50:kind='FLASH_TRANSITION'
        elif r['laplacian']<min(p['laplacian'],n['laplacian'])*.3 and r.get('robust_continuity'):kind='BLUR_TRANSITION'
        if kind and not any(e['type']==kind and e['end_ms']>=a for e in output):output.append(event(kind,a,b,['temporal_luma_blur:'+str(r['start_ms'])],confidence=.6,uncertainty=['Effect candidate; exposure or optical blur can resemble an editorial transition']))
    # Fades need an ordered approach to or from black, not a single dark scene.
    for group in [samples[i:i+5] for i in range(max(0,len(samples)-4))]:
        values=[r['mean_luma'] for r in group]
        if group[-1]['start_ms']-group[0]['start_ms']>1000:continue
        kind='FADE_IN' if values[0]<12 and values[-1]>60 and all(b>=a-3 for a,b in zip(values,values[1:])) else 'FADE_OUT' if values[-1]<12 and values[0]>60 and all(b<=a+3 for a,b in zip(values,values[1:])) else None
        if kind and not any(e['end_ms']>=group[0]['start_ms'] for e in output):output.append(event(kind,group[0]['start_ms'],group[-1]['start_ms'],['monotone_luma_to_black'],confidence=.55))
    return output


def graphic_motion(text_rows):
    output=[]
    rows=sorted(text_rows,key=lambda r:r['start_ms'])
    for p,r in zip(rows,rows[1:]):
        # Caption phrase replacement is not animation; require the same actual text/object.
        text=str(p.get('text') or '').strip();a=p.get('bbox');b=r.get('bbox')
        if not text or text!=str(r.get('text') or '').strip() or not a or not b or r['start_ms']-p['end_ms']>250 or r['start_ms']<=p['start_ms']:continue
        scale=math.sqrt(b['width']*b['height']/max(1e-8,a['width']*a['height']));movement=math.hypot(b['x']-a['x'],b['y']-a['y'])
        kind='TEXT_SCALE' if 1.12<=scale<=1.8 and movement<.04 else 'TEXT_SLIDE' if .95<=scale<=1.05 and movement>.05 else None
        if kind:output.append(event(kind,p['start_ms'],r['end_ms'],[str(p.get('event_id')),str(r.get('event_id'))],confidence=.6))
    return output


def speed_ramp_candidate(anchors):
    """Experimental: cross-verified timing only; source jumps/removals are never speed ramps."""
    if len(anchors)<5 or not all(a.get('visual_correspondence') and a.get('audio_timing_verified') and a.get('evidence_refs') for a in anchors):return None
    final=np.diff([a['final_ms'] for a in anchors]);source=np.diff([a['source_ms'] for a in anchors])
    if np.any(final<100) or np.any(final>1000) or np.any(source<=0):return None
    rates=source/final;change=float(rates[-1]/rates[0]);steps=np.diff(rates)
    if not (change>=1.35 and np.all(steps>=0) or change<=.74 and np.all(steps<=0)):return None
    return event('SPEED_RAMP_VISUAL',anchors[0]['final_ms'],anchors[-1]['final_ms'],[r for a in anchors for r in a['evidence_refs']],
        confidence=.55,experimental=True,timing_rate_start=float(rates[0]),timing_rate_end=float(rates[-1]),
        uncertainty=['Requires independent continuous visual/audio timing, not span-duration or motion-energy change alone'])
