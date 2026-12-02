"""Transcript-grounded clipping input; enrichment is explicit and budgeted."""
import os
import math
from .jobs.queue import Stage,StageError
from .source_analysis.story import build_story_semantics
from .candidates.chapter_map import build_chapter_map, SCHEMA_VERSION as CHAPTER_MAP_SCHEMA, MAX_SOURCE_DURATION_SEC
from .candidates.cache_identity import digest, PROVIDER_FIELDS


def evidence_input_identity(ctx):
    prior=ctx.prior or {}
    requested=os.environ.get('IDEOGEN_CHAPTER_LLM')=='1' and ctx.settings.llm_mode!='manual'
    try:
        return digest({'version':1,'chapter_map_schema':CHAPTER_MAP_SCHEMA,'requested':requested,
            'duration':(prior.get('ingest') or {}).get('probe',{}).get('duration_sec'),
            'segments':(prior.get('diarize') or prior.get('asr') or {}).get('segments'),
            'audio_events':(prior.get('events') or {}).get('timeline'),
            'provider':{key:getattr(ctx.settings,key,None) for key in PROVIDER_FIELDS} if requested else None})
    except (TypeError,ValueError,OverflowError): return None


class BudgetedStoryClient:
    """At most six model windows; remaining windows retain transcript rules."""
    def __init__(self,client,max_calls=6,max_prompt_characters=32000):
        self.client=client; self.model=getattr(client,'model',None)
        self.max_calls=max_calls; self.max_prompt_characters=max_prompt_characters
        self.calls=0; self.skipped=0

    def generate_json(self,prompt,schema):
        if self.calls>=self.max_calls or len(prompt)>self.max_prompt_characters:
            self.skipped+=1
            raise ValueError('Story enrichment budget reached; retain transcript rules')
        self.calls+=1
        return self.client.generate_json(prompt,schema)


class ClippingEvidenceStage(Stage):
    name='clipping_evidence'
    schema_version=3

    def artifacts_ok(self,ctx,data):
        expected=os.environ.get('IDEOGEN_CHAPTER_LLM')=='1' and ctx.settings.llm_mode!='manual'
        provenance=data.get('provenance') or {}
        identity=evidence_input_identity(ctx)
        inference=(data.get('story_semantics') or {}).get('provenance') or {}
        entirely_failed=expected and (provenance.get('enrichment_error') or
            (inference.get('llm_call_count',0)>0 and inference.get('llm_failure_count',0)>=inference.get('llm_call_count',0)))
        return bool(identity and data.get('input_evidence_identity')==identity and not entirely_failed and provenance.get('enrichment_requested',False)==expected and data.get('chapter_map'))

    def run(self,ctx):
        prior=ctx.prior or {}
        ingest=prior.get('ingest') or {}
        segments=(prior.get('diarize') or prior.get('asr') or {}).get('segments') or []
        if not segments:raise StageError('Clipping evidence requires a timestamped transcript')
        editing={'cuts':[],'transitions':[],'reframes':[],'zooms':[],'pattern_interrupts':[],'status':'unavailable'}
        try:
            raw_duration=ingest['probe']['duration_sec']
            duration=float(raw_duration)
            if isinstance(raw_duration,bool) or not math.isfinite(duration) or not 0 < duration <= MAX_SOURCE_DURATION_SEC:
                raise ValueError('outside metadata bounds')
        except (KeyError,TypeError,ValueError,OverflowError) as exc:
            raise StageError('Clipping evidence requires a valid positive source duration within 366 days') from exc
        events=(prior.get('events') or {}).get('timeline') or []
        requested=os.environ.get('IDEOGEN_CHAPTER_LLM')=='1' and ctx.settings.llm_mode!='manual'
        client=budgeted=None; error=None
        try:
            if requested:
                try:
                    from .scoring.llm import make_client
                    client=make_client(ctx.settings.llm_mode,gemini_model=ctx.settings.gemini_model,
                        ollama_model=ctx.settings.ollama_model,ollama_base_url=ctx.settings.ollama_base_url,
                        ollama_num_predict=max(4096,ctx.settings.ollama_num_predict),ollama_num_ctx=16384)
                    budgeted=BudgetedStoryClient(client)
                except Exception as exc:
                    error=f'{type(exc).__name__}: enrichment unavailable; using transcript rules'
            story=build_story_semantics(duration=duration,transcript_segments=segments,source_editing=editing,
                visual_units=[],caption_tracks=[],emphasis_events=[],title_hooks=[],audio_events=events,llm_client=budgeted)
        finally:
            if client is not None:
                try: client.unload()
                except Exception: pass
        chapter_map=build_chapter_map(duration_sec=duration,transcript_segments=segments,story_semantics=story,audio_events=events)
        return {'story_semantics':story,'chapter_map':chapter_map,'source_editing':editing,'status':'limited',
            'input_evidence_identity':evidence_input_identity(ctx),
            'provenance':{'method':'transcript_story_with_soft_chapter_map','enrichment_requested':requested,
                'model_calls':budgeted.calls if budgeted else 0,'budget_skipped_windows':budgeted.skipped if budgeted else 0,
                'enrichment_error':error,'visual_evidence':'not_required_for_selection',
                'chapter_filtering':False,'audience_response_prediction':False}}
