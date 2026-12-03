"""Exercise the real edit orchestration with every media operation replaced."""
import json
from pathlib import Path
import pytest
from ideogen_pipeline.clipping_styles import restore_published_layout, validate_layout_plan
from ideogen_pipeline.edits import render_clip as module
from ideogen_pipeline.edits.timeline import ClipEdit, Overlay


def test_published_camera_is_scoped_to_source_ranges_and_camera_mode():
    camera = {"frames": [[0, 0, 320, 576]], "fps": 25, "meta": {"speaker_change": "pan"}}
    previous = {
        "tracks": {"video": [{"camera": camera}]},
        "edit_decisions": {"retained_ranges_ms": [[1000, 3000], [5000, 7000]]},
        "camera_edit_mode": "pan",
    }
    ranges = [(1, 3), (5, 7)]
    restored = module._published_camera(previous, ranges, "pan")
    assert restored == camera and restored is not camera
    assert module._published_camera(previous, ranges, None) is None
    assert module._published_camera(previous, [(2, 4), (5, 7)], "pan") is None
    previous.pop("camera_edit_mode")
    previous["caption_corrections"] = {}
    assert module._published_camera(previous, ranges, None) is None


def test_published_layout_keeps_exact_timing_and_relocates_visuals(tmp_path, monkeypatch):
    cache = tmp_path / 'cache'
    downloaded = cache / 'pexels_v1' / 'stock.mp4'
    downloaded.parent.mkdir(parents=True)
    downloaded.write_bytes(b'asset metadata fixture')
    monkeypatch.setattr('ideogen_pipeline.config.cache_dir', lambda: cache)
    stock = r'C:\old\cache\pexels_v1\stock.mp4'
    previous = {
        'edit_decisions': {'retained_ranges_ms': [[1000, 3000], [5000, 7000]]},
        'layout_plan': {'events': [
            {'start_s': 0, 'end_s': 2, 'layout_id': 'split_top_broll',
             'primary_media': {'asset': 'old-source.mp4'}, 'secondary_asset_id': stock,
             'secondary_media': {'asset': stock, 'kind': 'video', 'source_start_s': 1.25,
                                 'provenance': {'source': 'pexels'}}},
            {'start_s': 2, 'end_s': 4, 'layout_id': 'full_subject'},
        ]},
    }
    args = dict(job_dir=tmp_path, media='current-source.mp4')
    assert restore_published_layout(previous, [(1, 3), (6, 8)], **args) is None
    plan = restore_published_layout(previous, [(1, 3), (5, 7)], **args)
    validate_layout_plan(plan, 4)
    first = plan['events'][0]
    assert first['layout_id'] == 'split_top_broll'
    assert first['primary_media']['asset'] == 'current-source.mp4'
    assert first['secondary_media']['asset'] == str(downloaded.resolve())
    assert first['secondary_media']['source_start_s'] == 1.25
    assert previous['layout_plan']['events'][0]['secondary_media']['asset'] == stock

    downloaded.unlink()
    plan = restore_published_layout(previous, [(1, 3), (5, 7)], **args)
    validate_layout_plan(plan, 4)
    assert [event['layout_id'] for event in plan['events']] == ['full_subject', 'full_subject']
    assert 'missing' in plan['fallback_reasons'][0]


def test_callout_requires_retained_spoken_claim_even_when_display_tail_survives(tmp_path, monkeypatch):
    from ideogen_pipeline import visual_callouts

    writes = []
    monkeypatch.setattr(visual_callouts, 'render_callout_card_png', lambda _, __, path: writes.append(path))
    words = [
        {'word': '$10', 'start': 2, 'end': 2.3, 'score': .99},
        {'word': 'million', 'start': 2.3, 'end': 2.7, 'score': .99},
    ]
    evidence = {'semantic_units': [{'start_ms': 1900, 'end_ms': 2900, 'transcript': '$10 million in revenue'}]}
    for ranges in ([(0, 1.5), (2.7, 6)], [(0, 2.3), (2.4, 6)]):
        timeline = {'duration_ms': 4000, 'tracks': {'overlay': []}}
        result = visual_callouts.build_visual_callouts(
            timeline=timeline, story_semantics=evidence, source_words=words,
            retained_ranges=ranges, out_dir=tmp_path, asset_stem='unique-render',
        )
        assert [item['reason'] for item in result['rejected']] == ['claim_removed_by_speech_cut']
        assert not timeline['tracks']['overlay'] and not writes

    timeline = {'duration_ms': 5000, 'tracks': {'overlay': []}}
    result = visual_callouts.build_visual_callouts(
        timeline=timeline, story_semantics=evidence, source_words=words,
        retained_ranges=[(0, 1), (2, 6)], out_dir=tmp_path, asset_stem='unique-render',
    )
    assert result['scheduled'][0]['start_ms'] == 1000
    assert writes[0].name.startswith('unique-render_callout_')


def test_entity_callout_starts_at_the_mention_and_disappears_with_it(tmp_path, monkeypatch):
    from ideogen_pipeline import visual_callouts

    (tmp_path / 'conor_benn.jpg').write_bytes(b'asset fixture')
    monkeypatch.setattr(visual_callouts, 'ENTITY_ASSETS_DIR', tmp_path)
    words = [
        {'word': 'Today', 'start': 1, 'end': 1.2},
        {'word': 'Conor', 'start': 4, 'end': 4.3},
        {'word': 'Benn', 'start': 4.3, 'end': 4.6},
    ]
    evidence = {'semantic_units': [{'start_ms': 900, 'end_ms': 4700, 'transcript': 'Today we discuss Conor Benn'}]}
    args = dict(story_semantics=evidence, source_words=words, out_dir=tmp_path)
    intact = {'duration_ms': 10000, 'tracks': {}}
    visual_callouts.build_visual_callouts(timeline=intact, retained_ranges=[(0, 10)], **args)
    assert intact['tracks']['overlay'][0]['start_ms'] == 4000
    cut = {'duration_ms': 9200, 'tracks': {'overlay': []}}
    visual_callouts.build_visual_callouts(timeline=cut, retained_ranges=[(0, 3.9), (4.7, 10)], **args)
    assert not cut['tracks']['overlay']


@pytest.mark.parametrize('verification_ok',[False,True])
def test_previous_generation_survives_verification_failure_and_success(tmp_path,monkeypatch,verification_ok):
    clips=tmp_path/'clips';clips.mkdir()
    old=clips/'clip_00.mp4';old.write_bytes(b'previous video sentinel')
    old_ass=clips/'clip_00.ass';old_ass.write_text('previous captions')
    old_timeline=clips/'clip_00.edit_timeline_v1.json';old_timeline.write_text('{}')
    stages={
        'ingest':{'media_path':str(tmp_path/'source.mp4'),'probe':{'width':1280,'height':720,'duration_sec':5}},
        'diarize':{'segments':[{'words':[{'word':'No','start':0.,'end':.1},{'word':'Hello','start':2.,'end':2.2}]}]},
        'events':{'timeline':[],'curves_path':str(tmp_path/'curves.json')},
        'score':{'clips':[{'start':0.,'end':5.,'score':50,'best_platform':'source_material'}]},
        'render':{'outputs':[{'clip':0,'path':str(old),'edit_timeline':str(old_timeline)}]},
    }
    for name,data in stages.items(): (tmp_path/f'{name}.json').write_text(json.dumps({'data':data}))
    (tmp_path/'settings.json').write_text('{}')
    (tmp_path/'curves.json').write_text(json.dumps({'rms':[.1],'grid_sec':1}))
    image = tmp_path / 'overlays' / 'run-a' / 'overlay.jpg'
    image.parent.mkdir(parents=True)
    image.write_bytes(b'image sentinel')
    before=(tmp_path/'render.json').read_bytes()
    monkeypatch.setattr(module,'source_index_for_output',lambda *args:0)
    monkeypatch.setattr(module.store,'edit_for_clip',lambda *args:ClipEdit(
        start=0,end=5,remove_dead_space=True,disabled_cuts=[0],cut_policy='manual',
        overlays=[
            Overlay('visible', 'cue', image_path=r'C:\old\jobs\old-id\overlays\run-a\overlay.jpg', start=2.3, end=4),
            Overlay('outside', 'old cue', image_path=str(tmp_path / 'missing.jpg'), start=3, end=4),
        ]))
    monkeypatch.setattr(module,'_trajectory_for',lambda *args:{
        'fps':10, 'frames':[[0,0,720,720]] * 50, 'cuts':[15, 30, 49],
    })
    monkeypatch.setattr(module.ffmpeg_bin,'supports_captions',lambda:False)
    monkeypatch.setattr(module.ass_mod,'mark_emphasis',lambda *args,**kwargs:None)
    monkeypatch.setattr(module.ass_mod,'build_ass',lambda *args,**kwargs:'new captions')
    monkeypatch.setattr(module.generation_config,'get_project_config',lambda *args:{'resolved_config':{'layout':{}}})
    def resolve(**kwargs):
        assert kwargs['retained_ranges'] == [(0, 2.35), (4.85, 5)]
        assert kwargs['executed_removals'] == [{
            'start':2.35, 'end':4.85, 'start_ms':2350, 'end_ms':4850,
        }]
        assert kwargs['trajectory']['cuts'] == [15, 24]
        return {'duration_ms':2500,'tracks':{'video':[{}],'captions':[],'headline':[],'overlay':[]}}
    monkeypatch.setattr(module.edit_timeline,'resolve_timeline',resolve)
    monkeypatch.setattr(module.edit_timeline,'save_timeline',lambda document,path:Path(path).write_text(json.dumps(document)))
    def render(document,path,*args,**kwargs):
        overlays = document['tracks']['overlay']
        assert [(item['id'], item['start_ms'], item['end_ms']) for item in overlays] == [('visible', 2300, 2500)]
        assert Path(overlays[0]['asset']) == image.resolve()
        Path(path).write_bytes(b'new video sentinel')
    monkeypatch.setattr(module.renderer,'render_timeline',render)
    monkeypatch.setattr(module.renderer,'verify_output',lambda *args:{'ok':verification_ok,'duration':1})
    if not verification_ok:
        with pytest.raises(RuntimeError,match='verification'): module.render_clip_edit(tmp_path,0,lambda *args:None)
        assert (tmp_path/'render.json').read_bytes()==before
    else:
        entry=module.render_clip_edit(tmp_path,0,lambda *args:None)
        assert Path(entry['path'])!=old
        assert json.loads((tmp_path/'render.json').read_text())['data']['outputs']==[entry]
        assert Path(entry['edit_timeline']).is_file()
    assert old.read_bytes()==b'previous video sentinel'
    assert old_ass.read_text()=='previous captions'
    assert old_timeline.read_text()=='{}'


@pytest.mark.parametrize('missing', ['timeline', 'overlay'])
def test_missing_edit_artifact_stops_before_any_render_work(tmp_path, monkeypatch, missing):
    stages={
        'ingest':{'media_path':'source.mp4','probe':{'duration_sec':20}},
        'diarize':{'segments':[]}, 'events':{'timeline':[]},
        'score':{'clips':[{'start':0,'end':20}]},
        'render':{'outputs':[{'clip':0,'edit_timeline':'/old/clips/missing.json'}]},
    }
    for name,data in stages.items(): (tmp_path/f'{name}.json').write_text(json.dumps({'data':data}))
    (tmp_path/'settings.json').write_text('{}')
    monkeypatch.setattr(module,'source_index_for_output',lambda *args:0)
    edit = ClipEdit(0, 20)
    if missing == 'overlay':
        edit.cut_policy = 'manual'
        edit.overlays.append(Overlay('missing', 'cue', image_path='overlays/run-a/missing.png'))
    monkeypatch.setattr(module.store, 'edit_for_clip', lambda *args: edit)
    monkeypatch.setattr(module,'_trajectory_for',lambda *args:pytest.fail('Camera work must not start'))
    before={p:p.read_bytes() for p in tmp_path.rglob('*.json')}
    error, message = (ValueError, 'Saved cut mapping is missing') if missing == 'timeline' else (FileNotFoundError, 'Overlay image missing')
    with pytest.raises(error, match=message):
        module.render_clip_edit(tmp_path,0,lambda *args:None)
    assert all(path.read_bytes()==raw for path,raw in before.items())
    assert not (tmp_path/'clips').exists()


def test_renderer_applies_crossfades_to_the_matching_internal_join(tmp_path, monkeypatch):
    timeline = {
        'schema_version': '1.0',
        'tracks': {
            'video': [{'source': {'asset': 'fixture', 'in_ms': 0, 'out_ms': 7000}, 'camera': {}}],
            'audio': [{}],
        },
        'edit_decisions': {
            'retained_ranges_ms': [[1000, 4000], [5000, 7000]],
            'removed_ranges': [
                {'start_ms': 0, 'end_ms': 1000, 'audio_crossfade_ms': 80},
                {'start': 2, 'end': 3, 'audio_crossfade_ms': 60},
                {'refined_left_boundary_ms': 4000, 'refined_right_boundary_ms': 5000, 'audio_crossfade_ms': 20},
            ],
        },
    }
    calls = []
    monkeypatch.setattr(module.renderer, 'render_clip', lambda *args, **kwargs: calls.append(kwargs))
    module.renderer.render_timeline(timeline, tmp_path/'output.mp4', None, None)
    assert len(calls) == 1
    assert calls[0]['retained_ranges'] == [(1, 4), (5, 7)]
    assert calls[0]['crossfades_ms'] == [20]
