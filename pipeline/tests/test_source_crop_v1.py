import copy
import math
import pytest
from ideogen_pipeline.source_crop import centered_crop,crop_pixels,validate_crop
from ideogen_pipeline import edit_timeline
from ideogen_pipeline.clipping_styles import apply_layout_plan
from ideogen_pipeline.render.renderer import _timeline_video_graph

@pytest.mark.parametrize('preset,expected',[('free',[0,0,1920,1080]),('1:1',[420,0,1080,1080]),('3:4',[555,0,810,1080]),('4:3',[240,0,1440,1080]),('9:16',[656.25,0,607.5,1080])])
def test_source_geometry_and_normalized_equivalents(preset,expected):
    crop=centered_crop(1920,1080,preset)
    assert crop_pixels(crop,1920,1080)==pytest.approx(expected)
    assert crop['y']==0 and crop['height']==1
    assert [crop[k] for k in ('x','y','width','height')]==pytest.approx([expected[0]/1920,expected[1]/1080,expected[2]/1920,expected[3]/1080])

def test_portrait_source_maximum_square():
    assert crop_pixels(centered_crop(1080,1920,'1:1'),1080,1920)==[0,420,1080,1080]

@pytest.mark.parametrize('change',[{'width':2},{'x':-.1},{'height':0},{'x':math.nan},{'rotation_deg':90},{'crop_version':2}])
def test_invalid_crop_rejected(change):
    with pytest.raises(ValueError):validate_crop({**centered_crop(1920,1080),**change})

def timeline():
    return edit_timeline.resolve_timeline(config={'source_crop':centered_crop(1920,1080,'1:1'),'layout':{'frame_aspect_ratio':'1:1','fit_mode':'contain'},'captions':{'enabled':False}},media_path='/cached/source.mp4',clip_start=0,clip_end=2,retained_ranges=[(0,2)],words=[],events=[],trajectory={'fps':25,'frames':[[650,200,200,400]]},source_job_id='fixture',generation_run_id=None,source_width=1920,source_height=1080)

def test_square_crop_is_not_portrait_crop_followed_by_cover():
    t=timeline();v=t['tracks']['video'][0]
    assert v['camera']['frames']==[[420,0,1080,1080]]
    assert v['viewport']['aspect_ratio']=='1:1' and v['viewport']['fit_mode']=='fit'
    filters,_,_= _timeline_video_graph(t,output_size=(1080,1920))
    graph=';'.join(filters)
    assert 'scale=1080:1080' in graph and 'pad=' not in graph
    assert 'crop=' not in graph and 'media-crop' not in graph
    assert v['source_crop']==centered_crop(1920,1080,'1:1')

@pytest.mark.parametrize('style',['talking_head','podcast_dynamic','split_broll','educational'])
def test_manual_crop_and_frame_survive_clipping_styles(style):
    t=timeline();before=copy.deepcopy(t['tracks']['video'][0]);plan={'style_id':style,'caption_preset_id':'creator','events':[{'start_s':0,'end_s':2,'layout_id':'tight_subject','primary_media':before['source'],'secondary_media':None,'reason':'preset','confidence':None}],'fallback_reasons':[]}
    apply_layout_plan(t,plan,fast=True)
    assert t['tracks']['video'][0]['source_crop']==before['source_crop']
    assert t['tracks']['video'][0]['camera']['frames']==[[420,0,1080,1080]]
    assert t['layout_plan']['events'][0]['layout_id']=='full_subject'

def test_source_crop_saved_run_snapshot_roundtrip(tmp_path,monkeypatch):
    import json
    from ideogen_pipeline import config,generation_config
    from ideogen_pipeline.jobs import queue
    monkeypatch.setenv('IDEOGEN_HOME',str(tmp_path/'home'))
    job=queue.create_job('file','/fixture.mp4',json.dumps(config.Settings().to_json()))
    payload={'source_crop':centered_crop(1920,1080,'1:1'),'layout':{'frame_aspect_ratio':'1:1','fit_mode':'contain'},'captions':{'preset_id':'boxed_minimal'}}
    generation_config.save_project_config(job.id,payload)
    snapshot=generation_config.snapshot_run(job.id)
    assert snapshot['resolved_config']['source_crop']==payload['source_crop']
    assert snapshot['resolved_config']['layout']['frame_aspect_ratio']=='1:1'
    assert snapshot['resolved_config']['captions']['preset_id']=='boxed_minimal'
    assert generation_config.get_run_snapshot(snapshot['run_id'])==snapshot

def test_format_deferred_until_real_dimensions_and_matches_preview_geometry():
    from ideogen_pipeline.source_crop import centered_crop
    cfg={'source_crop':centered_crop(1920,1080,'1:1'),'layout':{'frame_aspect_ratio':'1:1','fit_mode':'contain'},'user_overrides':{'source_crop_pending':True},'captions':{'enabled':False}}
    t=edit_timeline.resolve_timeline(config=cfg,media_path='/fixture.mp4',clip_start=0,clip_end=2,retained_ranges=[(0,2)],words=[],events=[],trajectory={},source_job_id='fixture',generation_run_id=None,source_width=1080,source_height=1920)
    assert t['tracks']['video'][0]['source_crop']==centered_crop(1080,1920,'1:1')
    assert t['tracks']['video'][0]['camera']['frames']==[[0,420,1080,1080]]
    assert t['generation_config_snapshot']['user_overrides']['source_crop_pending'] is False
