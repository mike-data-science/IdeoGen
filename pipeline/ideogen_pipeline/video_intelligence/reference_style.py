"""A read-only reference-style preview, separate from validated CREATE instructions."""
from copy import deepcopy
from math import isfinite
from .calibration import digest, predictions


def box(value):
    if not isinstance(value,dict):return None
    if any(type(value.get(k)) not in (int,float) or not isfinite(value[k]) for k in ('x','y','width','height')):return None
    if value['x']<0 or value['y']<0 or min(value['width'],value['height'])<=0 or value['x']+value['width']>1.001 or value['y']+value['height']>1.001:return None
    return {k:round(value[k],6) for k in ('x','y','width','height')}


def reference_style_blueprint(baseline,result,view):
    if baseline['reference_id']!=result['reference_id'] or view['reference_id']!=result['reference_id']:
        raise ValueError('Reference identities must agree')
    confirmed={r['observation_id']:r for r in view['confirmed_observations']}
    held={r['observation_id']:r['state'] for r in view['held_observations']}
    observations=[]
    for observation in predictions(result):
        state='HUMAN_CONFIRMED' if observation['observation_id'] in confirmed else held.get(observation['observation_id'],'UNREVIEWED')
        if state not in {'HUMAN_CONFIRMED','UNREVIEWED'}:continue
        p=observation['prediction'];a=p.get('start_ms');b=p.get('end_ms')
        if type(a) not in (int,float) or type(b) not in (int,float) or not isfinite(a) or not isfinite(b) or not 0<=a<b<=baseline['duration_ms']:continue
        observations.append((observation,state))
    def representative(modality,roles=None):
        rows=[r for r in observations if r[0]['modality']==modality and (roles is None or r[0]['prediction'].get('role') in roles)]
        rows.sort(key=lambda r:(r[1]!='HUMAN_CONFIRMED',-(r[0]['prediction']['end_ms']-r[0]['prediction']['start_ms']),r[0]['observation_id']))
        if not rows:return {'state':'UNKNOWN','label':None,'bbox':None,'observation_id':None}
        r,state=rows[0];p=r['prediction']
        return {'state':state,'label':r['label'],'bbox':box(p.get('content_bbox') if modality=='Layout' else p.get('bbox')),
                'zone':p.get('zone'),'line_count':p.get('line_count'),'background_box':p.get('background_box',p.get('box_presence')),
                'start_ms':p['start_ms'],'end_ms':p['end_ms'],'observation_id':r['observation_id'],
                'confidence':r.get('prediction_confidence'),'evidence_refs':deepcopy(p.get('evidence_refs',[])),
                'review_id':confirmed.get(r['observation_id'],{}).get('review_id')}
    events=[]
    for r,state in observations:
        if r['modality'] not in {'Motion','B-roll','Music','SFX','Layout'}:continue
        p=r['prediction'];label=r['label']
        if label.lower() in {'unknown','unknown_motion'}:continue
        events.append({'observation_id':r['observation_id'],'modality':r['modality'],'type':label,'start_ms':p['start_ms'],
                       'end_ms':p['end_ms'],'state':state,'confidence':r.get('prediction_confidence')})
    events.sort(key=lambda r:(r['start_ms'],r['modality'],r['observation_id']))
    output={'schema_version':'reference_style_blueprint_v1','reference_id':result['reference_id'],'baseline_id':baseline['baseline_id'],
        'title':baseline['title'],'population':baseline['population'],'duration_ms':baseline['duration_ms'],'execution_enabled':False,
        'scope':'SINGLE_REFERENCE_OBSERVATION; not a creator-wide editing rule',
        'framing':representative('Layout'),'caption':representative('Caption/Text',{'CAPTION','CAPTIONS'}),
        'headline':representative('Caption/Text',{'HEADLINE'}),'events':events[:80],'event_count':len(events),
        'review':{'confirmed':len(confirmed),'unreviewed':sum(s=='UNREVIEWED' for s in held.values()),
                  'held':sum(s!='UNREVIEWED' for s in held.values())},
        'eligibility':deepcopy(view.get('eligibility',{})),
        'unknown_fields':['font_family','font_weight','font_color','corner_radius','source_crop_transform','exact_animation_curve'],
        'provenance':{'artifacts':deepcopy(baseline['artifacts']),'media_sha256':baseline['media']['sha256'],
                      'review_ids':sorted({r['review_id'] for r in view['confirmed_observations'] if r.get('review_id')}),
                      'method':'existing_frozen_geometry_and_append_only_observation_reviews','model_calls':0},
        'warnings':['A media-region box is observed final-frame geometry, not a source crop transform.',
                    'Unreviewed detections are preview evidence only; they cannot become CREATE preferences.',
                    'Single-reference events do not establish a reusable cadence or safe source removals.']}
    output['blueprint_id']='reference_style_'+digest(output)[:20]
    return output
