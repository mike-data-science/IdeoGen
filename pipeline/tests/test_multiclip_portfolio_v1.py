import copy
import pytest

from ideogen_pipeline.candidates.clip_plan import apply_plans, candidate_pool, ensure_headlines
from ideogen_pipeline.candidates.selection import select_portfolio, deduplicate, resolve_target_clip_count
from ideogen_pipeline.scoring.stage import _selection_v2_output
from ideogen_pipeline.generation_config import validate_config


def five_moments():
    units=[];stories=[];candidates=[]
    topics=['Garden irrigation','Battery chemistry','Cafe pricing','Camera lenses','Piano practice']
    for i,topic in enumerate(topics):
        start=i*110000;uid=f'unit{i}'
        text=f'{topic} produces useful results with this simple method.'
        units.append({'semantic_unit_id':uid,'start_ms':start,'end_ms':start+30000,'transcript':text,'primary_story_role':'payoff'})
        stories.append({'story_id':f'story{i}','semantic_unit_ids':[uid]})
        candidates.append({'candidate_id':f'c{i}','story_id':f'story{i}','semantic_unit_ids':[uid],
             'start_ms':start,'end_ms':start+30000,'start':start/1000,'end':start/1000+30,
             'score':90-i,'quality_bucket':'strong','related_candidates':[],'topic_summary':topic,'source_transcript':text,'provenance':{}})
    selected,_=select_portfolio(candidates,maximum=resolve_target_clip_count(None,600))
    return {'candidates':candidates,'portfolio':copy.deepcopy(selected),'target_clip_count':5,'final_count':len(selected)}, {'semantic_units':units,'story_segments':stories}


def test_ten_minute_five_distinct_moments_survive_one_valid_model_plan():
    selection,story=five_moments();pool=candidate_pool(selection,story)
    plan={'candidate_id':'c0','variant':'conservative','retained_unit_ids':['unit0'],'optional_removal_candidates':[],
        'hook_type':'explanation','hook_text':'Garden irrigation produces useful results','hook_source_basis':'unit0',
        'minimum_context_reason':'Subject is explicit','payoff_reason':'Method explained','titleability':'Clear subject',
        'discussion_potential':'Practical method','confidence':.9}
    apply_plans(selection,story,{'plans':[plan]}, {},pool)
    assert len(selection['portfolio'])==5
    assert len({c['story_id'] for c in selection['portfolio']})==5
    assert selection['clip_plan_validation']['accepted']==1
    assert selection['count_outcome']['fallback_count']==4
    ensure_headlines(selection,story)
    assert len(_selection_v2_output(selection,[])['clips'])==5


def test_actual_duplicates_and_weak_moments_not_used_to_fill_count():
    selection,story=five_moments()
    duplicate=copy.deepcopy(selection['candidates'][0]);duplicate['candidate_id']='duplicate'
    kept,rejected=deduplicate([*selection['candidates'],duplicate])
    assert len(kept)==5 and len(rejected)==1
    selection['candidates']=selection['candidates'][:2]
    selection['portfolio']=selection['portfolio'][:2]
    selection['portfolio'][1]['quality_bucket']='weak'
    # Reuse the grounded plan structure through the same test assembly.
    plan={'candidate_id':'c0','variant':'conservative','retained_unit_ids':['unit0'],'optional_removal_candidates':[],
        'hook_type':'explanation','hook_text':'Garden irrigation produces useful results','hook_source_basis':'unit0',
        'minimum_context_reason':'Explicit subject','payoff_reason':'Method','titleability':'Clear',
        'discussion_potential':'Useful','confidence':.9}
    apply_plans(selection,story,{'plans':[plan]}, {},candidate_pool(selection,story))
    assert len(selection['portfolio'])==1
    assert selection['count_outcome']['shortfall_reason']


@pytest.mark.parametrize('duration,target',[(200,12),(600,12),(1000,12)])
def test_bounded_auto_count(duration,target):
    assert resolve_target_clip_count(None,duration)==target
    assert resolve_target_clip_count(2,duration)==2


@pytest.mark.parametrize('value',[0,13,True,2.5,'5'])
def test_invalid_count_rejected(value):
    with pytest.raises(ValueError):validate_config({'target_clip_count':value})


def test_old_complete_config_without_count_remains_readable():
    from ideogen_pipeline.generation_config import system_default_config
    old=system_default_config();old.pop('target_clip_count')
    validate_config(old,partial=False)


def test_old_one_clip_downstream_caches_are_invalidated():
    from types import SimpleNamespace
    from ideogen_pipeline.scoring.stage import ScoreStage
    from ideogen_pipeline.semantic_compression_stage import SemanticCompressionStage
    from ideogen_pipeline.safe_edit_execution_stage import SafeEditExecutionStage
    from ideogen_pipeline.camera.stage import CameraStage
    from ideogen_pipeline.render.stage import RenderStage
    from ideogen_pipeline.candidates.selection import candidate_signature
    selection,_=five_moments()
    old={'input_candidate_signature':candidate_signature(selection['portfolio'][:1])}
    source={'selection_version':'clip-selection-v2','portfolio':selection['portfolio']}
    assert not ScoreStage().artifacts_ok(SimpleNamespace(prior={'candidates':source}),old)
    assert not SemanticCompressionStage().artifacts_ok(SimpleNamespace(prior={'candidates':source}),old)
    assert not SafeEditExecutionStage().artifacts_ok(SimpleNamespace(prior={'semantic_compression':{'candidates':selection['portfolio']}}),old)
    ctx=SimpleNamespace(prior={'score':{'clips':selection['portfolio']}})
    assert not CameraStage().artifacts_ok(ctx,old)
    assert not RenderStage().artifacts_ok(ctx,old)


def test_cache_validation_receives_resolved_upstream_context(tmp_path,monkeypatch):
    import json
    from ideogen_pipeline import config
    from ideogen_pipeline.jobs import queue
    monkeypatch.setenv('IDEOGEN_HOME',str(tmp_path/'home'))
    job=queue.create_job('file','fixture.mp4',json.dumps(config.Settings().to_json()))
    class Source(queue.Stage):
        name='fixture_source'
        def run(self,ctx):pytest.fail('Cached source reran')
    class Consumer(queue.Stage):
        name='fixture_consumer'
        def artifacts_ok(self,ctx,data):return ctx.prior['fixture_source']['count']==5
        def run(self,ctx):pytest.fail('Valid dependent cache reran')
    queue.write_checkpoint(job,'fixture_source',1,{'count':5})
    queue.write_checkpoint(job,'fixture_consumer',1,{'count':5})
    result=queue.run_stages(job,[Source(),Consumer()],lambda *_:None)
    assert result['fixture_consumer']['count']==5
