import copy

import pytest

from ideogen_pipeline.edit_integrity import assess_retained_support
from ideogen_pipeline.candidates.moment_refinement import refine_moment
from test_retention_edit_production_v1 import segments


def kinds(result): return {x['kind'] for x in result['issues']}


def test_token2049_compound_quantity_cannot_lose_its_coefficient():
    words = segments('The service was popular.', 'And you picked up five hundred',
                     'yeah, thousand in the eighteen months preceding that.', 'Growth continued.')
    check = assess_retained_support({},[[0,5],[10,20]],words,{})
    assert 'compound_quantity_fragmented' in kinds(check)
    assert 'compound_quantity_fragmented' not in kinds(assess_retained_support({},[[0,20]],words,{}))


def test_normalized_asr_quantity_is_not_a_spoken_boundary_certificate():
    words=segments('The service was popular.', 'And you picked up 500,000 in that',
                   '18 months preceding that.', 'The discussion continued.')
    result=assess_retained_support({},[[0,5],[10,20]],words,{})
    assert 'normalized_numeric_deletion_requires_alignment_review' in kinds(result)


def test_complete_quantity_removal_and_separate_numbers_are_not_fragments():
    words = segments('The company expanded.', 'We hired twenty five people.',
                     'Customers stayed satisfied.', 'We opened three offices.')
    assert 'compound_quantity_fragmented' not in kinds(assess_retained_support({},[[0,5],[10,20]],words,{}))


def test_currency_unit_closes_a_quantity_and_hyphenated_numbers_are_preserved():
    words=segments('We discussed costs.', 'Twenty five dollars.', 'Thirty people attended.', 'That was enough.')
    assert 'compound_quantity_fragmented' not in kinds(assess_retained_support({},[[0,5],[10,20]],words,{}))
    words=segments('We discussed visitors.', 'Twenty-five', 'thousand people attended.', 'The event finished.')
    assert 'compound_quantity_fragmented' in kinds(assess_retained_support({},[[0,5],[10,20]],words,{}))


def test_teofimo_join_requires_review_of_its_antecedent():
    words = segments('Do you think you are a different animal in the ring?',
                     'I needed that in that moment in time.',
                     "Let's just say, yeah man, it hits differently.", 'We trained harder.')
    assert 'new_join_requires_antecedent_review' in kinds(assess_retained_support({},[[0,5],[10,20]],words,{}))


@pytest.mark.parametrize('opening',['So we changed direction.', 'Which made us leave.', 'Then the business closed.'])
def test_additional_connective_joins_are_held(opening):
    words=segments('We started a company.', 'A necessary event happened.',opening)
    assert 'new_join_requires_causal_review' in kinds(assess_retained_support({},[[0,5],[10,15]],words,{}))


def test_missing_explicit_protections_fall_back_to_semantic_endpoints():
    units={'semantic_units':[{'semantic_unit_id':str(i),'start_ms':i*5000,'end_ms':(i+1)*5000} for i in range(3)]}
    result=assess_retained_support({'start':0,'end':15},[[0,10]],segments('Start here.','A middle fact.','The final outcome.'),units)
    assert result['protection_basis']=='candidate_endpoint_units'
    assert 'protected_source_support_removed' in kinds(result)


def fixture():
    units=[{'semantic_unit_id':str(i),'start_ms':i*5000,'end_ms':(i+1)*5000,'primary_story_role':'claim','transcript':text}
           for i,text in enumerate(['We launched a new service.', 'We hired twenty five people.',
                                   'Revenue covered all operating costs.', 'A different topic begins.'])]
    candidate={'candidate_id':'c','story_id':'s','start':0,'end':10,'start_ms':0,'end_ms':10000,
               'semantic_unit_ids':['0','1'],'duration_contract':{'max_duration_ms':20000}}
    sem={'semantic_units':units,'story_segments':[{'story_id':'s','semantic_unit_ids':['0','1','2','3']}]}
    class Client:
        def generate_json(self,prompt,schema):
            if 'relations' in schema['properties']:
                assert 'CURRENT ANSWER' in prompt
                return {'relations':{'2':'same_answer_outcome','3':'new_topic'}}
            return {'thesis':'Revenue covered all operating costs.',
                    'thesis_basis_unit_id':'2','spine_unit_ids':['0','2'],'digression_unit_ids':[]}
        def generation_metadata(self): return {'model':'fixture'}
    return candidate,sem,Client()


def test_automatic_thesis_is_grounded_and_ending_extension_preserves_all_speech():
    c,sem,client=fixture();before=copy.deepcopy(c)
    result,trace=refine_moment(c,sem,client,include_thesis=True)
    assert c==before
    assert result['end']==15 and result['semantic_unit_ids']==['0','1','2']
    assert result['editorial_thesis']['basis_unit_id']=='2' and result['editorial_thesis']['origin']=='automatic_source_moment'
    assert trace['thesis_status']=='source_grounded_unreviewed'


def test_refinement_rejects_shortening_and_never_crosses_topic_or_duration_limit():
    c,sem,client=fixture()
    c['next_topic_boundary_ms']=10000
    class Bad:
        def generate_json(self,prompt,schema):
            raise AssertionError('No allowed continuation: no model call needed')
        def generation_metadata(self): return {}
    result,trace=refine_moment(c,sem,Bad())
    assert result['end']==10 and trace['calls']==0
    c.pop('next_topic_boundary_ms')
    class Missing(Bad):
        def generate_json(self,prompt,schema): return {'relations':{'2':'same_answer_outcome'}}
    with pytest.raises(ValueError,match='continuation relations'): refine_moment(c,sem,Missing())


def test_automatic_filler_thesis_abstains_without_discarding_valid_ending():
    c,sem,client=fixture()
    sem['semantic_units'][1]['transcript']="Well yeah I mean it just hits differently."
    class Filler:
        def generate_json(self,prompt,schema):
            if 'relations' in schema['properties']: return {'relations':{'2':'same_answer_outcome','3':'new_topic'}}
            return {'thesis':sem['semantic_units'][1]['transcript'],
                    'thesis_basis_unit_id':'1','spine_unit_ids':['1'],'digression_unit_ids':[]}
        def generation_metadata(self): return {}
    result,trace=refine_moment(c,sem,Filler(),include_thesis=True)
    assert result['end']==15 and 'editorial_thesis' not in result
    assert trace['thesis_status']=='rejected'


def test_short_numeric_claim_is_substantive():
    c,sem,client=fixture()
    sem['semantic_units'][2]['transcript']='It costs $8.'
    class Numeric:
        def generate_json(self,prompt,schema):
            if 'relations' in schema['properties']: return {'relations':{'2':'same_answer_outcome','3':'new_topic'}}
            return {'thesis':'It costs $8.','thesis_basis_unit_id':'2','spine_unit_ids':['2'],'digression_unit_ids':[]}
        def generation_metadata(self): return {}
    result,trace=refine_moment(c,sem,Numeric(),include_thesis=True)
    assert result['editorial_thesis']['thesis']=='It costs $8.'


def test_prevalidated_boundary_options_preserve_protected_units_and_decode():
    import json
    from test_clip_plan_v2 import fixture as selection_fixture
    from ideogen_pipeline.candidates.clip_plan import evaluate_selection
    selection,sem,plan=selection_fixture()
    class Client:
        model=backend='fixture'
        def generate_json(self,prompt,schema):
            supplied=json.loads(prompt.split('CACHED CANDIDATES:\n')[1])
            first=supplied[0];option=first['boundary_options'][0]
            positions={u['id']:i for i,u in enumerate(first['units'])}
            a,b=positions[option['unit_ids'][0]],positions[option['unit_ids'][-1]]
            assert all(a<=i<=b for i,u in enumerate(first['units']) if u['protected'])
            assert option['duration_s']*1000 >= ((first.get('duration_limits') or {}).get('min_duration_ms') or 10000)
            return {'plans':[{**plan,'candidate_id':first['candidate_id'],'boundary_option_id':option['id']}]}
        def generation_metadata(self): return {}
    evaluate_selection(selection,sem,Client())
    assert selection['clip_plan_validation']['accepted']==1
    assert not selection['portfolio'][0]['clip_plan']['optional_removal_candidates']


def test_model_approval_cannot_displace_a_stronger_source_moment():
    from test_clip_plan_v2 import fixture as selection_fixture
    from ideogen_pipeline.candidates.clip_plan import apply_plans,candidate_pool
    selection,sem,plan=selection_fixture()
    weaker=copy.deepcopy(selection['candidates'][0])
    weaker.update(candidate_id='weaker',story_id='other',score=.5,start=50,end=90,start_ms=50000,end_ms=90000,
                  semantic_unit_ids=['v0','v1','v2','v3'],hook_unit_id='v0',setup_context_unit_ids=['v1'],payoff_reveal_unit_ids=['v3'])
    original_units=copy.deepcopy(sem['semantic_units'])
    sem['semantic_units'] += [{**u,'semantic_unit_id':f'v{i}','start_ms':u['start_ms']+50000,'end_ms':u['end_ms']+50000} for i,u in enumerate(original_units)]
    sem['story_segments'].append({'story_id':'other','semantic_unit_ids':weaker['semantic_unit_ids']})
    selection['candidates'].append(weaker);selection['target_clip_count']=1
    plan.update(candidate_id='weaker',retained_unit_ids=['v0','v1','v3'],optional_removal_candidates=[])
    apply_plans(selection,sem,{'plans':[plan]},{'source':'test'},candidate_pool(selection,sem))
    assert selection['clip_plan_validation']['accepted']==1
    assert selection['portfolio'][0]['candidate_id']=='c1'


def test_optional_keep_label_is_not_counted_as_a_removal_proposal():
    from ideogen_pipeline.retention_semantic_decision import legacy_decision
    d={'unit_id':'u0','editorial_value':'optional','dependency':'none','semantic_role':'setup',
       'removal_confidence':0,'depends_on':[],'reason':'Optional information; KEEP'}
    analysis={'units':[d],'provenance':{'response_contract':'comparative_categories_v2_1'}}
    assert legacy_decision(analysis)['units'][0]['action']=='keep'
    d.update(editorial_value='removable',removal_confidence=.95,reason='Explicit supported removal')
    assert legacy_decision(analysis)['units'][0]['action']=='remove'
