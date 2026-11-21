import copy
import pytest
from ideogen_pipeline import removal_groups as g


def fixture():
    texts=['What is the central question?','A disconnected anecdote happened yesterday.','Another tangent happened elsewhere.','The answer is clear.']
    segments=[];semantics={'semantic_units':[]}
    for i,text in enumerate(texts):
        words=[{'word':w,'start':i*4+j*.3,'end':i*4+j*.3+.2} for j,w in enumerate(text.split())]
        segments.append({'start':i*4,'end':i*4+3,'words':words,'speaker':'A'})
        semantics['semantic_units'].append({'semantic_unit_id':f'd{i}','start_ms':i*4000,'end_ms':i*4000+3000,'transcript':text})
    return {'candidate_id':'c','start':0,'end':15,'hook_basis_unit_ids':['d0'],'payoff_reveal_unit_ids':['d3']},segments,semantics


def test_discovery_reports_signal_and_mapping_and_prefilters():
    c,s,m=fixture();r=g.discover(c,s,m)
    assert r['signals']['low_relevance']['available']
    assert len(r['eligible'])<=12
    assert all(x['prefilter']['approved'] and x['mapping_valid'] for x in r['eligible'])
    assert any(not x['prefilter']['approved'] for x in r['groups'])


def decision(group,rank=1):
    return {'group_id':group['group_id'],'decision':'approve','rank':rank,'reason':'self-contained aside','evidence_quote':group['text']}


def test_tied_ranks_do_not_require_retry():
    groups=[{'group_id':'z','text':'Z.'},{'group_id':'a','text':'A.'}]
    assert [x['group_id'] for x in g.validate({'decisions':[decision(x) for x in groups]},groups)]==['a','z']


@pytest.mark.parametrize('mutation',[lambda d:d.update(group_id='unknown'),lambda d:d.update(rank=True),lambda d:d.update(evidence_quote='invented')])
def test_invalid_decisions_rejected(mutation):
    group={'group_id':'a','text':'An aside.'};d=decision(group);mutation(d)
    with pytest.raises(ValueError):g.validate({'decisions':[d]},[group])


def test_cap_and_atomic_cumulative_execution(monkeypatch):
    c,s,m=fixture();groups=[{'group_id':'big','source_s':[4,10],'text':'Two sentences.'},{'group_id':'small','source_s':[5,7],'text':'One sentence.'}]
    monkeypatch.setattr(g,'discover',lambda *args:{'units':[], 'eligible':groups,'prefilter_eligible_count':2,'cap_excluded_ids':[]})
    monkeypatch.setattr(g,'guard',lambda *args:{'approved':True})
    class Client:
        def generate_json(self,*args):return {'decisions':[decision(groups[0],2),decision(groups[1],1)]}
    trials=[]
    def gate(spans):
        trials.append(copy.deepcopy(spans));return {'approved':len(trials)==1}
    r=g.review(c,s,m,Client(),gate)
    assert r['calls']==1 and r['retained_spans']==[[0,5],[7,15]]
    assert [a['group_id'] for a in r['audit'] if a['executed']]==['small']
    assert trials[1]==[[0,4],[10,15]]  # Entire large group rejected; no sentence salvage.


def test_schema_failure_is_bounded_to_two_calls(monkeypatch):
    c,s,m=fixture();groups=[{'group_id':'g','text':'Aside.'}]
    monkeypatch.setattr(g,'discover',lambda *args:{'units':[], 'eligible':groups,'prefilter_eligible_count':1,'cap_excluded_ids':[]})
    class Client:
        def generate_json(self,*args):raise ValueError('bad schema')
    r=g.review(c,s,m,Client());assert r['calls']==2 and r['retained_spans']==[[0,15]]


def test_no_candidates_no_model_calls(monkeypatch):
    c,s,m=fixture();monkeypatch.setattr(g,'discover',lambda *args:{'units':[], 'eligible':[],'prefilter_eligible_count':0,'cap_excluded_ids':[]})
    r=g.review(c,s,m,None);assert r['calls']==0


def test_guard_protects_quantity_and_qualification():
    c,s,m=fixture();s[1]['words'][0]['word']='500,000'
    group={'source_s':[4,7],'text':'500,000 disconnected anecdote.'}
    assert not g.guard(c,[[0,15]],group,s,m)['approved']
    group={'source_s':[4,7],'text':'Only a conditional answer.'}
    assert not g.guard(c,[[0,15]],group,s,m)['approved']


def test_discovery_cap_records_every_excluded_eligible_group():
    c,s,m=fixture()
    # Distinct short speaker interjections supply more than twelve safe candidates.
    s=[];m={'semantic_units':[]}
    for i in range(35):
        text='Opening question?' if i==0 else 'Final payoff.' if i==34 else 'A separate aside.'
        s.append({'start':i*3,'end':i*3+2,'speaker':str(i%2),'words':[{'word':w,'start':i*3+j*.3,'end':i*3+j*.3+.2} for j,w in enumerate(text.split())]})
        m['semantic_units'].append({'semantic_unit_id':f'd{i}','start_ms':i*3000,'end_ms':i*3000+2000,'transcript':text})
    c.update(end=104,payoff_reveal_unit_ids=['d34'])
    r=g.discover(c,s,m)
    assert len(r['eligible'])==12
    assert len(r['cap_excluded_ids'])==r['prefilter_eligible_count']-12
    assert len({g['group_id'] for g in r['eligible']})==12


def test_new_antecedent_and_protected_ending_held():
    c,s,m=fixture();s[2]['words'][0]['word']='He'
    assert not g.guard(c,[[0,15]],{'source_s':[4,7],'text':'A person introduction.'},s,m)['approved']
    assert not g.guard(c,[[0,15]],{'source_s':[12,15],'text':'The answer is clear.'},s,m)['approved']


def test_whole_unit_ceiling_and_three_second_difference():
    from ideogen_pipeline.evaluation.group_diagnostics import ceilings,symmetric_difference
    assert symmetric_difference([[0,10]],[[0,4],[7,10]])==3
    c,s,m=fixture();r=g.discover(c,s,m)
    assert ceilings(c,r)['whole_unit'] is None
    truth={'verified_keep_s':[[0,4],[10,15]],'verified_remove_s':[[4,10]]}
    report=ceilings(c,r,truth,tolerance=0)
    assert report['reachable_seconds']['candidate']==6
    assert report['reachable_seconds']['whole_unit']<=6


def test_approval_describing_harm_abstains_without_retry():
    group={'group_id':'a','text':'The setup.'};d=decision(group)
    d['reason']='This provides essential context. Removing it would significantly impact the story.'
    result=g.validate({'decisions':[d]},[group])
    assert result[0]['decision']=='abstain' and result[0]['consistency_hold']
