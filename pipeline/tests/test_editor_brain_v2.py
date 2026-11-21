"""Source-only unit decisions, deterministic variants and final Critic regression gates."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from ideogen_pipeline import editor_brain_v2 as brain
from ideogen_pipeline.retention_edit_production import plan_candidate, RetentionEditPlannerStage, approved_hints
from ideogen_pipeline.retention_semantic_decision import evaluate, source_units, normalize_analysis, reference_hints, VERSION, uncertain
from ideogen_pipeline.candidates.clip_plan import evaluate_selection, SCHEMA
from test_retention_edit_production_v1 import segments
from test_reference_dna_retrieval_v1 import build


def analysis(segs, *, dependency='none', unknown=False):
    c={'candidate_id':'story','start':0,'end':segs[-1]['end']}
    units=source_units(c,segs);decisions=[]
    for i,u in enumerate(units):
        d={**uncertain(u['unit_id']),'dependency':'none','semantic_role':'hook' if i==0 else 'payoff' if i==len(units)-1 else 'redundancy',
           'editorial_value':'required' if i in {0,len(units)-1} else 'removable',
           'opening_value':'strong' if i==0 else 'weak','information_gain':'high' if i in {0,len(units)-1} else 'low',
           'removal_confidence':.95,'reason':'Supported repetition'}
        if i==1:
            if dependency!='none':d.update(dependency=dependency,depends_on=['u0'])
            if unknown:d=uncertain(u['unit_id'])
        decisions.append(d)
    return c,{'schema_version':VERSION,'source_units':units,'candidate_id':'story','units':decisions,
        'opening_unit_id':'u0','payoff_unit_id':units[-1]['unit_id'],'provenance':{'model_calls':1}}


def render_plan(tmp_path,c,a,segs):
    path=tmp_path/'asr.json';path.write_text(json.dumps({'data':{'segments':segs}}))
    return plan_candidate(c,segments=segs,semantics={},source_id='fixture',media='not_processed.mp4',asr=path,directory=tmp_path/'plan',semantic_decision=a)


def test_selection_schema_and_production_ignore_internal_edits():
    from test_clip_plan_v2 import fixture
    selection,story,old=fixture()
    class Client:
        model=backend='fixture'
        def generate_json(self,prompt,schema):
            assert 'optional_removal_candidates' not in schema['properties']['plans']['items']['properties']
            assert 'reference_short_id' not in prompt
            return {'plans':[old]}
        def generation_metadata(self):return {}
    evaluate_selection(selection,story,Client(),[{'reference_short_id':'should-not-leak'}])
    plan=selection['portfolio'][0]['clip_plan']
    assert plan['retained_spans']==[{'source_start':0,'source_end':40}]
    assert plan['optional_removal_candidates']==[]


def test_one_model_call_builds_all_three_variants(tmp_path,monkeypatch):
    segs=segments('I built a company with ten million dollars in sales.','I built a company.','We kept customers and grew revenue.')
    c,a=analysis(segs)
    class Client:
        model=backend='fixture';calls=0
        def generate_json(self,prompt,schema):self.calls+=1;return {k:v for k,v in a.items() if k in {'units','opening_unit_id','payoff_unit_id'}}
        def unload(self):pass
    client=Client()
    monkeypatch.setattr('ideogen_pipeline.scoring.llm.make_client',lambda *args,**kw:client)
    monkeypatch.setattr('ideogen_pipeline.retention_edit_production.approved_hints',lambda:[])
    settings=SimpleNamespace(llm_mode='ollama',gemini_model='fixture',ollama_model='fixture',ollama_base_url='none')
    ctx=SimpleNamespace(prior={'score':{'clips':[c]},'diarize':{'segments':segs},'ingest':{'media_path':'fixture.mp4'}},settings=settings,
        job_dir=tmp_path,job=SimpleNamespace(id='fixture'),generation_config={},emit=lambda *args:None)
    p=RetentionEditPlannerStage().run(ctx)['candidates'][0]
    variants=json.loads(Path(p['editor_brain_artifacts']['edit_variants_v2']).read_text())['variants']
    assert client.calls==1 and [v['variant'] for v in variants]==list(brain.ORDER)
    assert p['selected_variant']=='tight' and p['retained_spans']==[{'start_ms':0,'end_ms':5000},{'start_ms':10000,'end_ms':15000}]
    assert p['raw_selected_candidate']==c and p['provenance']['additional_llm_calls']==0
    assert set(p['timing'])>={'semantic_analysis_ms','variant_build_ms','safety_ms','critic_ms'}


@pytest.mark.parametrize('dependency',['causal','antecedent','required_before','uncertain'])
def test_aggressive_cannot_remove_dependency(dependency):
    segs=segments('A customer joined our chat.','He offered to fund the company.','We built a profitable company.')
    c,a=analysis(segs,dependency=dependency)
    cuts=[{'source_start_ms':5000,'source_end_ms':10000}]
    assert all(v['spans']==[[0,15]] for v in brain.build_variants(c,a,cuts))


def test_uncertain_context_preserved_in_all_variants():
    segs=segments('I built a company with ten million dollars in sales.','I built a company.','We grew our revenue.')
    c,a=analysis(segs,unknown=True)
    assert all(v['spans']==[[0,15]] for v in brain.build_variants(c,a,[{'source_start_ms':5000,'source_end_ms':10000}]))


def test_tight_and_aggressive_have_distinct_supported_rules():
    segs=segments('I built a company with ten million dollars in sales.','I built a company.','A little optional setup.','We grew revenue.')
    c,a=analysis(segs);a['units'][2]['semantic_role']='setup'
    cuts=[{'source_start_ms':5000,'source_end_ms':10000},{'source_start_ms':10000,'source_end_ms':15000}]
    variants=brain.build_variants(c,a,cuts)
    assert [v['duration_s'] for v in variants]==[20,15,10]


def test_payoff_protected_even_if_model_calls_it_removable():
    segs=segments('We built a company.','We grew revenue.')
    c,a=analysis(segs);a['units'][-1].update(semantic_role='reaction',editorial_value='removable',information_gain='low')
    assert all(v['spans']==[[0,10]] for v in brain.build_variants(c,a,[{'source_start_ms':5000,'source_end_ms':10000}]))


def test_critic_cannot_choose_failed_and_ties_keep_safe():
    base={'required_information_lost':[],'payoff_preservation':True,'context_sufficiency':True,'uncertain_information_removed':[],
          'join_risk':'low','opening_strength':'self_contained','redundancy_remaining':0}
    variants=[{'variant':n,'duration_s':10,'eligible':True,'dimensions':copy.deepcopy(base)} for n in brain.ORDER]
    assert brain.critic(variants)['selected_variant']=='safe'
    variants[-1].update(duration_s=3,eligible=False)
    variants[1].update(duration_s=5)
    expected=brain.critic(variants)
    assert expected['selected_variant']=='tight' and expected['fallback_variant']=='safe'
    assert brain.critic(list(reversed(variants)))==expected
    variants[1]['dimensions']['required_information_lost']=['antecedent']
    assert brain.critic(variants)['selected_variant']=='safe'


def test_historical_adapter_immutable_unknown_ids_rejected():
    segs=segments('We built a company.','We grew revenue.');c,a=analysis(segs)
    old={'source_units':a['source_units'],'opening_unit_id':'u0','payoff_unit_id':'u1',
         'units':[{'unit_id':'u0','classification':'required_core','action':'keep','confidence':1,'depends_on':[],'reason':'core'}]}
    before=copy.deepcopy(old);converted=normalize_analysis(old)
    assert converted['schema_version']==VERSION and old==before
    assert converted['units'][1]['editorial_value']=='uncertain'
    old['units'][0]['unit_id']='invented'
    with pytest.raises(ValueError):normalize_analysis(old)


def test_reference_operation_gate_and_no_word_or_timestamp_leakage():
    good=build();bad=copy.deepcopy(good);bad['reference_id']='generated';bad['eligibility']['retention_reference']['eligible']=False
    hints=reference_hints([bad,good],{'topic_summary':'Product launch proof','duration_s':10},job_id='new-job')
    assert [h['reference_id'] for h in hints]==['short']
    assert 'source_s' not in json.dumps(hints) and 'Product launch proof' not in json.dumps(hints)
    assert reference_hints([bad],{'topic_summary':'Product launch proof'})==[]
    assert reference_hints([good],{'topic_summary':'Product launch proof'},job_id='job')==[]


def test_no_reference_registry_keeps_guidance_empty(tmp_path,monkeypatch):
    monkeypatch.setenv('IDEOGEN_DATASET_REGISTRY',str(tmp_path/'absent'))
    assert approved_hints()==[] and not (tmp_path/'absent').exists()


def test_ineligible_hint_never_enters_model_prompt():
    segs=segments('We built a company.','We grew revenue.');c,a=analysis(segs)
    class Client:
        model=backend='fixture'
        def generate_json(self,prompt,schema):
            assert 'rejected-id' not in prompt and 'generated-id' not in prompt
            return {k:v for k,v in a.items() if k in {'units','opening_unit_id','payoff_unit_id'}}
    assert evaluate([c],segs,Client(),[{'reference_id':'rejected-id'},
        {'reference_id':'generated-id','operation':'retention_reference','eligibility':{'eligible':True},'trust':{'tier':'C','generated':True}}])[c['candidate_id']]['schema_version']==VERSION


def test_future_verified_reference_is_structural_in_single_analysis():
    segs=segments('We built a company.','We grew revenue.');c,a=analysis(segs)
    hints=reference_hints([build()],{'topic_summary':'Product launch proof','duration_s':10})
    class Client:
        model=backend='fixture';calls=0
        def generate_json(self,prompt,schema):
            self.calls+=1
            assert '"operation": "retention_reference"' in prompt and '"verified_removal_count": 1' in prompt
            assert '[25, 30]' not in prompt and 'Product launch proof' not in prompt
            return {k:v for k,v in a.items() if k in {'units','opening_unit_id','payoff_unit_id'}}
    client=Client();result=evaluate([c],segs,client,hints)
    assert client.calls==1 and result[c['candidate_id']]['provenance']['retention_reference_ids']==['short']


def test_false_causal_classification_does_not_override_source_guard(tmp_path):
    segs=segments('I built a company with ten million dollars in sales.',
        'Because we needed money, we built the company.', 'We sold useful software to our customers.')
    c,a=analysis(segs)
    p=render_plan(tmp_path,c,a,segs)
    assert p['semantic_removals']==[] and p['selected_variant']=='safe'


def test_variant_safety_failure_falls_back_without_mutating_source(tmp_path,monkeypatch):
    segs=segments('I built a company with ten million dollars in sales.','I built a company.','We kept customers and grew revenue.')
    c,a=analysis(segs);before=copy.deepcopy(a)
    # The final packaged safety gate has sole authority over variant eligibility.
    original=__import__('ideogen_pipeline.retention_edit_production',fromlist=['guarded_variant']).guarded_variant
    def reject(doc,spans,asr,path):
        if Path(path).name in {'tight.json','aggressive.json'}:return {},{'gate_decision':'reject'}
        return original(doc,spans,asr,path)
    monkeypatch.setattr('ideogen_pipeline.retention_edit_production.guarded_variant',reject)
    p=render_plan(tmp_path,c,a,segs)
    assert p['selected_variant']=='safe' and p['semantic_removals']==[] and a==before


def test_failed_call_does_not_skip_later_stories(tmp_path,monkeypatch):
    segs=segments('I built a company with ten million dollars in sales.','I built a company.','We grew revenue.')
    c,a=analysis(segs);clips=[{**c,'candidate_id':str(i)} for i in range(2)]
    class Client:
        model=backend='fixture';calls=0
        def generate_json(self,prompt,schema):
            self.calls+=1
            if self.calls==1:raise ValueError('fixture provider failure')
            return {k:v for k,v in a.items() if k in {'units','opening_unit_id','payoff_unit_id'}}
        def unload(self):pass
    client=Client();monkeypatch.setattr('ideogen_pipeline.scoring.llm.make_client',lambda *args,**kw:client)
    monkeypatch.setattr('ideogen_pipeline.retention_edit_production.approved_hints',lambda:[])
    ctx=SimpleNamespace(prior={'score':{'clips':clips},'diarize':{'segments':segs},'ingest':{'media_path':'fixture.mp4'}},
        settings=SimpleNamespace(llm_mode='ollama',gemini_model='fixture',ollama_model='fixture',ollama_base_url='none'),
        job_dir=tmp_path,job=SimpleNamespace(id='fixture'),generation_config={},emit=lambda *args:None)
    result=RetentionEditPlannerStage().run(ctx)
    assert client.calls==2 and len(result['candidates'])==2
    assert not result['semantic_decisions'][0]['accepted_response'] and result['semantic_decisions'][1]['accepted_response']
    assert all(c['provenance']['semantic_model_calls']==1 for c in result['candidates'])


def test_planning_does_not_mutate_dataset(tmp_path,monkeypatch):
    from test_clipping_mvp_v1 import registry
    r=registry(tmp_path);before={p:p.read_bytes() for p in r.root.rglob('*') if p.is_file()}
    monkeypatch.setenv('IDEOGEN_DATASET_REGISTRY',str(r.root))
    monkeypatch.setenv('IDEOGEN_SOURCE_IDENTITY_INDEX',str(tmp_path/'missing-index.json'))
    assert approved_hints()==[]
    segs=segments('We built a company.','We grew revenue.');c,a=analysis(segs)
    render_plan(tmp_path,c,a,segs)
    assert {p:p.read_bytes() for p in r.root.rglob('*') if p.is_file()}==before
