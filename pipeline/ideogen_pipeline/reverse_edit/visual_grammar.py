"""Bounded final-video geometry/feature observations. No neural or language inference."""
from __future__ import annotations

import copy
import hashlib
import math
import subprocess
import time
from pathlib import Path
from statistics import median

import cv2
import numpy as np

from .alignment import stable_id
from .reference_video import union_duration
from .visual_alignment import FRAME_SIZE, describe_frame, match_features
from ..source_analysis.core import bbox_center, bbox_iou, _union_bbox
from ..source_analysis.stage import estimate_content_bbox
from ..edit_receipt import sha256

LAYOUTS = {'speaker_full', 'speaker_framed', 'split', 'picture_in_picture', 'screen_demo', 'full_visual', 'unknown'}
MOTION = {'zoom_in', 'zoom_out', 'punch_in', 'pan_left', 'pan_right', 'pan_up', 'pan_down', 'reframe'}
MAX_SAMPLES = 160


def sample_frames(media, duration_ms):
    step_ms = max(500, math.ceil(duration_ms / MAX_SAMPLES))
    width, height = 360, 640
    command = ['ffmpeg', '-nostdin', '-v', 'error', '-i', str(media), '-an', '-vf',
        f'fps={1000/step_ms}:start_time=0,scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2',
        '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-']
    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    frames = []
    bounded = False
    try:
        while True:
            data = proc.stdout.read(width * height * 3)
            if not data:
                break
            if len(data) != width * height * 3:
                raise RuntimeError('Incomplete reference sample')
            if len(frames) >= MAX_SAMPLES or len(frames) * step_ms >= duration_ms:
                bounded = True
                break
            frames.append(np.frombuffer(data, np.uint8).reshape(height, width, 3).copy())
        if not bounded and proc.wait(timeout=30) != 0:
            raise RuntimeError('Reference sample decode failed')
    finally:
        proc.stdout.close()
        if proc.poll() is None:
            proc.kill()
        proc.wait()
    if not frames:
        raise ValueError('Reference has no readable frames')
    return frames, step_ms


def text_zone(box, content):
    _, y = bbox_center(box)
    if y < .28:
        return 'top'
    if content['y'] + content['height'] < .9 and box['y'] >= content['y'] + content['height'] - .01:
        return 'end'
    if y >= content['y'] + content['height'] * .67:
        return 'near_end'
    return 'center'


def text_geometry(frame, content):
    """Aligned glyph-component candidates; no transcription or character recognition."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    lines = []
    # Bright glyphs with dark contrast are common; black text/complex charts may abstain.
    ink = (gray > 205).astype(np.uint8)
    count, _, stats, centers = cv2.connectedComponentsWithStats(ink, 8)
    glyphs = []
    for i in range(1, count):
        x, y, gw, gh, area = stats[i]
        if .008*h <= gh <= .11*h and 1 <= gw <= .12*w and area >= 5 and .08 <= gw/gh <= 2 and .08 <= area/(gw*gh) <= .95:
            glyphs.append((int(x), int(y), int(gw), int(gh)))
    for glyph in sorted(glyphs, key=lambda b: (b[1] + b[3]/2, b[0])):
        target = next((line for line in lines if abs(median(b[1]+b[3]/2 for b in line)-(glyph[1]+glyph[3]/2)) < min(median(b[3] for b in line),glyph[3])*.4), None)
        if target is None:
            lines.append([glyph])
        else:
            target.append(glyph)
    result = []
    for line in lines:
        ordered = sorted(line)
        groups = [[]]
        for glyph in ordered:
            if groups[-1] and glyph[0] - (groups[-1][-1][0]+groups[-1][-1][2]) > median(b[3] for b in line)*2:
                groups.append([])
            groups[-1].append(glyph)
        for group in groups:
            if len(group) < 3:
                continue
            x1, y1 = min(b[0] for b in group), min(b[1] for b in group)
            x2, y2 = max(b[0]+b[2] for b in group), max(b[1]+b[3] for b in group)
            region = gray[y1:y2, x1:x2]
            if region.std() < 35 or x2-x1 < .09*w:
                continue
            box = {'x': x1/w, 'y': y1/h, 'width': (x2-x1)/w, 'height': (y2-y1)/h}
            binary = cv2.resize((region>205).astype(np.uint8), (48,12), interpolation=cv2.INTER_AREA)
            result.append({'bbox': box, 'zone': text_zone(box,content), 'line_count': 1, 'text': None,
                'signature': hashlib.sha256(binary.tobytes()).hexdigest()[:16],
                'box_presence': None, 'confidence': .6, 'method': 'aligned_bright_glyph_components', 'status': 'candidate'})
    blocks=[]
    for r in sorted(result, key=lambda r: (r['bbox']['y'],r['bbox']['x'])):
        prior=next((p for p in reversed(blocks) if p['zone']==r['zone']
            and -1e-6<=r['bbox']['y']-(p['bbox']['y']+p['bbox']['height'])<=r['bbox']['height']+1e-6
            and min(p['bbox']['x']+p['bbox']['width'],r['bbox']['x']+r['bbox']['width'])-max(p['bbox']['x'],r['bbox']['x'])>.4*min(p['bbox']['width'],r['bbox']['width'])),None)
        if prior:
            prior['bbox']=_union_bbox([prior['bbox'],r['bbox']]);prior['line_count']+=1
            prior['signature']+=r['signature']
        else:blocks.append(r)
    return blocks


def visual_state(frame, start_ms, end_ms, *, cached_faces=None, cached_layout=None, cached_text=()):
    content = estimate_content_bbox(frame)
    texts = copy.deepcopy(list(cached_text)) or text_geometry(frame, content)
    for r in texts:
        r.setdefault('zone', text_zone(r['bbox'], content))
    faces = cached_faces
    count = len(faces) if faces is not None else None
    dominant = sum(f['width']*f['height'] >= .015 for f in faces) if faces is not None else None
    layout = cached_layout if cached_layout in LAYOUTS else 'unknown'
    panels=panel_geometry(frame)
    if layout=='unknown' and panels.get('layout')=='split':
        layout='split'
    if layout == 'unknown' and dominant:
        layout = 'speaker_full' if content['width'] >= .94 and content['height'] >= .92 else 'speaker_framed'
    if layout == 'unknown' and content['width'] >= .94 and content['height'] >= .92:
        layout = 'full_visual'  # Geometry only; this does not assert B-roll or speaker identity.
    return {'schema_version':'visual_state_observation_v1', 'start_ms':start_ms, 'end_ms':end_ms,
        'layout':layout, 'subject_count':None, 'dominant_face_count':dominant, 'face_count':count,
        'faces':copy.deepcopy(faces), 'content_bbox':content,
        'panel_evidence':panels,
        'text_presence':True if texts else None, 'text_zones':sorted({r['zone'] for r in texts}),
        'text_regions':texts, 'frame_change_confidence':None,
        'evidence_refs':[f'frame:{start_ms}'], 'uncertainty':['Speaker labels require cached faces; full_visual describes coverage, not purpose']}


def panel_geometry(frame):
    """Separate substantial visual panes, not text/title islands or semantic classes."""
    gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY).astype(np.float32)
    h,w=gray.shape
    active=(gray.mean(axis=1)>17)|(gray.std(axis=1)>19)
    bounds=np.flatnonzero(np.diff(np.r_[False,active,False].astype(np.int8)))
    runs=[(int(a),int(b)) for a,b in zip(bounds[::2],bounds[1::2]) if b-a>=h*.18]
    if len(runs)==2 and .015*h<=runs[1][0]-runs[0][1]<=.14*h:
        return {'layout':'split','method':'two_substantial_row_regions','confidence':.7,'regions':[[a/h,b/h] for a,b in runs]}
    # A strong straight discontinuity between two textured regions is a candidate seam.
    delta=np.abs(np.diff(gray[:,round(w*.05):round(w*.95)],axis=0))
    coverage=(delta>45).mean(axis=1)
    for y in np.argsort(-coverage):
        if not .3*h<=y<=.7*h or coverage[y]<.8:
            continue
        radius=round(h*.1)
        if gray[y-radius:y].std()>22 and gray[y+1:y+radius].std()>22:
            return {'layout':'split','method':'straight_seam_between_textured_regions','confidence':.65,'seam_y':float(y/h),'edge_coverage':float(coverage[y])}
    for y in np.argsort(-coverage):
        if .35*h<=y<=.65*h and coverage[y]>=.5 and delta[y].mean()>=50:
            radius=round(h*.1)
            if gray[y-radius:y].std()>22 and gray[y+1:y+radius].std()>22:
                return {'layout':'unknown','seam_candidate_y':float(y/h),'edge_coverage':float(coverage[y]),'confidence':None}
    return {'layout':'unknown','confidence':None}


def confirm_panel_seams(states,cuts):
    """Weak seams need three consistent samples and an observed scene transition."""
    for i,state in enumerate(states):
        panel=state['panel_evidence'];y=panel.get('seam_candidate_y')
        if y is None:continue
        nearby=states[max(0,i-2):i+3]
        hits=[s for s in nearby if abs(s['panel_evidence'].get('seam_candidate_y',s['panel_evidence'].get('seam_y',-1))-y)<=.01]
        if len(hits)>=3 and any(0<=state['start_ms']-c<=5000 for c in cuts):
            state['layout']='split'
            panel.update(layout='split',method='temporally_consistent_seam_geometry',confidence=.6,
                warning='Repeated pane boundary candidate; natural scene edges remain an alternative')


def estimate_transform(previous, current, *, cut=False):
    """Existing distributed ORB + affine RANSAC; never infer motion from a failed fit."""
    metrics = match_features(current, previous)
    if cut and metrics is None:
        return {'type':'hard_cut','confidence':.8,'metrics':None}
    if metrics is None:
        return {'type':'unknown','confidence':None,'metrics':None}
    affine = np.asarray(metrics['affine'])
    center_delta = (affine @ np.array([FRAME_SIZE/2,FRAME_SIZE/2,1])-FRAME_SIZE/2)/FRAME_SIZE
    angle = abs(math.atan2(affine[1,0],affine[0,0]))
    scale = metrics['scale']
    metrics = {**metrics, 'center_delta':center_delta.tolist(),'rotation_rad':angle}
    if cut:
        return {'type':'hard_cut','confidence':.8,'metrics':metrics}
    if metrics['inliers'] < 16 or metrics['inlier_fraction'] < .65 or angle > .06:
        kind = 'unknown'
    elif scale > 1.025 and max(abs(center_delta)) < .035:
        kind = 'zoom_in'
    elif scale < .975 and max(abs(center_delta)) < .035:
        kind = 'zoom_out'
    elif max(abs(center_delta)) >= .025 and .98 <= scale <= 1.02:
        axis = int(abs(center_delta[1]) > abs(center_delta[0]))
        kind = ('pan_down' if center_delta[1]>0 else 'pan_up') if axis else ('pan_right' if center_delta[0]>0 else 'pan_left')
    elif .985 <= scale <= 1.015 and max(abs(center_delta)) < .015:
        kind = 'static'
    else:
        kind = 'unknown'
    return {'type':kind, 'confidence':min(.85,metrics['inlier_fraction']) if kind!='unknown' else None,'metrics':metrics}


def face_reframe(previous, current):
    if not previous or not current or len(previous)!=1 or len(current)!=1:
        return None
    a, b = previous[0], current[0]
    if abs(a['width']/max(b['width'],1e-6)-1) > .12:
        return None
    dx, dy = np.asarray(bbox_center(b))-np.asarray(bbox_center(a))
    return [float(dx),float(dy)] if max(abs(dx),abs(dy)) >= .05 else None


def motion_events(pairs, states):
    events = []
    i = 0
    while i < len(pairs):
        row = pairs[i]
        kind = row['type']
        if kind in MOTION:
            j = i+1
            while j < len(pairs) and pairs[j]['type']==kind:
                j += 1
            if j-i >= 2:
                events.append({'schema_version':'motion_observation_v1','event_id':stable_id('grammar_motion',kind,row['start_ms']),
                    'start_ms':row['start_ms'],'end_ms':pairs[j-1]['end_ms'],'type':'pan' if kind.startswith('pan_') else kind,'target':'video',
                    'direction':kind[4:] if kind.startswith('pan_') else None,
                    'confidence':min(r['confidence'] for r in pairs[i:j]),'status':'observed_candidate',
                    'magnitude':round(math.prod(r['metrics']['scale'] for r in pairs[i:j]),4) if kind.startswith('zoom') else None,
                    'evidence_refs':[f'pair:{k}' for k in range(i,j)],'warning':'Global image transform; not proof of digital rather than physical camera motion'})
            i = j
            continue
        # A face trajectory is only supporting evidence, never a person-tracking claim.
        if i+1<len(pairs) and kind!='hard_cut' and pairs[i+1]['type']!='hard_cut':
            a=face_reframe(states[i].get('faces'),states[i+1].get('faces'))
            b=face_reframe(states[i+1].get('faces'),states[i+2].get('faces'))
            if a and b and np.dot(a,b)>0:
                events.append({'schema_version':'motion_observation_v1','event_id':stable_id('face_reframe',row['start_ms']),
                    'start_ms':row['start_ms'],'end_ms':pairs[i+1]['end_ms'],'type':'reframe','target':'subject',
                    'confidence':.6,'status':'candidate','magnitude':None,'evidence_refs':[f'face_samples:{i}-{i+2}'],
                    'warning':'Face movement may be subject movement; editing origin unknown'})
        i += 1
    # Isolated large same-image scale jump followed by a supported stable frame.
    for i,row in enumerate(pairs[:-1]):
        m=row.get('metrics')
        if m and m['scale']>=1.12 and m['inliers']>=24 and m['inlier_fraction']>=.75 and pairs[i+1]['type']=='static':
            events.append({'schema_version':'motion_observation_v1','event_id':stable_id('punch',row['end_ms']),
                'start_ms':row['end_ms'],'end_ms':row['end_ms'],'type':'punch_in','target':'video',
                'confidence':.75,'status':'observed_candidate','magnitude':m['scale'],
                'evidence_refs':[f'pair:{i}',f'pair:{i+1}'],'warning':'Same-content scale jump; editorial intent not established'})
    return sorted(events,key=lambda e:(e['start_ms'],e['end_ms'],e['type']))


def stabilize_states(states):
    """Collapse repeated sampled states; one-sample layout changes remain unknown."""
    result=[]
    for i,state in enumerate(states):
        state=copy.deepcopy(state)
        same_neighbor=(i and states[i-1]['layout']==state['layout']) or (i+1<len(states) and states[i+1]['layout']==state['layout'])
        if not same_neighbor and len(states)>1:
            state['layout']='unknown'
        key=(state['layout'],state['dominant_face_count'],tuple(state['text_zones']))
        if result and result[-1]['_key']==key:
            result[-1]['end_ms']=state['end_ms']
            result[-1]['evidence_refs']+=state['evidence_refs']
        else:
            result.append({**state,'_key':key})
    for r in result:r.pop('_key')
    return result


def text_tracks(states, step_ms, speech_spans=()):
    tracks=[]
    for state in states:
        for r in state['text_regions']:
            prior=next((t for t in reversed(tracks) if t['end_ms']>=state['start_ms']-step_ms and t['zone']==r['zone'] and bbox_iou(t['bbox'],r['bbox'])>=.45),None)
            if prior is None:
                prior={'event_id':stable_id('text_geometry',state['start_ms'],r['bbox']), 'start_ms':state['start_ms'],
                    'end_ms':state['end_ms'],'zone':r['zone'],'bbox':r['bbox'],'line_count':r.get('line_count',1),
                    'text':r.get('text'),'box_presence':r.get('box_presence'),'confidence':r['confidence'],
                    'signatures':[],'change_times_ms':[],'sample_hits':0,'evidence_refs':[]}
                tracks.append(prior)
            if prior['signatures'] and r.get('signature') and prior['signatures'][-1]!=r['signature']:
                prior['change_times_ms'].append(state['start_ms'])
            prior['signatures'].append(r.get('signature'))
            prior['sample_hits']+=1;prior['end_ms']=state['end_ms'];prior['evidence_refs']+=state['evidence_refs']
    for t in tracks:
        speech=union_duration([[max(t['start_ms'],a),min(t['end_ms'],b)] for a,b in speech_spans if a<t['end_ms'] and b>t['start_ms']])/max(1,t['end_ms']-t['start_ms'])
        caption_zone=t['zone'] in {'near_end','end'} or t['zone']=='center' and speech>=.7 and t['end_ms']-t['start_ms']<=6000
        t['role']='headline_candidate' if t['zone']=='top' and t['sample_hits']>=4 else 'caption_candidate' if caption_zone and t['change_times_ms'] else 'text_unknown'
        t['persistence']='persistent' if len(t['change_times_ms'])<=1 and t['end_ms']-t['start_ms']>=5000 else 'temporary'
        t.pop('signatures')
    return sorted([t for t in tracks if t['sample_hits']>=2],key=lambda t:(t['start_ms'],t['end_ms'],t['event_id']))


def broll_intervals(states, cuts, speech_spans):
    result=[]
    for i,s in enumerate(states):
        if s['layout'] not in {'full_visual','screen_demo','split','picture_in_picture'}:
            continue
        prior=states[i-1] if i else None
        disappeared=bool(prior and (prior.get('dominant_face_count') or 0)>0 and s.get('dominant_face_count')==0)
        switched=bool(prior and prior['layout'] in {'speaker_full','speaker_framed'} and prior['layout']!=s['layout'])
        novelty=any(s['start_ms']-500<=c<=s['start_ms']+500 for c in cuts)
        speech=union_duration([[max(s['start_ms'],a),min(s['end_ms'],b)] for a,b in speech_spans if a<s['end_ms'] and b>s['start_ms']])/max(1,s['end_ms']-s['start_ms'])
        if speech>=.7 and novelty and (disappeared or switched or s['layout']=='screen_demo'):
            result.append({'schema_version':'broll_observation_v1','event_id':stable_id('grammar_broll',s['start_ms']),
                'start_ms':s['start_ms'],'end_ms':s['end_ms'],'mode':'split' if s['layout']=='split' else 'overlay' if s['layout']=='picture_in_picture' else 'full',
                'status':'candidate','source_relation':'unknown','semantic_relation':'unknown','confidence':.6,
                'evidence_refs':s['evidence_refs'],'evidence':{'speaker_disappearance':disappeared,'layout_switch':switched,'scene_novelty':novelty,'speech_coverage':round(speech,4)},
                'warning':'Final-only visual interval; no source origin or semantic purpose established'})
    return result


def pattern_interrupts(cuts, motion, states, text, broll):
    events=[]
    def add(kind,a,b,confidence,refs):
        events.append({'schema_version':'pattern_interrupt_observation_v1','event_id':stable_id('interrupt',kind,a,b),
            'type':kind,'start_ms':a,'end_ms':b,'confidence':confidence,'evidence_refs':refs})
    for c in cuts:add('cut',c,c,.8,[f'scene:{c}'])
    for e in motion:add('zoom' if e['type'] in {'zoom_in','zoom_out','punch_in'} else 'reframe',e['start_ms'],e['end_ms'],e['confidence'],e['evidence_refs'])
    for a,b in zip(states,states[1:]):
        different=a['layout']!=b['layout']
        geometry_change='split' in {a['layout'],b['layout']} and max(abs(a.get('content_bbox',{}).get(k,0)-b.get('content_bbox',{}).get(k,0)) for k in ('x','y','width','height'))>=.08
        if different and (a['layout']!='unknown' and b['layout']!='unknown' or geometry_change):
            add('layout_change',b['start_ms'],b['start_ms'],.65,b['evidence_refs'])
    for t in text:
        for c in t['change_times_ms']:add('text_change',c,c,.6,t['evidence_refs'])
    for e in broll:
        add('broll_enter',e['start_ms'],e['start_ms'],e['confidence'],e['evidence_refs'])
        add('broll_exit',e['end_ms'],e['end_ms'],e['confidence'],e['evidence_refs'])
    return sorted({(e['type'],e['start_ms'],e['end_ms']):e for e in events}.values(),key=lambda e:(e['start_ms'],e['end_ms'],e['type']))


def pattern_metrics(events,duration_ms):
    times=sorted({e['start_ms'] for e in events if 0<e['start_ms']<duration_ms})
    intervals=[b-a for a,b in zip(times,times[1:])]
    bounds=[0]+times+[duration_ms]
    return {'first_visual_change_ms':times[0] if times else None,
        'median_visual_change_interval_ms':median(intervals) if intervals else None,
        'longest_static_interval_ms':max(b-a for a,b in zip(bounds,bounds[1:])),
        'events_per_10s':round(len(times)/duration_ms*10000,4),
        'basis':'Unique sampled editorial-change onsets, not a psychological score'}


def enrich_visual_timeline(dna, grammar):
    """Meaningful transitions only; caption-word/sample changes stay in observations."""
    duration=grammar['duration_ms']
    states=grammar['visual_states'];motions=grammar['motion_observations'];text=grammar['text_observations'];broll=grammar['broll_observations']
    anchors={0,duration,*grammar['cuts_ms']}
    proposed=[r['start_ms'] for r in states if r['end_ms']-r['start_ms']>=1000]
    proposed += [t for r in motions+broll for t in (r['start_ms'],r['end_ms'])]
    proposed += [t for r in text if r['role']=='headline_candidate' for t in (r['start_ms'],r['end_ms'])]
    # Retain source-story inspection landmarks, not every sampled OCR change.
    proposed += [t for r in dna['story'].get('observations',[]) for t in (r['start_ms'],r['end_ms'])]
    for t in sorted(set(proposed)):
        if 0<t<duration and min(abs(t-a) for a in anchors)>=750:
            anchors.add(t)
    points=sorted(anchors);segments=[]
    for a,b in zip(points,points[1:]):
        overlap=lambda rows:[r for r in rows if r['start_ms']<b and r['end_ms']>a]
        best=lambda rows: max(rows,key=lambda r:min(b,r['end_ms'])-max(a,r['start_ms']),default=None)
        state=best(overlap(states));role=best(overlap(dna['story'].get('observations',[])))
        texts=overlap(text)
        segments.append({'start_ms':a,'end_ms':b,'story_role':role['role'] if role else 'unknown',
            'layout':state['layout'] if state else 'unknown','headline':True if any(t['role']=='headline_candidate' for t in texts) else None,
            'caption':True if any(t['role']=='caption_candidate' for t in texts) else None,
            'text_zones':sorted({t['zone'] for t in texts}),
            'motion':sorted({m['type'] for m in motions if a<=m['start_ms']<b or m['start_ms']<a<m['end_ms']}),
            'broll': [{'status':r['status'],'mode':r['mode']} for r in overlap(broll)] or None})
    return {'schema_version':'reference_timeline_v1','reference_id':dna['reference_id'],'duration_ms':duration,
        'intent':'observations_only_not_renderer_commands','visual_grammar_version':'reference_visual_grammar_v1',
        'aggregation_min_spacing_ms':750,'segments':segments}


def apply_visual_grammar(dna, grammar):
    if grammar.get('schema_version')!='reference_visual_grammar_v1' or grammar['reference_id']!=dna['reference_id']:
        raise ValueError('Visual grammar belongs to another reference/version')
    if abs(grammar['duration_ms']-dna['edit']['final_duration_s']*1000)>1:
        raise ValueError('Visual grammar/reference duration differs')
    media=dna['provenance']['evidence_refs'][0]
    if grammar.get('provenance',{}).get('media_sha256') and isinstance(media,dict) and grammar['provenance']['media_sha256']!=media.get('sha256'):
        raise ValueError('Visual grammar/reference media differs')
    result=copy.deepcopy(dna)
    result['visual_states']=copy.deepcopy(grammar['visual_states'])
    result['pattern_interrupts']=copy.deepcopy(grammar['pattern_interrupts'])
    result['presentation']['text_geometry']=copy.deepcopy(grammar['text_observations'])
    result['presentation']['layout']['observations']=copy.deepcopy(grammar['visual_states'])
    result['motion']['grammar_observations']=copy.deepcopy(grammar['motion_observations'])
    candidates=copy.deepcopy(grammar['broll_observations'])
    for row in candidates:
        supported=[r for r in result['broll']['observations'] if r['start_ms']<row['end_ms'] and r['end_ms']>row['start_ms']
            and (r.get('status') in {'verified','supporting_evidence'}) and
            (r.get('audio_alignment_refs') and r.get('visual_mismatch') or r.get('status')=='verified' and r.get('source_relation')=='inserted_visual' and r.get('evidence_refs'))]
        coverage=union_duration([[max(row['start_ms'],r['start_ms']),min(row['end_ms'],r['end_ms'])] for r in supported])/max(1,row['end_ms']-row['start_ms'])
        if coverage>=.7 and result['provenance'].get('evidence_mode')=='verified_source_and_final':
            verified=[r for r in supported if r.get('status')=='verified' and r.get('source_relation')=='inserted_visual']
            row.update(status='supported',source_evidence_refs=[e for r in supported for e in r.get('evidence_refs',[])],
                hypothesis='inserted_visual',source_relation='inserted_visual' if verified else 'unknown')
    result['broll']['grammar_observations']=candidates
    timeline_grammar={**grammar,'broll_observations':candidates}
    result['reference_timeline']=enrich_visual_timeline(result,timeline_grammar)
    result['attention']['visual_pattern_metrics']=copy.deepcopy(grammar['attention'])
    result['provenance']['visual_grammar']={k:copy.deepcopy(grammar[k]) for k in ('schema_version','coverage','runtime_ms','provenance')}
    return result


def analyze_visual_grammar(media, *, reference_id, duration_ms, cached_analysis=None, cached_cuts=None, speech_spans=()):
    if not isinstance(duration_ms,(int,float)) or isinstance(duration_ms,bool) or not math.isfinite(duration_ms) or duration_ms<=0:
        raise ValueError('Reference duration must be positive and finite')
    cached=cached_analysis or {};runtime={};total=time.perf_counter()
    start=time.perf_counter()
    if cached_cuts is None:
        from ..candidates.stage import detect_scenes
        try:
            cuts=[round(s*1000) for s in detect_scenes(str(media)) if s>0]
            scene_method='existing_PySceneDetect'
        except (RuntimeError,OSError,ValueError):
            cuts=[];scene_method='unavailable'
    else:
        cuts=list(cached_cuts);scene_method='cached_scene_boundaries'
    cuts=sorted({int(c) for c in cuts if 0<c<duration_ms})
    runtime['scene_analysis_ms']=(time.perf_counter()-start)*1000
    start=time.perf_counter();frames,step=sample_frames(media,duration_ms);runtime['frame_sampling_ms']=(time.perf_counter()-start)*1000
    start=time.perf_counter();states=[]
    face_rows=cached.get('raw_visual_observations') or []
    ocr=cached.get('raw_ocr_detections') or []
    for i,frame in enumerate(frames):
        a=i*step;b=min(duration_ms,(i+1)*step)
        near=lambda r: isinstance(r.get('timestamp'),(int,float)) and abs(r['timestamp']*1000-a)<=step/2
        face=next((r for r in face_rows if near(r)),None)
        faces=[f['bbox'] for f in face.get('faces') or []] if face is not None and 'faces' in face else None
        texts=[{'bbox':r['bbox'],'text':r.get('text'),'confidence':r.get('confidence',.6),'line_count':r.get('line_count',1),'signature':str(r.get('text')),'box_presence':None} for r in ocr if near(r)]
        if not texts:
            system=cached.get('caption_system') or {}
            for r in (system.get('caption_tracks') or [])+(system.get('overlays') or []):
                if r.get('bbox') and r.get('start_ms',math.inf)<=a<r.get('end_ms',-1):
                    box_style=r.get('style',{}).get('background_box') or {}
                    texts.append({'bbox':r['bbox'],'text':r.get('text'),'confidence':r.get('confidence') or .6,'line_count':r.get('line_count',1),
                        'signature':str(r.get('text')),'box_presence':box_style.get('present') if box_style.get('status') in {'observed','verified'} else None})
        label=next((r['layout'] for r in cached.get('layout_observations') or [] if r['start_ms']<=a<r['end_ms']),None)
        if label is None:
            unit=next((r for r in (cached.get('visual_understanding') or {}).get('visual_units') or [] if r.get('start_ms',math.inf)<=a<r.get('end_ms',-1) and (r.get('confidence') or 0)>=.7),None)
            if unit and unit.get('visual_type')=='screen_recording':label='screen_demo'
        states.append(visual_state(frame,a,b,cached_faces=faces,cached_layout=label,cached_text=texts))
    confirm_panel_seams(states,cuts)
    runtime['text_layout_observation_ms']=(time.perf_counter()-start)*1000
    start=time.perf_counter()
    # One stable media window excludes persistent header/caption bands from feature fits.
    box={k:median(s['content_bbox'][k] for s in states) for k in ('x','y','width','height')}
    h,w=frames[0].shape[:2];x,y=int(box['x']*w),int(box['y']*h);cw,ch=max(2,int(box['width']*w)),max(2,int(box['height']*h))
    features=[describe_frame(frame[y:y+ch,x:x+cw],i*step) for i,frame in enumerate(frames)]
    pairs=[]
    for i,(a,b) in enumerate(zip(features,features[1:])):
        row=estimate_transform(a,b,cut=any(a.time_ms<c<=b.time_ms for c in cuts))
        row.update(start_ms=a.time_ms,end_ms=b.time_ms);pairs.append(row)
        states[i+1]['frame_change_confidence']=0.0 if row['type']=='static' else row['confidence']
    motions=motion_events(pairs,states);runtime['motion_estimation_ms']=(time.perf_counter()-start)*1000
    start=time.perf_counter();collapsed=stabilize_states(states);text=text_tracks(states,step,speech_spans);broll=broll_intervals(collapsed,cuts,speech_spans)
    interrupts=pattern_interrupts(cuts,motions,collapsed,text,broll)
    tail=max(0,duration_ms-states[-1]['end_ms'])
    unknown=(tail+sum(s['end_ms']-s['start_ms'] for s in states if s['layout']=='unknown'))/duration_ms*100
    transform_unknown=sum(p['type']=='unknown' for p in pairs)/max(1,len(pairs))*100
    result={'schema_version':'reference_visual_grammar_v1','reference_id':reference_id,'duration_ms':duration_ms,
        'visual_states':collapsed,'sampled_states':states,'motion_observations':motions,'transform_pairs':pairs,
        'text_observations':text,'broll_observations':broll,'pattern_interrupts':interrupts,
        'attention':pattern_metrics(interrupts,duration_ms),'cuts_ms':cuts,
        'coverage':{'layout_unknown_pct':round(unknown,2),'transform_unknown_pct':round(transform_unknown,2),
            'affine_unavailable_pct':round(sum(p.get('metrics') is None for p in pairs)/max(1,len(pairs))*100,2),
            'subject_unknown_pct':100.0,'face_unknown_pct':round(sum(s['face_count'] is None for s in states)/len(states)*100,2),
            'face_evidence_available':bool(face_rows),'ocr_text_available':bool(ocr),'sample_count':len(states),'sample_interval_ms':step,'unobserved_tail_ms':tail},
        'provenance':{'method':'cached_evidence_and_OpenCV_geometry_ORB_affine_v1','scene_method':scene_method,
            'model_calls':0,'asr_calls':0,'source_analysis_calls':0,'media_path':str(media),'media_sha256':sha256(media),'timing_uncertainty_ms':step},
        'runtime_ms':runtime}
    runtime['timeline_aggregation_ms']=(time.perf_counter()-start)*1000;runtime['total_ms']=(time.perf_counter()-total)*1000
    return result,frames
