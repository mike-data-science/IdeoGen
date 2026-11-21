"""Incremental motion/sound enrichment over frozen Temporal Coherence v2, never CREATE."""
from copy import deepcopy
import json
from pathlib import Path
import time
import cv2
import numpy as np
from .motion_intelligence_v1 import analyze_motion,event,transition_effects,graphic_motion,attribute_motion,speed_ramp_candidate,VERSION as MOTION_VERSION
from .sound_design_v1 import decode_audio,extract_sound,VERSION as AUDIO_VERSION,KNOWN_SOUND_ASSET_CONTRACT,attribute_audio,sound_fingerprint
from .visual_identity_v2 import frames_at
from .visual_alignment import describe_frame,match_features
from .visual_grammar import estimate_transform
from .media_fingerprint import persist_knowledge
from ..video_intelligence.calibration import digest,asset
from ..video_intelligence.automated.integrity import atomic_json,artifact_lock

VERSION='motion_sound_design_v1.7'
CONFIG={'max_visual_windows':12,'window_radius_ms':750,'sample_ms':250,'beat_window_ms':250,'max_source_motion_events':4}


def editorial_beats(visual,audio,*,window_ms=250):
    """One bounded anchor, no transitive chaining; original event IDs survive association."""
    output=[];used_visual=set();used_audio=set()
    def identity(r):return r.get('event_id') or r.get('region_id') or digest(r)
    def point(r):return r.get('timestamp_ms',r['start_ms'])
    for anchor in sorted(visual,key=lambda r:(r['start_ms'],r.get('type')!='CUT')):
        at=point(anchor);aid=identity(anchor)
        if aid in used_visual:continue
        vs=[v for v in visual if identity(v) not in used_visual and abs(point(v)-at)<=window_ms]
        sounds=[a for a in audio if a.get('timing_uncertainty_ms',0)<=window_ms and identity(a) not in used_audio and abs((a['end_ms'] if a.get('type')=='RISER' else point(a))-at)<=window_ms]
        if not sounds and len(vs)<2:continue
        used_visual.update(identity(v) for v in vs);used_audio.update(identity(a) for a in sounds)
        vrefs=[{'event_id':identity(v),'type':v['type'],'start_ms':v['start_ms'],'end_ms':v['end_ms'],'confidence':v.get('confidence'),'evidence_refs':v.get('evidence_refs',[]),'motion_origin':v.get('motion_origin','UNKNOWN'),'delta_ms':point(v)-at} for v in vs]
        arefs=[{'event_id':identity(a),'type':a['type'],'confidence':a.get('confidence'),'evidence_refs':a.get('evidence_refs',[]),'audio_origin':a.get('audio_origin','UNKNOWN'),'delta_ms':(a['end_ms'] if a.get('type')=='RISER' else point(a))-at,
            'start_delta_ms':a['start_ms']-at,'end_delta_ms':a['end_ms']-at} for a in sounds]
        confidence=[v['confidence'] for v in vs+sounds if v.get('confidence') is not None]
        beat={'schema_version':'editorial_beat_v1','type':'EDITORIAL_BEAT','timestamp_ms':at,'start_ms':min([v['start_ms'] for v in vs+sounds]),
            'end_ms':max([v['end_ms'] for v in vs+sounds]),'visual_events':vrefs,'audio_events':arefs,
            'layout_event':next((v for v in vrefs if v['type'] in {'LAYOUT_CHANGE','SPLIT_ENTER','SPLIT_EXIT','PIP_ENTER','PIP_EXIT'}),None),
            'text_event':next((v for v in vrefs if v['type'].startswith(('TEXT_','IMAGE_','CALLOUT_'))),None),
            'broll_event':next((v for v in vrefs if v['type']=='BROLL_ENTER'),None),
            'confidence':min(confidence) if confidence else None,'evidence_refs':sorted([identity(v) for v in vs+sounds]),
            'timing_relationships':[{'audio_event_id':identity(a),'visual_event_id':identity(v),'relation':'END' if a.get('type')=='RISER' else 'ONSET',
                'delta_ms':(a['end_ms'] if a.get('type')=='RISER' else point(a))-point(v),
                'audio_start_delta_ms':a['start_ms']-point(v),'audio_end_delta_ms':a['end_ms']-point(v),
                'timing_uncertainty_ms':max(a.get('timing_uncertainty_ms',0),v.get('timing_uncertainty_ms',0))}
                for a in sounds for v in vs if abs((a['end_ms'] if a.get('type')=='RISER' else point(a))-point(v))<=window_ms],
            'association_window_ms':window_ms,'uncertainty':['Temporal association is not proof of deliberate synchronization or event correctness']}
        beat['event_id']='editorial_beat_v1_'+digest(beat)[:20];output.append(beat)
    return output


def priority(row):
    p=row['prediction'];m=row['modality'];uncertain=bool(p.get('uncertainty'))
    score=95 if m=='Editorial beats' else 90 if m=='SFX' else 85 if m=='Motion' else 80 if m=='B-roll' else 70 if m=='Source/Edit operations' else 60 if m=='Caption/Text' else 45 if m=='Music' else 10
    if uncertain:score+=3
    if p.get('motion_origin') in {'SOURCE_NATIVE','EDITORIAL_ADDED'}:score+=5
    return min(100,score)


def review_projection(old,stage):
    # Unavailable stages preserve the preceding review projection exactly.
    if not stage:return deepcopy(old)
    def replaced(row):
        events=stage.get('motion_events',[]) if row['modality']=='Motion' else stage.get('sound_events',[]) if row['modality']=='SFX' else []
        p=row['prediction']
        return any(max(p['start_ms'],e['start_ms'])<min(p['end_ms'],e['end_ms']) for e in events)
    output=[deepcopy(r) for r in old if not replaced(r)]
    associated={c['event_id'] for b in stage.get('editorial_beats',[]) for c in b['visual_events']+b['audio_events']}
    output=[r for r in output if not (r['modality']=='Music' and r['prediction'].get('type')=='MUSIC_STING' and r['prediction'].get('event_id') in associated)]
    groups={'Motion':[e for e in stage.get('motion_events',[])+stage.get('graphic_events',[]) if e['event_id'] not in associated],
        'SFX':[e for e in stage.get('sound_events',[])+stage.get('review_sound_candidates',[]) if e['event_id'] not in associated],
        'Editorial beats':stage.get('editorial_beats',[])}
    for modality,rows in groups.items():
        for p in rows:
            sha=digest(p);row={'observation_id':p['schema_version']+':'+sha[:20],'modality':modality,'prediction':deepcopy(p),'prediction_sha256':sha,
                'prediction_confidence':p.get('confidence'),'label':p['type']}
            row['review_priority_score']=priority(row);row['review_priority']=100-row['review_priority_score'];output.append(row)
    for row in output:
        if row not in old:continue
        # Preserve historic rows/IDs: priority is presentation metadata outside the prediction.
        row['review_priority_score']=priority(row);row['review_priority']=100-row['review_priority_score']
    return output


def index_path(registry,result):return Path(registry)/'analysis_work/motion_sound_v1/index'/f'{digest(result)}.json'


def load_stage(registry,result,*,visual_context_stage_key=None):
    p=index_path(registry.root,result)
    if not p.exists():return {}
    value=asset(registry,json.loads(p.read_text()))
    if (value.get('version')!=VERSION or value.get('input_sha256')!=digest(result) or value.get('config')!=CONFIG
        or value.get('provenance',{}).get('visual_context_stage_key')!=visual_context_stage_key
        or value.get('provenance',{}).get('versions')!=[VERSION,MOTION_VERSION,AUDIO_VERSION]):return {}
    return value


def source_comparison(assets,result,source,events):
    """Local source windows only; pair identity alone cannot attribute origin."""
    if not source or not result['operations'].get('source_pair_verified'):return []
    binding=result['dna'].get('provenance',{}).get('source_media_binding') or {}
    if binding.get('state')!='verified' or binding.get('source_sha256')!=source['media']['sha256']:return []
    comparisons=[]
    for e in events[:CONFIG['max_source_motion_events']]:
        if e.get('target'):continue  # Panel origin needs panel-specific source correspondence.
        a,b=e['start_ms'],e['end_ms'];op=next((o for o in result['operations']['operations'] if o['type']=='KEEP_SOURCE' and o.get('source_span') and o['start_ms']<=a and b<=o['end_ms']),None)
        if not op:continue
        span=op['source_span'];ratio=(span['end_ms']-span['start_ms'])/max(1,op['end_ms']-op['start_ms'])
        if not .9<=ratio<=1.1:continue
        times=[round(span['start_ms']+(t-op['start_ms'])*ratio) for t in [a,b]]
        sf=[describe_frame(f,t) for t,f in frames_at(assets.path(source['media']),times)]
        if len(sf)!=2:continue
        measured=analyze_motion([{'start_ms':a,'end_ms':b,**estimate_transform(sf[0],sf[1])}])['transforms']
        if not measured:continue
        comparisons.append({'start_ms':a,'end_ms':b,'source_transform':measured[0],'source_times_ms':times,'verified_pair':True,
            'visual_correspondence':False,'evidence_refs':['verified_KEEP_source_window'],
            'uncertainty':['Reference/source visual correspondence must also be established']})
    return comparisons


def enrich(assets,baseline,result,fused,grammar,*,source=None):
    stage_key=digest([VERSION,MOTION_VERSION,AUDIO_VERSION,CONFIG,baseline['media']['sha256'],digest(result),digest(fused),digest(grammar),(source or {}).get('media',{}).get('sha256')]);root=assets.registry.root/'analysis_work/motion_sound_v1';index=root/'stages'/f'{stage_key}.json';started=time.perf_counter()
    with artifact_lock(root,stage_key):
        if index.exists():
            ref=json.loads(index.read_text());value=assets.read(ref);atomic_json(index_path(assets.registry.root,result),ref)
            return value,{'cache_hit':True,'wall_ms':(time.perf_counter()-started)*1000,'new_decodes':0}
        began=time.perf_counter();cuts=sorted({r['start_ms'] for r in fused['events'] if r['type']=='CUT'});cached=grammar.get('transform_pairs',[])
        candidates=analyze_motion(cached,cuts=cuts)['events']
        centers=[(e['start_ms']+e['end_ms'])//2 for e in candidates+fused['events'] if e.get('event_family')=='CAMERA_OR_EDITORIAL_MOTION']+cuts[:6]
        centers+= [r['start_ms'] for r in fused['editing_regions'][:3]]
        centers=list(dict.fromkeys(centers))[:CONFIG['max_visual_windows']]
        times=sorted({max(0,min(result['duration_ms']-1,round(t/250)*250)) for at in centers for t in range(max(0,at-750),min(result['duration_ms'],at+751),250)})
        features={};pixels=[];pairs=[];panel_pairs={};panel_previous={};prev=None
        from .visual_identity_v2 import load_context
        panel_context=load_context(assets.registry.root,result).get('samples',[])
        for t,frame in frames_at(assets.path(baseline['media']),times):
            desc=describe_frame(frame,t);features[t]=desc;gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
            sample={'start_ms':t,'mean_luma':float(gray.mean()),'laplacian':float(cv2.Laplacian(gray,cv2.CV_64F).var()),'robust_continuity':False}
            if prev is not None and t-prev.time_ms<=250:
                p={'start_ms':prev.time_ms,'end_ms':t,**estimate_transform(prev,desc)};pairs.append(p);sample['robust_continuity']=bool(p.get('metrics') and p['metrics']['inlier_fraction']>=.75)
            prev=desc;pixels.append(sample)
            layout=next((r for r in fused['layout_regions'] if r['start_ms']<=t<r['end_ms'] and r['layout'].startswith('SPLIT')),None)
            evidence=min(panel_context,key=lambda r:abs(r['start_ms']-t)) if panel_context else {}
            if layout and abs(evidence.get('start_ms',-10000)-t)<=1500 and evidence.get('seam'):
                seam=evidence['seam'];horizontal=layout['layout']=='SPLIT_HORIZONTAL';axis=frame.shape[0] if horizontal else frame.shape[1];edge=round(axis*seam)
                panes=[frame[:edge],frame[edge:]] if horizontal else [frame[:,:edge],frame[:,edge:]]
                for name,pane in zip(['top','bottom'] if horizontal else ['left','right'],panes):
                    target=layout['region_id']+':'+name;pd=describe_frame(pane,t);before=panel_previous.get(target)
                    if before is not None and t-before.time_ms<=250:panel_pairs.setdefault(target,[]).append({'start_ms':before.time_ms,'end_ms':t,**estimate_transform(before,pd)})
                    panel_previous[target]=pd
        # Dense rows replace only their exact cached intervals; trajectory groups cannot cross unsampled holes.
        merged=[p for p in cached if not any(q['start_ms']<=p['start_ms'] and p['end_ms']<=q['end_ms'] for q in pairs)];merged+=pairs
        # Choose dense rows over overlapping sparse rows to avoid multiplying the same transform twice.
        merged=[p for p in merged if p in pairs or not any(max(p['start_ms'],q['start_ms'])<min(p['end_ms'],q['end_ms']) for q in pairs)]
        motion=analyze_motion(merged,cuts=cuts,subject_tracks=grammar.get('subject_viewport_tracks',[]))
        for target,rows in panel_pairs.items():
            local=analyze_motion(rows,cuts=cuts)
            for e in local['events']:
                e['target']=target;e['evidence_refs'].append('validated_split_panel:'+target)
                e['event_id']='motion_event_v1_'+digest({k:v for k,v in e.items() if k!='event_id'})[:20]
            motion['events']+=local['events'];motion['transforms'] += [{**r,'target':target} for r in local['transforms']]
        ramp=speed_ramp_candidate(grammar.get('verified_timing_anchors',[]))
        if ramp:motion['events'].append(ramp)
        motion['events'].sort(key=lambda e:(e['start_ms'],e['type']))
        comparisons=source_comparison(assets,result,source,motion['events'])
        for comp in comparisons:
            e=next(e for e in motion['events'] if e['start_ms']==comp['start_ms'] and e['end_ms']==comp['end_ms'])
            refs=[features.get(t) for t in [e['start_ms'],e['end_ms']]]
            source_features=[describe_frame(frame,t) for t,frame in frames_at(assets.path(source['media']),comp['source_times_ms'])]
            fits=[match_features(r,s) for r,s in zip(refs,source_features)] if all(r is not None for r in refs) else []
            comp['visual_correspondence']=len(fits)==2 and all(f and f['inliers']>=24 and f['inlier_fraction']>=.75 and min(f['spatial_span_px'])>=100 for f in fits)
            e['motion_origin']=attribute_motion(e,comp['source_transform'],verified_pair=True,visual_correspondence=comp['visual_correspondence'])
            e['evidence_refs']+=comp['evidence_refs'];e['event_id']='motion_event_v1_'+digest({k:v for k,v in e.items() if k!='event_id'})[:20]
        effects=transition_effects(pixels,cuts);graphics=graphic_motion(result['text']['observations'])
        motion_ms=(time.perf_counter()-began)*1000;began=time.perf_counter()
        y=decode_audio(assets.path(baseline['media']),result['duration_ms'])
        sounds=extract_sound(y,speech=fused['speech_regions'],music=fused['music_regions'],cached_events=result['audio']['sfx_events'],beats=result['audio'].get('beat_observations',{}).get('beat_times_ms',[]))
        sound_ms=(time.perf_counter()-began)*1000;began=time.perf_counter()
        useful_unknown=sorted([e for e in sounds['held_events'] if e.get('speech_overlap_ratio',1)<.25 and not e.get('periodic_music') and e.get('flux_prominence',0)>=6
            and any(abs(e['timestamp_ms']-at)<=250 for at in cuts)],key=lambda e:-e.get('flux_prominence',0))[:2]
        # Audio preservation can be supported by a measured identical local window; absence of source evidence stays UNKNOWN.
        sound_assets=[]
        for e in sounds['events']:
            e['audio_origin']='UNKNOWN'
            if source and result['operations'].get('source_pair_verified'):
                binding=result['dna'].get('provenance',{}).get('source_media_binding') or {}
                op=next((o for o in result['operations']['operations'] if o['type']=='KEEP_SOURCE' and o.get('source_span') and o['start_ms']<=e['start_ms'] and e['end_ms']<=o['end_ms']),None)
                if op and binding.get('source_sha256')==source['media']['sha256'] and binding.get('state')=='verified':
                    span=op['source_span'];ratio=(span['end_ms']-span['start_ms'])/max(1,op['end_ms']-op['start_ms'])
                    if .9<=ratio<=1.1 and 70<=e['end_ms']-e['start_ms']<=4000:
                        at=round(span['start_ms']+(e['start_ms']-op['start_ms'])*ratio);duration=e['end_ms']-e['start_ms']
                        original=decode_audio(assets.path(source['media']),duration+200,start_ms=max(0,at-100))
                        segment=y[round(e['start_ms']*16):round(e['end_ms']*16)];n=len(segment);similarity=None
                        if n>=1000 and np.linalg.norm(segment)>1e-6:
                            similarities=[float(np.dot(segment,original[i:i+n])/(np.linalg.norm(segment)*np.linalg.norm(original[i:i+n]))) for i in range(0,len(original)-n+1,16) if np.linalg.norm(original[i:i+n])>1e-6]
                            similarity=max(similarities,default=None)
                        e['source_audio_comparison']={'local_waveform_cosine':similarity,'source_start_ms':at,'method':'bounded waveform lag; no source absence inference'}
                        e['audio_origin']=attribute_audio(verified_pair=True,local_waveform_cosine=similarity)
            e['event_id']='sound_design_event_v1_'+digest({k:v for k,v in e.items() if k!='event_id'})[:20]
            fp_ref=assets.json(e['fingerprint'],'sound_fingerprint_v1')
            sound_assets.append({'schema_version':'known_sound_asset_v1','asset_id':'sound_window_'+e['fingerprint']['identity_sha256'][:24],
                'fingerprint_ref':fp_ref,'embedding_ref':None,'label':e['type'],'source':{'reference_id':result['reference_id'],'event_id':e['event_id']},
                'confidence':e['confidence'],'recognition_state':'CANDIDATE','identity_scope':'MIXED_AUDIO_WINDOW; not a licensed isolated SFX asset'})
        verification_ms=(time.perf_counter()-began)*1000;began=time.perf_counter()
        transitions=[deepcopy(e) for e in fused['events'] if e.get('event_family')=='EDIT_TRANSITION']+effects
        for e in transitions:e.setdefault('event_id','transition_'+digest(e)[:20])
        structural=[{'event_id':r['region_id']+':enter','type':'BROLL_ENTER','event_family':'REGION_BOUNDARY','start_ms':r['start_ms'],'end_ms':r['start_ms'],'confidence':r.get('confidence'),'evidence_refs':r['evidence_refs']} for r in fused['editing_regions']]
        structural += [e for e in fused['events'] if e.get('event_family')=='LAYOUT_EVENT']
        stings=[{**r,'type':'MUSIC_STING','audio_origin':'UNKNOWN'} for r in fused['music_regions'] if r['type']=='MUSIC_STING']
        beats=editorial_beats(transitions+motion['events']+graphics+structural,sounds['events']+stings,window_ms=CONFIG['beat_window_ms'])
        payload={'schema_version':'motion_sound_design_intelligence_v1','version':VERSION,'input_sha256':digest(result),'stage_key':stage_key,'config':CONFIG,'reference_id':result['reference_id'],
            'motion_transforms':motion['transforms'],'motion_events':motion['events'],'graphic_events':graphics,'edit_transitions':transitions,
            'review_sound_candidates':useful_unknown,'music_stings':stings,'sound_candidates':sounds['candidates'],'sound_events':sounds['events'],'held_sound_events':sounds['held_events'],'audio_summary':sounds['audio_summary'],
            'music_regions':deepcopy(fused['music_regions']),'editorial_beats':beats,'source_motion_comparisons':comparisons,
            'known_sound_assets':sound_assets,'known_sound_asset_contract':KNOWN_SOUND_ASSET_CONTRACT,'visual_sample_count':len(features),'experimental_speed_ramp':motion['experimental_speed_ramp'],
            'runtime':{'motion_ms':motion_ms,'sound_ms':sound_ms,'source_audio_and_asset_ms':verification_ms,'association_ms':(time.perf_counter()-began)*1000,'cpu_only':True},
            'provenance':{'media_sha256':baseline['media']['sha256'],'fused_v2_sha256':digest(fused),'visual_context_stage_key':fused['provenance'].get('visual_context_stage_key'),'versions':[VERSION,MOTION_VERSION,AUDIO_VERSION],
                'model_calls':0,'asr_calls':0,'source_matching_calls':0,'source_operations_unchanged':True},
            'coverage':{'motion':'PARTIAL','sound_design':'PARTIAL','audio_origin':'UNKNOWN','unobserved_is_absence':False}}
        ref=persist_knowledge(assets,media_hash=baseline['media']['sha256'],kind='temporal_fusion',version=VERSION,value=payload,input_sha256=digest(result))
        atomic_json(index,ref);atomic_json(index_path(assets.registry.root,result),ref)
        return payload,{'cache_hit':False,'wall_ms':(time.perf_counter()-started)*1000,'new_decodes':1,'bytes':assets.path(ref).stat().st_size}
