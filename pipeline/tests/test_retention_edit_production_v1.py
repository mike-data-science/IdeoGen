import copy,json
from pathlib import Path
from types import SimpleNamespace
import pytest

from ideogen_pipeline.micro_speech_cleanup import cleanup
from ideogen_pipeline.retention_edit_production import plan_candidate,MicroSpeechCleanupStage,RetentionSafetyStage
from ideogen_pipeline.retention_semantic_decision import evaluate,source_units
from ideogen_pipeline.retention_planner.semantic_continuity_guard_v1 import assess_cut
from ideogen_pipeline.retention_planner.causal_setup_preservation_v1 import assess_causal_setup
from ideogen_pipeline.retention_planner.opening_self_containment_v1 import assess_opening
from ideogen_pipeline.dataset_factory.reference_profiles import editorial_hints
from ideogen_pipeline.edit_timeline import resolve_timeline


def segments(*texts):
    result=[]
    for i,text in enumerate(texts):
        tokens=text.split();start=i*5;end=(i+1)*5
        words=[{'word':word,'start':start+j*5/len(tokens),'end':start+(j+1)*5/len(tokens),'score':.99,'speaker':0} for j,word in enumerate(tokens)]
        result.append({'start':start,'end':end,'text':text,'speaker':0,'words':words})
    return result


def planned(tmp_path,segs,candidate=None):
    c=candidate or {'candidate_id':'a','story_id':'s','start':0,'end':segs[-1]['end']}
    path=tmp_path/'asr.json';path.write_text(json.dumps({'data':{'segments':segs}}))
    return plan_candidate(c,segments=segs,semantics={'semantic_units':[],'story_segments':[]},source_id='fixture',media='source.mp4',asr=path,directory=tmp_path/'plan')


def finish(tmp_path,segs,p,config=None):
    ctx=SimpleNamespace(prior={'retention_edit_planner':{'candidates':[p]},'diarize':{'segments':segs}},job_dir=tmp_path,generation_config=config or {},emit=lambda *args:None)
    ctx.prior['micro_speech_cleanup']=MicroSpeechCleanupStage().run(ctx)
    return RetentionSafetyStage().run(ctx)['retention_edit_plans'][0]


def test_repeated_setup_can_be_removed_and_raw_is_immutable(tmp_path):
    segs=segments('I built a company.','I built a company that makes ten million dollars.')
    c={'candidate_id':'a','start':0,'end':10};before=copy.deepcopy(c);p=planned(tmp_path,segs,c)
    assert p['semantic_removals'] and p['retained_spans'][0]['start_ms']>=5000
    assert c==before and p['raw_selected_candidate']==before
    assert p['safety_status']=='safe'


def test_silence_toggle_does_not_disable_story_editing(tmp_path):
    segs=segments('I built a company.','I built a company that makes ten million dollars.')
    final=finish(tmp_path,segs,planned(tmp_path,segs),{'user_overrides':{'remove_silences':False}})
    assert final['audit']['semantic_cut_count']==1
    assert not final['micro_removals']
    assert final['micro_cleanup_audit']['policy']['speech_cleanup']=='disabled_by_existing_setting'


def word(text,a,b,score=.99):return {'word':text,'start':a,'end':b,'speaker':0,'score':score}


def test_filler_and_duplicate_false_start_are_safe_audio_cuts():
    words=[word('I',0,.2),word('um',.4,.8),word('I',1,1.2),word('think',1.5,1.8),word('actually',2,2.3),word('actually',2.6,2.9),word('matters.',3.2,3.6)]
    data=cleanup([{'words':words,'speaker':0}],[{'start_ms':0,'end_ms':4000}])
    assert any(c['reason']=='repeated_false_start' for c in data['cuts'])
    assert any(c['reason']=='repeated_word' for c in data['cuts'])
    assert all(c['source_end_ms']-c['source_start_ms']>=180 and c['join_risk']=='low' for c in data['cuts'])


@pytest.mark.parametrize('token',['um','uh','erm'])
def test_safe_filler_exact_match(token):
    data=cleanup([{'words':[word('I',0,.2),word(token,.4,.8),word('think',1,1.3)],'speaker':0}],[{'start_ms':0,'end_ms':2000}])
    assert data['cuts'][0]['reason']=='filler'


@pytest.mark.parametrize('token',['Ah,','Hmm,','Umberto'])
def test_meaningful_hesitation_and_names_preserved(token):
    assert not cleanup([{'words':[word('I',0,.2),word(token,.4,.8),word('agree.',1,1.3)],'speaker':0}],[{'start_ms':0,'end_ms':2000}])['cuts']


def test_unsafe_tiny_and_unknown_alignment_remain_keep():
    for filler in [word('um',.4,.45),word('um',.4,.8,None)]:
        assert not cleanup([{'words':[word('I',0,.2),filler,word('think',1,1.3)],'speaker':0}],[{'start_ms':0,'end_ms':2000}])['cuts']


@pytest.mark.parametrize('texts',[['I','had','had','enough.'],['I','know','that','that','matters.'],['I','said','uh','huh']])
def test_grammatical_repetitions_and_affirmation_stay(texts):
    words=[word(t,i*.6,i*.6+.3) for i,t in enumerate(texts)]
    assert not cleanup([{'words':words,'speaker':0}],[{'start_ms':0,'end_ms':4000}])['cuts']


def test_micro_cut_cannot_leave_a_piece_of_deleted_word():
    words=[word('I',0,.2),word('think',.2,.7),word('think',.7,1.1),word('clearly.',1.1,1.5)]
    assert not cleanup([{'words':words,'speaker':0}],[{'start_ms':0,'end_ms':2000}])['cuts']


def test_false_start_cannot_delete_another_speakers_turn():
    words=[word('I',0,.2),word('um',.4,.8),{**word('I',1,1.2),'speaker':1},word('think',1.4,1.7)]
    assert not cleanup([{'words':words,'speaker':0}],[{'start_ms':0,'end_ms':2000}])['cuts']


def test_antecedent_and_causal_setup_guard():
    assert assess_cut('', 'A guy came to my chat.', 'He offered to pay.')['classification']!='safe'
    assert assess_causal_setup([{'source_s':[0,5],'text':'Because the bridge collapsed, we took a detour.'}], 'We took a detour through town.')['classification']=='required_causal_setup'


def test_named_question_topic_does_not_need_fixture_specific_keywords():
    assert assess_opening('Did you create the phrase vibe coding?')['classification']=='self_contained'
    assert assess_opening('Did you create the phrase?')['classification']!='self_contained'
    assert assess_opening('Did you do it?')['classification']!='self_contained'
    assert assess_opening('Do you remember the term we used before?')['classification']!='self_contained'


def test_payoff_and_wording_cannot_be_invented():
    c={'candidate_id':'a','start':0,'end':10};s=segments('I built a company.','I made ten million dollars.')
    class Invalid:
        model='fixture';backend='fixture'
        def generate_json(self,*args):return {'plans':[{'candidate_id':'a','opening_unit_id':'invented','payoff_unit_id':'u1','units':[]}]}
    assert evaluate([c],s,Invalid())=={}
    assert all(u['text'] in ' '.join(x['text'] for x in s) for u in source_units(c,s))


def test_rejected_references_cannot_guide_editing():
    p={'schema_version':'reference_edit_profile_v1','reference_eligible':True,'overall_human_review':'approved','approval':{'label':{'status':'approved'}},'short_id':'approved','retained_source_spans':[{}]}
    assert editorial_hints([p])[0]['reference_short_id']=='approved'
    p['approval']['label']['status']='rejected'
    with pytest.raises(ValueError):editorial_hints([p])


def test_safety_failure_restores_safe_original(tmp_path,monkeypatch):
    import ideogen_pipeline.retention_edit_production as module
    segs=segments('I built a company.','I built a company that makes ten million dollars.')
    p=planned(tmp_path,segs);assert p['semantic_removals']
    monkeypatch.setattr(module,'guarded_variant',lambda *args:({}, {'gate_decision':'reject'}))
    final=finish(tmp_path,segs,p)
    assert final['retained_spans']==[{'start_ms':0,'end_ms':10000}]
    assert final['audit']['safety_status']=='safe_original_fallback'


def test_noncontiguous_timeline_is_exact(tmp_path):
    segs=segments('I built a company with ten million dollars in sales.','I built a company.','We sell useful software to customers.','We kept every customer and grew our revenue.')
    c={'candidate_id':'a','start':0,'end':20};path=tmp_path/'asr.json';path.write_text(json.dumps({'data':{'segments':segs}}))
    decision={'source_units':source_units(c,segs),'opening_unit_id':'u0','payoff_unit_id':'u3','units':[{'unit_id':'u1','classification':'redundant','action':'remove','confidence':.99,'reason':'repeated_setup','depends_on':[]}]}
    p=plan_candidate(c,segments=segs,semantics={},source_id='fixture',media='source.mp4',asr=path,directory=tmp_path/'plan',semantic_decision=decision);final=finish(tmp_path,segs,p)
    spans=[(s['start_ms']/1000,s['end_ms']/1000) for s in final['retained_spans']]
    assert spans==[(0,5),(10,20)]
    assert 'grew our revenue' in final['transcripts']['retained']
    timeline=resolve_timeline(config={},media_path='source.mp4',clip_start=0,clip_end=20,retained_ranges=spans,words=[],events=[],trajectory={},source_job_id='fixture',generation_run_id=None)
    assert timeline['edit_decisions']['retained_ranges_ms']==[[round(a*1000),round(b*1000)] for a,b in spans]
    assert timeline['duration_ms']==sum(s['end_ms']-s['start_ms'] for s in final['retained_spans'])


def test_causal_unit_and_required_antecedent_cannot_be_removed(tmp_path):
    segs=segments('I built a company with ten million dollars in sales.','Because we needed money, we built the company.','We sold useful software to our customers.')
    c={'candidate_id':'a','start':0,'end':15};path=tmp_path/'asr.json';path.write_text(json.dumps({'data':{'segments':segs}}))
    for classification in ['redundant','required_context']:
        decision={'source_units':source_units(c,segs),'opening_unit_id':'u0','payoff_unit_id':'u2','units':[{'unit_id':'u1','classification':classification,'action':'remove','confidence':1,'reason':'fixture_attempt','depends_on':[]}]}
        p=plan_candidate(c,segments=segs,semantics={},source_id='fixture',media='source.mp4',asr=path,directory=tmp_path/classification,semantic_decision=decision)
        assert not p['semantic_removals']


def test_missing_model_never_blocks_or_changes_selected_count(tmp_path):
    from ideogen_pipeline.retention_edit_production import RetentionEditPlannerStage
    segs=segments('I built a company.','I built a company that makes ten million dollars.')
    clips=[{'candidate_id':str(i),'start':0,'end':10} for i in range(7)]
    ctx=SimpleNamespace(prior={'score':{'clips':clips},'diarize':{'segments':segs},'ingest':{'media_path':'source.mp4'}},job_dir=tmp_path,job=SimpleNamespace(id='fixture'),emit=lambda *a:None,generation_config={})
    data=RetentionEditPlannerStage().run(ctx)
    assert len(data['candidates'])==7
    assert [c['raw_selected_candidate'] for c in data['candidates']]==clips


def test_unverified_redundancy_cannot_delete_unique_claims(tmp_path):
    segs=segments('I built a company with ten million dollars in sales.','That is incredible.','We kept every customer and grew our revenue.')
    c={'candidate_id':'a','start':0,'end':15};path=tmp_path/'asr.json';path.write_text(json.dumps({'data':{'segments':segs}}))
    units=source_units(c,segs)
    for u,role in zip(units,['claim','reaction','payoff']):u['source_story_evidence']={'role':role,'confidence':.92}
    decision={'source_units':units,'opening_unit_id':'u0','payoff_unit_id':'u2','units':[{'unit_id':u['unit_id'],'classification':'redundant','action':'remove','confidence':.95,'reason':'bad_model_proposal','depends_on':[]} for u in units]}
    p=plan_candidate(c,segments=segs,semantics={},source_id='fixture',media='source.mp4',asr=path,directory=tmp_path/'plan',semantic_decision=decision)
    final=finish(tmp_path,segs,p)
    assert final['retained_spans']==[{'start_ms':0,'end_ms':5000},{'start_ms':10000,'end_ms':15000}]
    assert 'ten million dollars' in final['transcripts']['retained']
    assert final['audit']['semantic_cut_count']==1


def test_revoked_approval_invalidates_cached_planning(tmp_path,monkeypatch):
    import ideogen_pipeline.retention_edit_production as module
    ctx=SimpleNamespace(prior={'score':{'clips':[{'candidate_id':'a','start':0,'end':10}]},'diarize':{'segments':segments('I built a company.','I built a company that makes ten million dollars.')},'ingest':{'media_path':'source.mp4'}},job_dir=tmp_path,job=SimpleNamespace(id='fixture'),emit=lambda *a:None)
    from test_reference_dna_retrieval_v1 import build
    monkeypatch.setattr(module,'approved_hints',lambda:[build()])
    stage=module.RetentionEditPlannerStage();data=stage.run(ctx)
    assert stage.artifacts_ok(ctx,data)
    monkeypatch.setattr(module,'approved_hints',lambda:[])
    assert not stage.artifacts_ok(ctx,data)


def test_verified_stronger_opening_crosses_only_wordless_padding(tmp_path):
    segs=segments('Is your company the fastest growing in the world?','We were fastest to hit $100 million in revenue.','We kept growing to $300 million after another year.')
    for i,s in enumerate(segs):
        s['start']+=i*.6;s['end']+=i*.6
        for w in s['words']:w['start']+=i*.6;w['end']+=i*.6
    units=[{'semantic_unit_id':f's{i}','start_ms':round(s['start']*1000),'end_ms':round(s['end']*1000),'primary_story_role':role} for i,(s,role) in enumerate(zip(segs,['question','claim','conclusion']))]
    c={'candidate_id':'a','start':0,'end':16.2,'hook_unit_id':'s0','setup_context_unit_ids':['s0'],'payoff_reveal_unit_ids':['s2']}
    path=tmp_path/'asr.json';path.write_text(json.dumps({'data':{'segments':segs}}))
    # A model that keeps the original opening must not undo the verified entry.
    decision={'source_units':source_units(c,segs),'opening_unit_id':'u0','payoff_unit_id':'u2','units':[]}
    p=plan_candidate(c,segments=segs,semantics={'semantic_units':units},source_id='fixture',media='source.mp4',asr=path,directory=tmp_path/'plan',semantic_decision=decision)
    final=finish(tmp_path,segs,p)
    assert final['retained_spans'][0]['start_ms']==5600
    assert final['transcripts']['hook_after'].startswith('We were fastest')
    assert final['audit']['safety_status']=='safe'
    assert final['raw_selected_candidate']==c


def test_production_order_separates_selection_from_edits():
    from ideogen_pipeline.cli import _stages
    names=[s.name for s in _stages()]
    assert names.index('score')<names.index('retention_edit_planner')<names.index('micro_speech_cleanup')<names.index('safe_edit_execution')<names.index('render')<names.index('source_analysis')
