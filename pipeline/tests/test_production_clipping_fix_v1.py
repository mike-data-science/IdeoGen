import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from ideogen_pipeline.candidates.selection import select_portfolio,resolve_target_clip_count,duration_contract
from ideogen_pipeline.scoring.stage import _selection_v2_output
from ideogen_pipeline.selection_trace import update
from ideogen_pipeline import clip_styles


@pytest.mark.parametrize('available,expected',[(4,4),(7,7),(12,12),(19,12),(3,3)])
def test_automatic_returns_all_qualified_independent_moments_until_safety_cap(available,expected):
    candidates=[{'candidate_id':str(i),'story_id':str(i),'start_ms':i*30000,'end_ms':i*30000+20000,'start':i*30,'end':i*30+20,'score':.9,'quality_bucket':'strong','features':{},'evidence':{}} for i in range(available)]
    selected,_=select_portfolio(candidates,maximum=resolve_target_clip_count(None,1301),min_duration_ms=duration_contract()['min_duration_ms'])
    assert len(selected)==expected
    score=_selection_v2_output({'portfolio':selected},[])
    assert len(score['clips'])==expected
    for style_id in clip_styles.PRESETS:
        cfg=clip_styles.apply_clip_style({'layout':{'clip_style_preset_id':style_id}},1920,1080)
        assert resolve_target_clip_count(cfg.get('target_clip_count'),1301)==12


def test_tiny_high_scores_cannot_exhaust_portfolio_before_edit_minimum():
    tiny=[{'candidate_id':'tiny','story_id':'tiny','start_ms':0,'end_ms':1500,'score':1,'quality_bucket':'exceptional'}]
    valid=[{'candidate_id':str(i),'story_id':str(i),'start_ms':i*30000+20000,'end_ms':i*30000+45000,'score':.8,'quality_bucket':'strong'} for i in range(7)]
    selected,rejected=select_portfolio(tiny+valid,maximum=12,min_duration_ms=duration_contract()['min_duration_ms'])
    assert len(selected)==7 and rejected[0]['rejection_reason']=='below_configured_minimum_duration'


def test_trace_counts_verified_persisted_outputs_and_ui_projection(tmp_path):
    from backend.studio_jobs import list_project_jobs
    update(tmp_path,'ingest',{'probe':{'duration_sec':1301}})
    update(tmp_path,'candidates',{'broad_candidate_count':19,'duration_valid_count':16,'duration_rejected_count':3,'quality_passed_count':15,'post_dedupe_count':14,'portfolio_before_edit_count':12,'portfolio':[{}]*12,'selection_counts':{'ranked':19,'dedupe_removed':2,'safety_cap_removed':2,'diversity_removed':0}})
    clips=[{'candidate_id':str(i),'start':i*30,'end':i*30+20} for i in range(7)]
    update(tmp_path,'score',{'clips':clips})
    update(tmp_path,'render_start',{'clips':clips})
    outputs=[]
    for i in range(7):
        media=tmp_path/f'clip_{i}.mp4';media.write_bytes(b'fixture'*20)
        outputs.append({'clip':i,'path':str(media)})
        (tmp_path/'render.json').write_text(json.dumps({'data':{'outputs':outputs}}))
        update(tmp_path,'render_progress',{'outputs':outputs})
        trace=json.loads((tmp_path/'selection_trace.json').read_text())
        assert trace['rendered_successfully']==trace['persisted']==i+1
    trace=json.loads((tmp_path/'selection_trace.json').read_text())
    assert trace['discovered']==19 and trace['valid_duration']==16 and trace['rejections']['duration']==3
    assert trace['sent_to_render']==7 and len(trace['final_candidates'])==7
    job=SimpleNamespace(id='fixture',dir=tmp_path,source='fixture',source_type='file',source_provenance_json=None,title='Fixture',status='done',job_mode='clipping',created_at=0,error=None,campaign_dir=None)
    assert list_project_jobs([job])[0]['clip_count']==7


def test_fast_clipping_dependencies_keep_deep_analysis_after_render():
    from ideogen_pipeline.cli import _stages
    stages=[s.name for s in _stages()]
    assert stages.index('clipping_evidence')<stages.index('candidates')<stages.index('render')<stages.index('source_analysis')
    assert resolve_target_clip_count(None,100)==resolve_target_clip_count(None,1301)==12


def test_transcript_evidence_does_not_call_models():
    from ideogen_pipeline.clipping_evidence import ClippingEvidenceStage
    ctx=SimpleNamespace(prior={'ingest':{'probe':{'duration_sec':20}},'asr':{'segments':[{'start':0,'end':20,'text':'The laptop produces forty percent faster results. This is the final answer.','words':[]}]}})
    data=ClippingEvidenceStage().run(ctx)
    assert data['story_semantics']['semantic_units']
    assert data['story_semantics']['provenance']['llm_call_count']==0
    assert data['source_editing']['status']=='unavailable'
