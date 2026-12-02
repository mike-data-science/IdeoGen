import copy
import pytest

from ideogen_pipeline.candidates.clip_plan import apply_plans, candidate_pool, evaluate_selection
from ideogen_pipeline.semantic_compression import build_plan
from ideogen_pipeline.edit_timeline import resolve_timeline
from ideogen_pipeline.generation_config import system_default_config


def fixture():
    units = [dict(semantic_unit_id=f'u{i}', start_ms=i*10000, end_ms=(i+1)*10000,
                  transcript=text, primary_story_role=role) for i,(text,role) in enumerate([
        ('Why did this startup fail?', 'hook'), ('They spent too much on ads.', 'context'),
        ('Well, I repeat that again.', 'reaction'), ('The business ran out of cash.', 'payoff')])]
    candidate=dict(candidate_id='c1',story_id='s1',semantic_unit_ids=['u0','u1','u2','u3'],
        start_ms=0,end_ms=40000,start=0,end=40,hook_unit_id='u0',setup_context_unit_ids=['u1'],
        payoff_reveal_unit_ids=['u3'],score=.9,quality_bucket='strong',provenance={})
    selection=dict(candidates=[candidate],portfolio=[copy.deepcopy(candidate)],provenance={},final_count=1)
    story=dict(semantic_units=units,story_segments=[dict(story_id='s1',semantic_unit_ids=['u0','u1','u2','u3'])])
    plan=dict(candidate_id='c1',variant='retention_optimized',retained_unit_ids=['u0','u1','u3'],
        optional_removal_candidates=[dict(semantic_unit_id='u2',reason='Optional repeated reaction',confidence=.95)],
        hook_type='question',hook_text='Why this startup ran out of cash',hook_source_basis='The business ran out of cash.',
        minimum_context_reason='Ad spending explains cause.',payoff_reason='Failure is explained.',
        titleability='Specific consequence',discussion_potential='Spending decisions',confidence=.9)
    return selection,story,plan


def apply(selection,story,plan):
    return apply_plans(selection,story,{'plans':[plan]},dict(prompt_version='test',model='fixture'),candidate_pool(selection,story))


def test_source_times_and_optional_omissions_grounded():
    selection,story,plan=fixture();result=apply(selection,story,plan)
    c=result['portfolio'][0]
    assert c['clip_plan']['retained_spans']==[dict(source_start=0,source_end=20),dict(source_start=30,source_end=40)]
    assert c['clip_plan']['planned_duration_s']==30
    assert c['score']==.9  # model judgment never rewrites measured/rule features
    assert c['candidate_id']=='c1-retention_optimized'


@pytest.mark.parametrize('change', ['unknown_unit','protected_omission','trim_setup','unsupported_number','invented_quote','nan','conservative_omission'])
def test_unsafe_model_outputs_keep_original(change):
    selection,story,plan=fixture()
    if change=='unknown_unit':plan['retained_unit_ids']=['imaginary']
    if change=='protected_omission':plan['optional_removal_candidates'][0]['semantic_unit_id']='u1'
    if change=='trim_setup':plan['retained_unit_ids']=['u2','u3']
    if change=='unsupported_number':plan['hook_text']='The startup lost 500 million dollars'
    if change=='invented_quote':plan['hook_source_basis']='This quote does not exist.'
    if change=='nan':plan['confidence']=float('nan')
    if change=='conservative_omission':plan['variant']='conservative'
    result=apply(selection,story,plan)
    assert result['clip_plan_validation']['accepted']==0
    assert result['portfolio'][0]['candidate_id']=='c1'


def test_batch_call_once_variants_bounded():
    selection,story,plan=fixture()
    class Client:
        model='fixture';backend='fixture';calls=0
        def generate_json(self,prompt,schema):
            self.calls+=1
            assert 'spent too much' in prompt and 'causal context' in prompt
            return {'plans':[plan]*10}
        def generation_metadata(self):return {'call_count':self.calls}
    client=Client();evaluate_selection(selection,story,client)
    assert client.calls==1 and len(selection['portfolio'])==1


def test_story_unit_ids_only_still_protect_context():
    selection,story,plan=fixture();apply(selection,story,plan)
    result=build_plan(candidates=selection['portfolio'],segments=[],story_semantics=story)
    assert {r['semantic_unit_id'] for r in result['candidates'][0]['protected_ranges']} >= {'u0','u1','u3'}
    conservative=copy.deepcopy(selection['portfolio'][0]);conservative['clip_plan']['variant']='conservative'
    kept=build_plan(candidates=[conservative],segments=[],story_semantics=story)['candidates'][0]
    assert kept['removed_ranges']==[] and kept['retained_ranges']==[{'start_ms':0,'end_ms':40000}]


def test_persistent_generated_headline_manual_override_and_off():
    selection,story,plan=fixture();apply(selection,story,plan);c=selection['portfolio'][0]
    config=system_default_config()
    kwargs=dict(media_path='fixture.mp4',clip_start=0,clip_end=40,retained_ranges=[(0,20),(30,40)],
        words=[],events=[],trajectory={},source_job_id='fixture',generation_run_id=None,candidate_id=c['candidate_id'],clip_plan=c['clip_plan'])
    head=resolve_timeline(config=config,**kwargs)['tracks']['headline'][0]
    assert head['text']==plan['hook_text'] and head['end_ms']==30000
    assert head['provenance']['source']=='generated_from_clip_plan'
    assert 0<=head['position']['x']<=1 and 0<=head['position']['y']<=1
    config['title_hook'].update(mode='manual',manual_text='My chosen title')
    assert resolve_timeline(config=config,**kwargs)['tracks']['headline'][0]['text']=='My chosen title'
    config['title_hook']['enabled']=False
    assert resolve_timeline(config=config,**kwargs)['tracks']['headline']==[]
    config['title_hook'].update(enabled=True,mode='none',manual_text='Previously entered')
    assert resolve_timeline(config=config,**kwargs)['tracks']['headline']==[]


def test_recorded_unit_id_basis_resolves_to_quote():
    selection,story,plan=fixture();plan['hook_source_basis']='u3'
    result=apply(selection,story,plan)
    assert result['portfolio'][0]['clip_plan']['hook_source_basis']=='The business ran out of cash.'
    assert result['portfolio'][0]['hook_basis_unit_ids']==['u3']


def test_provider_fallback_has_grounded_title_not_fake_confidence():
    from ideogen_pipeline.candidates.clip_plan import ensure_headlines
    selection,story,_=fixture();ensure_headlines(selection,story)
    plan=selection['portfolio'][0]['clip_plan']
    assert plan['hook_text']=='Why did this startup fail?'
    assert plan['confidence'] is None and plan['provenance']['model'] is None


def test_candidate_seed_receives_full_short_story_context():
    selection,story,_=fixture()
    c=selection['candidates'][0];c.update(start_ms=30000,end_ms=40000,semantic_unit_ids=['u3'])
    before=copy.deepcopy(selection)
    pool=candidate_pool(selection,story)
    assert len(pool[0]['units'])==4
    assert selection==before  # Prompt context must never rewrite scored source evidence.
