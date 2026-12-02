from types import SimpleNamespace
import sys
import pytest
from ideogen_pipeline.clipping_evidence import BudgetedStoryClient, ClippingEvidenceStage


def test_provider_budget_caps_actual_calls_even_after_failures():
    class Client:
        calls=0
        def generate_json(self,prompt,schema):
            self.calls+=1
            raise RuntimeError('offline')
    client=Client(); wrapper=BudgetedStoryClient(client,max_calls=2)
    for _ in range(5):
        with pytest.raises((RuntimeError,ValueError)): wrapper.generate_json('prompt',{})
    assert client.calls==wrapper.calls==2
    assert wrapper.skipped==3


def test_oversized_prompt_never_calls_provider():
    class Client:
        def generate_json(self,*args): raise AssertionError('Must not call')
    wrapper=BudgetedStoryClient(Client(),max_prompt_characters=3)
    with pytest.raises(ValueError): wrapper.generate_json('too long',{})
    assert wrapper.calls==0


def context():
    return SimpleNamespace(settings=SimpleNamespace(llm_mode='manual'),prior={
        'ingest':{'probe':{'duration_sec':45}},
        'asr':{'segments':[{'start':0,'end':10,'text':'What is the plan?','speaker':0}]}})


def test_default_stage_is_offline_and_map_does_not_filter_source(monkeypatch):
    monkeypatch.delenv('IDEOGEN_CHAPTER_LLM',raising=False)
    result=ClippingEvidenceStage().run(context())
    assert result['provenance']['model_calls']==0
    assert result['provenance']['chapter_filtering'] is False
    assert result['chapter_map']['chapters']
    assert ClippingEvidenceStage().artifacts_ok(context(),result)


def test_opt_in_provider_failure_falls_back_without_losing_transcript(monkeypatch):
    ctx=context(); ctx.settings.llm_mode='gemini'
    ctx.settings.gemini_model='offline'; ctx.settings.ollama_model='offline'
    ctx.settings.ollama_base_url='offline'; ctx.settings.ollama_num_predict=4096
    monkeypatch.setenv('IDEOGEN_CHAPTER_LLM','1')
    def fail(*args,**kwargs): raise RuntimeError('offline provider')
    monkeypatch.setitem(sys.modules,'ideogen_pipeline.scoring.llm',SimpleNamespace(make_client=fail))
    result=ClippingEvidenceStage().run(ctx)
    assert result['story_semantics']['semantic_units']
    assert result['provenance']['model_calls']==0
    assert 'unavailable' in result['provenance']['enrichment_error']
    assert not ClippingEvidenceStage().artifacts_ok(ctx,result)


def test_evidence_cache_changes_when_source_transcript_changes(monkeypatch):
    monkeypatch.delenv('IDEOGEN_CHAPTER_LLM',raising=False)
    ctx=context(); stage=ClippingEvidenceStage(); result=stage.run(ctx)
    ctx.prior['asr']['segments'][0]['text']='A different question?'
    assert not stage.artifacts_ok(ctx,result)


def test_provider_change_invalidates_opt_in_evidence(monkeypatch):
    from ideogen_pipeline.clipping_evidence import evidence_input_identity
    monkeypatch.setenv('IDEOGEN_CHAPTER_LLM','1')
    ctx=context(); ctx.settings.llm_mode='gemini'; ctx.settings.gemini_model='one'
    before=evidence_input_identity(ctx)
    ctx.settings.gemini_model='two'
    assert evidence_input_identity(ctx)!=before
