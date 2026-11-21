import json
from types import SimpleNamespace

import pytest

from ideogen_pipeline.candidates import stage as candidates_stage
from ideogen_pipeline.candidates import windows
from ideogen_pipeline.jobs.queue import StageError


def test_normal_clipping_still_fails_when_candidate_generation_is_empty(monkeypatch, tmp_path):
    curves = tmp_path / "curves.json"
    curves.write_text(json.dumps({
        "dynamics": [0.0] * 40, "grid_sec": 1.0,
        "arousal": [0.0] * 40, "arousal_grid_sec": 1.0,
    }))
    monkeypatch.setattr(candidates_stage, "detect_scenes", lambda media_path: [])
    monkeypatch.setattr(windows, "extract", lambda *args, **kwargs: [])
    ctx = SimpleNamespace(
        prior={
            "ingest": {"probe": {"duration_sec": 40.0}, "media_path": "media.mkv", "heatmap": None},
            "diarize": {"segments": [], "turns": []},
            "events": {"curves_path": str(curves), "timeline": []},
        },
        job_dir=tmp_path,
        emit=lambda *args, **kwargs: None,
    )
    with pytest.raises(StageError, match="No candidate moments found"):
        candidates_stage.CandidatesStage().run(ctx)


def fast_context(tmp_path):
    units, stories = [], []
    for i, topic in enumerate(['solar batteries', 'rail logistics', 'ocean robotics', 'medical staffing', 'cloud storage', 'farm irrigation', 'urban housing']):
        start=i*80_000
        ids=[f'q{i}',f'p{i}']
        for uid,a,b,role,text in [(ids[0],start,start+4000,'question',f'Why did {topic} revenue change?'),(ids[1],start+4000,start+24000,'payoff',f'{topic} generated 43 million dollars after we solved the key problem.')]:
            units.append({'semantic_unit_id':uid,'start_ms':a,'end_ms':b,'speaker_ids':['A'],'transcript':text,'semantic_summary':text,'primary_story_role':role,'secondary_roles':[],'confidence':.9,'references':{},'evidence':{}})
        stories.append({'story_id':f's{i}','start_ms':start,'end_ms':start+24000,'semantic_unit_ids':ids,'topic_summary':topic,'confidence':.9,'completeness':{'setup_complete':True,'claim_complete':True,'payoff_present':True,'conclusion_present':True,'unresolved':False,'next_topic_started':True,'likely_semantic_end_ms':start+24000}})
    story={'semantic_units':units,'story_segments':stories,'hooks':[], 'speech_signals':[], 'payoff_relationships':[]}
    curves=tmp_path/'curves.json';curves.write_text(json.dumps({'dynamics':[.5]*600,'rms':[.5]*600,'grid_sec':1,'arousal':[]}))
    return SimpleNamespace(prior={'ingest':{'probe':{'duration_sec':600},'media_path':'unused.mp4'},'diarize':{'segments':[], 'turns':[]},'events':{'curves_path':str(curves),'timeline':[]},'clipping_evidence':{'story_semantics':story,'source_editing':{'cuts':[],'status':'unavailable'}}},job_dir=tmp_path,emit=lambda *args:None,settings=SimpleNamespace(llm_mode='manual'),generation_config={})


@pytest.mark.parametrize('scene_artifact,expected_count,expected_outcome',[
    ([10,80],2,'success_with_detections'),
    (None,0,'unavailable'),
    ([],0,'success_no_detections'),
])
def test_fast_candidates_optional_scene_artifact(monkeypatch,tmp_path,scene_artifact,expected_count,expected_outcome):
    ctx=fast_context(tmp_path)
    if scene_artifact is not None:(tmp_path/'scenes.json').write_text(json.dumps(scene_artifact))
    monkeypatch.setattr(candidates_stage,'detect_scenes',lambda *args:pytest.fail('Fast clipping must not run scene detection'))
    result=candidates_stage.CandidatesStage().run(ctx)
    assert result['scene_count']==expected_count
    assert result['scene_detector_outcome']==expected_outcome
    assert bool(result['effective_weights'].get('scenes'))==bool(expected_count)
    assert result['candidates'] and result['selection_version']=='clip-selection-v2'
    assert 'source_analysis' not in ctx.prior
    assert (tmp_path/'scenes.json').exists()==(scene_artifact is not None)


def test_scene_fallback_keeps_portfolio_and_safety_cap(monkeypatch,tmp_path):
    ctx=fast_context(tmp_path)
    monkeypatch.setattr(candidates_stage,'detect_scenes',lambda *args:pytest.fail('Unexpected scene analysis'))
    without=candidates_stage.CandidatesStage().run(ctx)
    (tmp_path/'scenes.json').write_text('[10,80]')
    with_scenes=candidates_stage.CandidatesStage().run(ctx)
    assert without['target_clip_count']==with_scenes['target_clip_count']==12
    assert len(without['candidates'])>3
    assert [c['candidate_id'] for c in without['candidates']]==[c['candidate_id'] for c in with_scenes['candidates']]
