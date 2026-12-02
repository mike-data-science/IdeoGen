import json
import random
import subprocess
from pathlib import Path

import pytest
from ideogen_pipeline.gaming_split import validate,game_region,overlaps,pixels,attach,graph,resolve_gameplay_fit


@pytest.mark.parametrize('box',[[0,0,.25,.3],[.75,0,.25,.3],[0,.7,.25,.3],[.75,.7,.25,.3],[.3,.3,.4,.4]])
def test_game_crop_excludes_entire_camera_panel(box):
    face=pixels(box,1920,1080);crop=game_region(1920,1080,face,1080/1248)
    assert not overlaps(face,crop)
    assert all(v%2==0 for v in crop)
    assert crop[0]>=0 and crop[1]>=0 and crop[0]+crop[2]<=1920 and crop[1]+crop[3]<=1080


def test_many_panel_positions_are_disjoint():
    rng=random.Random(7)
    for _ in range(200):
        w,h=rng.uniform(.1,.45),rng.uniform(.1,.45)
        face=pixels([rng.uniform(0,1-w),rng.uniform(0,1-h),w,h],1920,1080)
        crop=game_region(1920,1080,face,.8654)
        assert not overlaps(face,crop)


def test_missing_camera_or_overlapping_manual_game_crop_is_rejected():
    with pytest.raises(ValueError):validate({'mode':'facecam_game'})
    with pytest.raises(ValueError):game_region(640,360,[0,0,160,120],.86,[0,0,1,1])
    with pytest.raises(ValueError):game_region(640,360,[0,0,640,360],.86)


def test_adaptive_fit_reveals_more_horizontal_gameplay_without_losing_height():
    options = validate({'facecam': [0, .5, .44, .5], 'top_share': .35, 'gameplay_view': 'crop', 'adaptive_fit': True})
    face = pixels(options['facecam'], 1920, 1080)
    fixed_top, fixed = resolve_gameplay_fit((1920, 1080), face, {**options, 'adaptive_fit': False}, 1080, 1920)
    top, wider = resolve_gameplay_fit((1920, 1080), face, options, 1080, 1920)
    assert fixed_top == 672
    assert fixed_top < top <= 1152
    assert wider[2] > fixed[2] * 1.10
    assert wider[3] == fixed[3]
    assert not overlaps(face, wider)


def test_adaptive_fit_keeps_the_requested_split_when_safe_width_cannot_grow():
    options = validate({'facecam': [0, 0, .7, 1], 'gameplay_view': 'crop', 'adaptive_fit': True})
    face = pixels(options['facecam'], 1920, 1080)
    fit = resolve_gameplay_fit((1920, 1080), face, options, 1080, 1920)
    assert fit == resolve_gameplay_fit((1920, 1080), face, {**options, 'adaptive_fit': False}, 1080, 1920)


@pytest.mark.parametrize('value',[float('nan'),float('inf'),True,-.1,.9])
def test_invalid_split_ratio(value):
    with pytest.raises(ValueError):validate({'facecam':[0,0,.25,.3],'top_share':value})


def test_other_source_requires_background_and_finite_offset():
    with pytest.raises(ValueError):validate({'mode':'source_gameplay'})
    with pytest.raises(ValueError):validate({'mode':'source_gameplay','gameplay_asset':'x.mp4','gameplay_start_s':float('nan')})


def test_fill_crop_preserves_source_center_when_facecam_is_close_to_it():
    facecam = pixels([0, .5, .44, .5], 1280, 720)
    crop = game_region(1280, 720, facecam, 1080 / 1152)
    x, y, w, h = crop
    assert x == 572
    assert x < 640 < x + w and y < 360 < y + h
    assert not overlaps(facecam, crop)


def test_centered_action_keeps_both_sides_of_the_source_center(tmp_path):
    timeline = fixture_timeline(tmp_path / 'source.mp4')
    attach(timeline, {'facecam': [0, .5, .44, .5]})
    plan = timeline['gaming_split']
    graph(plan, 1080, 1920, 1)
    geometry = plan['render_geometry']
    left, _, width, _ = geometry['game_crop_px']
    assert left + width / 2 == pytest.approx(320, abs=1)
    assert left < 200 < 440 < left + width
    assert geometry['gameplay_mask_px'] is None
    assert overlaps(geometry['primary_crop_px'], geometry['game_crop_px'])
    assert (geometry['top_height'], geometry['bottom_height']) == (768, 1152)


def fixture_timeline(source):
    from ideogen_pipeline.edit_timeline import resolve_timeline
    from ideogen_pipeline.generation_config import system_default_config
    cfg=system_default_config();cfg['captions']['enabled']=False;cfg['title_hook']['enabled']=False
    return resolve_timeline(config=cfg,media_path=str(source),clip_start=0,clip_end=6,retained_ranges=[(0,2),(4,6)],words=[],events=[],trajectory={'fps':30,'frames':[]},source_job_id='fixture',generation_run_id=None,source_width=640,source_height=360)


def test_persistent_layout_keeps_edit_decisions_and_audio(tmp_path):
    timeline=fixture_timeline(tmp_path/'source.mp4')
    audio=json.dumps(timeline['tracks']['audio'],sort_keys=True);decisions=json.dumps(timeline['edit_decisions'],sort_keys=True)
    attach(timeline,{'facecam':[0,0,.25,1/3]})
    assert json.dumps(timeline['tracks']['audio'],sort_keys=True)==audio
    assert json.dumps(timeline['edit_decisions'],sort_keys=True)==decisions
    assert 'layout_plan' not in timeline
    assert timeline['gaming_split']['source_audio_only']
    filters,assets=graph(timeline['gaming_split'],720,1280,1)
    assert '[vc]split=2' in filters[0] and not assets


def test_gaming_hook_is_saved_for_the_thumbnail_and_captions_follow_the_seam(tmp_path):
    timeline = fixture_timeline(tmp_path / 'source.mp4')
    timeline['tracks']['headline'] = [{'text': 'The opening hook', 'start_ms': 0, 'end_ms': 4000}]
    timeline['tracks']['captions'] = [{'style': {}}]
    attach(timeline, {'facecam': [0, .5, .44, .5]})
    assert timeline['tracks']['headline'] == []
    assert timeline['thumbnail_headline']['text'] == 'The opening hook'
    plan = timeline['gaming_split']
    graph(plan, 1080, 1920, 1)
    y = timeline['tracks']['captions'][0]['style']['position']['y']
    assert y == pytest.approx(plan['render_geometry']['top_height'] / 1920 + .045)


def test_real_split_and_background_loop_preserve_only_source_audio(tmp_path,monkeypatch):
    import numpy as np
    from ideogen_pipeline.render import renderer,ffmpeg_bin
    monkeypatch.setattr(renderer,'OUT_W',180);monkeypatch.setattr(renderer,'OUT_H',320)
    monkeypatch.setattr(renderer,'cuda_scale_available',lambda:False)
    monkeypatch.setattr(renderer,'nvenc_available',lambda:False)
    source=tmp_path/'source.mp4';background=tmp_path/'game.mp4'
    def make(path,duration,tone,filter):
        subprocess.run([ffmpeg_bin.ffmpeg(),'-nostdin','-v','error','-y','-f','lavfi','-i',f'color=c=blue:size=640x360:rate=30:duration={duration}','-f','lavfi','-i',f'sine=frequency={tone}:sample_rate=48000:duration={duration}','-vf',filter,'-c:v','libx264','-preset','ultrafast','-c:a','aac',str(path)],check=True,capture_output=True,timeout=20)
    make(source,6,440,'drawbox=x=0:y=0:w=160:h=120:color=magenta:t=fill,drawbox=x=300:y=160:w=40:h=40:color=lime:t=fill')
    make(background,1,1400,'drawbox=x=250:y=200:w=80:h=80:color=green:t=fill')
    for mode, view in [('facecam_game', 'crop'), ('facecam_game', 'full'), ('source_gameplay', None)]:
        t=fixture_timeline(source);opts={'mode':mode,'facecam':[0,0,.25,1/3]}
        if view:
            opts['gameplay_view'] = view
        if mode=='source_gameplay':opts['gameplay_asset']=str(background)
        attach(t,opts);t['render_profile']={'id':'gaming-test','width':180,'height':320}
        out=tmp_path/(f'{mode}-{view}.mp4');renderer.render_timeline(t,out,None,None,timeout=40)
        quality=renderer.verify_output(out,4);assert quality['ok'] and quality['av_sync_delta']<.08
        frame=subprocess.run([ffmpeg_bin.ffmpeg(),'-nostdin','-v','error','-ss','2.5','-i',str(out),'-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-'],capture_output=True,check=True).stdout
        image=np.frombuffer(frame,dtype=np.uint8).reshape(320,180,3)
        if mode=='facecam_game':
            seam = t['gaming_split']['render_geometry']['top_height']
            assert seam == 128
            lower=image[seam:];magenta=(lower[:,:,0]>150)&(lower[:,:,2]>150)&(lower[:,:,1]<70)
            assert magenta.mean()<.001
            assert (image[25:80,:,0]>150).mean()>.8
            assert (lower[:, :, 1] > 180).any(), 'center gameplay should remain visible'
            geometry = t['gaming_split']['render_geometry']
            if view == 'crop':
                assert geometry['gameplay_mask_px'] is None
                assert np.all(lower[:, :, :3].max(axis=2) > 100), 'gameplay fills the pane without a mask or padding'
            else:
                assert geometry['game_crop_px'] == [0, 0, 640, 360]
                assert lower[0, 90].max() < 40 and lower[-1, 90].max() < 40
                assert geometry['gameplay_foreground_zoom'] == 1.12
        audio=subprocess.run([ffmpeg_bin.ffmpeg(),'-nostdin','-v','error','-i',str(out),'-map','0:a:0','-ar','48000','-ac','1','-f','f32le','-'],capture_output=True,check=True).stdout
        samples=np.frombuffer(audio,dtype=np.float32);spectrum=abs(np.fft.rfft(samples));freq=np.fft.rfftfreq(len(samples),1/48000)
        energy=lambda f:spectrum[(freq>f-10)&(freq<f+10)].max()
        assert energy(440)>energy(1400)*20


def test_generation_config_accepts_both_modes_and_rejects_missing_regions():
    from ideogen_pipeline.generation_config import validate_config
    cfg=validate_config({'layout':{'gaming_split':{'facecam':[0,0,.25,.3]}}})
    assert cfg['layout']['gaming_split']['top_share']==.40
    assert cfg['layout']['gaming_split']['gameplay_view'] == 'center'
    assert cfg['layout']['gaming_split']['adaptive_fit'] is False
    cfg=validate_config({'layout':{'gaming_split':{'mode':'source_gameplay','gameplay_asset':'game.mp4'}}})
    assert cfg['layout']['gaming_split']['top_share']==.5
    with pytest.raises(ValueError):validate_config({'layout':{'gaming_split':{'facecam':[0,0,2,1]}}})


def test_background_rejects_reusing_source_asset(tmp_path):
    source=tmp_path/'source.mp4';source.write_bytes(b'not decoded')
    with pytest.raises(ValueError,match='separate gameplay'):
        attach(fixture_timeline(source),{'mode':'source_gameplay','gameplay_asset':str(source)})


def test_background_uses_relocated_media_before_probing(tmp_path, monkeypatch):
    from types import SimpleNamespace
    source = tmp_path / 'source.mp4'
    background = tmp_path / 'creative_assets' / 'game.mp4'
    background.parent.mkdir()
    background.write_bytes(b'metadata fixture')
    saved = r'C:\old\jobs\original\creative_assets\game.mp4'

    def probe(path):
        assert path == background.resolve()
        return SimpleNamespace(duration_sec=20, width=1280, height=720)

    monkeypatch.setattr('ideogen_pipeline.ingest.normalize.probe', probe)
    timeline = fixture_timeline(source)
    attach(timeline, {'mode': 'source_gameplay', 'gameplay_asset': saved}, project_dir=tmp_path)
    assert timeline['gaming_split']['gameplay_asset'] == str(background.resolve())
    assert timeline['gaming_split']['options']['gameplay_asset'] == saved
