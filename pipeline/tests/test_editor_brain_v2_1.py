"""Comparative calibration; same guards and one semantic call."""
import copy
import json
from pathlib import Path

import pytest

from ideogen_pipeline.retention_semantic_decision import evaluate, source_units, decode_categories, normalize_analysis, CATEGORIES, VERSION
from ideogen_pipeline.retention_edit_production import plan_candidate
from ideogen_pipeline.semantic_information_gain import information_gain
from test_retention_edit_production_v1 import segments


def response(*, core=(), optional=(), redundant=(), reaction=(), transition=(), uncertain=(), removals=(), dependencies=(), opening='u0',payoff='u2'):
    categories={k:[] for k in CATEGORIES}
    categories.update(required_core=list(core),useful_optional=list(optional),redundant=list(redundant),reaction=list(reaction),transition=list(transition),uncertain=list(uncertain))
    return {'opening_unit_id':opening,'payoff_unit_id':payoff,'categories':categories,
        'removals':[{'unit_id':u,'surviving_unit_ids':list(p)} for u,p in removals],'dependencies':list(dependencies)}


def run(tmp_path,segs,r,semantics=None):
    c={'candidate_id':'fixture','start':0,'end':segs[-1]['end']};before=copy.deepcopy(r)
    class Client:
        model=backend='fixture';calls=0
        def generate_json(self,prompt,schema):
            self.calls+=1
            assert 'COMPARATIVELY' in prompt and 'advisory_information_gain' in prompt
            assert 'units' not in schema['properties']
            return r
    client=Client();a=evaluate([c],segs,client,semantics=semantics)[c['candidate_id']]
    path=tmp_path/'asr.json';path.write_text(json.dumps({'data':{'segments':segs}}))
    p=plan_candidate(c,segments=segs,semantics=semantics or {},source_id='source',media='none.mp4',asr=path,directory=tmp_path/'plan',semantic_decision=a)
    assert client.calls==1 and r==before and p['raw_selected_candidate']==c
    return p,json.loads(Path(p['editor_brain_artifacts']['edit_variants_v2']).read_text())['variants']


def test_repeated_unit_can_be_redundant_and_tight_differs(tmp_path):
    s=segments('I built a company with ten million dollars in sales.','I built a company.','We kept customers and grew revenue.')
    p,v=run(tmp_path,s,response(core=['u0','u2'],redundant=['u1'],removals=[('u1',['u0'])]))
    assert [x['duration_s'] for x in v]==[15,10,10] and p['selected_variant']=='tight'
    assert v[0]['spans']==[[0,15]]


def test_new_profitability_is_not_redundancy_and_gain_is_advisory(tmp_path):
    s=segments('We grew to 300 million visits.','We became profitable.','We retained our customers.')
    c={'start':0,'end':15};e=information_gain(source_units(c,s))
    assert e[1]['comparisons'][0]['new_content_terms'] and not e[1]['comparisons'][0]['verified_duplicate_setup']
    p,v=run(tmp_path,s,response(core=['u0','u2'],redundant=['u1'],removals=[('u1',['u0'])]))
    assert all(x['spans']==[[0,15]] for x in v) and not p['semantic_removals']
    assert any(x['rejection_stage']=='source_support_unverified' for x in p['semantic_proposal_audit'])


def test_omitted_reaction_can_be_resolved_by_source_guard_not_permanent_keep(tmp_path):
    s=segments('I built a company with ten million dollars in sales.','Oh my God.','We kept customers and grew revenue.')
    p,v=run(tmp_path,s,response(core=['u0','u2']))
    a=json.loads(Path(p['editor_brain_artifacts']['semantic_edit_analysis_v2']).read_text())
    assert a['provenance']['omitted_unit_ids']==['u1']
    assert a['units'][1]['removal_safety']=='source_guarded'
    assert v[1]['duration_s']<v[0]['duration_s']


def test_explicit_uncertainty_is_not_overridden(tmp_path):
    s=segments('I built a company with ten million dollars in sales.','Oh my God.','We kept customers and grew revenue.')
    p,v=run(tmp_path,s,response(core=['u0','u2'],uncertain=['u1']))
    assert all(x['duration_s']==15 for x in v) and p['selected_variant']=='safe'


@pytest.mark.parametrize('kind',['causal','antecedent'])
def test_actual_dependencies_remain_protected(tmp_path,kind):
    s=segments('A customer joined our chat.','He funded our company.','We grew revenue.')
    r=response(core=['u0','u2'],optional=['u1'],removals=[('u1',[])],dependencies=[{'unit_id':'u2','kind':kind,'requires':['u1']}])
    p,v=run(tmp_path,s,r)
    assert all(x['duration_s']==15 for x in v)


def test_causal_source_guard_vetoes_false_optional_classification(tmp_path):
    s=segments('I built a company with ten million dollars in sales.','Because we needed money, we built the company.','We sold software to our customers.')
    p,v=run(tmp_path,s,response(core=['u0','u2'],optional=['u1'],removals=[('u1',[])]))
    assert all(x['duration_s']==15 for x in v)
    assert any(x['rejection_stage']=='semantic_causal_safety' for x in p['semantic_proposal_audit'])


def test_cached_reaction_can_be_confirmed_optional(tmp_path):
    s=segments('I built a company with ten million dollars in sales.','That is incredible.','We kept customers and grew revenue.')
    sem={'semantic_units':[{'semantic_unit_id':f's{i}','start_ms':i*5000,'end_ms':(i+1)*5000,
         'primary_story_role':role,'confidence':.95} for i,role in enumerate(['claim','reaction','payoff'])]}
    p,v=run(tmp_path,s,response(core=['u0','u2'],reaction=['u1'],removals=[('u1',[])]),sem)
    assert v[1]['duration_s']==10 and p['selected_variant']=='tight'


def test_short_unique_fact_cannot_masquerade_as_reaction(tmp_path):
    s=segments('We grew to 300 million visits.','We became profitable.','We retained our customers.')
    p,v=run(tmp_path,s,response(core=['u0','u2'],reaction=['u1'],removals=[('u1',[])]))
    assert all(x['duration_s']==15 for x in v)


def test_aggressive_requires_its_own_safety_validation(tmp_path,monkeypatch):
    s=segments('I built a company with ten million dollars in sales.','I built a company.','The background gives extra detail.','We kept customers and grew revenue.')
    r=response(core=['u0','u3'],redundant=['u1'],optional=['u2'],removals=[('u1',['u0']),('u2',[])],payoff='u3')
    import ideogen_pipeline.retention_edit_production as module
    original=module.guarded_variant
    def guarded(doc,spans,asr,path):
        if Path(path).name=='aggressive.json':return {},{'gate_decision':'reject'}
        return original(doc,spans,asr,path)
    monkeypatch.setattr(module,'guarded_variant',guarded)
    p,v=run(tmp_path,s,r)
    assert v[2]['duration_s']<v[1]['duration_s'] and not v[2]['eligible']
    assert p['selected_variant']=='tight'


def test_complete_categorical_response_covers_more_than_eight_units():
    s=segments(*['We kept customers and grew revenue.']*20);c={'candidate_id':'fixture','start':0,'end':100}
    r=response(core=[f'u{i}' for i in range(20)],payoff='u19')
    class Client:
        model=backend='fixture';calls=0
        def generate_json(self,prompt,schema):self.calls+=1;return r
    client=Client();a=evaluate([c],s,client)['fixture']
    assert len(a['units'])==20 and a['provenance']['omitted_unit_ids']==[] and client.calls==1


@pytest.mark.parametrize('mutation',['payoff','duplicate','foreign','unsupported_redundancy','lost_peer'])
def test_invalid_or_protected_categorical_proposals_rejected(mutation):
    s=segments('We grew our company.','We grew our company.','We became profitable.')
    r=response(core=['u0','u2'],redundant=['u1'],removals=[('u1',['u0'])])
    if mutation=='payoff':r['removals'][0]['unit_id']='u2'
    if mutation=='duplicate':r['categories']['reaction']=['u1']
    if mutation=='foreign':r['removals'][0]['surviving_unit_ids']=['fake']
    if mutation=='unsupported_redundancy':r['removals'][0]['surviving_unit_ids']=[]
    if mutation=='lost_peer':r['opening_unit_id']='u2';r['categories']['required_core'].remove('u0');r['categories']['reaction'].append('u0');r['removals'].append({'unit_id':'u0','surviving_unit_ids':[]})
    if mutation in {'duplicate','foreign'}:
        with pytest.raises(ValueError):decode_categories(r,source_units({'start':0,'end':15},s))
    else:
        result=decode_categories(r,source_units({'start':0,'end':15},s))
        assert result['provenance']['held_model_proposals']
        assert all(d['editorial_value']!='removable' for d in result['units'])


def test_historical_v2_values_are_not_recalibrated():
    path = Path('artifacts/editor_brain_v2/anton/plan/semantic_edit_analysis_v2.json')
    if not path.exists():
        pytest.skip("Historical v2 artifact not present in workspace")
    a=json.loads(path.read_text());before=copy.deepcopy(a)
    converted=normalize_analysis(a)
    assert converted['units']==a['units'] and a==before and converted['schema_version']==VERSION


def test_primary_category_map_cannot_make_overlapping_classifications():
    s=segments('We grew our company.','We grew our company.','We became profitable.')
    r=response(core=['u0','u2'],redundant=['u1'],removals=[('u1',['u0'])])
    r['unit_classes']={uid:category for category,ids in r.pop('categories').items() for uid in ids}
    result=decode_categories(r,source_units({'start':0,'end':15},s))
    assert len(result['units'])==3 and result['units'][1]['editorial_value']=='removable'


def test_semantically_optional_reaction_uses_existing_source_certificate(tmp_path):
    s=segments('I built a company with ten million dollars in sales.','Oh my God.','We kept customers and grew revenue.')
    p,v=run(tmp_path,s,response(core=['u0','u2'],optional=['u1']))
    assert v[1]['duration_s']==10 and p['selected_variant']=='tight'


def test_wordless_sliver_between_validated_cuts_is_coalesced():
    from ideogen_pipeline.editor_brain_v2 import build_variants
    from test_editor_brain_v2 import analysis
    s=segments('I built a company.','I built a company.','Optional extra background.','We kept customers and grew revenue.')
    for seg in s[2:]:
        seg['start']+=.04;seg['end']+=.04
        for w in seg['words']:w['start']+=.04;w['end']+=.04
    c,a=analysis(s);a['units'][2]['semantic_role']='setup'
    cuts=[{'source_start_ms':5000,'source_end_ms':10000,'confidence':.95},
        {'source_start_ms':10040,'source_end_ms':15040,'confidence':.95}]
    v=build_variants(c,a,cuts,s)
    assert v[2]['spans']==[[0,5.0],[15.04,20.04]]
    assert v[2]['removals'][0]['wordless_padding_ms']==[[10000,10040]]


def test_information_gain_alone_cannot_delete_model_required_speech(tmp_path):
    s=segments('I built a company.','I built a company with ten million dollars in sales.','We grew revenue.')
    gains=information_gain(source_units({'start':0,'end':15},s))
    assert gains[0]['comparisons'][0]['verified_duplicate_setup']
    p,v=run(tmp_path,s,response(core=['u0','u1','u2']))
    assert all(x['spans']==[[0,15]] for x in v)


def test_candidate_gold_fields_are_not_semantic_prompt_inputs():
    s=segments('We built a company.','We grew revenue.')
    c={'candidate_id':'fixture','start':0,'end':10,'clip_plan':{'gold_reference':'SECRET_GOLD_EDIT'},'human_reference':'SECRET_GOLD_EDIT'}
    r=response(core=['u0','u1'],payoff='u1')
    class Client:
        model=backend='fixture';calls=0
        def generate_json(self,prompt,schema):
            self.calls+=1
            assert 'SECRET_GOLD_EDIT' not in prompt
            return r
    client=Client();assert evaluate([c],s,client) and client.calls==1


def test_asr_segment_boundary_is_not_a_complete_sentence_boundary():
    from ideogen_pipeline.editor_brain_v2 import build_variants
    from test_editor_brain_v2 import analysis
    s=segments('We now serve a lot of','designers and product managers.','We kept growing profitably.')
    c,a=analysis(s);a['units'][1].update(semantic_role='setup')
    cut={'source_start_ms':5000,'source_end_ms':10000,'confidence':.95}
    v=build_variants(c,a,[cut],s)
    assert all(x['spans']==[[0,15]] for x in v)
    assert 'unfinished_left_clause' in v[2]['cut_decisions'][0]['reasons']
