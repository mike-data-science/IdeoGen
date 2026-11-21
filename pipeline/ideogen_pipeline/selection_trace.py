"""Incremental audit of the production candidate-to-render funnel."""
import json,time
from pathlib import Path
from .jobs.queue import _atomic_write_json


def update(job_dir,stage,data):
    path=Path(job_dir)/'selection_trace.json'
    trace=json.loads(path.read_text()) if path.exists() else {'schema_version':1,'source_duration_s':None,**{key:None for key in ('discovered','constructed','valid_duration','quality_passed','ranked','after_overlap','after_dedupe','after_diversity','after_safety_cap','sent_to_render','rendered_successfully','persisted')},'rejections':{k:0 for k in ('quality','duration','overlap','duplicate','continuity','other')},'final_candidates':[],'milestones':{}}
    now=time.time()
    trace['milestones'].setdefault(stage,now)
    if stage=='clipping_evidence':
        story=data.get('story_semantics') or {}
        trace['semantic_unit_count']=len(story.get('semantic_units') or [])
        trace['story_count']=len(story.get('story_segments') or [])
    if stage=='ingest':trace['source_duration_s']=(data.get('probe') or {}).get('duration_sec')
    if stage=='candidates':
        counts=data.get('selection_counts') or {}
        trace.update(discovered=data.get('broad_candidate_count',data.get('count')),constructed=data.get('broad_candidate_count',data.get('count')),valid_duration=data.get('duration_valid_count'),quality_passed=data.get('quality_passed_count'),ranked=counts.get('ranked'),after_overlap=data.get('post_dedupe_count'),after_dedupe=data.get('post_dedupe_count'),after_diversity=data.get('post_dedupe_count',0)-counts.get('diversity_removed',0),after_safety_cap=data.get('portfolio_before_edit_count',len(data.get('portfolio') or [])))
        trace['rejections'].update(duration=data.get('duration_rejected_count') or 0,duplicate=counts.get('dedupe_removed',0),quality=max(0,(data.get('duration_valid_count') or 0)-(data.get('quality_passed_count') or 0)),other=counts.get('safety_cap_removed',0)+counts.get('diversity_removed',0))
        trace['edit_validation']=data.get('clip_plan_validation')
        trace['ranking_diagnostics']=data.get('ranking_diagnostics')
        trace['after_edit_construction']=len(data.get('portfolio') or data.get('candidates') or [])
        trace['combined_overlap_dedupe']=True
    if stage=='score':
        trace['final_candidates']=[{'candidate_id':c.get('candidate_id'),'selected_at':trace['milestones']['score'],'source_start_s':c['start'],'source_end_s':c['end']} for c in data.get('clips') or []]
        trace['final_selected']=len(trace['final_candidates'])
    if stage in {'render_start','render','render_progress'}:
        if stage=='render_start':
            trace['sent_to_render']=data.get('output_variant_count',len(data.get('clips') or []))
            trace['selected_moments_to_render']=len(data.get('clips') or [])
            trace['rendered_successfully']=trace['persisted']=0
        else:
            valid=[o for o in data.get('outputs') or [] if Path(o['path']).is_file()]
            trace['rendered_successfully']=len(valid)
            trace['persisted']=len(valid)
            trace['render_outputs']=valid
            if valid:trace['milestones'].setdefault('first_rendered_clip',now)
    trace['updated_at']=now
    _atomic_write_json(path,trace)
