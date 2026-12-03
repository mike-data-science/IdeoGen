"""Bounded clipping layouts from cached evidence and explicitly tagged local assets."""
from __future__ import annotations

import copy
import math
import re
from pathlib import Path
from .layout_placement import caption_position, PLACEMENTS

STYLES = {
    'talking_head': {'name': 'Talking Head', 'caption_preset': 'creator'},
    'podcast_dynamic': {'name': 'Podcast Dynamic', 'caption_preset': 'creator'},
    'split_broll': {'name': 'Split B-roll', 'caption_preset': 'creator'},
    'educational': {'name': 'Educational', 'caption_preset': 'documentary'},
}
LAYOUTS = {'full_subject','tight_subject','wide_source','split_top_broll','split_bottom_broll','full_broll'}
REACTIONS = {'laugh','gasp','scream','shout','cheer'}


def source_time(t, ranges):
    for a,b in ranges:
        if t < b-a:return a+t
        t-=b-a
    return ranges[-1][1]


def output_time(t, ranges):
    elapsed=0
    for a,b in ranges:
        if a<=t<b:return elapsed+t-a
        elapsed+=b-a
    return None


def relevant_assets(assets, transcript):
    tokens=set(re.findall(r"[\w]+",transcript.casefold()))
    return [a for a in assets if Path(str(a.get('asset',''))).is_file()
            and a.get('provenance') and any(str(tag).casefold() in tokens for tag in a.get('tags',[]))]


def choose_style(requested, segments, assets, transcript, story):
    if requested not in {'auto',*STYLES}:raise ValueError('Unsupported clipping style')
    if requested!='auto':return requested
    speakers={s.get('speaker') for s in segments if s.get('speaker') is not None}
    if len(speakers)>1:return 'podcast_dynamic'
    if relevant_assets(assets,transcript) and any(u.get('primary_story_role') in {'explanation','claim','proof'} for u in story):return 'educational'
    return 'talking_head'


def dominant_crop(frames, width):
    """Choose a crop from the most sustained horizontal framing."""
    buckets = {}
    for frame in frames:
        x, _, w, h = frame
        bucket = round((x + w / 2) / max(1, width * .1))
        count, representative = buckets.get(bucket, (0, frame))
        if w * h > representative[2] * representative[3]:
            representative = frame
        buckets[bucket] = count + 1, representative
    return max(buckets.values(), key=lambda item: item[0])[1]


def cached_camera(analysis, ranges, width, height, *, style='talking_head', fps=25, beats=(),
                  speaker_change=None, pan_duration_s=.6):
    """Sparse face evidence is used within 1.25s; unknown frames use a center crop."""
    duration=sum(b-a for a,b in ranges)
    portrait_w=min(width,height*9/16);portrait_h=min(height,width*16/9)
    center=[(width-portrait_w)/2,(height-portrait_h)/2,portrait_w,portrait_h]
    observations=[o for o in analysis.get('raw_visual_observations',[]) if any(a-1.25<=o.get('timestamp',-1)<=b+1.25 for a,b in ranges)]
    observations.sort(key=lambda o:o['timestamp'])
    frames=[];last=center;face_frames=0;cuts=[];supported=[]
    shot_cuts=[float(c.get('timestamp_ms',c.get('start_ms',0)))/1000 for c in (analysis.get('source_editing') or {}).get('cuts',[]) if c.get('confidence',0)>=.7]
    pan_step = 1 - math.exp(-3 / max(1, fps * pan_duration_s)) if speaker_change == 'pan' else .12
    for i in range(math.ceil(duration*fps)):
        t=source_time(i/fps,ranges)
        obs=min(observations,key=lambda o:abs(o['timestamp']-t),default=None)
        faces=(obs or {}).get('faces',[]) if obs and abs(obs['timestamp']-t)<=1.25 else []
        faces=[f['bbox'] for f in faces if f.get('confidence',0)>=.8 and {'x','y','width','height'}<=f.get('bbox',{}).keys()]
        target=list(center)
        if len(faces)==1:
            box=faces[0];cx=(box['x']+box['width']/2)*width
            if box['width']*width*1.2<=portrait_w and box['height']*height*1.3<=portrait_h:
                target[0]=max(0,min(width-portrait_w,cx-portrait_w/2));face_frames+=1
                # A 5% beat punch is allowed only if the recorded face still fits.
                pulse=max((max(0,1-abs(i/fps-b)/1.2) for b in beats if b>=2),default=0)
                if speaker_change != 'locked' and style in {'talking_head','podcast_dynamic'} and pulse:
                    factor=1+.05*pulse
                    nw,nh=portrait_w/factor,portrait_h/factor
                    ny=max(0,min(height-nh,(height-nh)/2))
                    nx=max(0,min(width-nw,cx-nw/2))
                    if nx<=box['x']*width-8 and nx+nw>=(box['x']+box['width'])*width+8 and ny<=box['y']*height-8 and ny+nh>=(box['y']+box['height'])*height+8:target=[nx,ny,nw,nh]
        at_cut=any(abs(t-c)<1/fps for c in shot_cuts) or (i and abs(source_time((i-1)/fps,ranges)+1/fps-t)>.1)
        threshold = .05 if speaker_change == 'cut' else .18
        jump = speaker_change != 'pan' and abs(target[0] - last[0]) > width * threshold
        if i and (at_cut or (speaker_change == 'cut' and jump)):
            cuts.append(i)
        current=target if not i or at_cut or jump else [last[k]+(target[k]-last[k])*pan_step for k in range(4)]
        if speaker_change != 'pan' and len(faces)==1 and face_frames and (current[0]>faces[0]['x']*width or current[0]+current[2]<(faces[0]['x']+faces[0]['width'])*width):current=target
        frame=[int(v)//2*2 for v in current];frame[2]=max(2,min(width-frame[0],frame[2]));frame[3]=max(2,min(height-frame[1],frame[3]))
        frames.append(frame);last=current
        if speaker_change == 'locked' and len(faces) == 1 and target != center:
            supported.append(frame)
    if speaker_change == 'locked' and frames:
        fixed = dominant_crop(supported or frames, width)
        frames = [fixed.copy() for _ in frames]
    return {'fps':fps,'frames':frames,'cuts':cuts,'meta':{'method':'cached_faces_v1','face_supported_frames':face_frames,'unknown_strategy':'center_crop','no_models':True,'speaker_change':speaker_change}}


MAX_TOTAL_ZOOM = 1.12


def reaspect_trajectory(trajectory: dict, width: int, height: int, target_ratio: float) -> dict:
    """Adapt each frame of an active-speaker trajectory to a target aspect ratio while preserving speaker center."""
    if not trajectory or not (trajectory.get("frames") or []):
        return trajectory
    out = copy.deepcopy(trajectory)
    frames = []
    base_w = min(float(width), float(height) * target_ratio)
    base_h = min(float(height), base_w / max(0.05, target_ratio))
    orig_portrait_h = float(height)
    for raw in out.get("frames") or []:
        x, y, w, h = map(float, raw[:4])
        cx = x + w / 2.0
        cy = y + h / 2.0
        scale = max(1.0, min(MAX_TOTAL_ZOOM, orig_portrait_h / max(2.0, h)))
        nw = max(2, int(round(base_w / scale)) // 2 * 2)
        nh = max(2, int(round(base_h / scale)) // 2 * 2)
        nx = max(0, min(width - nw, int(round(cx - nw / 2.0)) // 2 * 2))
        ny = max(0, min(height - nh, int(round(cy - nh / 2.0)) // 2 * 2))
        frames.append([nx, ny, nw, nh])
    out["frames"] = frames
    meta = dict(out.get("meta") or {})
    meta["reaspected_ratio"] = round(target_ratio, 4)
    out["meta"] = meta
    return out


def compose_camera_trajectory(
    base_trajectory: dict | None,
    *,
    joins: list[dict] | None = None,
    beats_output_s: list[float] | tuple[float, ...] = (),
    style_zoom_cap: float = 1.05,
    aspect_ratio: float | None = None,
    src_w: int = 1920,
    src_h: int = 1080,
    fallback_ranges: list[tuple[float, float]] | None = None,
    fallback_analysis: dict | None = None,
    style: str = "talking_head",
) -> dict:
    """Single authoritative composable camera transformation pipeline (output-time domain).

    Order of operations:
    1. Base active-speaker trajectory (or cached_camera fallback only if base has no frames).
    2. VisualJoinTreatment continuity adjustments (bounded subtle punch/reframe).
    3. Meaningful beat-punch envelopes (non-compounding max-envelope zoom <= MAX_TOTAL_ZOOM).
    4. Optional aspect-ratio framing adaptation & even-pixel bounds clamping.
    """
    has_frames = bool(base_trajectory and len(base_trajectory.get("frames") or []) > 0)
    if not has_frames:
        ranges = fallback_ranges or [(0.0, 4.0)]
        return cached_camera(fallback_analysis or {}, ranges, src_w, src_h, style=style, beats=beats_output_s)

    traj = copy.deepcopy(base_trajectory)
    if (traj.get("meta") or {}).get("speaker_change") == "locked":
        beats_output_s = ()
        joins = []
    fps = float(traj.get("fps") or 25.0)
    if joins:
        from .visual_join_treatment import apply_treatments
        traj, conflicts = apply_treatments(traj, joins, src_w, src_h)
        traj.setdefault("meta", {})["visual_join_conflicts"] = conflicts

    frames = [list(map(float, f[:4])) for f in (traj.get("frames") or [])]
    if not frames:
        return traj

    ref_w = max(f[2] for f in frames)
    ref_h = max(f[3] for f in frames)
    if aspect_ratio is not None and aspect_ratio > 0:
        ref_w = min(float(src_w), float(src_h) * aspect_ratio)
        ref_h = min(float(src_h), ref_w / aspect_ratio)

    effective_cap = max(1.0, min(MAX_TOTAL_ZOOM, float(style_zoom_cap)))
    composed_frames: list[list[int]] = []
    beat_applied = 0
    for idx, (x, y, w, h) in enumerate(frames):
        t_out = idx / max(fps, 1.0)
        cx = x + w / 2.0
        cy = y + h / 2.0
        existing_zoom = max(1.0, ref_h / max(2.0, h))
        pulse = max((max(0.0, 1.0 - abs(t_out - float(b)) / 1.0) for b in (beats_output_s or ()) if float(b) >= 1.0), default=0.0)
        beat_zoom = 1.0 + (effective_cap - 1.0) * pulse if (style in {"talking_head", "podcast_dynamic"} and pulse > 0) else 1.0
        if beat_zoom > 1.001:
            beat_applied += 1
        total_zoom = min(MAX_TOTAL_ZOOM, max(existing_zoom, beat_zoom))
        nw = max(2, min(src_w, int(round(ref_w / total_zoom)) // 2 * 2))
        nh = max(2, min(src_h, int(round(ref_h / total_zoom)) // 2 * 2))
        nx = max(0, min(src_w - nw, int(round(cx - nw / 2.0)) // 2 * 2))
        ny = max(0, min(src_h - nh, int(round(cy - nh / 2.0)) // 2 * 2))
        composed_frames.append([nx, ny, nw, nh])

    traj["frames"] = composed_frames
    meta = dict(traj.get("meta") or {})
    meta["composed_camera_v3"] = True
    meta["beat_punch_frames"] = beat_applied
    meta["max_total_zoom_cap"] = MAX_TOTAL_ZOOM
    traj["meta"] = meta
    return traj


def build_layout_plan(*, requested, media, ranges, segments, analysis, words, events, assets=(), clip_plan=None, behavior="automatic", allow_broll=True, ai_edit_clip=None):
    if behavior not in {'automatic','speaker','split','broll_full','return_to_speaker'}:raise ValueError('Unsupported layout behavior')
    duration=sum(b-a for a,b in ranges);clip_plan=clip_plan or {}
    kept_segments=[s for s in segments if any(s.get('end',0)>a and s.get('start',0)<b for a,b in ranges)]
    transcript=' '.join(w.text for w in words)
    units=[u for u in (analysis.get('story_semantics') or {}).get('semantic_units',[]) if any(u.get('end_ms',0)/1000>a and u.get('start_ms',0)/1000<b for a,b in ranges)]
    chosen=choose_style(requested,kept_segments,assets,transcript,units)
    fallback=[]
    valid_assets=[a for a in assets if Path(str(a.get('asset',''))).is_file() and a.get('provenance')] if allow_broll and behavior not in {'speaker','return_to_speaker'} else []
    usable=relevant_assets(assets,transcript) if allow_broll and behavior not in {'speaker','return_to_speaker'} else []
    if chosen=='split_broll' and not usable and not valid_assets:
        fallback.append('No related local secondary media; using Talking Head');chosen='talking_head'
    spans=[];primary={'asset':str(media),'source_ranges':[[a,b] for a,b in ranges]}
    def add(a,b,layout,reason,confidence,secondary=None,trigger=None):
        ev={'start_s':round(a,3),'end_s':round(b,3),'layout_id':layout,'primary_media':primary,'secondary_media':secondary,'reason':reason,'confidence':confidence,'semantic_trigger':trigger}
        if isinstance(secondary, dict):
            for k in ('transition_in','transition_out','transition_duration_s','split_ratio','full_bleed'):
                if secondary.get(k) is not None:
                    ev[k]=secondary[k]
        spans.append(ev)
    targeted_assets=[a for a in valid_assets if a.get('target_start_s') is not None and a.get('target_end_s') is not None]
    if targeted_assets:
        for t_asset in targeted_assets:
            a=max(0.5,float(t_asset['target_start_s']))
            b=min(duration-0.5,float(t_asset['target_end_s']))
            if b-a<1.2 or any(a<s['end_s']+0.8 and b>s['start_s']-0.8 for s in spans):continue
            if any(e.get('type') in REACTIONS and e.get('end',0)>a-.3 and e.get('start',0)<b+.3 for e in events):continue
            layout='full_broll' if behavior=='broll_full' else ('split_top_broll' if behavior=='split' else str(t_asset.get('layout') or 'split_top_broll'))
            if layout not in {'split_top_broll','split_bottom_broll','full_broll'}:layout='split_top_broll'
            q_label=(t_asset.get('provenance') or {}).get('query') or layout
            add(a,b,layout,f"Stock B-roll ({q_label})",0.88,copy.deepcopy(t_asset),layout)
            if len(spans)>=3:break
    if chosen=='podcast_dynamic' and behavior=='automatic' and not targeted_assets:
        for obs in analysis.get('raw_visual_observations',[]):
            t=output_time(float(obs.get('timestamp',-1)),ranges)
            if t is not None and len(obs.get('faces') or [])>1 and duration>=4:
                a=max(4,t-.5);b=min(duration-4,a+4)
                if b-a<4:continue
                add(a,b,'wide_source','Recorded multiple faces; preserve shared source context',min(float(f.get('confidence',0)) for f in obs['faces']))
                break
    if ai_edit_clip and allow_broll and behavior not in {'speaker','return_to_speaker'} and not targeted_assets:
        from .edits.timeline import TimeRemap
        remap = TimeRemap(ranges)
        opportunities = list((ai_edit_clip or {}).get("opportunities") or [])
        for cover_req in (ai_edit_clip or {}).get("visual_cover_requirements") or []:
            if not any(op.get("requires_visual_cover") and op.get("start_ms") == cover_req.get("start_ms") for op in opportunities):
                opportunities.insert(0, {
                    "opportunity_id": f"cover_{cover_req.get('cut_id', 'cut')}",
                    "start_ms": cover_req.get("start_ms", 0),
                    "end_ms": cover_req.get("end_ms", 0),
                    "reason": cover_req.get("reason", "executed cut requires visual cover"),
                    "suggested_visual_role": "visual_cover",
                    "requires_visual_cover": True,
                    "confidence": 0.95,
                })
        for op in opportunities:
            if len(spans) >= 2:
                break
            mapped = remap.remap_interval_ms(int(op.get("start_ms") or 0), int(op.get("end_ms") or 0))
            if not mapped:
                continue
            a = max(0.8, mapped[0] / 1000.0)
            b = min(duration - 0.8, max(a + 1.2, mapped[1] / 1000.0))
            if b - a < 1.0 or any(a < s['end_s'] + 1.5 and b > s['start_s'] - 1.5 for s in spans):
                continue
            reason_tokens = set(re.findall(r"[\w]+", str(op.get("reason") or "").casefold()))
            matched_asset = next(
                (asset_item for asset_item in valid_assets if any(str(tag).casefold() in reason_tokens for tag in asset_item.get("tags", []))),
                usable[0] if usable else (valid_assets[0] if (op.get("requires_visual_cover") and valid_assets) else None),
            )
            if matched_asset:
                layout = 'full_broll' if behavior == 'broll_full' or chosen == 'educational' and behavior != 'split' else 'split_top_broll'
                if matched_asset.get('layout') == 'split_bottom_broll' and layout == 'split_top_broll':
                    layout = 'split_bottom_broll'
                add(a, b, layout, f"AI edit plan: {op.get('reason')}", float(op.get('confidence') or 0.8), copy.deepcopy(matched_asset), op.get('suggested_visual_role'))
            elif op.get("requires_visual_cover"):
                fallback.append(f"Visual cover requested at {a:.2f}s-{b:.2f}s ({op.get('reason')}), no matching B-roll asset; fallback to tight_subject")
                add(a, b, 'tight_subject', f"Continuity cover fallback: {op.get('reason')}", float(op.get('confidence') or 0.75), None, 'visual_cover_fallback')
    if usable and not targeted_assets:
        for asset in usable:
            tags={str(t).casefold() for t in asset.get('tags',[])}
            matches=[w for w in words if w.start>=4 and w.start<=duration-8 and w.text.casefold().strip('.,!?;:') in tags]
            for w in matches:
                a=w.start;b=min(duration-4,a+min(6,max(4,duration*.18)))
                if b-a<4 or sum(s['end_s']-s['start_s'] for s in spans)+(b-a)>duration*(.35 if chosen=='educational' else .3) or any(a < s['end_s']+4 and b > s['start_s']-4 for s in spans):continue
                if any(e.get('type') in REACTIONS and e.get('end',0)>a-.5 and e.get('start',0)<b+.5 for e in events):continue
                layout='full_broll' if behavior=='broll_full' or chosen=='educational' and behavior!='split' else 'split_top_broll'
                if asset.get('layout')=='split_bottom_broll' and layout=='split_top_broll':layout='split_bottom_broll'
                add(a,b,layout,'Declared local asset tag matches retained speech',.65,copy.deepcopy(asset),w.text)
                if len(spans)>=2:break
            if len(spans)>=2:break
    spans.sort(key=lambda s:s['start_s']);result=[];cursor=0
    for s in spans:
        if s['start_s']>cursor:addition={'start_s':round(cursor,3),'end_s':s['start_s'],'layout_id':'full_subject','primary_media':primary,'secondary_media':None,'reason':'Speaker remains dominant','confidence':None};result.append(addition)
        result.append(s);cursor=s['end_s']
    if cursor<duration:result.append({'start_s':round(cursor,3),'end_s':round(duration,3),'layout_id':'full_subject','primary_media':primary,'secondary_media':None,'reason':'Return to source speaker','confidence':None})
    beats=[]
    for u in units:
        if u.get('primary_story_role') in {'payoff','reveal','claim'}:
            t=output_time(u['start_ms']/1000,ranges)
            if t is not None and 2<=t<=duration-2 and all(abs(t-v)>=8 for v in beats):beats.append(t)
    for event in result:
        event.update(start_ms=round(event['start_s']*1000),end_ms=round(event['end_s']*1000),layout={'full_subject':'speaker_full','full_broll':'broll_full'}.get(event['layout_id'],'split' if event['layout_id'].startswith('split_') else event['layout_id']),secondary_asset_id=(event.get('secondary_media') or {}).get('asset_id') or (event.get('secondary_media') or {}).get('asset'))
    return {'schema_version':1,'requested_style':requested,'style_id':chosen,'caption_preset_id':STYLES[chosen]['caption_preset'],'events':result,'meaningful_beats_s':beats[:2],'fallback_reasons':fallback,'provenance':{'method':'cached_evidence_layout_v1','model_calls':0}}


def restore_published_layout(previous, ranges, *, job_dir, media):
    """Reuse output-time decisions only when their source mapping still matches."""
    from .edits.timeline import same_source_ranges

    saved = previous.get('layout_plan')
    if not isinstance(saved, dict) or not saved.get('events'):
        return None
    if not same_source_ranges(previous, ranges):
        return None

    from . import config
    from .artifact_paths import creative_asset, project_artifact

    plan = copy.deepcopy(saved)
    for event in plan['events']:
        event['primary_media'] = {**(event.get('primary_media') or {}), 'asset': media}
        if event['layout_id'] not in {'split_top_broll', 'split_bottom_broll', 'full_broll'}:
            continue
        secondary = event.get('secondary_media') or {}
        reference = secondary.get('asset')
        asset = creative_asset(job_dir, reference)
        if asset is None and isinstance(reference, str) and '/pexels_v1/' in reference.replace('\\', '/'):
            asset = project_artifact(config.cache_dir(), reference, preferred_directory='pexels_v1')
        if asset is not None:
            secondary['asset'] = str(asset)
            event['secondary_media'] = secondary
            if event.get('secondary_asset_id') == reference:
                event['secondary_asset_id'] = str(asset)
            continue
        reason = 'Published B-roll file is missing; showing the speaker during this span'
        event.update(layout_id='full_subject', layout='speaker_full', secondary_media=None,
                     secondary_asset_id=None, reason=reason)
        reasons = plan.setdefault('fallback_reasons', [])
        if reason not in reasons:
            reasons.append(reason)
    return plan


def validate_layout_plan(plan,duration):
    cursor=0
    for event in plan['events']:
        a=event.get('start_s') if event.get('start_s') is not None else event.get('start_ms',0)/1000.0
        b=event.get('end_s') if event.get('end_s') is not None else event.get('end_ms',0)/1000.0
        event['start_s']=a; event['end_s']=b
        if event['layout_id'] not in LAYOUTS or not all(math.isfinite(v) for v in [a,b]) or abs(a-cursor)>.002 or b<=a or b>duration+.002:raise ValueError('Invalid or non-contiguous layout timing')
        media=event.get('secondary_media')
        if event['layout_id'] in {'split_top_broll','split_bottom_broll','full_broll'}:
            if not media or not Path(str(media.get('asset',''))).is_file():raise ValueError('Missing secondary media')
            if media.get('kind','image') not in {'image','video'}:raise ValueError('Unsupported local asset kind')
            if not media.get('provenance'):raise ValueError('Secondary media provenance required')
            if media.get('kind')=='video' and (not math.isfinite(float(media.get('source_start_s',0))) or float(media.get('source_start_s',0))<0):raise ValueError('Invalid secondary media source offset')
        cursor=b
    if abs(cursor-duration)>.002:raise ValueError('Layout does not cover output')


def apply_layout_plan(timeline, plan, *, fast=False):
    validate_layout_plan(plan,timeline['duration_ms']/1000)
    config = timeline.get('generation_config_snapshot') or {}
    manual = (config.get('user_overrides') or {}).get('manual_choices') or {}
    explicit_crop = bool(config.get('source_crop') and (
        manual.get('crop') or not (config.get('user_overrides') or {}).get('style_owned_crop')))
    if (config.get('layout') or {}).get('layout_behavior') in {'speaker','return_to_speaker'}:
        plan = copy.deepcopy(plan)
        plan['events'] = [{'start_s':0,'end_s':timeline['duration_ms']/1000,'layout_id':'full_subject',
            'primary_media':timeline['tracks']['video'][0]['source'],'secondary_media':None,
            'reason':'Explicit source crop/frame preserved','confidence':None}]
    elif explicit_crop:
        # Preserve B-roll composition while preventing automatic source reframing.
        plan = copy.deepcopy(plan)
        for event in plan['events']:
            if event['layout_id'] in {'tight_subject', 'wide_source'}:
                event.update(layout_id='full_subject', layout='speaker_full',
                             reason='Explicit source crop/frame preserved')
    if any(manual.get(k) for k in ('caption','font','caption_settings')):
        plan = {**plan,'caption_preset_id':(config.get('captions') or {}).get('preset_id') or plan['caption_preset_id']}
    for e in plan['events']:
        e.update(start_ms=round(e['start_s']*1000),end_ms=round(e['end_s']*1000),layout=e.get('layout') or {'full_subject':'speaker_full','full_broll':'broll_full'}.get(e['layout_id'],'split' if e['layout_id'].startswith('split_') else e['layout_id']))
    timeline['layout_plan']=copy.deepcopy(plan)
    timeline['dynamic_layout_plan']={'schema_version':1,'events':[{k:e.get(k) for k in ('start_ms','end_ms','layout','layout_id','secondary_asset_id','secondary_media','reason','confidence','semantic_trigger','transition_in','transition_out','transition_duration_s','split_ratio','full_bleed')} for e in plan['events']],'provenance':plan.get('provenance')}
    if config.get('source_crop'):
        from .source_crop import crop_pixels
        video=timeline['tracks']['video'][0];source=video['source']
        overrides = config.get('user_overrides') or {}
        is_manual_crop = bool(manual.get('crop') or not overrides.get('style_owned_crop'))
        has_dynamic_traj = len((video.get('camera') or {}).get('frames') or []) > 1
        if source.get('width') and source.get('height'):
            box = crop_pixels(config['source_crop'],source['width'],source['height'],even=True)
            if is_manual_crop or not has_dynamic_traj:
                video['camera']={'fps':25,'frames':[box],'meta':{'method':'explicit_source_crop'}}
            else:
                target_ratio = box[2] / max(2, box[3])
                video['camera'] = reaspect_trajectory(video['camera'], int(source['width']), int(source['height']), target_ratio)
    if fast:
        timeline['render_profile']={'id':'clipping_fast_1080','width':1080,'height':1920}
        timeline['canvas'].update(width=1080,height=1920)
    placement=(config.get('user_overrides') or {}).get('caption_placement')
    if placement and timeline['tracks']['captions']:
        cap=timeline['tracks']['captions'][0]['style']
        viewport=timeline['tracks']['video'][0]['viewport']
        height=cap['size']*1.15*cap['max_lines']/1920
        cap['layout_positions']=[{'start_s':e['start_s'],'end_s':e['end_s'],'position':caption_position(placement,viewport,e['layout_id'],height)} for e in plan['events']]
        cap['position']=caption_position(placement,viewport,height=height)
        cap['position_explicit']=True
        cap['placement_provenance']={'source':'semantic_media_geometry','placement':placement}
    elif timeline['tracks']['captions'] and not (manual.get('caption') or manual.get('caption_settings')):
        splits=[e for e in plan['events'] if e['layout_id'].startswith('split_')]
        if splits:
            cap=timeline['tracks']['captions'][0]['style']
            cap['layout_positions']=[{'start_s':e['start_s'],'end_s':e['end_s'],'position':{'x':.5,'y':.53 if e['layout_id']=='split_top_broll' else .81}} for e in splits]
            cap['background_style']='none';cap['background']=None;cap['background_opacity']=0.0
            cap['stroke_width']=max(3,int(cap.get('stroke_width') or 3))
            cap['shadow']=max(3,int(cap.get('shadow') or 3))
            cap['position_explicit']=True
    from .creative_templates import resolve_template
    from .video_intelligence.style_learning import resolve_learned
    resolved_tl = resolve_learned(resolve_template(timeline))
    template_id = ((timeline.get('generation_config_snapshot') or {}).get('layout') or {}).get('template_id')
    dylan_splits = [e for e in plan['events'] if e.get('split_ratio') and e.get('layout_id') in {'split_top_broll', 'split_bottom_broll'}]
    if (dylan_splits or template_id == 'dylan_dna') and not manual.get('headline'):
        first_split = dylan_splits[0] if dylan_splits else None
        for head in resolved_tl.get('tracks', {}).get('headline') or []:
            if first_split and float(first_split.get('start_s', 0)) <= 0.45:
                # Starts directly in split B-roll (e.g. DfDglUjIoqs): straddle the split seam and disappear at ~3.4s
                seam_y = round(float(first_split['split_ratio']) + 0.038, 4)
                head['position'] = {'x': 0.5, 'y': seam_y}
                head['end_ms'] = min(int(head.get('end_ms') or 3400), 3400, round(float(first_split['end_s']) * 1000))
            elif first_split and float(first_split.get('start_s', 0)) <= 6.0 and first_split.get('layout_id') == 'split_top_broll':
                # Starts in full 9:16 source before curtaining into top split:
                # Keep hook in upper safe zone above head and auto-delete right as split transition begins!
                head['position'] = {'x': 0.5, 'y': 0.16}
                split_start_ms = round(float(first_split['start_s']) * 1000)
                head['end_ms'] = min(3500, max(1800, split_start_ms))
            else:
                # Persistent top headline throughout the video (matches human manual gold reference)
                duration_ms = int(timeline.get('duration_ms') or 30000)
                head['end_ms'] = duration_ms
            t_hook = head.get('style', {}).get('template_hook')
            if isinstance(t_hook, dict):
                t_hook.setdefault('card', True)
                t_hook.setdefault('card_radius', 16)
                t_hook.setdefault('card_padding', 22)
                t_hook.setdefault('card_padding_x', 22)
                t_hook.setdefault('card_padding_y', 14)
                t_hook.setdefault('fill', '#111111')
                t_hook.setdefault('accent', '#111111')
                head['style'].update(fill=t_hook.get('fill', '#111111'), background='#ffffff', stroke=t_hook.get('fill', '#111111'))
        if not (manual.get('caption') or manual.get('caption_settings')):
            for cap_item in resolved_tl.get('tracks', {}).get('captions') or []:
                cap_style = cap_item.get('style') or {}
                cap_style.update(
                    background_style='none',
                    background=None,
                    background_opacity=0.0,
                    stroke_width=max(3, int(cap_style.get('stroke_width') or 3)),
                    shadow=max(3, int(cap_style.get('shadow') or 3)),
                    position={'x': 0.5, 'y': 0.68},
                    position_explicit=True,
                )
                if dylan_splits:
                    cap_style['layout_positions'] = [
                        {
                            'start_s': e['start_s'],
                            'end_s': e['end_s'],
                            'position': {
                                'x': 0.5,
                                'y': (
                                    0.73 if e['layout_id'] == 'split_top_broll'
                                    else (0.36 if e['layout_id'] == 'split_bottom_broll' else 0.68)
                                ),
                            },
                        }
                        for e in plan['events']
                    ]
    return resolved_tl


def conservative_fallback(timeline, reason):
    """Preserve speech, captions and hook; abandon failed optional composition."""
    video = timeline['tracks']['video'][0]
    source = video['source']
    ranges = [(a/1000,b/1000) for a,b in timeline['edit_decisions']['retained_ranges_ms']]
    video['camera'] = cached_camera({}, ranges, int(source.get('width') or 1920), int(source.get('height') or 1080))
    for caption in timeline['tracks']['captions']:
        caption['style'].pop('layout_positions', None)
    plan = timeline['layout_plan']
    plan['style_id'] = 'talking_head'
    plan['fallback_reasons'].append(str(reason)[:500])
    plan['events'] = [{'start_s':0,'end_s':timeline['duration_ms']/1000,'layout_id':'full_subject',
                      'primary_media':{'asset':source['asset']},'secondary_media':None,
                      'reason':'Optional dynamic layout unavailable; conservative subject crop','confidence':None}]
    resolved = apply_layout_plan(timeline, plan)
    if preset_id := timeline.get('caption_preset_override'):
        from .edit_timeline import apply_caption_preset_override
        apply_caption_preset_override(resolved, preset_id)
    return resolved
