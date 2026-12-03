from copy import deepcopy
import pytest
from ideogen_pipeline.video_intelligence.style_learning import (
    build_profiles, learned_template, face_crop, apply_style_timeline,
)
from test_reference_style_blueprint_v1 import inputs
from ideogen_pipeline.video_intelligence.calibration import predictions


def reviewed(b, r):
    return [{'baseline_id': b['baseline_id'], 'observation_id': o['observation_id'],
             'prediction_sha256': o['prediction_sha256'], 'human_verdict': 'CORRECT',
             'review_id': 'review_' + str(i)} for i, o in enumerate(predictions(r))]


def profile(confirm=True):
    b, r = inputs()
    b['artifacts']['result']['uri'] = 'artifact:sha256:' + 'a'*64
    return build_profiles([(b, r)], reviewed(b, r) if confirm else [])[0]


def timeline():
    return {'duration_ms': 10000, 'canvas': {'width': 1080, 'height': 1920},
            'generation_config_snapshot': {'user_overrides': {}},
            'tracks': {'video': [{'viewport': {}, 'source': {'width': 1920, 'height': 1080}, 'camera': {}}],
                       'captions': [{'style': {}}], 'headline': [{'style': {}, 'text': 'New source headline'}],
                       'logo': [], 'broll': [], 'music': [], 'sfx': []}}


def test_population_separation_and_determinism():
    b, r = inputs(); other = {**b, 'reference_id': 'other', 'population': 'Other'}
    b['artifacts']['result']['uri'] = 'artifact:sha256:' + 'a'*64
    out = build_profiles([(b, r), (other, {**r, 'reference_id': 'other'})], [])
    assert {p['population'] for p in out} == {'DoubleCoverage', 'Other'}
    assert out == build_profiles([(other, {**r, 'reference_id': 'other'}), (b, r)], [])


def test_unknown_ignored_unreviewed_preview_only():
    p = profile(False); t = learned_template(p)
    assert p['framing']['media_bbox']['state'] == 'UNREVIEWED'
    assert p['audio']['music_level_relation']['state'] == 'UNKNOWN'
    assert not t['execution_enabled'] and t['preview_rules']['media']['left'] == .1
    with pytest.raises(ValueError, match='review'): apply_style_timeline(timeline(), t)


def test_geometry_and_text_transferred_without_copying_content():
    t = learned_template(profile()); tl = timeline(); apply_style_timeline(tl, t)
    assert tl['tracks']['video'][0]['viewport']['width'] == .8
    assert tl['tracks']['video'][0]['viewport']['position'] == {'x': .5, 'y': .5}
    assert tl['tracks']['captions'][0]['style']['position'] == {'x': .5, 'y': .8}
    assert tl['tracks']['headline'][0]['text'] == 'New source headline'
    assert tl['learned_style_plan']['template_id'] == t['template_id']


def test_face_crop_and_two_person_fallback():
    box = {'x': .1, 'y': .2, 'width': .2, 'height': .3}
    crop, reason = face_crop(1920, 1080, .5625, [box], None, None)
    assert 0 <= crop['x'] < .1 and crop['x'] + crop['width'] <= 1
    assert reason == 'single_face'
    _, reason = face_crop(1920, 1080, .5625, [box, {**box, 'x': .7}], None, None)
    assert reason == 'two_person_context'
    crop, reason = face_crop(1920, 1080, .5625, [{**box, 'width': .7}], None, None)
    assert crop['width'] == 1 and reason == 'face_does_not_fit_target'


def test_manual_overrides_win_and_no_reference_assets_are_copied():
    t = learned_template(profile()); tl = timeline()
    tl['generation_config_snapshot']['user_overrides'] = {'manual_choices': {'caption': True, 'layout': True, 'headline': True}}
    before = deepcopy(tl['tracks']); apply_style_timeline(tl, t)
    assert tl['tracks'] == before
    assert not any('asset' in str(t[s]) for s in ('motion_preferences', 'broll_preferences', 'audio_preferences'))


def test_motion_bounded_and_safe_canvas_geometry():
    p = profile(); t = learned_template(p)
    assert 0 <= t['motion_preferences']['max_zoom'] <= 1.15
    assert t['rules']['hook']['max_width'] <= .92
    assert t['rules']['hook']['max_lines'] <= 3
    assert t['rules']['caption']['max_words'] <= 7


def test_rejected_geometry_never_becomes_supported():
    b, r = inputs(); reviews = reviewed(b, r)
    b['artifacts']['result']['uri'] = 'artifact:sha256:' + 'a'*64
    for row in reviews: row['human_verdict'] = 'INCORRECT'
    p = build_profiles([(b, r)], reviews)[0]
    assert p['framing']['media_bbox']['state'] == 'UNKNOWN'
    assert not learned_template(p)['execution_enabled']


def test_persistence_restart_and_canonical_hashes(tmp_path, monkeypatch):
    from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
    from ideogen_pipeline.video_intelligence.style_learning import persist_styles, style_catalog, load_template
    root = tmp_path/'registry'; reg = DatasetRegistry(root); p = profile()
    before = deepcopy(p); ts = persist_styles(reg, [p]); persist_styles(reg, [p])
    assert len(reg.read('learned_styles')) == 1 and len(reg.read('learned_style_catalogs')) == 1
    assert style_catalog(DatasetRegistry(root)) == ts and p == before
    monkeypatch.setenv('IDEOGEN_DATASET_REGISTRY', str(root))
    assert load_template(ts[0]['template_id']) == ts[0]
    manifest = reg.snapshot_manifest()
    assert 'learned_styles_v1.jsonl' in manifest['collections']
    assert reg.read('learned_styles')[0]['template']['sha256'] in manifest['artifact_sha256']
    with pytest.raises(ValueError): load_template('../../other')


def test_canonical_edit_timeline_integration_and_old_config(tmp_path, monkeypatch):
    from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
    from ideogen_pipeline.video_intelligence.style_learning import persist_styles
    from ideogen_pipeline.generation_config import validate_config
    from ideogen_pipeline.edit_timeline import resolve_timeline
    reg = DatasetRegistry(tmp_path/'registry'); t = persist_styles(reg, [profile()])[0]
    monkeypatch.setenv('IDEOGEN_DATASET_REGISTRY', str(reg.root))
    cfg = validate_config({'layout': {'learned_template_id': t['template_id']}, 'captions': {'enabled': False}, 'title_hook': {'enabled': False}})
    tl = resolve_timeline(config=cfg, media_path='/new.mp4', clip_start=0, clip_end=10, retained_ranges=[(0, 10)],
                          words=[], events=[], trajectory={}, source_job_id='new', generation_run_id=None, source_width=1920, source_height=1080)
    assert tl['schema_version'] == '1.0' and tl['learned_style_plan']['template_id'] == t['template_id']
    assert tl['edit_decisions']['retained_ranges_ms'] == [[0, 10000]]
    assert validate_config({'layout': {'template_id': 'minimal_punch'}})['layout']['template_id'] == 'minimal_punch'
    with pytest.raises(ValueError, match='Choose'): validate_config({'layout': {'template_id': 'minimal_punch', 'learned_template_id': t['template_id']}})


def test_caption_manual_fields_and_headline_geometry():
    p = profile(); p['headline']['bbox'] = {**p['captions']['bbox'], 'value': {'x': .1, 'y': .1, 'width': .8, 'height': .1}}
    tl = timeline(); tl['tracks']['captions'][0]['style'] = {'size': 101, 'font': 'Anton', 'base_color': '#ff0000'}
    tl['generation_config_snapshot']['user_overrides'] = {'caption_settings_manual_fields': ['size', 'font', 'text']}
    apply_style_timeline(tl, learned_template(p))
    s = tl['tracks']['captions'][0]['style']
    assert (s['size'], s['font'], s['base_color']) == (101, 'Anton', '#ff0000')
    assert tl['tracks']['headline'][0]['position'] == {'x': .5, 'y': .2}


def test_speaker_changes_use_cached_faces_without_model_calls():
    t = learned_template(profile()); tl = timeline(); tl['edit_decisions'] = {'retained_ranges_ms': [[0, 10000]]}
    obs = [{'timestamp': time, 'faces': [{'bbox': {'x': x, 'y': .2, 'width': .1, 'height': .2}, 'confidence': .95}]} for time, x in [(0, .1), (1, .1), (4, .7), (5, .7), (8, .7)]]
    apply_style_timeline(tl, t, observations=obs)
    cam = tl['tracks']['video'][0]['camera']
    assert cam['meta']['model_calls'] == 0 and cam['frames'][0][0] < cam['frames'][125][0]
    assert len(cam['frames']) == 250


@pytest.mark.parametrize("mode", ["locked", "pan"])
def test_reference_style_respects_camera_mode_from_cached_evidence(mode):
    tl = timeline()
    tl['generation_config_snapshot']['user_overrides'] = {'manual_choices': {'camera': True}}
    video = tl['tracks']['video'][0]
    frame = [100, 0, 320, 576]
    frames = [frame, frame if mode == 'locked' else [350, 0, 320, 576]]
    video['camera'] = {'fps': 25, 'frames': frames, 'meta': {
        'method': 'cached_faces_v1', 'speaker_change': mode,
    }}
    apply_style_timeline(tl, learned_template(profile()), observations=[{
        'timestamp': 0, 'faces': [{'confidence': .95, 'bbox': {
            'x': .7, 'y': .2, 'width': .1, 'height': .2,
        }}],
    }])
    assert video['camera']['meta']['speaker_change'] == mode
    assert len({tuple(frame) for frame in video['camera']['frames']}) == (1 if mode == 'locked' else 2)


def test_clusters_need_repeated_support_and_do_not_merge_populations():
    entries = []
    for i, y in enumerate([.7, .7, .7, .9, .9, .9]):
        b, r = inputs(); b['reference_id'] = r['reference_id'] = 'r' + str(i); b['baseline_id'] += str(i)
        b['artifacts']['result']['uri'] = 'artifact:sha256:' + 'a'*64
        r['text']['observations'][0]['bbox']['y'] = y-.1
        entries.append((b, r))
    profiles = build_profiles(entries, [])
    assert len(profiles) == 2 and sorted(len(p['source_references']) for p in profiles) == [3, 3]
    assert all(not learned_template(p)['execution_enabled'] for p in profiles)


def test_confirmed_broll_uses_only_new_clip_assets_and_bounded_density():
    p = profile()
    for k, value in [('mode', 'FULL'), ('events_per_10s', 1), ('average_duration_ms', 1500)]:
        p['broll'][k] = {**p['broll'][k], 'value': value, 'state': 'CONFIRMED'}
    tl = timeline(); media = {'asset': '/new_local_licensed.mp4', 'provenance': {'license': 'user'}}
    tl['layout_plan'] = {'events': [{'start_s': 0, 'end_s': 5, 'start_ms': 0, 'end_ms': 5000, 'layout_id': 'split_top_broll', 'secondary_media': media},
                                      {'start_s': 5, 'end_s': 10, 'start_ms': 5000, 'end_ms': 10000, 'layout_id': 'split_top_broll', 'secondary_media': media}]}
    apply_style_timeline(tl, learned_template(p))
    used = [e for e in tl['layout_plan']['events'] if e.get('secondary_media')]
    assert len(used) == 1 and used[0]['end_s'] == 1.5 and used[0]['secondary_media'] == media
    assert tl['tracks']['music'] == [] and tl['tracks']['sfx'] == []


def test_learned_reframing_executes_camera_instead_of_locking_first_crop(tmp_path, monkeypatch):
    import subprocess
    from ideogen_pipeline.edit_timeline import resolve_timeline
    from ideogen_pipeline.render import renderer, ffmpeg_bin
    from ideogen_pipeline.source_crop import centered_crop
    from PIL import Image
    media = tmp_path/'source.mp4'
    subprocess.run([ffmpeg_bin.ffmpeg(), '-v', 'error', '-y', '-f', 'lavfi', '-i',
                    'color=red:s=640x360:r=25:d=1,drawbox=x=320:y=0:w=320:h=360:color=blue:t=fill',
                    '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000', '-t', '1', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', str(media)], check=True, timeout=30)
    cfg = {'captions': {'enabled': False}, 'title_hook': {'enabled': False}, 'source_crop': centered_crop(640, 360, '9:16')}
    tl = resolve_timeline(config=cfg, media_path=str(media), clip_start=0, clip_end=1, retained_ranges=[(0, 1)], words=[], events=[],
                          trajectory={}, source_job_id='fixture', generation_run_id=None, source_width=640, source_height=360)
    tl['render_profile'] = {'id': 'fixture', 'width': 720, 'height': 1280}
    v = tl['tracks']['video'][0]; v['viewport'].update(width=1, height=1, position={'x': .5, 'y': .5}, fit_mode='fit')
    v['camera'] = {'fps': 25, 'frames': [[0, 0, 200, 360]]*12+[[440, 36, 160, 288]]*13, 'meta': {'method': 'learned_face_geometry'}}
    monkeypatch.setattr(renderer, 'cuda_scale_available', lambda: False)
    monkeypatch.setattr(renderer, 'nvenc_available', lambda: False)
    destination = tmp_path/'result.mp4'; renderer.render_timeline(tl, destination, None, None, timeout=90)
    assert any('CPU zoom fallback' in warning for warning in tl['render_warnings'])
    colors = []
    for index, time in enumerate((.2, .8)):
        image = tmp_path/f'{index}.png'
        subprocess.run([ffmpeg_bin.ffmpeg(), '-v', 'error', '-y', '-ss', str(time), '-i', str(destination), '-frames:v', '1', str(image)], check=True, timeout=30)
        with Image.open(image) as frame: colors.append(frame.convert('RGB').getpixel((frame.width//2, frame.height//2)))
    assert colors[0][0] > 180 and colors[0][2] < 60
    assert colors[1][2] > 180 and colors[1][0] < 60


def test_style_api_reads_without_rebuilding_or_mutating(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
    from ideogen_pipeline.video_intelligence.style_learning import persist_styles
    from backend import video_intelligence_calibration_api as api
    reg = DatasetRegistry(tmp_path/'registry'); ts = persist_styles(reg, [profile()])
    monkeypatch.setattr(api, 'registry', lambda: DatasetRegistry(reg.root))
    app = FastAPI(); app.include_router(api.router); client = TestClient(app)
    files = {str(p): p.read_bytes() for p in reg.root.rglob('*') if p.is_file()}
    response = client.get('/learning/calibration/styles')
    assert response.status_code == 200 and response.json()['styles'] == ts
    assert files == {str(p): p.read_bytes() for p in reg.root.rglob('*') if p.is_file()}


def test_unsupported_audio_does_not_enable_music_or_sfx(tmp_path, monkeypatch):
    from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
    from ideogen_pipeline.video_intelligence.style_learning import persist_styles, configure_learned
    reg = DatasetRegistry(tmp_path/'registry'); t = persist_styles(reg, [profile()])[0]
    monkeypatch.setenv('IDEOGEN_DATASET_REGISTRY', str(reg.root))
    config = {'layout': {'learned_template_id': t['template_id']}, 'music': {'mode': 'off'}, 'sfx': {'mode': 'off'}, 'broll': {'mode': 'off'}}
    before = deepcopy(config); applied = configure_learned(config)
    assert config == before and applied['music'] == before['music'] and applied['sfx'] == before['sfx'] and applied['broll']['mode'] == 'off'


def test_selecting_template_clears_inherited_alternative(tmp_path, monkeypatch):
    from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
    from ideogen_pipeline.video_intelligence.style_learning import persist_styles
    from ideogen_pipeline.generation_config import merge_config_overrides
    reg = DatasetRegistry(tmp_path/'registry'); t = persist_styles(reg, [profile()])[0]
    monkeypatch.setenv('IDEOGEN_DATASET_REGISTRY', str(reg.root))
    learned = merge_config_overrides({'layout': {'template_id': 'minimal_punch'}}, {'layout': {'learned_template_id': t['template_id']}})
    assert 'template_id' not in learned['layout']
    base = merge_config_overrides(learned, {'layout': {'template_id': 'minimal_punch'}})
    assert 'learned_template_id' not in base['layout']
