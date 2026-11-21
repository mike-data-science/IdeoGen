"""Focused v2 corrections over cached Analyzer observations; v1 remains replayable."""
from collections import Counter
from copy import deepcopy
from statistics import median
import numpy as np
from . import temporal_fusion as v1
from .text_tracks_v2 import text_tracks,union,duration,intersection
from .visual_identity_v2 import hash_distance,validate_panel_sequence
from ..video_intelligence.calibration import digest

VERSION='temporal_coherence_v2.0'


def overlap(a,b):return max(a['start_ms'],b['start_ms'])<min(a['end_ms'],b['end_ms'])

def make_region(kind,rows,**extra):
    a=min(r['start_ms'] for r in rows);b=max(r['end_ms'] for r in rows)
    return {'schema_version':'editing_region_v2','region_id':'region_v2_'+digest([VERSION,kind,a,b,extra])[:20],
        'start_ms':a,'end_ms':b,'region_type':kind,'layout':'UNKNOWN','primary_visual_origin':'UNKNOWN',
        'internal_events':[],'confidence':None,'evidence_refs':sorted({x for r in rows for x in r.get('evidence_refs',[])}),
        'uncertainty':[],**extra}


def panel_tracks(samples,a,b,events):
    selected=[s for s in samples if a<=s['start_ms']<b and s.get('split_supported')]
    horizontal=not selected or selected[0].get('orientation')=='HORIZONTAL';names=['top','bottom'] if horizontal else ['left','right'];out=[]
    for i,name in enumerate(names):
        hashes=[s['panel_hashes'][i] for s in selected if len(s.get('panel_hashes',[]))==2]
        changes=[(s['start_ms'],hash_distance(p['panel_hashes'][i],s['panel_hashes'][i])) for p,s in zip(selected,selected[1:]) if len(p.get('panel_hashes',[]))==len(s.get('panel_hashes',[]))==2]
        matches=[s.get('panel_source_matches',['UNKNOWN','UNKNOWN'])[i] for s in selected]
        source='YES' if 'YES' in matches else 'NO' if matches and all(v=='NO' for v in matches) else 'UNKNOWN'
        role='SOURCE_VISUAL' if source=='YES' else 'CHANGING_VISUAL' if changes and sum(d>=12 for _,d in changes)>=2 else 'RECURRING_VISUAL' if len(hashes)>=3 else 'UNKNOWN'
        internal=[{**e,'panel_id':name} for e in events if (e.get('event_family')=='EDIT_TRANSITION' or e.get('type') in v1.TRANSITIONS) and any(abs(t-e['start_ms'])<=1000 and d>=12 for t,d in changes)]
        out.append({'panel_id':name,'panel_role':role,'source_origin':'SOURCE_VISUAL' if source=='YES' else 'UNKNOWN',
            'source_match':source,'start_ms':a,'end_ms':b,'visual_asset_ref':None,'fingerprint_refs':[{'time_ms':s['start_ms'],'phash':s['panel_hashes'][i]} for s in selected if len(s.get('panel_hashes',[]))==2],
            'face_subject_continuity':{'state':'UNKNOWN','visual_continuity':'SUPPORTED' if len(hashes)>=3 else 'UNKNOWN','method':'panel fingerprints; no person identity inference'},
            'internal_events':internal})
    return out


def layout_regions(rows,total,samples,events=()):
    boundaries=sorted({0,total,*[r['start_ms'] for r in rows],*[min(total,r['end_ms']) for r in rows],*[s['start_ms'] for s in samples],*[min(total,s['end_ms']) for s in samples]})
    # Hold an established split through internal panel cuts or a briefly weak seam.
    samples=deepcopy(samples)
    for i,s in enumerate(samples):
        if s.get('split_supported') or s.get('end_card') or s.get('reference_appearance')=='ANCHOR_MATCH':continue
        before=next((p for p in reversed(samples[:i]) if p.get('split_supported')),None)
        after=next((p for p in samples[i+1:] if p.get('split_supported')),None)
        if (before and after and after['start_ms']-before['start_ms']<=3500
            and s.get('orientation')==before.get('orientation')==after.get('orientation')
            and s.get('seam') is not None and abs(s['seam']-before['seam'])<.045 and abs(s['seam']-after['seam'])<.045
            and s.get('independent_content')
            and (s.get('stable_panel_visual_support') or min(s.get('panel_texture') or [0])>=5)):s['split_supported']=True
    pieces=[]
    for a,b in zip(boundaries,boundaries[1:]):
        if a>=b:continue
        base=next((r for r in rows if r['start_ms']<=a<r['end_ms']),{})
        near=next((s for s in reversed(samples) if s['start_ms']<=a and a-s['start_ms']<=2000),{})
        layout=v1.LAYOUTS.get(base.get('layout'),'UNKNOWN');kind='UNKNOWN';uncertainty=[]
        if layout.startswith('SPLIT') or layout=='PIP':layout='UNKNOWN';uncertainty=['Cached split/PiP lacked v2 multi-signal validation']
        if near.get('end_card') and a<near['end_ms']+750:layout='FULL_VISUAL';kind='GRAPHIC_REGION'
        elif near.get('split_supported'):
            layout='SPLIT_'+near.get('orientation','HORIZONTAL');kind='SPLIT_LAYOUT_REGION'
            uncertainty=['Panel geometry and temporal continuity supported; semantic roles/source origin remain conditional']
        elif layout=='UNKNOWN':
            box=base.get('content_bbox') or {}
            if box.get('width',0)>=.9 and box.get('height',0)>=.9 or near.get('reference_appearance')=='ANCHOR_MATCH':layout='FULL_VISUAL'
            elif box.get('width',0)>=.7 and .2<box.get('height',1)<.8:layout='FRAMED'
        if kind=='UNKNOWN' and layout=='FRAMED':kind='SOURCE_REGION' if base.get('source_origin')=='SOURCE_VISUAL' else 'UNKNOWN'
        row={'start_ms':a,'end_ms':b,'layout':layout,'kind':kind,'evidence_refs':near.get('evidence_refs',base.get('evidence_refs',[])),'uncertainty':uncertainty}
        if pieces and pieces[-1]['layout']==layout and pieces[-1]['kind']==kind and pieces[-1]['end_ms']==a:
            pieces[-1]['end_ms']=b;pieces[-1]['evidence_refs']=sorted(set(pieces[-1]['evidence_refs']+row['evidence_refs']))
        else:pieces.append(row)
    # A brief one-sample framing dropout is not a new layout without sustained support.
    for i in range(1,len(pieces)-1):
        p=pieces[i];before=pieces[i-1];after=pieces[i+1]
        if (p['end_ms']-p['start_ms']<=1500 and p['kind']=='UNKNOWN' and p['layout'] in {'UNKNOWN','FRAMED'}
            and before['layout']==after['layout'] and before['kind']==after['kind']
            and (before['kind']!='GRAPHIC_REGION' or p['end_ms']-p['start_ms']<=750 and all(r.get('speech_ratio',1)<.15 for r in samples if p['start_ms']<=r['start_ms']<p['end_ms']))):
            p['layout']=before['layout'];p['kind']=before['kind'];p['uncertainty']=['Short unsupported layout dropout bridged between consistent neighbors']
    merged=[]
    for p in pieces:
        if merged and merged[-1]['layout']==p['layout'] and merged[-1]['kind']==p['kind']:
            merged[-1]['end_ms']=p['end_ms'];merged[-1]['evidence_refs']=sorted(set(merged[-1]['evidence_refs']+p['evidence_refs']))
        else:merged.append(p)
    out=[]
    for p in merged:
        r=make_region(p['kind'],[p],layout=p['layout'],uncertainty=p['uncertainty'])
        r['internal_events']=[e for e in events if p['start_ms']<=e['start_ms']<p['end_ms']]
        r['panel_tracks']=panel_tracks(samples,p['start_ms'],p['end_ms'],events) if p['kind']=='SPLIT_LAYOUT_REGION' else []
        if p['kind']=='GRAPHIC_REGION':r['visual_kind']='END_CARD'
        out.append(r)
    return out


def cosine(a,b):
    if a is None or b is None:return None
    a=np.asarray(a);b=np.asarray(b)
    den=np.linalg.norm(a)*np.linalg.norm(b)
    return float(np.dot(a,b)/den) if den>1e-8 else None


def music_beds(rows,speech,*,signature=None,transitions=(),features=()):
    signature=signature or {};frames=signature.get('audio_frames',[])
    def mean(row):
        f=next((f for f in features if f['start_ms']==row['start_ms'] and f['end_ms']==row['end_ms']),None)
        if f:return f.get('spectral_mean')
        values=frames[row['start_ms']//250:row['end_ms']//250]
        return np.mean(values,axis=0).tolist() if values else None
    def silence(a,b):
        values=frames[a//250:b//250]
        if values:return sum(not any(v) for v in values)*250>=750
        return any(f.get('silent') and f['start_ms']<b and f['end_ms']>a for f in features)
    groups=[];gaps=[]
    for row in sorted(rows,key=lambda r:(r['start_ms'],r['end_ms'])):
        if not groups:groups.append([row]);gaps.append([]);continue
        before=groups[-1][-1];a=max(r['end_ms'] for r in groups[-1]);b=row['start_ms'];gap=max(0,b-a)
        explicit=any(t.get('type','').upper() in {'MUSIC_CHANGE','MUSIC_END','SILENCE_BREAK'} and t['start_ms']<=b and t['end_ms']>=a for t in transitions)
        similarity=cosine(mean(before),mean(row));speech_ratio=intersection([{'start_ms':a,'end_ms':b}],speech)/gap if gap else 1
        ea=(before.get('relative_energy') or {}).get('mean_rms');eb=(row.get('relative_energy') or {}).get('mean_rms')
        level_ok=ea is None or eb is None or max(ea,eb)/max(1e-8,min(ea,eb))<=4
        compatible_track=before.get('track_id')==row.get('track_id')
        strong_bridge=gap<=1000 or (gap<=9000 and speech_ratio>=.5 and similarity is not None and similarity>=.55 and level_ok)
        background=(before.get('presence')==row.get('presence')=='background' or 'Background music' in set((before.get('evidence') or {}).get('source_detector_labels',[]))&set((row.get('evidence') or {}).get('source_detector_labels',[])))
        # Group a possible bed with explicit UNKNOWN holes rather than claiming silence or a recording change.
        supported=strong_bridge or (background and gap<=9000 and speech_ratio>=.5 and level_ok)
        contradictory=similarity is not None and similarity<0 and not level_ok
        explicit=explicit or contradictory
        if compatible_track and supported and not explicit and not silence(a,b):
            groups[-1].append(row)
            if gap:gaps[-1].append({'start_ms':a,'end_ms':b,'state':'SUPPORTED_BRIDGE' if strong_bridge else 'UNKNOWN','spectral_similarity':similarity,'speech_ratio':speech_ratio,'uncertainty':'Mixed speech/music spectra support continuity, not exact recording identity'})
        else:groups.append([row]);gaps.append([])
    output=[]
    for group,internal in zip(groups,gaps):
        a=min(r['start_ms'] for r in group);b=max(r['end_ms'] for r in group)
        role='MUSIC_BED' if any(r.get('presence')=='background' for r in group) or b-a>2000 else 'MUSIC_STING'
        output.append({'schema_version':'music_bed_region_v2','event_id':'music_bed_v2_'+digest([VERSION,a,b,[r.get('event_id') for r in group]])[:20],
            'start_ms':a,'end_ms':b,'type':role,'observed_intervals':union(group),'internal_gaps':internal,
            'speech_overlap_ratio':intersection([{'start_ms':a,'end_ms':b}],speech)/(b-a) if b>a else None,
            'energy_profile':[{'start_ms':r['start_ms'],'end_ms':r['end_ms'],'energy':r.get('relative_energy'),'trend':r.get('energy_trend')} for r in group],
            'confidence':None if any(g['state']=='UNKNOWN' for g in internal) else min([r['confidence'] for r in group if r.get('confidence') is not None],default=None),
            'continuity_state':'PARTIAL' if any(g['state']=='UNKNOWN' for g in internal) else 'SUPPORTED',
            'evidence_refs':sorted({str(r.get('event_id') or r.get('id')) for r in group}),
            'uncertainty':['Bed continuity is an unreviewed hypothesis; bridges are explicit; SFX remain separate']})
    return output


def broll_regions(result,layouts,samples,origins,events,speech):
    raw=result['broll']['observations'];candidates=[]
    for i,s in enumerate(samples):
        a=s['start_ms'];b=min(result['duration_ms'],samples[i+1]['start_ms'] if i+1<len(samples) else s['end_ms'])
        span={'start_ms':a,'end_ms':b};origin=next((o for o in origins if o['start_ms']==a),{})
        seed=any(overlap(span,r) for r in raw)
        layout=next((r for r in layouts if r['start_ms']<=a<r['end_ms']),{})
        speaker_return=layout.get('layout')=='FULL_SPEAKER' and not s.get('split_supported')
        appearance=s.get('reference_appearance')=='DISTINCT'
        ongoing=intersection([span],speech)/max(1,b-a)>.5
        # A bounded diversion requires a return to the known reference composition.
        before=any(r.get('reference_appearance')=='ANCHOR_MATCH' and r['start_ms']<a for r in samples)
        after=any(r.get('reference_appearance')=='ANCHOR_MATCH' and r['start_ms']>a for r in samples)
        candidate=origin.get('origin')=='INSERTED_VISUAL' or seed or (appearance and ongoing and before and after and not speaker_return)
        if s.get('end_card') or s.get('reference_appearance')=='ANCHOR_MATCH' or origin.get('origin')=='SOURCE_VISUAL' or speaker_return and not seed:candidate=False
        candidates.append({**span,'candidate':candidate,'speaker_return':speaker_return,'layout':layout.get('layout'),'origin':origin.get('origin','UNKNOWN'),'reference_appearance':s.get('reference_appearance'),
            'source_audio_continues':origin.get('source_audio_continues'),'visual_hash':s.get('visual',{}).get('full',{}).get('phash'),
            'text_area':s.get('text_area',0),'end_card':s.get('end_card'),
            'evidence_refs':s.get('evidence_refs',[]),'speech_ratio':intersection([span],speech)/max(1,b-a),'mode':'SPLIT' if s.get('split_supported') else 'FULL'})
    if not samples:
        candidates=[{**r,'candidate':True,'origin':r.get('origin','UNKNOWN')} for r in raw]
    # A speech pause does not end a continuing inserted composition.
    for previous,row in zip(candidates,candidates[1:]):
        if (previous['candidate'] and row.get('reference_appearance')=='DISTINCT' and row.get('layout')=='FULL_VISUAL'
            and not row.get('end_card') and not row.get('speaker_return')):row['candidate']=True
    # Only bridge a short unknown dropout with positive candidates on both sides and speech.
    for i in range(1,len(candidates)-1):
        p,r,n=candidates[i-1:i+2]
        if p['candidate'] and n['candidate'] and not r.get('speaker_return') and r.get('reference_appearance')=='UNKNOWN' and r['end_ms']-r['start_ms']<=1000 and r.get('speech_ratio',0)>.8 and not r.get('end_card'):r['candidate']=True
    groups=[]
    for c in candidates:
        if not c['candidate']:continue
        if groups and c['start_ms']<=groups[-1][-1]['end_ms']:groups[-1].append(c)
        else:groups.append([c])
    regions=[]
    for group in groups:
        a=group[0]['start_ms'];b=group[-1]['end_ms']
        if b-a<1000 and not any(r.get('origin')=='INSERTED_VISUAL' for r in group):continue
        hashes=[r['visual_hash'] for r in group if r.get('visual_hash')]
        stability=sum(hash_distance(x,y)<=5 for x,y in zip(hashes,hashes[1:]))/max(1,len(hashes)-1) if hashes else None
        origin='INSERTED_VISUAL' if any(r.get('origin')=='INSERTED_VISUAL' for r in group) else 'UNKNOWN'
        visual_kind='INSERTED_IMAGE' if stability is not None and stability>=.85 and origin=='INSERTED_VISUAL' else 'STATIC_VISUAL_CANDIDATE' if stability is not None and stability>=.85 else 'BROLL_VIDEO' if len(hashes)>=3 else 'UNKNOWN'
        kind='IMAGE_REGION' if visual_kind in {'INSERTED_IMAGE','STATIC_VISUAL_CANDIDATE'} else 'BROLL_REGION'
        r=make_region(kind,group,primary_visual_origin=origin,visual_kind=visual_kind,
            internal_events=[e for e in events if a<=e['start_ms']<b],confidence=.65,
            uncertainty=['Bounded reference appearance change is not source identity; alternate camera or static video remains possible'])
        r['mode']='SPLIT' if any(c.get('mode')=='SPLIT' for c in group) else 'FULL'
        r['source_audio_continues']=True if any(c.get('source_audio_continues') for c in group) else None
        r['speech_continues']=intersection([r],speech)/max(1,b-a)>.6;r['boundary_uncertainty_ms']=250 if samples else 500
        regions.append(r)
    return regions


def fuse(result,*,context=None,transform_pairs=(),signature=None):
    context=context or {};samples=validate_panel_sequence(context.get('samples',[]));total=result['duration_ms'];speech=result['timeline']['tracks'].get('speech',[])
    # Keep v1 taxonomy/geometry behavior available, but allow a cut and a strong affine event together.
    base=v1.fuse(result,transform_pairs=[]);events=list(base['events'])
    for pair in transform_pairs:
        m=pair.get('metrics') or {}
        if not m or pair.get('type') in {'unknown','static'}:continue
        kind=v1.geometry_motion(m.get('scale',1),m.get('center_delta',[0,0]),inliers=m.get('inliers',0),inlier_fraction=m.get('inlier_fraction',0),rotation=m.get('rotation_rad',0),duration_ms=pair['end_ms']-pair['start_ms'])
        if kind!='UNKNOWN':events.append(v1.taxonomy({**pair,'type':kind,'evidence_refs':['cached:affine_transform'],'uncertainty':['Affine content correspondence is required; cut does not prohibit simultaneous motion']}))
    events=list({digest([e['type'],e['start_ms'],e['end_ms']]):e for e in events}.values());events.sort(key=lambda e:(e['start_ms'],e['type']))
    layouts=layout_regions(result['timeline']['tracks'].get('layout',[]),total,samples,events)
    endcards=[{'start_ms':r['start_ms'],'end_ms':r['end_ms']} for r in layouts if r.get('visual_kind')=='END_CARD']
    text,stats=text_tracks(result['text']['observations']+result['graphics']['observations'],duration_ms=total,speech=speech,endcards=endcards)
    origins=deepcopy(context.get('visual_origin_map',[]))
    for origin in origins:
        sample=next((s for s in samples if s['start_ms']==origin['start_ms']),{})
        if origin['origin']=='INSERTED_VISUAL' and (sample.get('cached_layout') in {'speaker_full','speaker_framed'} or sample.get('end_card')):
            origin.update(origin='UNKNOWN',verification_state='UNKNOWN',confidence=None)
            origin.setdefault('uncertainty',[]).append('Speaker crop/camera or end card can explain mismatch; inserted origin unverified')
    visuals=broll_regions(result,layouts,samples,origins,events,speech)
    operations=deepcopy(result['operations'])
    for op in operations['operations']:
        if op['type']=='KEEP_SOURCE':
            op['visual_overrides']=[{'region_id':r['region_id'],'start_ms':max(op['start_ms'],r['start_ms']),'end_ms':min(op['end_ms'],r['end_ms']),
                'type':r['visual_kind'],'visual_origin':r['primary_visual_origin'],'verification_state':'CANDIDATE'} for r in visuals if overlap(op,r)]
    sfx=[{**r,'audio_role':'SFX_IMPACT' if r.get('type') in {'IMPACT','HIT'} else 'SFX_RISER' if r.get('type') in {'RISER','WHOOSH'} else 'SFX_UI' if r.get('type') in {'CLICK','POP','NOTIFICATION'} else 'OTHER_AUDIO'} for r in result['audio']['sfx_events']]
    return {'schema_version':'temporal_coherence_visual_identity_v2','version':VERSION,'reference_id':result['reference_id'],'input_sha256':digest(result),
        'duration_ms':total,'layout_regions':layouts,'editing_regions':visuals,'caption_tracks':[t for t in text if t['role']=='CAPTION'],
        'text_tracks':[t for t in text if t['role']!='CAPTION'],'text_deduplication':stats,'events':events,
        'music_regions':music_beds(result['audio']['music_regions'],speech,signature=signature,transitions=result['audio'].get('audio_transitions',[]),features=context.get('audio_features',[])),
        'sfx_events':sfx,'speech_regions':speech,'source_operations':operations,'visual_origin_map':origins,
        'coverage':deepcopy(result.get('coverage',{})),'empty_track_is_verified_absence':False,
        'provenance':{'raw_prediction_sha256':digest(result),'visual_context_stage_key':context.get('stage_key'),'asr_calls':0,'model_calls':0,'source_match_calls':0,
            'old_review_policy':'No migration or reinterpretation; v1 remains replayable'}}


def review_predictions(result,transform_pairs=(),context=None,signature=None):
    f=fuse(result,context=context,transform_pairs=transform_pairs,signature=signature)
    primary=[t for t in f['text_tracks'] if t['role'] not in {'OTHER_TEXT','END_CARD_TEXT'} or t['role']=='OTHER_TEXT' and t['fragment_count']>=3]
    cards=[r for r in f['layout_regions'] if r.get('visual_kind')=='END_CARD']
    for card in cards:
        primary.append({**card,'role':'END_CARD_TEXT','text_children':[t['event_id'] for t in f['text_tracks'] if t['role']=='END_CARD_TEXT' and overlap(t,card)]})
    # Two lines of the same persistent corner brand form one review object; raw tracks stay separate.
    brands=[t for t in primary if t.get('role') in {'WATERMARK','LOGO_TEXT'}]
    for a in brands:
        if a not in primary or not a.get('bbox_samples'):continue
        for b in brands:
            if b is a or b not in primary or not b.get('bbox_samples'):continue
            x,y=a['bbox_samples'][0],b['bbox_samples'][0]
            x_overlap=max(0,min(x['x']+x['width'],y['x']+y['width'])-max(x['x'],y['x']))/max(1e-6,min(x['width'],y['width']))
            close=abs(x['y']+x['height']/2-y['y']-y['height']/2)<.06
            shared=intersection([a],[b])/max(1,min(a['end_ms']-a['start_ms'],b['end_ms']-b['start_ms']))
            if x_overlap>.7 and close and shared>.85:
                a=deepcopy(a);a['role']='LOGO_TEXT';a['components']=[a.get('event_id'),b['event_id']];a['evidence_refs']=sorted(set(a['evidence_refs']+b['evidence_refs']))
                primary=[p for p in primary if p not in [b] and p.get('event_id')!=a['event_id']]+[a]
    groups={'Layout':[r for r in f['layout_regions'] if r.get('visual_kind')!='END_CARD'],'Caption/Text':f['caption_tracks']+primary,'Motion':[e for e in f['events'] if e['event_family']=='CAMERA_OR_EDITORIAL_MOTION'],
        'B-roll':f['editing_regions'],'Music':f['music_regions'],'SFX':f['sfx_events'],
        'Source/Edit operations':[o for o in f['source_operations']['operations'] if o['type'] in {'KEEP_SOURCE','REMOVE_SOURCE','MOVE_SOURCE'}]}
    output=[];seen=set()
    for modality,rows in groups.items():
        for p in rows:
            # Merge exact duplicate derived predictions, never different spatial objects.
            normalized={k:v for k,v in p.items() if k not in {'event_id','region_id','evidence_refs'}};key=digest([modality,normalized])
            if key in seen:continue
            seen.add(key);sha=digest(p)
            output.append({'observation_id':'fused_v2:'+modality+':'+sha[:20],'modality':modality,'prediction':deepcopy(p),'prediction_sha256':sha,
                'prediction_confidence':p.get('confidence'),'label':p.get('role') or p.get('layout') or p.get('type') or p.get('visual_kind') or modality,
                'review_priority':0 if modality in {'B-roll','Layout'} and p.get('uncertainty') else 1 if modality=='Caption/Text' else 2})
    return output
