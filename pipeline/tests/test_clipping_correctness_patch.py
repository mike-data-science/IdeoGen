import copy
import pytest
from ideogen_pipeline.candidates.clip_plan import (ensure_headlines, synthesize_hook_headline,
    merge_adjacent_removals, unmerged_removals, validated_thesis, evaluate_selection)
from ideogen_pipeline.retention_semantic_decision import thesis_context
from test_clip_plan_v2 import fixture


def test_accepted_headline_and_provenance_survive_fallback():
    selection,story,_=fixture()
    c=selection['portfolio'][0]
    c['headline']='Accepted grounded title'
    c['clip_plan']={'hook_text':c['headline'],'schema_version':3,'provenance':{'model':'fixture'},'optional_removal_candidates':[]}
    before=copy.deepcopy(c)
    ensure_headlines(selection,story)
    assert selection['portfolio'][0]==before


def test_fallback_keeps_amounts_qualifications_and_negation():
    text='Alice Smith did not earn a million dollars, according to her estimate.'
    assert synthesize_hook_headline(text)==text
    assert synthesize_hook_headline('Alice Smith made one dollar.')=='Alice Smith made one dollar.'


def test_merged_removals_roundtrip_all_units_without_cutting_unverified_gaps():
    rows=[dict(semantic_unit_id='a',source_start=1,source_end=2,confidence=.95),
          dict(semantic_unit_id='b',source_start=2,source_end=3,confidence=.9),
          dict(semantic_unit_id='c',source_start=3.2,source_end=4,confidence=.9)]
    merged=merge_adjacent_removals(rows,max_gap_s=.35)
    assert len(merged)==2 and merged[0]['semantic_unit_ids']==['a','b']
    units={r['semantic_unit_id']:dict(start_ms=r['source_start']*1000,end_ms=r['source_end']*1000) for r in rows}
    assert list(unmerged_removals(merged,units))==rows
    with pytest.raises(ValueError):list(unmerged_removals([dict(rows[0],source_end=3)],units))


def test_selection_ignores_unsolicited_removals():
    selection,story,plan=fixture()
    class Client:
        model=backend='fixture'
        def generate_json(self,*args):return {'plans':[plan]}
        def generation_metadata(self):return {}
    evaluate_selection(selection,story,Client())
    assert selection['portfolio'][0]['clip_plan']['optional_removal_candidates']==[]
    assert selection['portfolio'][0]['clip_plan']['retained_spans']==[{'source_start':0,'source_end':40}]


@pytest.mark.parametrize('thesis', ['0', '1'])
def test_selection_boundary_schema_uses_speech_ids_not_story_ids(monkeypatch, thesis):
    """Real Qwen output used story_id as story_unit_ids when the domains were ambiguous."""
    monkeypatch.setenv('IDEOGEN_THESIS_EDITING', thesis)
    selection, story, plan = fixture()
    unit_ids = {u['semantic_unit_id'] for u in story['semantic_units']}
    story_ids = {c['story_id'] for c in selection['candidates']}
    class Client:
        model = backend = 'fixture'
        def generate_json(self, prompt, schema):
            import json
            props = schema['properties']['plans']['items']['properties']
            supplied = json.loads(prompt.split('CACHED CANDIDATES:\n')[1])
            options = [o for c in supplied for o in c['boundary_options']]
            assert set(props['boundary_option_id']['enum']) == {o['id'] for o in options}
            assert all(1 <= len(o['unit_ids']) <= 2 and set(o['unit_ids']) <= unit_ids for o in options)
            assert not {u for o in options for u in o['unit_ids']} & story_ids
            assert 'never use story_id' in prompt
            # Automatic thesis annotation follows selection; a failed thesis
            # cannot invalidate a source-boundary choice.
            assert 'thesis_basis_unit_id' not in props
            return {'plans': [plan]}
        def generation_metadata(self): return {}
    evaluate_selection(selection, story, Client())


def test_thesis_rejects_unknown_and_overlapping_ids():
    inside=[dict(semantic_unit_id='durable-1',transcript='We kept our customers.')]
    raw=dict(thesis='We kept our customers.',thesis_basis_unit_id='durable-1',spine_unit_ids=['durable-1'],digression_unit_ids=[])
    assert validated_thesis(raw,inside)['basis_text']==inside[0]['transcript']
    with pytest.raises(ValueError):validated_thesis(dict(raw,digression_unit_ids=['durable-1']),inside)
    with pytest.raises(ValueError):validated_thesis(dict(raw,thesis='We lost customers.'),inside)


def test_thesis_mapping_uses_time_coverage_and_abstains_on_gaps(monkeypatch):
    monkeypatch.setenv('IDEOGEN_THESIS_EDITING','1')
    c={'editorial_thesis':dict(thesis='Source.',spine_unit_ids=['u9'],digression_unit_ids=[],basis_unit_id='u9')}
    sem={'semantic_units':[dict(semantic_unit_id='u9',start_ms=1000,end_ms=3000)]}
    units=[dict(unit_id='u0',source_s=[1,2],source_semantic_unit_ids=['u9']),dict(unit_id='u1',source_s=[2,3],source_semantic_unit_ids=['u9'])]
    assert thesis_context(c,units,sem)['durable_to_retention_ids']=={'u9':['u0','u1']}
    assert thesis_context(c,[units[0]],sem) is None
    monkeypatch.delenv('IDEOGEN_THESIS_EDITING')
    assert thesis_context(c,units,sem) is None


def test_thesis_reaches_retention_and_spine_proposal_is_held(monkeypatch):
    from ideogen_pipeline.retention_semantic_decision import evaluate
    from test_retention_edit_production_v1 import segments
    monkeypatch.setenv('IDEOGEN_THESIS_EDITING','1')
    segs=segments('We built a company.','We used three warehouses.','We retained customers.')
    c={'candidate_id':'test','start':0,'end':15,'editorial_thesis':dict(
        thesis='We used three warehouses.',basis_unit_id='durable',basis_text='We used three warehouses.',
        spine_unit_ids=['durable'],digression_unit_ids=[])}
    semantics={'semantic_units':[dict(semantic_unit_id='durable',start_ms=5000,end_ms=10000)]}
    class Client:
        model=backend='fixture'
        def generate_json(self,prompt,schema):
            assert 'durable_to_retention_ids' in prompt and 'retention_spine_ids' in prompt
            return dict(opening_unit_id='u0',payoff_unit_id='u2',
                unit_classes={'u0':'required_core','u1':'useful_optional','u2':'required_core'},
                removals=[{'unit_id':'u1','surviving_unit_ids':[]}],dependencies=[])
    result=evaluate([c],segs,Client(),semantics=semantics)['test']
    assert result['units'][1]['editorial_value']=='required'
    assert result['units'][1]['removal_confidence']==0
    assert result['provenance']['thesis_experiment']['durable_to_retention_ids']=={'durable':['u1']}


def test_thesis_toggle_invalidates_retention_evidence_cache(monkeypatch):
    from types import SimpleNamespace
    from ideogen_pipeline.retention_edit_production import evidence_signature
    ctx=SimpleNamespace(prior={})
    monkeypatch.delenv('IDEOGEN_THESIS_EDITING',raising=False)
    baseline=evidence_signature(ctx,[])
    monkeypatch.setenv('IDEOGEN_THESIS_EDITING','1')
    assert evidence_signature(ctx,[])!=baseline


def test_thesis_abstains_on_straddling_or_unmapped_units(monkeypatch):
    monkeypatch.setenv('IDEOGEN_THESIS_EDITING','1')
    c={'editorial_thesis':dict(thesis='Source.',basis_unit_id='a',spine_unit_ids=['a'],digression_unit_ids=['b'])}
    sem={'semantic_units':[dict(semantic_unit_id='a',start_ms=0,end_ms=2000),
                           dict(semantic_unit_id='b',start_ms=2000,end_ms=4000)]}
    assert thesis_context(c,[dict(unit_id='u0',source_s=[0,3],source_semantic_unit_ids=['a']),
                             dict(unit_id='u1',source_s=[3,4],source_semantic_unit_ids=['b'])],sem) is None
    units=[dict(unit_id='u0',source_s=[0,2]),dict(unit_id='u1',source_s=[2,4])]
    assert thesis_context(c,units,sem) is None
    units[0]['source_semantic_unit_ids']=['a'];units[1]['source_semantic_unit_ids']=['b']
    assert thesis_context(c,units,sem)['durable_to_retention_ids']=={'a':['u0'],'b':['u1']}
    units[0]['source_semantic_unit_ids']=['a','b']
    assert thesis_context(c,units,sem) is None
