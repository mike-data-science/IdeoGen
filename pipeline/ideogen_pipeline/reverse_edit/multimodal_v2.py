"""Versioned observational fusion. No selection, matching, ASR or execution authority."""
from __future__ import annotations
from copy import deepcopy
import hashlib
import json
import math
import re
import time
from .reference_video import interval, number, union_duration
from .alignment import stable_id

VERSION = 'analyzer_multimodal_v2.6'
SFX = {'impact/hit':'IMPACT','impact':'IMPACT','hit':'HIT','whoosh/swish':'WHOOSH','whoosh':'WHOOSH',
       'riser':'RISER','pop':'POP','click':'CLICK','notification':'NOTIFICATION','clap/applause':'APPLAUSE',
       'applause':'APPLAUSE','laughter':'LAUGHTER','laugh':'LAUGHTER','other':'OTHER'}
SFX.update({'click/shutter':'CLICK','beep/notification':'NOTIFICATION','other_sfx':'OTHER','engine/mechanical':'OTHER','crowd':'OTHER'})
MOTION = {'cut':'CUT','hard_cut':'CUT','zoom_in':'ZOOM_IN','zoom_out':'ZOOM_OUT','punch_in':'PUNCH_IN',
          'reframe':'REFRAME','layout_change':'LAYOUT_CHANGE','text_enter':'TEXT_ENTER','text_exit':'TEXT_EXIT',
          'overlay_enter':'OVERLAY_ENTER','overlay_exit':'OVERLAY_EXIT','shake':'SHAKE','unknown':'UNKNOWN','unknown_motion':'UNKNOWN'}
TEXT_ROLES = {'caption_candidate':'CAPTIONS','caption':'CAPTIONS','title_hook':'HEADLINE','headline_candidate':'HEADLINE',
              'lower_third':'LOWER_THIRD','callout':'CALLOUT','watermark':'WATERMARK'}


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,allow_nan=False,ensure_ascii=False).encode()).hexdigest()


def timed(rows,duration,*,points=False):
    result=[]
    for source in rows or []:
        if not isinstance(source,dict):continue
        span=interval(source,duration,point=points)
        if span:result.append({**deepcopy(source),'start_ms':span[0],'end_ms':span[1]})
    return sorted(result,key=lambda r:(r['start_ms'],r['end_ms'],str(r.get('event_id') or r.get('id') or '')))


def overlap(a,b):return max(0,min(a['end_ms'],b['end_ms'])-max(a['start_ms'],b['start_ms']))


def coverage(status='UNKNOWN',ratio=None,basis='No compatible evidence'):
    return {'status':status,'ratio':round(max(0,min(1,ratio)),4) if number(ratio) else None,'basis':basis}


def decorate(row,kind,prefix):
    return {**row,'schema_version':prefix+'_v1','event_id':row.get('event_id') or stable_id(prefix,kind,row['start_ms'],row['end_ms'],row.get('text')),
            'confidence':row.get('confidence'),'evidence_refs':row.get('evidence_refs') or [f'cached:{prefix}'],
            'verification_state':row.get('verification_state') or 'CANDIDATE'}


def text_grammar(grammar,observations,transcript,duration):
    rows=[{**r,'observation_origin':'geometry_track'} for r in grammar.get('text_observations') or []]
    system=observations.get('caption_system') or {}
    rows += [{**r,'role':'caption'} for r in system.get('caption_tracks') or []]
    rows += list(system.get('overlays') or [])
    result=[];seen=set()
    speech=transcript.get('segments') or []
    for row in timed(rows,duration):
        role=TEXT_ROLES.get(row.get('role'),'OTHER_TEXT');text=row.get('text');bbox=row.get('bbox') or {}
        words=re.findall(r"\w+",text.lower()) if isinstance(text,str) and text.strip() else []
        nearby=' '.join(str(s.get('text') or '') for s in speech if s.get('start',0)*1000<row['end_ms']+600 and s.get('end',0)*1000>row['start_ms']-600).lower()
        spoken=set(re.findall(r'\w+',nearby))
        lexical=len(set(words)&spoken)/len(set(words)) if words else None
        zone=row.get('zone') or (row.get('style') or {}).get('placement') or 'unknown'
        if row.get('role')=='headline_candidate' and ((words and len(words)<2) or number(bbox.get('height')) and bbox['height']<.03):role='OTHER_TEXT'
        if role=='OTHER_TEXT' and lexical is not None and lexical>=.5 and zone in {'center','near_end','end','bottom'} and row['end_ms']-row['start_ms']<=6000:
            role='CAPTIONS'
        if role=='OTHER_TEXT' and text and re.search(r'@|\.com\b',text) and row['end_ms']-row['start_ms']>=5000:role='WATERMARK'
        if row.get('observation_origin')=='geometry_track' and role=='CAPTIONS':
            ocr=timed(system.get('caption_tracks'),duration)
            center=bbox.get('y',0)+bbox.get('height',0)/2
            duplicated=[r for r in ocr if abs((r.get('bbox') or {}).get('y',2)+(r.get('bbox') or {}).get('height',0)/2-center)<.12 and overlap(r,row)]
            if union_duration([[max(r['start_ms'],row['start_ms']),min(r['end_ms'],row['end_ms'])] for r in duplicated])>=.7*(row['end_ms']-row['start_ms']):continue
        key=(row['start_ms'],row['end_ms'],role,text,zone)
        if key in seen:continue
        seen.add(key)
        style=row.get('style') or {};height=bbox.get('height');changes=sorted({t for t in row.get('change_times_ms') or [] if number(t) and row['start_ms']<=t<row['end_ms']})
        result.append({**decorate(row,role,'text_observation'),'role':role,'zone':zone,'word_count':len(words) if words else None,
            'capitalization':'UPPERCASE' if text and any(c.isalpha() for c in text) and text.upper()==text else 'MIXED' if text else None,
            'line_count':row.get('line_count') or style.get('line_count'),
            'size_class':'LARGE' if number(height) and height>=.065 else 'SMALL' if number(height) and height<.03 else 'MEDIUM' if number(height) else None,
            'background_box':row.get('box_presence',style.get('background_box',{}).get('present') if isinstance(style.get('background_box'),dict) and style['background_box'].get('status') in {'observed','verified'} else None),
            'stroke':style.get('stroke'),'shadow':style.get('shadow'),'active_word_highlighting':style.get('active_word_highlighting'),
            'behavior':'CHANGING_GEOMETRY' if changes else 'STATIC_OBSERVED' if row.get('persistence')=='persistent' else 'UNKNOWN',
            'persistence':row.get('persistence') or ('persistent' if row['end_ms']-row['start_ms']>=duration*.7 else 'temporary'),
            'change_times_ms':changes,'speech_lexical_overlap':lexical,'observation_basis':'cached OCR/geometry; no invented transcription'})
    return result


def motion_graphics(grammar,text,duration):
    motions=[];graphics=[]
    for row in timed(grammar.get('motion_observations'),duration,points=True):
        kind=MOTION.get(row.get('type'),'UNKNOWN')
        if row.get('type')=='pan':kind='PAN_'+str(row.get('direction') or '').upper() if row.get('direction') in {'left','right','up','down'} else 'UNKNOWN'
        if row.get('type')=='static':continue
        origin=row.get('motion_origin') if row.get('motion_origin') in {'SOURCE_CAMERA_MOTION','EDITORIAL_MOTION'} and row.get('evidence_refs') else 'UNKNOWN'
        motions.append({**decorate(row,kind,'motion_observation'),'type':kind,'motion_origin':origin,
                        'warning':'Image motion does not by itself establish camera vs editorial origin'})
    # Slow cumulative changes can be meaningful even below each v1 pair threshold.
    pairs=grammar.get('transform_pairs') or []
    for i in range(0,len(pairs)-3):
        window=pairs[i:i+4];metrics=[r.get('metrics') or {} for r in window]
        if any(r.get('type')=='hard_cut' for r in window) or any(m.get('inliers',0)<24 or m.get('inlier_fraction',0)<.75 or m.get('rotation_rad',1)>.02 for m in metrics):continue
        scales=[m.get('scale',1) for m in metrics];scale=math.prod(scales)
        kind='ZOOM_IN' if all(s>1.008 for s in scales) and scale>=1.05 else 'ZOOM_OUT' if all(s<.992 for s in scales) and scale<=.95 else None
        if kind and all(max(abs(v) for v in m.get('center_delta',[1,1]))<.025 for m in metrics):
            a,b=window[0]['start_ms'],window[-1]['end_ms']
            if not any(r['type']==kind and r['start_ms']<b and r['end_ms']>a for r in motions):
                motions.append({**decorate({'start_ms':a,'end_ms':b,'confidence':.75,'evidence_refs':[f'cached:transform_pair:{j}' for j in range(i,i+4)]},kind,'motion_observation'),
                    'type':kind,'motion_origin':'UNKNOWN','magnitude':scale,'warning':'Consistent cumulative scale change; camera vs edit origin unknown'})
    for t in text:
        if t['role'] not in {'HEADLINE','LOWER_THIRD','CALLOUT','WATERMARK'}:continue
        graphics.append({**decorate(t,t['role'],'graphic_observation'),'type':t['role']+'_CARD' if t['background_box'] is True else t['role'],
            'zone':t['zone'],'animated':None,'warning':'Visibility/geometry does not prove animation or arbitrary graphic identity'})
        for kind,at in [('TEXT_ENTER',t['start_ms']),('TEXT_EXIT',t['end_ms'])]:
            if 0<at<duration:motions.append({**decorate({'start_ms':at,'end_ms':at,'evidence_refs':[t['event_id']],'confidence':t.get('confidence')},kind,'motion_observation'),
                'type':kind,'target':t['role'],'motion_origin':'UNKNOWN','animation_observed':None})
    states=timed(grammar.get('visual_states'),duration)
    for prior,current in zip(states,states[1:]):
        if prior.get('layout') not in {None,'unknown'} and current.get('layout') not in {None,'unknown',prior.get('layout')}:
            motions.append({**decorate({'start_ms':current['start_ms'],'end_ms':current['start_ms'],'evidence_refs':current.get('evidence_refs'),'confidence':.65},'LAYOUT_CHANGE','motion_observation'),
                'type':'LAYOUT_CHANGE','motion_origin':'UNKNOWN','from_layout':prior['layout'],'to_layout':current['layout']})
    for row in timed(grammar.get('graphic_observations'),duration):
        graphics.append(decorate(row,row.get('type','UNKNOWN'),'graphic_observation'))
    return sorted(motions,key=lambda r:(r['start_ms'],r['end_ms'],r['type'])),graphics


def speech_rows(transcript,duration,diarization=None):
    speech=timed([{'start_ms':s.get('start',0)*1000,'end_ms':s.get('end',0)*1000,'text':s.get('text'),'speaker':s.get('speaker'),
                   'evidence_refs':['cached:ASR']} for s in transcript.get('segments') or []],duration)
    turns=timed([{'start_ms':r.get('start',0)*1000,'end_ms':r.get('end',0)*1000,'speaker':r.get('speaker')} for r in (diarization or {}).get('turns',[])],duration)
    for row in speech:
        matches=[t for t in turns if t.get('speaker') is not None and overlap(t,row)>=.7*(row['end_ms']-row['start_ms'])]
        if row['speaker'] is None and len({str(t['speaker']) for t in matches})==1:
            row['speaker']=matches[0]['speaker'];row['evidence_refs'].append('cached:diarization')
    return speech


def audio_grammar(audio,transcript,duration,diarization=None):
    speech=speech_rows(transcript,duration,diarization);music=[];sfx=[];transients=[]
    for row in timed(audio.get('music_regions') or audio.get('music_segments'),duration):
        overlap_speech=union_duration([[max(s['start_ms'],row['start_ms']),min(s['end_ms'],row['end_ms'])] for s in speech if overlap(s,row)])
        music.append({**decorate(row,'music','music_region'),'speech_overlap_ratio':round(overlap_speech/(row['end_ms']-row['start_ms']),4),
            'music_only':overlap_speech==0 if speech else None,'present':True,'source_change':'UNKNOWN'})
    for row in timed(audio.get('sfx_events'),duration):
        subtype=str(row.get('subtype') or row.get('type') or 'unknown').lower()
        labels=' '.join(row.get('source_detector_labels') or []).lower()
        kind=SFX.get(subtype,'UNKNOWN')
        if kind=='UNKNOWN' and subtype=='sfx':kind=next((v for k,v in SFX.items() if k in labels),'UNKNOWN')
        sfx.append({**decorate(row,kind,'sfx_event'),'type':kind,'detector_label':subtype,'source_change':'UNKNOWN',
                    'identity':'UNKNOWN','warning':'Recorded sound category; not proof of an added editorial effect'})
    # Signal transients are candidates only, and never labeled impact/whoosh without classifier evidence.
    for row in (audio.get('dynamics') or {}).get('transient_peaks') or []:
        at=row.get('time_ms',row.get('timestamp_ms'))
        if at is None and number(row.get('time')):at=round(row['time']*1000)
        if number(at) and 0<=at<duration and not any(abs(s['start_ms']-at)<250 for s in sfx):
            transients.append({**row,'start_ms':at,'end_ms':min(duration,at+100),'speech_overlap':any(s['start_ms']<=at<s['end_ms'] for s in speech),
                'classification':'UNKNOWN','warning':'Measured transient may be speech; not classified as SFX without corroboration'})
    for event in sfx:
        peaks=[p for p in (audio.get('dynamics') or {}).get('transient_peaks') or [] if number(p.get('timestamp_ms')) and event['start_ms']-250<=p['timestamp_ms']<=event['end_ms']+250]
        event['transient_support']={'peak_count':len(peaks),'energy_peak':event.get('energy_peak'),'duration_ms':event['end_ms']-event['start_ms']}
    beats=deepcopy(audio.get('beat_observations') or {'status':'UNKNOWN','tempo_bpm':None,'beat_times_ms':[]})
    return {'schema_version':'audio_observations_v2','speech_regions':speech,'music_regions':music,'sfx_events':sfx,
        'audio_transitions':timed(audio.get('audio_transitions') or audio.get('ducking_events'),duration),
        'beat_observations':beats,'energy':deepcopy(audio.get('energy_observations') or audio.get('dynamics') or {}),
        'transient_observations':transients,
        'coverage_evidence':deepcopy(audio.get('evidence') or {}),'audio_reference_library_required':False}


def broll_grammar(grammar,dna,speech,duration,pair):
    existing=list(grammar.get('broll_observations') or [])+list((dna.get('broll') or {}).get('observations') or [])
    states=timed(grammar.get('visual_states'),duration);cuts=grammar.get('cuts_ms') or []
    for i,state in enumerate(states):
        prior=states[i-1] if i else {};layout=state.get('layout');span=state['end_ms']-state['start_ms']
        talking=union_duration([[max(s['start_ms'],state['start_ms']),min(s['end_ms'],state['end_ms'])] for s in speech if overlap(s,state)])/span
        disappeared=(prior.get('dominant_face_count') or 0)>0 and state.get('dominant_face_count')==0
        switched=prior.get('layout') in {'speaker_full','speaker_framed'} and layout in {'split','picture_in_picture','screen_demo','full_visual'}
        novelty=any(abs(t-state['start_ms'])<=750 for t in cuts)
        if talking>=.7 and (disappeared or switched or layout=='screen_demo') and (novelty or layout=='screen_demo'):
            existing.append({**state,'mode':'split' if layout=='split' else 'pip' if layout=='picture_in_picture' else 'full',
                'status':'candidate','confidence':.65,'semantic_relation':'screen_demo' if layout=='screen_demo' else 'unknown',
                'evidence_refs':[*state.get('evidence_refs',[]),'cached:speech_continuity'],
                'combined_evidence':{'speech_ratio':talking,'speaker_disappearance':disappeared,'layout_switch':switched,'scene_novelty':novelty}})
    result={}
    for row in timed(existing,duration):
        mode={'full':'FULL','split':'SPLIT','overlay':'OVERLAY','pip':'PIP','picture_in_picture':'PIP'}.get(str(row.get('mode')).lower(),'UNKNOWN')
        semantic={'literal':'LITERAL','illustrative':'ILLUSTRATIVE','product/demo':'PRODUCT_DEMO','product_demo':'PRODUCT_DEMO','screen_demo':'SCREEN_DEMO','reaction':'REACTION','decorative':'DECORATIVE','meme':'MEME'}.get(row.get('semantic_relation'),'UNKNOWN')
        supported=pair and row.get('audio_alignment_coverage_ratio',0)>=.7 and row.get('visual_mismatch') is True and row.get('evidence_refs')
        origin='SOURCE_VISUAL' if pair and row.get('source_relation')=='source_visual' else 'INSERTED_VISUAL' if supported or pair and row.get('status')=='verified' and row.get('source_relation')=='inserted_visual' else 'UNKNOWN'
        status='SUPPORTED' if supported else 'CANDIDATE'
        event={**decorate(row,mode,'broll_observation'),'schema_version':'broll_observation_v2','mode':mode,'origin':origin,'semantic_type':semantic,'status':status,
               'verification_state':'VERIFIED' if pair and row.get('status')=='verified' and row.get('source_relation')=='inserted_visual' else 'CANDIDATE',
               'warning':'Combined evidence supports a hypothesis; visual mismatch alone never proves insertion'}
        key=(row['start_ms'],row['end_ms'],mode)
        if key not in result or status=='SUPPORTED':result[key]=event
    return sorted(result.values(),key=lambda r:(r['start_ms'],r['end_ms'],r['mode']))


def edit_operations(reverse,gaps,pair,reference_id,motion,text,graphics,broll,audio,duration):
    result=[]
    def add(kind,row,state='CANDIDATE',source_span=None):
        r={**decorate(row,kind,'observed_edit_operation'),'type':kind,'verification_state':state,'source_span':source_span,
           'source_change':'SUPPORTED' if kind in {'KEEP_SOURCE','REMOVE_SOURCE','MOVE_SOURCE'} else 'UNKNOWN'}
        r['event_id']=stable_id('edit_operation',kind,r['start_ms'],r['end_ms'],source_span)
        result.append(r)
    kept=[]
    if pair:
        for row in timed(reverse.get('alignment'),duration):
            a,b=row.get('source_start_ms'),row.get('source_end_ms')
            if row.get('decision') not in {'KEEP','MOVE'} or not number(a) or not number(b) or not 0<=a<b:continue
            kept.append(row);add(row['decision']+'_SOURCE',row,'SUPPORTED',{'start_ms':a,'end_ms':b})
        bound=bool(reverse.get('analysis_id')) and gaps.get('analysis_id')==reverse.get('analysis_id') and gaps.get('short_id')==reference_id
        source_id=(reverse.get('identities') or {}).get('source_asset_id')
        if source_id:bound=bound and gaps.get('source_id')==source_id
        candidates={r.get('id'):(r.get('source_start_ms'),r.get('source_end_ms')) for r in reverse.get('removed_ranges') or []}
        for row in gaps.get('validated_gaps') or [] if bound else []:
            a,b=row.get('source_start_ms'),row.get('source_end_ms')
            if row.get('status')!='verified_removed_gap' or not number(a) or not number(b) or not 0<=a<b:continue
            if candidates.get(row.get('candidate_gap_id'))!=(a,b):continue
            before=[k for k in kept if abs(k['source_end_ms']-a)<=250]
            after=[k for k in kept if abs(k['source_start_ms']-b)<=250]
            if not before or not after:continue
            at=before[-1]['end_ms'];add('REMOVE_SOURCE',{'start_ms':at,'end_ms':at,'confidence':row.get('confidence'),'evidence_refs':[row.get('candidate_gap_id') or 'cached:validated_gap']},'VERIFIED',{'start_ms':a,'end_ms':b})
    for row in motion:
        kind={'REFRAME':'REFRAME','PUNCH_IN':'PUNCH_IN','ZOOM_IN':'ZOOM','ZOOM_OUT':'ZOOM','CUT':'VISUAL_TRANSITION','LAYOUT_CHANGE':'SPLIT_LAYOUT' if row.get('to_layout')=='split' else 'VISUAL_TRANSITION'}.get(row['type'])
        if kind:add(kind,row)
    for row in text:
        if row['role'] in {'CAPTIONS','HEADLINE'}:add('ADD_CAPTION' if row['role']=='CAPTIONS' else 'ADD_HEADLINE',row)
    for row in graphics:add('ADD_GRAPHIC',row)
    for row in broll:add('INSERT_BROLL',row,row['verification_state'])
    for row in audio['music_regions']:add('ADD_MUSIC',row)
    for row in audio['sfx_events']:add('ADD_SFX' if row['type']!='UNKNOWN' else 'UNKNOWN',row)
    for row in audio['audio_transitions']:add('AUDIO_TRANSITION',row)
    unique={}
    for row in result:
        previous=unique.get(row['event_id'])
        if previous:
            refs={digest(ref):ref for ref in previous['evidence_refs']+row['evidence_refs']}
            previous['evidence_refs']=[refs[key] for key in sorted(refs)]
        else:unique[row['event_id']]=row
    return {'schema_version':'observed_edit_operations_v1','intent':'observations_only_not_create_commands',
            'source_pair_verified':pair,'operations':sorted(unique.values(),key=lambda r:(r['start_ms'],r['end_ms'],r['type'],r['event_id']))}


def timeline(tracks,duration,reference_id):
    for name,rows in tracks.items():
        for row in rows:row.setdefault('event_id',row.get('id') or stable_id(name,row['start_ms'],row['end_ms']))
    points={0,duration,*[r['start_ms'] for r in tracks.get('scene',[])]}
    candidates=sorted({t for name,rows in tracks.items() if name not in {'speech','caption'} for row in rows for t in (row['start_ms'],row['end_ms']) if 0<t<duration})
    for at in candidates:
        if min(abs(at-t) for t in points)>=500:points.add(at)
    # Keep exact event timestamps on separate tracks; intervals never need word/frame granularity.
    segments=[]
    for a,b in zip(sorted(points),sorted(points)[1:]):
        active={name:[r for r in rows if r['start_ms']<b and r['end_ms']>a or r['start_ms']==r['end_ms'] and a<=r['start_ms']<b] for name,rows in tracks.items()}
        segments.append({'start_ms':a,'end_ms':b,'story_role':next((r.get('role') or r.get('primary_story_role') for r in active['story']),'unknown'),
            'speaker':sorted({str(r['speaker']) for r in active['speech'] if r.get('speaker') is not None}) or None,
            'layout':next((r.get('layout') for r in active['layout']),'unknown'),
            'confidence':{name:min(r['confidence'] for r in rows if number(r.get('confidence'))) if any(number(r.get('confidence')) for r in rows) else None for name,rows in active.items() if rows},
            'evidence_refs':{name:[r.get('event_id') or r.get('id') or stable_id(name,r['start_ms'],r['end_ms']) for r in rows] for name,rows in active.items() if rows}})
    return {'schema_version':'multimodal_editing_timeline_v2','reference_id':reference_id,'duration_ms':duration,
            'intent':'observational_not_renderer_commands','segments':segments,'tracks':tracks,'timing_basis':'cached timestamps; sparse visual timing uncertainty retained'}


def alignment_summary(operations,reverse,gaps,pair):
    rows=operations['operations'];retained=[r for r in rows if r['type'] in {'KEEP_SOURCE','MOVE_SOURCE'}]
    removed=[r for r in rows if r['type']=='REMOVE_SOURCE'];ordered=sorted(retained,key=lambda r:r['start_ms'])
    spans=[r['source_span'] for r in retained];first=ordered[0]['source_span']['start_ms'] if ordered else None
    verified={(r['source_span']['start_ms'],r['source_span']['end_ms']) for r in removed}
    unresolved=[deepcopy(r) for r in reverse.get('removed_ranges') or [] if (r.get('source_start_ms'),r.get('source_end_ms')) not in verified] if pair else []
    bounds=(min(r['start_ms'] for r in spans),max(r['end_ms'] for r in spans)) if spans else None
    compression=None
    if bounds and not unresolved and removed:
        compression=round(1-union_duration([[r['start_ms'],r['end_ms']] for r in spans])/max(1,bounds[1]-bounds[0]),4)
    return {'status':'verified_pair' if pair else 'unavailable','retained_source_spans':spans,
        'verified_removed_spans':[r['source_span'] for r in removed],'unresolved_gaps':unresolved,
        'reorder_evidence':[r['source_span'] for r in retained if r['type']=='MOVE_SOURCE'],
        'opening_source_position_ms':first,'opening_relocation':True if first is not None and bounds and first>bounds[0]+250 else None,
        'compression_ratio':compression,'compression_basis':'fraction removed from matched source envelope, only with resolved internal gaps',
        'payoff_preservation':None,'warning':'Pair verification does not grant professional trust or positive learning eligibility'}


def analyze(*,reference_id,media_sha256,duration_ms,transcript=None,audio=None,grammar=None,observations=None,dna=None,reverse=None,validated_gaps=None,pair_verified=False,input_refs=None,diarization=None):
    if not number(duration_ms) or duration_ms<=0:raise ValueError('Positive reference duration required')
    if not re.fullmatch('[a-f0-9]{64}',media_sha256):raise ValueError('Valid media SHA required')
    transcript,audio,grammar,observations,dna,reverse,gaps=transcript or {},audio or {},grammar or {},observations or {},dna or {},reverse or {},validated_gaps or {}
    timing={};started=time.perf_counter();t=started
    text=text_grammar(grammar,observations,transcript,duration_ms);timing['ocr_ms']=(time.perf_counter()-t)*1000;t=time.perf_counter()
    motion,graphics=motion_graphics(grammar,text,duration_ms);timing['motion_ms']=(time.perf_counter()-t)*1000;t=time.perf_counter()
    for row in timed((observations.get('visual_understanding') or {}).get('visual_units'),duration_ms):
        if row.get('visual_type')=='meme_or_graphic' and (row.get('confidence') or 0)>=.7:
            graphics.append({**decorate(row,'GRAPHIC_CARD','graphic_observation'),'type':'GRAPHIC_CARD','zone':'unknown','animated':None})
    sounds=audio_grammar(audio,transcript,duration_ms,diarization);timing['audio_music_ms']=(time.perf_counter()-t)*1000;t=time.perf_counter()
    broll=broll_grammar(grammar,dna,sounds['speech_regions'],duration_ms,pair_verified);timing['broll_inference_ms']=(time.perf_counter()-t)*1000;t=time.perf_counter()
    cuts=[{**decorate({'start_ms':at,'end_ms':at,'evidence_refs':['cached:scene_boundaries']},'CUT','scene_observation'),'type':'CUT'} for at in grammar.get('cuts_ms') or [] if number(at) and 0<at<duration_ms]
    operations=edit_operations(reverse,gaps,pair_verified,reference_id,motion+cuts,text,graphics,broll,sounds,duration_ms)
    tracks={'story':timed((dna.get('story') or {}).get('observations') or (observations.get('story_semantics') or {}).get('semantic_units'),duration_ms),
        'speech':sounds['speech_regions'],'caption':[r for r in text if r['role']=='CAPTIONS'],'headline':[r for r in text if r['role']=='HEADLINE'],
        'graphics':graphics,'layout':timed(grammar.get('visual_states'),duration_ms),'motion':motion,'broll':broll,
        'music':sounds['music_regions'],'sfx':sounds['sfx_events'],'scene':cuts,
        'source_alignment':[r for r in operations['operations'] if r['type'] in {'KEEP_SOURCE','MOVE_SOURCE','REMOVE_SOURCE'}]}
    unified=timeline(tracks,duration_ms,reference_id)
    observed_visual={r['start_ms'] for r in cuts+motion+broll+text if 0<r['start_ms']<duration_ms}
    observed_visual.update(t for row in text for t in row['change_times_ms'] if 0<t<duration_ms)
    visual_points=sorted(observed_visual);allpoints=[0,*visual_points,duration_ms]
    rate=lambda rows:round(len(rows)/duration_ms*10000,4) if rows else None
    attention={'cuts_per_10s':rate(cuts),'visual_changes_per_10s':rate(visual_points),'motion_events_per_10s':rate(motion),
        'broll_events_per_10s':rate(broll),'caption_changes_per_10s':rate({t for r in tracks['caption'] for t in [r['start_ms'],*r['change_times_ms']]}),
        'sfx_events_per_10s':rate([r for r in sounds['sfx_events'] if r['type']!='UNKNOWN']),
        'layout_changes_per_10s':rate([r for r in motion if r['type']=='LAYOUT_CHANGE']),
        'first_visual_change_ms':visual_points[0] if visual_points else None,
        'longest_static_interval_ms':max(b-a for a,b in zip(allpoints,allpoints[1:])) if grammar else None,
        'music_presence_ratio':round(union_duration([[r['start_ms'],r['end_ms']] for r in sounds['music_regions']])/duration_ms,4) if sounds['music_regions'] else None,
        'broll_time_ratio':round(union_duration([[r['start_ms'],r['end_ms']] for r in broll])/duration_ms,4) if broll else None,
        'basis':'Observed/candidate cadence, not retention or virality; unknown detector absence is null'}
    sample_count=(grammar.get('coverage') or {}).get('sample_count',0);audio_ev=audio.get('evidence') or {}
    cov={
      'transcript':coverage('PARTIAL',union_duration([[r['start_ms'],r['end_ms']] for r in sounds['speech_regions']])/duration_ms,'ASR speech occupancy, not accuracy') if sounds['speech_regions'] else coverage(),
      'speakers':coverage('PARTIAL',union_duration([[r['start_ms'],r['end_ms']] for r in sounds['speech_regions'] if r.get('speaker') is not None])/duration_ms,'Cached diarization/ASR speaker-labeled speech occupancy') if any(r.get('speaker') is not None for r in sounds['speech_regions']) else coverage(),
      'audio':coverage('PARTIAL',min(1,audio_ev['rms_sample_count']*100/duration_ms) if audio_ev.get('rms_sample_count') else None,'Cached signal/classifier observations') if audio and audio.get('status')!='unavailable' else coverage(),
      'scene':coverage('COMPLETE',1,'Cached scene detector pass') if (grammar.get('provenance') or {}).get('scene_method')=='cached_scene_boundaries' else coverage('PARTIAL',None,'Observed cuts') if cuts else coverage(),
      'visual':coverage('PARTIAL',1-(grammar.get('coverage') or {}).get('layout_unknown_pct',100)/100,'Sparse layout support') if sample_count and (grammar.get('coverage') or {}).get('layout_unknown_pct',100)<100 else coverage(),
      'text':coverage('PARTIAL',union_duration([[r['start_ms'],r['end_ms']] for r in text])/duration_ms,'Observed text occupancy; OCR may be unavailable') if text else coverage(),
      'motion':coverage('PARTIAL',1-(grammar.get('coverage') or {}).get('transform_unknown_pct',100)/100,'Supported cached transforms, not physical/editorial origin') if sample_count and (grammar.get('coverage') or {}).get('transform_unknown_pct',100)<100 else coverage(),
      'broll':coverage('PARTIAL',attention['broll_time_ratio'],'Candidate/supported visual occupancy, not source truth') if broll else coverage(),
      'story':coverage('PARTIAL',None,'Cached semantic units') if tracks['story'] else coverage(),
      'source_alignment':coverage('PARTIAL',union_duration([[r['start_ms'],r['end_ms']] for r in tracks['source_alignment'] if r['type']!='REMOVE_SOURCE'])/duration_ms,'Existing exact-pair alignment; gaps independently verified') if pair_verified and tracks['source_alignment'] else coverage()}
    result_dna=deepcopy(dna);result_dna.update(schema_version='reference_dna_v2',reference_id=reference_id)
    result_dna.pop('reference_timeline',None)
    result_dna.pop('visual_states',None);result_dna.pop('pattern_interrupts',None)
    for section in ('captions','headline','layout'):
        value=(result_dna.get('presentation') or {}).get(section)
        if isinstance(value,dict):
            value.pop('timed_tracks',None);value.pop('observations',None)
    if not pair_verified:
        result_dna['source_alignment']={'status':'unavailable','retained_source_spans':[],'verified_removed_spans':[],'reorder_evidence':None,'compression_ratio':None}
        for name in ('retained_units','verified_removed_units','reorder_evidence','compression_ratio'):
            if name in result_dna.get('edit',{}):result_dna['edit'][name]=[] if name.endswith('units') else None
    result_dna['source_alignment']=alignment_summary(operations,reverse,gaps,pair_verified)
    result_dna.update(caption={'status':cov['text']['status'],'observed_caption_count':len(tracks['caption']),'cadence_per_10s':attention['caption_changes_per_10s']},
        motion={'observed_event_types':sorted({r['type'] for r in motion}),'coverage':cov['motion']},
        broll={'observed_insert_count':len(broll) if broll else None,'observed_modes':sorted({r['mode'] for r in broll}),'coverage':cov['broll']},
        audio={'music_presence':True if sounds['music_regions'] else None,'sfx_presence':True if any(r['type']!='UNKNOWN' for r in sounds['sfx_events']) else None,'coverage':cov['audio']},attention=attention)
    result_dna.setdefault('provenance',{}).update(analyzer_version=VERSION,media_sha256=media_sha256,input_refs=deepcopy(input_refs or {}),observational_not_execution=True)
    timing.update(timeline_aggregation_ms=(time.perf_counter()-t)*1000,shot_detection_ms=0.0,visual_embeddings_ms=0.0)
    return {'schema_version':'analyzer_multimodal_result_v2','reference_id':reference_id,'duration_ms':duration_ms,'dna':result_dna,'timeline':unified,'operations':operations,
       'text':{'observations':text},'motion':{'observations':motion},'graphics':{'observations':graphics},'broll':{'observations':broll},'audio':sounds,'attention':attention,'coverage':cov,
       'timing_ms':timing,'provenance':{'version':VERSION,'media_sha256':media_sha256,'input_refs':deepcopy(input_refs or {}),'asr_calls':0,'diarization_calls':0,'matching_calls':0,'reverse_edit_calls':0,'llm_calls':0,'normalization_only':True,'total_ms':(time.perf_counter()-started)*1000}}
