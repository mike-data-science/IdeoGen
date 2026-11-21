"""Deterministic observational regions over immutable Analyzer v2 predictions."""
from __future__ import annotations
from collections import Counter
from copy import deepcopy
from statistics import median
from ..video_intelligence.calibration import digest

VERSION = 'temporal_fusion_v1.0'
LAYOUTS = {'speaker_full':'FULL_SPEAKER', 'speaker_framed':'FRAMED', 'full_visual':'FULL_VISUAL',
           'split':'SPLIT_HORIZONTAL', 'split_vertical':'SPLIT_VERTICAL', 'picture_in_picture':'PIP',
           'image_full':'IMAGE_FULL', 'screen_demo':'FULL_VISUAL'}
TRANSITIONS = {'CUT','HARD_CUT','DISSOLVE','WIPE','OTHER_TRANSITION','VISUAL_TRANSITION'}
MOTION = {'PUNCH_IN','PUNCH_OUT','ZOOM_IN','ZOOM_OUT','REFRAME','REFRAME_LEFT','REFRAME_RIGHT',
          'REFRAME_UP','REFRAME_DOWN','PAN','PAN_LEFT','PAN_RIGHT','PAN_UP','PAN_DOWN','SHAKE','SUBJECT_TRACK'}


def refs(rows):
    return sorted(set(str(r.get('event_id') or r.get('id') or digest(r)) for r in rows))


def interval(row, duration):
    return isinstance(row.get('start_ms'), (int,float)) and isinstance(row.get('end_ms'), (int,float)) and 0 <= row['start_ms'] <= row['end_ms'] <= duration


def overlaps(a,b):return max(a['start_ms'], b['start_ms']) < min(a['end_ms'], b['end_ms'])


def region(kind, rows, **extra):
    a = min(r['start_ms'] for r in rows);b = max(r['end_ms'] for r in rows)
    confidence = [r['confidence'] for r in rows if isinstance(r.get('confidence'), (float,int))]
    return {'schema_version':'editing_region_v1', 'region_id':'region_'+digest([VERSION,kind,a,b,refs(rows),extra])[:20],
            'start_ms':a, 'end_ms':b, 'region_type':kind, 'primary_visual_origin':'UNKNOWN',
            'layout':'UNKNOWN', 'internal_events':[], 'confidence':min(confidence) if confidence else None,
            'evidence_refs':refs(rows), 'uncertainty':[], **extra}


def layout_regions(rows):
    """Bridge a short dropout only with matching supported neighbors. No blanket smoothing."""
    rows = sorted(deepcopy(rows), key=lambda r:(r['start_ms'],r['end_ms']))
    for row in rows:
        panel = row.get('panel_evidence') or {}
        row['state'] = LAYOUTS.get(row.get('layout'), 'UNKNOWN')
        if panel.get('layout') == 'split' and (panel.get('confidence') or 0) >= .6:
            row['state'] = 'SPLIT_HORIZONTAL'
        box = row.get('content_bbox') or {}
        if row['state'] == 'UNKNOWN' and .2 < box.get('height',1) < .8 and box.get('width',0) > .7:
            row['state'] = 'FRAMED'  # Supported letterbox geometry, no inferred speaker identity.
    for row in rows:
        panel=row.get('panel_evidence') or {};seam=panel.get('seam_candidate_y')
        if seam is None:continue
        neighbors=[r for r in rows if abs(r['start_ms']-row['start_ms'])<=3000
            and r['state']=='SPLIT_HORIZONTAL'
            and abs((r.get('panel_evidence') or {}).get('seam_y',(r.get('panel_evidence') or {}).get('seam_candidate_y',-1))-seam)<.02]
        if neighbors:
            row['state']='SPLIT_HORIZONTAL';row['hysteresis']='Repeated seam agrees with neighboring supported panel boundary'
    # Missing pane evidence across an internal cut is not positive evidence of a layout exit.
    anchors=[i for i,r in enumerate(rows) if r['state']=='SPLIT_HORIZONTAL' and
             any(k in (r.get('panel_evidence') or {}) for k in ('seam_y','seam_candidate_y'))]
    for left,right in zip(anchors,anchors[1:]):
        before,after=rows[left],rows[right]
        p,q=before['panel_evidence'],after['panel_evidence']
        a=p.get('seam_y',p.get('seam_candidate_y'));b=q.get('seam_y',q.get('seam_candidate_y'))
        middle=rows[left+1:right]
        if (0<=after['start_ms']-before['end_ms']<=2500 and abs(a-b)<=.02 and middle
            and all(r['state'] in {'FULL_VISUAL','UNKNOWN'} and not (r.get('dominant_face_count') or 0) for r in middle)):
            for row in middle:
                row['state']='SPLIT_HORIZONTAL';row['hysteresis']='Same pane boundary before/after short missing seam; internal cut retained, layout inference needs review'
    for i in range(1,len(rows)-1):
        before, row, after = rows[i-1:i+2]
        if (row['state']=='UNKNOWN' and before['state']==after['state']!='UNKNOWN'
            and row['end_ms']-row['start_ms'] <= 1000
            and before['end_ms']==row['start_ms'] and row['end_ms']==after['start_ms']):
            row['state']=before['state'];row['hysteresis']='Matching neighboring layout; short missing observation'
    groups=[]
    for row in rows:
        if groups and groups[-1][-1]['state']==row['state'] and groups[-1][-1]['end_ms']==row['start_ms']:
            groups[-1].append(row)
        else:groups.append([row])
    out=[]
    for group in groups:
        state=group[0]['state'];kind='SPLIT_LAYOUT_REGION' if state.startswith('SPLIT') else 'PIP_REGION' if state=='PIP' else 'IMAGE_REGION' if state=='IMAGE_FULL' else 'UNKNOWN'
        panels=[{'start_ms':r['start_ms'],'end_ms':r['end_ms'],'geometry':r['panel_evidence'],'panel_origins':'UNKNOWN'} for r in group if (r.get('panel_evidence') or {}).get('layout')=='split']
        out.append(region(kind,group,layout=state,panel_tracks=panels,
            uncertainty=[r['hysteresis'] for r in group if r.get('hysteresis')]))
    return out


def taxonomy(event):
    kind=str(event.get('type') or 'UNKNOWN').upper()
    category = ('EDIT_TRANSITION' if kind in TRANSITIONS else 'CAMERA_OR_EDITORIAL_MOTION' if kind in MOTION
                else 'LAYOUT_EVENT' if kind in {'LAYOUT_CHANGE','SPLIT_ENTER','SPLIT_EXIT','PIP_ENTER','PIP_EXIT'}
                else 'GRAPHIC_EVENT' if any(k in kind for k in ('TEXT_','GRAPHIC_','OVERLAY_','IMAGE_','CALLOUT_')) else 'UNKNOWN')
    return {**deepcopy(event), 'type':'CUT' if kind=='HARD_CUT' else kind, 'event_family':category,
            'motion_origin':event.get('motion_origin') or 'UNKNOWN'}


def geometry_motion(scale, translation, *, inliers, inlier_fraction, rotation=0, duration_ms=500):
    """Camera versus editorial cause remains unknown even with a strong affine fit."""
    if inliers<24 or inlier_fraction<.75 or abs(rotation)>.03:return 'UNKNOWN'
    if max(abs(v) for v in translation)<.025:
        if scale>=1.08:return 'PUNCH_IN' if duration_ms<=500 else 'ZOOM_IN'
        if scale<=.925:return 'PUNCH_OUT' if duration_ms<=500 else 'ZOOM_OUT'
    if .98<=scale<=1.02 and max(abs(v) for v in translation)>=.05:
        axis=int(abs(translation[1])>abs(translation[0]));return ('REFRAME_DOWN' if translation[1]>0 else 'REFRAME_UP') if axis else ('REFRAME_RIGHT' if translation[0]>0 else 'REFRAME_LEFT')
    return 'UNKNOWN'


def caption_tracks(rows):
    """Aggregate by speech role + geometry band; changing words are child evidence."""
    groups={}
    for row in sorted(rows,key=lambda r:(r['start_ms'],r['end_ms'],digest(r))):
        box=row.get('bbox') or {};role=row.get('role') or 'OTHER_TEXT'
        speech=row.get('speech_lexical_overlap')
        if isinstance(speech,(float,int)) and speech>=.6:role='CAPTIONS'
        elif role not in {'CAPTIONS','CAPTION','HEADLINE','LOWER_THIRD','CALLOUT','WATERMARK','LOGO_TEXT'}:role='OTHER_TEXT'
        if role=='CAPTION':role='CAPTIONS'
        key=(role,'style_track' if role=='CAPTIONS' else row.get('zone','unknown'),0)
        tracks=groups.setdefault(key,[])
        if tracks:tracks[-1].append(row)
        else:tracks.append([row])
    output=[]
    for (role,zone,_),tracks in sorted(groups.items()):
        for group in tracks:
            caption=role in {'CAPTION','CAPTIONS'};a=min(r['start_ms'] for r in group);b=max(r['end_ms'] for r in group)
            changes=sorted(set(r['start_ms'] for r in group));sizes=[(r.get('style') or {}).get('relative_font_size') or (r.get('bbox') or {}).get('height') for r in group]
            sizes=[s for s in sizes if isinstance(s,(int,float))];counts=[r['word_count'] for r in group if r.get('word_count') is not None]
            dynamic=[{'start_ms':r['start_ms'],'end_ms':r['end_ms'],**(r.get('style') or {})} for r in group]
            def supported(key):
                values=[r[key] for r in group if r.get(key) is not None]
                return values if values else None
            behavior=supported('behavior')
            animation='PHRASE_REPLACE' if len(changes)>=3 and any(r.get('text') for r in group) else 'UNKNOWN'
            output.append({'schema_version':'caption_track_v2' if caption else 'text_track_v2',
                'event_id':'track_'+digest([VERSION,role,zone,refs(group)])[:20], 'start_ms':a,'end_ms':b,
                'role':'CAPTIONS' if caption else role, 'zone':Counter(r.get('zone','unknown') for r in group).most_common(1)[0][0],
                'active_intervals':[{'start_ms':r['start_ms'],'end_ms':r['end_ms']} for r in group],
                'placement_distribution':dict(Counter(r.get('zone','unknown') for r in group)),
                'normalized_bbox_distribution':[r['bbox'] for r in group if r.get('bbox')],
                'font_exact':'UNKNOWN','font_family_candidate':None,'font_confidence':None,
                'relative_font_size_range':[min(sizes),max(sizes)] if sizes else None,
                'dynamic_size_behavior':'VARIABLE_OBSERVED_GEOMETRY' if sizes and max(sizes)>min(sizes)*1.2 else 'UNKNOWN',
                'dynamic_styles':dynamic,'capitalization':Counter(supported('capitalization') or []).most_common(1)[0][0] if supported('capitalization') else None,
                'line_count':Counter(supported('line_count')).most_common(1)[0][0] if supported('line_count') else None,
                'line_count_distribution':dict(Counter(supported('line_count') or [])),
                'words_per_phrase':median(counts) if counts else None,
                'phrase_duration_ms':median(r['end_ms']-r['start_ms'] for r in group),
                'change_count':len(changes), 'changes_per_10s':(len(changes)-1)*10000/(b-a) if b>a and len(changes)>1 else None,
                'animation_behavior':animation,'raw_behaviors':behavior,
                'active_word_behavior':supported('active_word_highlighting'),
                'background':supported('background_box'),'stroke':supported('stroke'),'shadow':supported('shadow'),
                'confidence':min((r.get('confidence') or 0) for r in group) or None,
                'evidence_refs':refs(group),'fragment_count':len(group),
                'track_semantics':'STYLE_GROUP_WITH_EXPLICIT_ACTIVE_INTERVALS',
                'uncertainty':['Geometry changes alone do not establish active-word animation or an exact font; grouped fragments need not be one continuous text object']})
    return sorted(output,key=lambda r:(r['start_ms'],r['event_id']))


def music_regions(rows, speech):
    groups=[]
    for row in sorted(rows,key=lambda r:(r['start_ms'],r['end_ms'])):
        previous=groups[-1][-1] if groups else {}
        labels=set((row.get('evidence') or {}).get('source_detector_labels',[]))
        old_labels=set((previous.get('evidence') or {}).get('source_detector_labels',[]))
        gap_limit=2000 if row.get('presence')==previous.get('presence')=='background' and labels&old_labels else 1000
        if groups and row['start_ms']<=max(r['end_ms'] for r in groups[-1])+gap_limit and row.get('track_id')==previous.get('track_id'):
            groups[-1].append(row)
        else:groups.append([row])
    output=[]
    for group in groups:
        a=min(r['start_ms'] for r in group);b=max(r['end_ms'] for r in group)
        spans=sorted((max(a,s['start_ms']),min(b,s['end_ms'])) for s in speech if overlaps({'start_ms':a,'end_ms':b},s))
        total=0;end=a
        for x,y in spans:total+=max(0,y-max(x,end));end=max(end,y)
        output.append({'schema_version':'music_region_v2','start_ms':a,'end_ms':b,'type':'MUSIC',
            'speech_overlap_ratio':round(total/(b-a),4) if b>a else None,
            'confidence':min((r.get('confidence') or 0) for r in group) or None,
            'energy_behavior':[r.get('energy_behavior') or r.get('energy_trend') for r in group if r.get('energy_behavior') or r.get('energy_trend')],
            'observed_intervals':[{'start_ms':r['start_ms'],'end_ms':r['end_ms']} for r in group],
            'evidence_refs':refs(group),'uncertainty':['Gaps bounded by nearby music evidence (up to 2s with shared background labels); not proof of the same recording; speech is not a boundary']})
    return output


def broll_regions(rows, layouts, origin_map, events, speech):
    supports=[]
    for row in rows:
        evidence=row.get('combined_evidence') or {}
        if ((evidence.get('speech_ratio') or 0)>.5 and (evidence.get('scene_novelty') or evidence.get('speaker_disappearance') or evidence.get('layout_switch'))) or row.get('origin')=='INSERTED_VISUAL':
            supports.append(deepcopy(row))
    # Origin evidence may extend beyond one sampled scene; only supported inserted intervals qualify.
    supports += [{**o,'origin':'INSERTED_VISUAL'} for o in origin_map if o['origin']=='INSERTED_VISUAL']
    for row in supports:
        # Extend only through the same observed non-speaker layout with continuous speech.
        # A return to the speaker ends the parent, regardless of temporal proximity.
        for layout in layouts:
            if overlaps(row,layout) and layout['layout']=='FULL_VISUAL':
                a,b=layout['start_ms'],layout['end_ms']
                spoken=sum(max(0,min(b,s['end_ms'])-max(a,s['start_ms'])) for s in speech)
                if b>a and spoken/(b-a)>=.6:
                    row['start_ms']=min(row['start_ms'],a);row['end_ms']=max(row['end_ms'],b)
                    row.setdefault('evidence_refs',[]).append(layout['region_id'])
    groups=[]
    for row in sorted(supports,key=lambda r:(r['start_ms'],r['end_ms'])):
        if groups:
            end=max(r['end_ms'] for r in groups[-1]);start=row['start_ms']
            bridge=[l for l in layouts if l['start_ms']<start and l['end_ms']>end]
            # A gap must be covered by an inserted map, not merely close to the next scene.
            covered=any(o['start_ms']<=end and o['end_ms']>=start and o['origin']=='INSERTED_VISUAL' for o in origin_map)
            continuation=(start<=end or (start-end<=1500 and covered))
            if continuation and not any(l['layout']=='FULL_SPEAKER' and l['start_ms']>=end and l['end_ms']<=start for l in bridge):groups[-1].append(row);continue
        groups.append([row])
    result=[]
    for group in groups:
        item=region('BROLL_REGION',group,primary_visual_origin='INSERTED_VISUAL' if all(r.get('origin')=='INSERTED_VISUAL' for r in group) else 'UNKNOWN',
                    uncertainty=['B-roll hypothesis, not a verified source removal or proven asset origin'])
        item['internal_events']=[e for e in events if item['start_ms']<=e['start_ms']<item['end_ms']]
        item['internal_layouts']=[l for l in layouts if overlaps(l,item)]
        item['source_speech_continued']=any(overlaps(item,s) for s in speech)
        result.append(item)
    return result


def fuse(result, origin_map=(), transform_pairs=()):
    duration=result['duration_ms'];tracks=result['timeline']['tracks']
    layouts=layout_regions([r for r in tracks.get('layout',[]) if interval(r,duration)])
    events={}
    for raw in result['motion']['observations']+tracks.get('scene',[]):
        if not interval(raw,duration):continue
        event=taxonomy(raw);events[digest([event['type'],event['start_ms'],event['end_ms']])]=event
    for pair in transform_pairs:
        metrics=pair.get('metrics') or {}
        if pair.get('type') in {'hard_cut','unknown','static'} or not metrics or not interval(pair,duration):continue
        if any(e['event_family']=='EDIT_TRANSITION' and pair['start_ms']<=e['start_ms']<=pair['end_ms'] for e in events.values()):continue
        kind=geometry_motion(metrics.get('scale',1),metrics.get('center_delta',[0,0]),
            inliers=metrics.get('inliers',0),inlier_fraction=metrics.get('inlier_fraction',0),
            rotation=metrics.get('rotation_rad',0),duration_ms=pair['end_ms']-pair['start_ms'])
        if kind=='UNKNOWN':continue
        event=taxonomy({'start_ms':pair['start_ms'],'end_ms':pair['end_ms'],'type':kind,
            'event_id':'geometry_'+digest(pair)[:16],'confidence':pair.get('confidence'),
            'evidence_refs':['cached:transform:'+digest(pair)],'verification_state':'CANDIDATE',
            'uncertainty':['Global transform does not distinguish camera motion from editorial motion']})
        events[digest([kind,pair['start_ms'],pair['end_ms']])]=event
    events=sorted(events.values(),key=lambda r:(r['start_ms'],r['type']))
    for layout in layouts:
        layout['internal_events']=[e for e in events if layout['start_ms']<=e['start_ms']<layout['end_ms']]
    text=caption_tracks([r for r in result['text']['observations'] if interval(r,duration)])
    speech=[s for s in tracks.get('speech',[]) if interval(s,duration)]
    broll=broll_regions(result['broll']['observations'],layouts,origin_map,events,speech)
    source_regions=[]
    for origin in sorted(origin_map,key=lambda r:r['start_ms']):
        if origin['origin']!='SOURCE_VISUAL':continue
        if source_regions and source_regions[-1][-1]['end_ms']==origin['start_ms']:source_regions[-1].append(origin)
        else:source_regions.append([origin])
    source_regions=[region('SOURCE_REGION',group,primary_visual_origin='SOURCE_VISUAL') for group in source_regions]
    operations=deepcopy(result['operations'])
    for op in operations['operations']:
        if op.get('type')=='KEEP_SOURCE':op['visual_children']=[r['region_id'] for r in broll if overlaps(r,op)]
    return {'schema_version':'temporal_fusion_v1','version':VERSION,'reference_id':result['reference_id'],
        'input_sha256':digest(result),'duration_ms':duration,'coverage':deepcopy(result.get('coverage',{})),
        'empty_track_is_verified_absence':False,'layout_regions':layouts,'editing_regions':sorted(broll+source_regions,key=lambda r:(r['start_ms'],r['region_id'])),
        'caption_tracks':[t for t in text if t['role']=='CAPTIONS'],'text_tracks':[t for t in text if t['role']!='CAPTIONS'],
        'music_regions':music_regions(result['audio']['music_regions'],speech),
        'events':events,'source_operations':operations,
        'visual_origin_map':{'schema_version':'visual_origin_map_v1','intervals':list(origin_map)},
        'raw_evidence_ref':{'result_sha256':digest(result),'lookup':'Frozen baseline result; raw prediction identities unchanged'},
        'provenance':{'asr_calls':0,'model_calls':0,'matching_calls':0,'review_migration':'Raw reviews retained; aggregate confirmation never inferred'}}


def review_predictions(result, transform_pairs=()):
    """Stable aggregate IDs: separate review targets, no inherited child approvals."""
    fused=fuse(result,transform_pairs=transform_pairs);groups={'Layout':fused['layout_regions'],'B-roll':[r for r in fused['editing_regions'] if r['region_type']=='BROLL_REGION'],
        'Caption/Text':fused['caption_tracks']+fused['text_tracks'], 'Music':fused['music_regions'],
        'Motion':[e for e in fused['events'] if e['event_family']=='CAMERA_OR_EDITORIAL_MOTION'],
        'SFX':result['audio']['sfx_events'],
        'Source/Edit operations':[o for o in result['operations']['operations'] if o['type'] in {'KEEP_SOURCE','REMOVE_SOURCE','MOVE_SOURCE'}]}
    output=[]
    for modality,rows in groups.items():
        for p in rows:
            key=digest(p)
            output.append({'observation_id':'fused_v1:'+modality+':'+key[:20], 'modality':modality, 'prediction':deepcopy(p),
                'prediction_sha256':key,'prediction_confidence':p.get('confidence'),
                'label':p.get('layout') if modality=='Layout' else p.get('role') or p.get('type') or p.get('region_type') or modality,
                'review_priority':0 if modality in {'Layout','B-roll'} and p.get('uncertainty') else 1 if modality=='B-roll' else 2 if modality=='Caption/Text' else 3 if modality=='Motion' else 4 if modality=='Layout' else 5 if modality=='Source/Edit operations' else 6})
    return output
