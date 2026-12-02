"""Cached-evidence clipping entry point. Never calls ingest, ASR or vision models."""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

from . import config, edit_timeline, generation_config
from .artifact_paths import source_artifact
from .captions import ass
from .clipping_styles import STYLES, apply_layout_plan, build_layout_plan, cached_camera
from .edits.timeline import TimeRemap
from .render import renderer


def load_artifact(job_dir, name):
    path=job_dir/f'{name}.json'
    if not path.is_file():raise ValueError(f'Cached {name} is required; analyze the source separately')
    body=json.loads(path.read_bytes());return body.get('data',body)


def select_cached(job_dir, analysis, curves, plans=None, *, reference_edit_profiles=None, client=None, timing=None):
    t=time.perf_counter()
    timing = timing if timing is not None else {}
    if reference_edit_profiles:
        from .candidates.selection import build_selection
        from .candidates.clip_plan import evaluate_selection
        from .dataset_factory.reference_profiles import editorial_hints
        editorial_hints(reference_edit_profiles)
        selected=build_selection(story_semantics=analysis['story_semantics'],source_editing=analysis.get('source_editing') or {},rms=curves['rms'],grid_sec=curves['grid_sec'],clip_length={'min_seconds':15,'max_seconds':60})
        if not selected or not client:
            raise ValueError('Reference-guided construction requires usable cached semantics and one batch judgment client')
        timing['candidate_discovery_ms']=round((time.perf_counter()-t)*1000,3)
        t=time.perf_counter()
        evaluate_selection(selected,analysis['story_semantics'],client,reference_edit_profiles)
        timing['ranking_ms']=round((time.perf_counter()-t)*1000,3)
        if not selected.get('clip_plan_validation',{}).get('accepted'):
            raise ValueError('Reference-guided plans did not pass semantic continuity guards')
        return selected['portfolio']
    if plans:
        body=json.loads(Path(plans).read_text())
        if body.get('job_id') and body['job_id']!=job_dir.name:raise ValueError('Candidate plans belong to a different source')
        timing.update(candidate_discovery_ms=round((time.perf_counter()-t)*1000,3),ranking_ms=0,candidate_cache='hit')
        return body.get('new_portfolio',body.get('portfolio',body.get('clips',[])))
    for name,key in [('score','clips'),('candidates','portfolio')]:
        if (job_dir/f'{name}.json').is_file():
            candidates=load_artifact(job_dir,name).get(key,[])
            if candidates and all(c.get('clip_plan') for c in candidates):
                timing.update(candidate_discovery_ms=0,ranking_ms=0,candidate_cache='hit')
                return candidates
    from .candidates.selection import build_selection
    from .candidates.clip_plan import ensure_headlines
    selected=build_selection(story_semantics=analysis['story_semantics'],source_editing=analysis.get('source_editing') or {},rms=curves['rms'],grid_sec=curves['grid_sec'],clip_length={'min_seconds':15,'max_seconds':60})
    if not selected:raise ValueError('Cached story evidence has no usable selection')
    timing.update(candidate_discovery_ms=round((time.perf_counter()-t)*1000,3),ranking_ms=0,candidate_cache='miss')
    return ensure_headlines(selected,analysis['story_semantics'])['portfolio']


def construct_timeline(job_dir, candidate, requested, *, assets=(), fast=True, config_override=None):
    timing={};t=time.perf_counter()
    ingest=load_artifact(job_dir,'ingest');diarize=load_artifact(job_dir,'diarize');analysis=load_artifact(job_dir,'source_analysis');curves=load_artifact(job_dir,'curves')
    media = source_artifact(job_dir, ingest.get('media_path'))
    if media is None:
        raise ValueError('Source media is unavailable; acquire it separately')
    probe = ingest['probe']
    start,end=float(candidate['start']),float(candidate['end'])
    plan=candidate.get('clip_plan') or {}
    ranges=[(float(s['source_start']),float(s['source_end'])) for s in plan.get('retained_spans',[])] or [(start,end)]
    if not 0<=start<end<=float(probe['duration_sec']) or any(not start<=a<b<=end for a,b in ranges) or any(a2<b1 for (_,b1),(a2,_) in zip(ranges,ranges[1:])):raise ValueError('Invalid retained source spans')
    remap=TimeRemap(ranges);source_words=[{**w,'speaker':w.get('speaker',s.get('speaker'))} for s in diarize['segments'] for w in s.get('words',[]) if start<=w['start']<end]
    words=[]
    marked=[ass.Word(w['word'],w['start']-start,min(w['end'],end)-start,speaker=w.get('speaker')) for w in source_words]
    ass.mark_emphasis(marked,curves['rms'],float(curves['grid_sec']),clip_start=start,hook_terms=str(plan.get('hook_text') or '').split())
    for w,m in zip(source_words,marked):
        relative=remap.remap_words([w])
        if relative:words.append(ass.Word(w['word'],relative[0]['start'],relative[0]['end'],m.emphasized,w.get('speaker')))
    recorded_events=load_artifact(job_dir,'events').get('timeline',[]) if (job_dir/'events.json').is_file() else []
    events=[]
    for e in recorded_events:
        if e.get('type')=='pause' or remap.to_output((e['start']+e['end'])/2) is None:continue
        events.append({**e,'start':remap.to_output_clamped(max(start,e['start'])),'end':remap.to_output_clamped(min(end,e['end']))})
    timing['cached_evidence_s']=round(time.perf_counter()-t,4);t=time.perf_counter()
    from .clip_styles import PRESETS, apply_clip_style
    cfg=generation_config.merge_config_overrides(generation_config.system_default_config(),config_override or {})
    if (cfg.get('layout') or {}).get('learned_template_id'):
        cfg=apply_clip_style(cfg,int(probe['width']),int(probe['height']))
    if requested in PRESETS:
        cfg.setdefault('layout',{})['clip_style_preset_id']=requested
        cfg=apply_clip_style(cfg,int(probe['width']),int(probe['height']),faces=analysis.get('raw_visual_observations') or (),source_start=start)
    from .creative_templates import TEMPLATES, apply_template
    if requested in TEMPLATES:
        cfg.setdefault('layout',{})['template_id']=requested
    if (cfg.get('layout') or {}).get('template_id'):
        cfg=apply_template(cfg,int(probe['width']),int(probe['height']))
    variant = None
    if requested == 'automatic' or requested in PRESETS:
        from .creative_variants import apply_variant
        cfg.setdefault('layout',{})['clip_style_preset_id']=requested
        cfg,variant=apply_variant(cfg,candidate,int(probe['width']),int(probe['height']),segments=diarize['segments'],analysis=analysis,assets=assets)
    dynamic=(cfg.get('layout') or {}).get('clipping_style','talking_head') if variant or any((cfg.get('layout') or {}).get(k) for k in ('template_id','learned_template_id')) else requested
    layout=build_layout_plan(requested=dynamic,media=media,ranges=ranges,segments=diarize['segments'],analysis=analysis,words=words,events=events,assets=assets,clip_plan=plan, behavior=(cfg.get('layout') or {}).get('layout_behavior','automatic'), allow_broll=(cfg.get('broll') or {}).get('mode')!='off')
    trajectory=cached_camera(analysis,ranges,int(probe['width']),int(probe['height']),style=layout['style_id'],beats=layout['meaningful_beats_s'])
    timing['layout_and_camera_s']=round(time.perf_counter()-t,4);t=time.perf_counter()
    if not any((cfg.get('layout') or {}).get(k) for k in ('template_id','learned_template_id')) and not variant and requested not in PRESETS and not ((cfg.get('user_overrides') or {}).get('manual_choices') or {}).get('caption'):
        cfg['captions']['preset_id']=layout['caption_preset_id']
    layout['caption_preset_id']=cfg['captions']['preset_id']
    timeline=edit_timeline.resolve_timeline(config=cfg,media_path=str(media),clip_start=start,clip_end=end,retained_ranges=ranges,words=words,events=events,trajectory=trajectory,source_job_id=job_dir.name,generation_run_id=None,candidate_id=candidate.get('candidate_id'),clip_plan=plan,face_observations=analysis.get('raw_visual_observations'),source_width=int(probe['width']),source_height=int(probe['height']))
    apply_layout_plan(timeline,layout,fast=fast)
    timing['timeline_s']=round(time.perf_counter()-t,4)
    timing.update(edit_construction_ms=round((timing['cached_evidence_s']+timing['layout_and_camera_s'])*1000,3),timeline_build_ms=round(timing['timeline_s']*1000,3))
    return timeline,words,events,timing


def render_cached(job_dir, candidate, requested, output, *, assets=(), fast=True, config_override=None, selection_timing=None):
    started=time.perf_counter()
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    timeline,words,events,timings=construct_timeline(job_dir,candidate,requested,assets=assets,fast=fast,config_override=config_override)
    t=time.perf_counter()
    def write_documents():
        captions=timeline['tracks']['captions'];heads=timeline['tracks']['headline']
        output.with_suffix('.edit_timeline_v1.json').write_text(json.dumps(timeline,indent=2)+'\n')
        output.with_suffix('.ass').write_text(ass.build_ass(words,events,preset_name=timeline['layout_plan']['caption_preset_id'],style=captions[0]['style'] if captions else None,headline=heads[0] if heads else None))
    write_documents();timings['captions_s']=round(time.perf_counter()-t,4);t=time.perf_counter()
    renderer.render_timeline(timeline,output,output.with_suffix('.ass'),ass.FONTS_DIR)
    write_documents()
    timings['render_s']=round(time.perf_counter()-t,3)
    timings.update(selection_timing or {})
    timings.setdefault('candidate_discovery_ms',0)
    timings.setdefault('ranking_ms',0)
    timings['render_ms']=round(timings['render_s']*1000,3)
    timings['total_ms']=round((time.perf_counter()-started)*1000+timings['candidate_discovery_ms']+timings['ranking_ms'],3)
    check=timeline.get('render_quality') or renderer.verify_output(output,timeline['duration_ms']/1000)
    if not check['ok']:raise RuntimeError('Output failed A/V duration verification')
    result={'path':str(output),'style':timeline['layout_plan']['style_id'],'requested_style':requested,'timings':timings,'verification':check,'layout_events':timeline['layout_plan']['events'],'fallback_reasons':timeline['layout_plan']['fallback_reasons'],'source_job_id':job_dir.name,'source_analysis_calls':0,'cache':{name:'hit' if (job_dir/f'{name}.json').is_file() else 'missing' for name in ('asr','diarize','source_analysis','curves','events')},'no_analysis_or_model_calls':not bool(timings.get('ranking_ms'))}
    output.with_suffix('.report.json').write_text(json.dumps(result,indent=2)+'\n');return result


def main(argv=None):
    parser=argparse.ArgumentParser(description='Clipping Fast Path: use only cached source evidence')
    parser.add_argument('job_id');parser.add_argument('--plans',type=Path);parser.add_argument('--candidate',type=int,default=0)
    from .clip_styles import PRESETS
    from .creative_templates import TEMPLATES
    parser.add_argument('--styles',nargs='+',choices=['auto','automatic',*STYLES,*PRESETS,*TEMPLATES],default=['ideogen_clean']);parser.add_argument('--assets',type=Path)
    parser.add_argument('--approved-reference', action='append', default=[], help='Explicitly approved Dataset short ID (up to three)')
    parser.add_argument('--registry',type=Path,default=Path(__file__).resolve().parents[2]/'data/dataset_registry/ideogen_dataset')
    parser.add_argument('--output-dir',type=Path,required=True);parser.add_argument('--quality',choices=['fast','legacy'],default='fast')
    args=parser.parse_args(argv);job=config.home_dir()/'jobs'/args.job_id
    if job.name!=args.job_id or not job.is_dir():raise ValueError('Unknown cached source job')
    protected=list(job.glob('*.json'));before={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in protected}
    profiles=None;client=None;selection_timing={}
    if args.approved_reference:
        from .dataset_factory.registry import DatasetRegistry
        from .dataset_factory.reference_profiles import reference_edit_profiles
        from .scoring.llm import make_client
        available={p['short_id']:p for p in reference_edit_profiles(DatasetRegistry(args.registry))}
        if len(args.approved_reference)>3 or any(sid not in available for sid in args.approved_reference):
            raise ValueError('Reference is unapproved or has no recorded mapping')
        profiles=[available[sid] for sid in args.approved_reference]
        client=make_client('ollama',ollama_num_predict=4096,ollama_num_ctx=16384)
    t=time.perf_counter();candidates=select_cached(job,load_artifact(job,'source_analysis'),load_artifact(job,'curves'),args.plans,reference_edit_profiles=profiles,client=client,timing=selection_timing)
    if not 0<=args.candidate<len(candidates):raise ValueError('Candidate index unavailable')
    selection_s=round(time.perf_counter()-t,4);assets=json.loads(args.assets.read_text()) if args.assets else []
    for style in args.styles:
        result=render_cached(job,candidates[args.candidate],style,args.output_dir/f'clip_{style}.mp4',assets=assets,fast=args.quality=='fast',selection_timing=selection_timing);result['selection_s']=selection_s;(args.output_dir/f'clip_{style}.report.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
    assert before=={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in protected},'Cached artifacts changed'
    return 0

if __name__=='__main__':raise SystemExit(main())
