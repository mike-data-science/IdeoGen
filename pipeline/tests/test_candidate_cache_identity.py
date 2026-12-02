from types import SimpleNamespace
from ideogen_pipeline.candidates.cache_identity import candidate_input_identity


def context(tmp_path):
    path=tmp_path/'curves.json'; path.write_text('{"rms":[1]}')
    return SimpleNamespace(job_dir=tmp_path,settings=SimpleNamespace(llm_mode='manual'),generation_config={},prior={
        'ingest':{'probe':{'duration_sec':10}},'diarize':{'segments':[{'start':0,'end':2,'text':'Hello'}]},
        'events':{'curves_path':str(path)},'clipping_evidence':{'story_semantics':{'semantic_units':[]},'chapter_map':{'chapters':[]}}})


def test_same_file_path_with_changed_curves_invalidates_cache(tmp_path):
    ctx=context(tmp_path); before=candidate_input_identity(ctx)
    (tmp_path/'curves.json').write_text('{"rms":[2]}')
    assert candidate_input_identity(ctx)!=before


def test_restored_curves_are_used_for_cache_identity(tmp_path):
    ctx = context(tmp_path)
    ctx.prior['events']['curves_path'] = r'C:\old\jobs\source\curves.json'
    before = candidate_input_identity(ctx)
    assert before is not None
    (tmp_path/'curves.json').write_text('{"rms":[2]}')
    assert candidate_input_identity(ctx) != before


def test_story_transcript_and_provider_changes_invalidate(tmp_path):
    ctx=context(tmp_path); identities=[candidate_input_identity(ctx)]
    ctx.prior['clipping_evidence']['story_semantics']['semantic_units']=[{'id':'new'}]
    identities.append(candidate_input_identity(ctx))
    ctx.prior['diarize']['segments'][0]['text']='Different words'
    identities.append(candidate_input_identity(ctx))
    ctx.settings.llm_mode='gemini'; identities.append(candidate_input_identity(ctx))
    assert len(set(identities))==4


def test_chapter_map_relevant_only_when_discovery_is_enabled(tmp_path,monkeypatch):
    ctx=context(tmp_path); monkeypatch.delenv('IDEOGEN_DISCOVERY_WINDOWS',raising=False)
    baseline=candidate_input_identity(ctx)
    ctx.prior['clipping_evidence']['chapter_map']['chapters']=[{'id':'one'}]
    assert candidate_input_identity(ctx)==baseline
    monkeypatch.setenv('IDEOGEN_DISCOVERY_WINDOWS','1')
    enabled=candidate_input_identity(ctx)
    ctx.prior['clipping_evidence']['chapter_map']['chapters']=[{'id':'two'}]
    assert candidate_input_identity(ctx)!=enabled


def test_no_identity_for_non_metadata_or_missing_inputs(tmp_path):
    ctx=context(tmp_path); ctx.prior['events']['curves_path']=str(tmp_path/'video.mp4')
    assert candidate_input_identity(ctx) is None
    ctx.prior['events']['curves_path']=str(tmp_path/'missing.json')
    assert candidate_input_identity(ctx) is None


def test_caption_style_does_not_repeat_selection_but_duration_does(tmp_path):
    ctx=context(tmp_path); baseline=candidate_input_identity(ctx)
    ctx.generation_config['caption_preset']='different-font'
    assert candidate_input_identity(ctx)==baseline
    ctx.generation_config['clip_length']={'min_seconds':30,'max_seconds':60}
    assert candidate_input_identity(ctx)!=baseline


def test_malformed_checkpoint_metadata_never_counts_as_cache_hit(tmp_path):
    ctx=context(tmp_path)
    ctx.prior['source_analysis']=['invalid']
    assert candidate_input_identity(ctx) is None
    ctx.prior['source_analysis']={}
    ctx.prior['ingest']['probe']='invalid'
    assert candidate_input_identity(ctx) is None


def test_candidate_artifact_rejects_stale_source_identity(tmp_path,monkeypatch):
    from ideogen_pipeline.candidates.stage import CandidatesStage
    from ideogen_pipeline.candidates.clip_plan import selection_policy
    monkeypatch.delenv('IDEOGEN_DISCOVERY_WINDOWS',raising=False)
    ctx=context(tmp_path)
    data={'selection_policy':selection_policy(),'target_clip_count':12,
        'discovery_windows_enabled':False,'input_evidence_identity':candidate_input_identity(ctx)}
    assert CandidatesStage().artifacts_ok(ctx,data)
    ctx.prior['diarize']['segments'][0]['text']='Updated transcript'
    assert not CandidatesStage().artifacts_ok(ctx,data)


def test_legacy_score_cache_depends_on_actual_windows(tmp_path):
    from ideogen_pipeline.scoring.stage import ScoreStage, _legacy_input_identity
    ctx=context(tmp_path)
    ctx.prior['candidates']={'input_evidence_identity':'source-one','candidates':[{'start':0,'end':5}]}
    data={'portfolio_maximum':12,'input_candidates_identity':_legacy_input_identity(ctx)}
    assert ScoreStage().artifacts_ok(ctx,data)
    ctx.prior['candidates']['candidates'][0]['start']=1
    assert not ScoreStage().artifacts_ok(ctx,data)
