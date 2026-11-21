"""Transcript-grounded clipping input; full source enrichment runs after renders."""
from .jobs.queue import Stage,StageError
from .source_analysis.story import build_story_semantics


class ClippingEvidenceStage(Stage):
    name='clipping_evidence'
    schema_version=1

    def run(self,ctx):
        prior=ctx.prior or {}
        ingest=prior.get('ingest') or {}
        segments=(prior.get('diarize') or prior.get('asr') or {}).get('segments') or []
        if not segments:raise StageError('Clipping evidence requires a timestamped transcript')
        editing={'cuts':[],'transitions':[],'reframes':[],'zooms':[],'pattern_interrupts':[],'status':'unavailable'}
        story=build_story_semantics(duration=float(ingest['probe']['duration_sec']),transcript_segments=segments,source_editing=editing,visual_units=[],caption_tracks=[],emphasis_events=[],title_hooks=[],audio_events=(prior.get('events') or {}).get('timeline') or [],llm_client=None)
        return {'story_semantics':story,'source_editing':editing,'status':'limited','provenance':{'method':'existing_transcript_story_rules','model_calls':0,'visual_evidence':'not_required_for_selection'}}
