"""Candidate-driven local visual evidence. No matcher verdicts, models or source scans."""
from copy import deepcopy
import json
import math
from pathlib import Path
import subprocess
import time
from types import SimpleNamespace
import cv2
import numpy as np
from .media_fingerprint import visual_fingerprint,visual_compare,audio_continuity,persist_knowledge
from .text_tracks_v2 import intersection
from ..video_intelligence.calibration import digest
from ..video_intelligence.automated.integrity import atomic_json,artifact_lock

VERSION='source_aware_visual_identity_v2.5'
CONFIG={'reference_samples':160,'max_new_times':96,'candidate_interval_ms':250,'decode_width':320}


def times_for(result,grammar):
    d=result['duration_ms'];base=list(range(0,d,2000));boundaries=set()
    for r in result['timeline']['tracks'].get('scene',[])+result['broll']['observations']:
        boundaries.add(r['start_ms']);boundaries.add(r['end_ms'])
    previous=None
    for r in result['timeline']['tracks'].get('layout',[]):
        if r.get('layout')!=previous:boundaries.add(r['start_ms']);previous=r.get('layout')
    candidates=sorted({max(0,min(d-1,round((t+delta)/250)*250)) for t in boundaries for delta in [-500,-250,0,250,500,1000]})
    if len(candidates)>CONFIG['max_new_times']:candidates=[candidates[round(i*(len(candidates)-1)/(CONFIG['max_new_times']-1))] for i in range(CONFIG['max_new_times'])]
    values=sorted(set(base+candidates))
    if len(values)>CONFIG['reference_samples']:values=[values[round(i*(len(values)-1)/(CONFIG['reference_samples']-1))] for i in range(CONFIG['reference_samples'])]
    return sorted(set(values))


def frames_at(path,times):
    """Stream selected local windows at 4fps; images never enter persistent metadata."""
    probe=subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','json',str(path)],capture_output=True,check=True,timeout=15)
    stream=json.loads(probe.stdout)['streams'][0];w=CONFIG['decode_width'];h=max(2,round(stream['height']/stream['width']*w/2)*2);groups=[]
    for t in sorted(set(times)):
        if groups and t-groups[-1][-1]<=3000:groups[-1].append(t)
        else:groups.append([t])
    for group in groups:
        base=group[0];wanted={}
        for t in group:wanted.setdefault(round((t-base)/250),[]).append(t)
        count=max(wanted)+1
        cmd=['ffmpeg','-nostdin','-v','error','-threads','2','-ss',str(base/1000),'-i',str(path),'-t',str(count/4),'-an','-vf',f'fps=4:start_time=0,scale={w}:{h}','-pix_fmt','bgr24','-f','rawvideo','-']
        proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        try:
            for i in range(count):
                data=proc.stdout.read(w*h*3)
                if len(data)!=w*h*3:break
                if i in wanted:
                    frame=np.frombuffer(data,np.uint8).reshape(h,w,3)
                    for t in wanted[i]:yield t,frame
        finally:
            proc.stdout.close()
            if proc.poll() is None:proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()


def hash_distance(a,b):return (int(a,16)^int(b,16)).bit_count()


def panel_metrics(frame,hint=None):
    from .media_fingerprint import perceptual
    gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY).astype(np.float32);h,w=gray.shape;options=[]
    for axis in [0,1]:
        view=gray if axis==0 else gray.T;length,width=view.shape
        delta=np.abs(np.diff(view[:,round(width*.08):round(width*.92)],axis=0))
        # Evaluate straight boundaries in the central canvas, not a single brightest text edge.
        strength=(delta>30).mean(axis=1)
        candidates=sorted(range(round(length*.28),round(length*.72)),key=lambda j:-strength[j])[:6]
        if axis==0 and hint is not None:candidates+= [max(3,min(length-4,round(hint*length)))]
        for i in sorted(set(candidates)):
            a=view[max(0,i-round(length*.18)):i-2];b=view[i+2:min(length,i+round(length*.18))]
            if not a.size or not b.size:continue
            texture=[float(np.mean(np.abs(cv2.Laplacian(x,cv2.CV_32F)))) for x in [a,b]]
            above=view[i-3:i].mean(axis=0);below=view[i+1:i+4].mean(axis=0)
            correlation=float(np.corrcoef(above,below)[0,1]) if min(above.std(),below.std())>1 else 1.0
            parts=[frame[:i],frame[i:]] if axis==0 else [frame[:,:i],frame[:,i:]]
            hashes=[perceptual(p)['phash'] for p in parts]
            independent=hash_distance(*hashes)>=14
            supported=bool(strength[i]>=.48 and min(texture)>=5 and independent and correlation<.9)
            options.append({'orientation':'HORIZONTAL' if axis==0 else 'VERTICAL','seam':round(i/length,4),
                'edge_coverage':round(float(strength[i]),4),'panel_texture':[round(v,3) for v in texture],
                'cross_seam_correlation':round(correlation,4),'panel_hashes':hashes,
                'independent_content':independent,'geometry_supported':supported})
    if not options:return {'orientation':'UNKNOWN','seam':None,'geometry_supported':False,'panel_texture':[],'panel_hashes':[]}
    return max(options,key=lambda p:(p['geometry_supported'],hint is not None and abs(p['seam']-hint)<.035,p['edge_coverage']))


def validate_panel_sequence(samples):
    result=deepcopy(samples)
    for row in result:
        nearby=[s for s in samples if abs(s['start_ms']-row['start_ms'])<=2500 and s.get('geometry_supported')
            and s.get('orientation')==row.get('orientation') and s.get('seam') is not None and row.get('seam') is not None and abs(s['seam']-row['seam'])<=.035
            and not s.get('end_card')]
        independent_motion=row.get('independent_motion') or any(abs(hash_distance(a['panel_hashes'][0],b['panel_hashes'][0])-hash_distance(a['panel_hashes'][1],b['panel_hashes'][1]))>=6 for a,b in zip(nearby,nearby[1:]) if len(a.get('panel_hashes',[]))==len(b.get('panel_hashes',[]))==2)
        persistent=len(nearby)>=3 and max((s['start_ms'] for s in nearby),default=0)-min((s['start_ms'] for s in nearby),default=0)>=750
        row['split_supported']=bool(row.get('geometry_supported') and row.get('independent_content') and persistent and independent_motion and row.get('stable_panel_visual_support',True) and not row.get('end_card'))
        row['split_validation']={'neighbor_support':len(nearby),'persistent_seam':persistent,'independent_motion':bool(independent_motion),'basis':'Persistent straight boundary + textured, distinct panels; source match optional'}
    for i,row in enumerate(result):
        if row['split_supported'] or row.get('end_card'):continue
        before=next((s for s in reversed(result[:i]) if s['split_supported']),None)
        after=next((s for s in result[i+1:] if s['split_supported']),None)
        if (before and after and after['start_ms']-before['start_ms']<=3500
            and before['orientation']==after['orientation']==row.get('orientation')
            and abs(before['seam']-after['seam'])<=.035
            and len(row.get('panel_hashes',[]))==2 and min(row.get('panel_texture') or [0])>=5
            and row.get('reference_appearance')!='ANCHOR_MATCH'
            and (row.get('stable_panel_visual_support') or row.get('geometry_supported') and row.get('independent_content')
                 or any(hash_distance(row['panel_hashes'][j],before['panel_hashes'][j])<=12 and hash_distance(row['panel_hashes'][j],after['panel_hashes'][j])<=12 for j in [0,1]))):
            row['split_supported']=True;row['split_validation']['inferred_continuity']='One panel persists between supported neighboring seams'
    previous=None
    for row in result:
        if row['split_supported']:previous=row;continue
        if (previous and row['start_ms']-previous['start_ms']<=2000 and row.get('stable_panel_visual_support')
            and not row.get('end_card') and row.get('reference_appearance')!='ANCHOR_MATCH'
            and row.get('orientation')==previous.get('orientation') and abs(row['seam']-previous['seam'])<=.045
            and len(row.get('panel_hashes',[]))==2
            and any(hash_distance(row['panel_hashes'][i],previous['panel_hashes'][i])<=12 for i in [0,1])):
            row['split_supported']=True;row['split_validation']['inferred_continuity']='Established pane fingerprint continues across internal cut/weak seam';previous=row
    return result


def source_origin(sample,*,verified_pair,audio,asr):
    origin='UNKNOWN';panels=sample.get('panel_source_matches') or []
    if verified_pair:
        if 'YES' in panels:origin='MIXED_LAYOUT' if any(s!='YES' for s in panels) else 'SOURCE_VISUAL'
        elif sample.get('visual_match')=='YES':origin='SOURCE_VISUAL'
        elif sample.get('visual_match')=='NO' and sample.get('comparable_visual') and audio and asr and sample.get('cached_layout') not in {'speaker_full','speaker_framed'} and not sample.get('end_card'):origin='INSERTED_VISUAL'
    return {'start_ms':sample['start_ms'],'end_ms':sample['end_ms'],'origin':origin,'panel_source_matches':panels or ['UNKNOWN','UNKNOWN'],
        'verification_state':'SUPPORTED' if origin!='UNKNOWN' else 'UNKNOWN','confidence':.7 if origin!='UNKNOWN' else None,
        'evidence_refs':sample.get('evidence_refs',[]),'source_audio_continues':audio if verified_pair else None,
        'uncertainty':['Sparse candidate evidence, not a source-match verdict or human approval']}


def context_path(registry,result):return Path(registry)/'analysis_work/temporal_coherence_v2/index'/f'{digest(result)}.json'


def load_context(registry,result):
    """Read only; never decodes media from a UI request."""
    from ..video_intelligence.calibration import asset
    path=context_path(registry,result)
    if not path.exists():return {}
    ref=json.loads(path.read_text());value=asset(SimpleNamespace(root=Path(registry)),ref)
    if value.get('version')!=VERSION or value.get('input_sha256')!=digest(result):return {}
    return value


def enrich(assets,baseline,result,grammar,*,reference_signature=None,source=None,source_signature=None):
    """Explicit bounded missing-stage work; authoritative predictions stay immutable."""
    media=baseline['media'];stage=digest([VERSION,media['sha256'],digest(result),digest(grammar),CONFIG,
        (source or {}).get('media',{}).get('sha256'),digest(reference_signature or {}),digest(source_signature or {})])
    root=assets.registry.root/'analysis_work/temporal_coherence_v2';index=root/'stages'/f'{stage}.json';started=time.perf_counter()
    with artifact_lock(root,stage):
        if index.exists():
            value=assets.read(json.loads(index.read_text()))
            if value.get('version')==VERSION and value.get('stage_key')==stage:
                atomic_json(context_path(assets.registry.root,result),json.loads(index.read_text()))
                return value,{'cache_hit':True,'wall_ms':(time.perf_counter()-started)*1000,'additional_fingerprints':0,'additional_bytes':0}
        d=result['duration_ms'];times=times_for(result,grammar);rows=[];anchor_features=[];speech=result['timeline']['tracks'].get('speech',[])
        states=grammar.get('sampled_states') or result['timeline']['tracks'].get('layout',[])
        for t,frame in frames_at(assets.path(media),times):
            cached=next((s for s in states if s['start_ms']<=t<s['end_ms']),{})
            h,w=frame.shape[:2];hist=cv2.calcHist([cv2.cvtColor(frame,cv2.COLOR_BGR2HSV)],[0],None,[16],[0,180]).flatten();hist/=max(1,hist.sum())
            cached_panel=cached.get('panel_evidence') or {};hint=cached_panel.get('seam_y',cached_panel.get('seam_candidate_y'))
            panel=panel_metrics(frame,hint=hint);full=visual_fingerprint(frame)
            from .visual_alignment import describe_frame,match_features
            own_features=None
            if t<min(5000,d*.15) and len(anchor_features)<3:
                own_features=describe_frame(frame,t);anchor_features.append(own_features)
            anchor_distances=[hash_distance(full['full']['phash'],r['visual']['full']['phash']) for r in rows[:3]]
            anchor_orb=False
            if anchor_features and (not anchor_distances or min(anchor_distances)>10):
                own_features=own_features or describe_frame(frame,t)
                for anchor in anchor_features:
                    fit=match_features(own_features,anchor)
                    if fit and fit['inliers']>=24 and fit['inlier_fraction']>=.7 and min(fit['spatial_span_px'])>=150 and fit['spatial_span_px'][1]>=300 and .85<=fit['scale']<=1.18:
                        anchor_orb=True;break
            previous_pair=min(grammar.get('transform_pairs') or [{'start_ms':t}],key=lambda p:abs(p['start_ms']-t))
            fit=previous_pair.get('metrics') or {};span=fit.get('spatial_span_px') or [0,0]
            # A narrow persistent logo is not a pane. A full-canvas fit is not two independent panes.
            stable_panel=bool(fit.get('inliers',0)>=24 and fit.get('inlier_fraction',0)>=.7 and span[0]>=150 and 90<=span[1]<=360)

            text=cached.get('text_regions') or []
            # Reuse the existing cheap geometry helper only for missing end-card text evidence.
            if t>=d*.8:
                from .visual_grammar import text_geometry
                text=text+text_geometry(frame,{'x':0,'y':0,'width':1,'height':1})
            text_area=sum((r.get('bbox') or {}).get('width',0)*(r.get('bbox') or {}).get('height',0) for r in text)
            span={'start_ms':t,'end_ms':min(d,t+1000)};speaking=intersection([span],speech)/max(1,span['end_ms']-t)
            rows.append({'start_ms':t,'end_ms':min(d,t+500),'visual':full,'color_hist':[round(float(v),5) for v in hist],
                'anchor_orb_match':anchor_orb,'stable_panel_visual_support':stable_panel,'cached_affine_spatial_span':fit.get('spatial_span_px'),
                'cached_layout':cached.get('layout','unknown'),'dominant_face_count':cached.get('dominant_face_count'),
                'faces':cached.get('faces'),'text_area':round(text_area,4),'text_geometry_count':len(text),'speech_ratio':speaking,**panel,
                'evidence_refs':[f'candidate_frame:{t}','cached:layout_and_speech']})
        if not rows:raise ValueError('Candidate samples unavailable; not a valid empty visual context')
        for i,row in enumerate(rows):
            near=rows[max(0,i-2):i+3];static=sum(hash_distance(row['visual']['full']['phash'],s['visual']['full']['phash'])<=9 for s in near)>=2
            row['end_card']=bool(row['start_ms']>=max(d*.8,d-7000) and row['speech_ratio']<.15 and row['text_area']>=.045 and (static or row['text_area']>=.12))
        # A returning reference composition supports a bounded visual diversion, not source identity.
        anchors=[r for r in rows if r['start_ms']<min(5000,d*.15) and not r.get('split_supported') and r['text_area']<.15]
        for row in rows:
            distances=[hash_distance(row['visual']['full']['phash'],a['visual']['full']['phash']) for a in anchors]
            colors=[float(np.linalg.norm(np.asarray(row['color_hist'])-np.asarray(a['color_hist']),ord=1))/2 for a in anchors]
            row['reference_appearance']='ANCHOR_MATCH' if row['anchor_orb_match'] or (distances and min(distances)<=10) else 'DISTINCT' if distances and min(distances)>=18 else 'UNKNOWN'
            row['reference_appearance_distance']=min(distances) if distances else None
        for i,row in enumerate(rows):
            near=rows[max(0,i-2):i+3];static=sum(hash_distance(row['visual']['full']['phash'],s['visual']['full']['phash'])<=10 for s in near)>=2
            if (row['start_ms']>=max(d*.8,d-6500) and row['speech_ratio']<.15 and row['reference_appearance_distance'] is not None
                and row['reference_appearance_distance']>=18 and row['text_area']>=.015 and static):row['end_card']=True
        for i,row in enumerate(rows):
            if row['end_card'] or row['speech_ratio']>.15:continue
            nearby=[s for s in rows if s['end_card'] and abs(s['start_ms']-row['start_ms'])<=1500]
            if nearby and any(hash_distance(row['visual']['full']['phash'],s['visual']['full']['phash'])<=14 for s in nearby):row['end_card']=True
        rows=validate_panel_sequence(rows)
        origins=[];binding=result['dna'].get('provenance',{}).get('source_media_binding') or {}
        paired=bool(result['operations'].get('source_pair_verified') and source and binding.get('state')=='verified' and binding.get('source_sha256')==source['media']['sha256'])
        mapping=[]
        if paired:
            for row in rows:
                op=next((o for o in result['operations']['operations'] if o['type']=='KEEP_SOURCE' and o.get('source_span') and o['start_ms']<=row['start_ms']<o['end_ms']),None)
                if op and op['end_ms']>op['start_ms']:
                    s=op['source_span'];t=round(s['start_ms']+(row['start_ms']-op['start_ms'])*(s['end_ms']-s['start_ms'])/(op['end_ms']-op['start_ms']))
                    if 0<=t<source['duration_s']*1000:mapping.append((row,t,op))
            # Bound source work independently of reference sampling density.
            if len(mapping)>64:mapping=[mapping[round(i*(len(mapping)-1)/63)] for i in range(64)]
            source_frames={t:visual_fingerprint(frame) for t,frame in frames_at(assets.path(source['media']),[t for _,t,_ in mapping])}
            for row,t,op in mapping:
                sf=source_frames.get(t)
                if sf is None:continue
                comp=visual_compare(row['visual'],sf);row['visual_match']='YES' if comp['state']=='MATCH_CANDIDATE' else 'NO' if comp['state']=='MISMATCH_CANDIDATE' else 'UNKNOWN'
                row['comparable_visual']=comp['distance'] is not None
                proof=next((e for e in op.get('evidence',[]) if e.get('kind')=='visual_local_feature_match' and e.get('final_start_ms',-1)<=row['start_ms']<e.get('final_end_ms',-1)),None)
                if proof:row['visual_match']='YES';row['evidence_refs'].append('cached:accepted_ORB_local_match')
                if row['split_supported']:
                    names=['top','bottom'] if row['orientation']=='HORIZONTAL' else ['left','right']
                    # Horizontal panes exist in the baseline; left/right use panel hashes computed above.
                    hashes=row['panel_hashes']
                    row['panel_source_matches']=['YES' if any(hash_distance(ph,h['phash'])<=6 for h in sf.values() if h['texture']>=12) else 'UNKNOWN' for ph in hashes]
                a=row['start_ms']//250;b=t//250
                audio=audio_continuity((reference_signature or {}).get('audio_frames',[])[a:a+4],(source_signature or {}).get('audio_frames',[])[b:b+4])['state']=='SUPPORTED'
                asr=any('asr' in e.get('kind','') for e in op.get('evidence',[]))
                origins.append(source_origin(row,verified_pair=True,audio=audio,asr=asr))
        for row in rows:
            if not any(o['start_ms']==row['start_ms'] for o in origins):origins.append(source_origin(row,verified_pair=False,audio=False,asr=False))
        audio_features=[];audio_frames=(reference_signature or {}).get('audio_frames',[])
        for music in result['audio']['music_regions']:
            vectors=audio_frames[music['start_ms']//250:music['end_ms']//250]
            audio_features.append({'start_ms':music['start_ms'],'end_ms':music['end_ms'],
                'spectral_mean':np.mean(vectors,axis=0).tolist() if vectors else None,'method':'mixed_audio_cached_spectral; not isolated music'})
        silence_start=None
        for i,vector in enumerate(audio_frames+[None]):
            quiet=vector is not None and not any(vector)
            if quiet and silence_start is None:silence_start=i*250
            if not quiet and silence_start is not None:
                if i*250-silence_start>=750:audio_features.append({'start_ms':silence_start,'end_ms':i*250,'silent':True})
                silence_start=None
        value={'schema_version':'source_aware_visual_identity_v2','version':VERSION,'input_sha256':digest(result),'stage_key':stage,
            'media_hash':media['sha256'],'audio_features':audio_features,'config':CONFIG,'samples':rows,'visual_origin_map':sorted(origins,key=lambda o:o['start_ms']),
            'signature_ref':{'method':'cached_reverse_edit_spectral','available':bool(reference_signature)},
            'runtime_ms':(time.perf_counter()-started)*1000,'asr_calls':0,'model_calls':0,'source_match_calls':0,
            'timing_uncertainty_ms':250,'source_window_comparisons':len(mapping)}
        ref=persist_knowledge(assets,media_hash=media['sha256'],kind='fingerprint',version=VERSION,value=value,input_sha256=digest(result))
        atomic_json(index,ref);atomic_json(context_path(assets.registry.root,result),ref)
        coarse=len(set(range(0,d,1000))&set(times));size=assets.path(ref).stat().st_size
        return value,{'cache_hit':False,'wall_ms':(time.perf_counter()-started)*1000,'additional_fingerprints':len(rows)-coarse,'additional_bytes':size,'samples':len(rows),'source_samples':len(mapping)}
