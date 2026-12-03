import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from ideogen_pipeline import clipping_styles as styles, generation_config
from ideogen_pipeline.captions.ass import Word
from ideogen_pipeline.camera.stage import CameraStage
from ideogen_pipeline.clipping_fast import construct_timeline
from ideogen_pipeline.render import renderer


def plan(tmp_path, style='talking_head', assets=(), events=(), analysis=None, duration=20):
    return styles.build_layout_plan(requested=style, media=tmp_path/'source.mp4', ranges=[(100,100+duration)],
        segments=[{'start':100,'end':100+duration,'speaker':'A'}], analysis=analysis or {},
        words=[Word('software',4,4.3),Word('payments',12,12.3)], events=events, assets=assets)


def asset(tmp_path):
    p=tmp_path/'asset.jpg';p.write_bytes(b'fixture')
    return {'asset':str(p),'kind':'image','tags':['software','payments'],'provenance':{'origin':'user_provided'}}


def test_exact_four_styles_auto_and_unknown():
    assert len(styles.STYLES)==4
    assert styles.choose_style('auto',[{'speaker':'A'},{'speaker':'B'}],[],'',[])=='podcast_dynamic'
    assert styles.choose_style('auto',[{}],[],'',[])=='talking_head'
    with pytest.raises(ValueError):styles.choose_style('rainbow',[],[],'',[])


def test_asset_topic_and_provenance_required(tmp_path):
    a=asset(tmp_path)
    assert styles.relevant_assets([a],'software works')==[a]
    assert not styles.relevant_assets([a],'emotional reaction')
    a.pop('provenance');assert not styles.relevant_assets([a],'software')


def test_auto_educational_only_supported_story_and_asset(tmp_path):
    a=asset(tmp_path)
    assert styles.choose_style('auto',[{'speaker':'A'}],[a],'software',[{'primary_story_role':'explanation'}])=='educational'


def test_split_missing_media_falls_back(tmp_path):
    p=plan(tmp_path,'split_broll')
    assert p['style_id']=='talking_head' and p['fallback_reasons']
    styles.validate_layout_plan(p,20)


@pytest.mark.parametrize('style,layout',[('split_broll','split_top_broll'),('educational','full_broll')])
def test_sparse_related_insert_and_source_return(tmp_path,style,layout):
    p=plan(tmp_path,style,[asset(tmp_path)])
    styles.validate_layout_plan(p,20)
    inserts=[e for e in p['events'] if e['secondary_media']]
    assert inserts and all(e['layout_id']==layout for e in inserts)
    assert sum(e['end_s']-e['start_s'] for e in inserts)<=20*.22
    assert p['events'][0]['layout_id']==p['events'][-1]['layout_id']=='full_subject'


def test_emotional_reaction_not_covered(tmp_path):
    p=plan(tmp_path,'split_broll',[asset(tmp_path)],[{'type':'laugh','start':2,'end':7}])
    assert all(not e['secondary_media'] or e['start_s']>=12 for e in p['events'])


def test_wide_uses_recorded_multi_face_only(tmp_path):
    a={'raw_visual_observations':[{'timestamp':105,'faces':[{'confidence':.95},{'confidence':.9}]}]}
    p=plan(tmp_path,'podcast_dynamic',analysis=a)
    assert any(e['layout_id']=='wide_source' for e in p['events'])
    assert all(e['layout_id']=='full_subject' for e in plan(tmp_path,'podcast_dynamic')['events'])


def test_invalid_timing_and_missing_secondary_rejected(tmp_path):
    p=plan(tmp_path,'split_broll',[asset(tmp_path)]);p['events'][1]['start_s']+=.5
    with pytest.raises(ValueError):styles.validate_layout_plan(p,20)
    p=plan(tmp_path,'split_broll',[asset(tmp_path)]);Path(p['events'][1]['secondary_media']['asset']).unlink()
    with pytest.raises(ValueError):styles.validate_layout_plan(p,20)


def test_source_mapping_across_omissions():
    ranges=[(100,104),(110,114)]
    assert styles.source_time(5,ranges)==111
    assert styles.output_time(111,ranges)==5
    assert styles.output_time(107,ranges) is None


def test_sparse_face_expiry_and_bounded_crop():
    a={'raw_visual_observations':[{'timestamp':100,'faces':[{'confidence':.98,'bbox':{'x':.2,'y':.2,'width':.1,'height':.3}}]}]}
    c=styles.cached_camera(a,[(100,104)],1920,1080)
    assert c['meta']['no_models'] and 0<c['meta']['face_supported_frames']<100
    assert c['frames'][0][0]<c['frames'][-1][0]
    assert all(0<=x and 0<=y and x+w<=1920 and y+h<=1080 for x,y,w,h in c['frames'])
    unknown=styles.cached_camera({},[(100,104)],1920,1080)
    assert len(set(tuple(f) for f in unknown['frames']))==1


def test_cached_export_camera_honors_editor_modes(tmp_path):
    from ideogen_pipeline.config import Settings
    from ideogen_pipeline.edits.render_clip import _trajectory_for
    from ideogen_pipeline.edits.timeline import ClipEdit

    def observation(timestamp, x):
        return {'timestamp': timestamp, 'faces': [
            {'confidence': .99, 'bbox': {'x': x, 'y': .2, 'width': .1, 'height': .3}},
        ]}

    data = {
        'ingest': {'probe': {'width': 1920, 'height': 1080}},
        'camera': {'clipping_style': 'podcast_dynamic'},
        'source_analysis': {'raw_visual_observations': [
            observation(0, .12), observation(1, .12), observation(2, .75), observation(3, .75),
        ]},
    }
    for stage, body in data.items():
        (tmp_path / f'{stage}.json').write_text(json.dumps({'data': body}), encoding='utf-8')

    def input_camera(mode):
        edit = ClipEdit(0, 4, camera_mode=mode)
        return _trajectory_for(tmp_path, 0, edit, {'start': 0, 'end': 4}, Settings(), lambda *_: None)

    cut, pan, locked = (input_camera(mode) for mode in ('cut', 'pan', 'locked'))
    switch = cut['cuts'][0]
    assert pan['cuts'] == []
    assert cut['frames'][switch - 1][0] < pan['frames'][switch][0] < cut['frames'][switch][0]
    assert len({tuple(frame) for frame in locked['frames']}) == 1
    composed = styles.compose_camera_trajectory(
        locked, src_w=1920, src_h=1080, style='podcast_dynamic', beats_output_s=[2],
    )
    assert len({tuple(frame) for frame in composed['frames']}) == 1


def test_cached_camera_stage_skips_vision_models(tmp_path,monkeypatch):
    import ideogen_pipeline.models.registry as registry
    monkeypatch.setattr(registry,'ensure',lambda *_:pytest.fail('Model called'))
    from ideogen_pipeline.config import Settings
    ctx=SimpleNamespace(job_dir=tmp_path,generation_config={'layout':{'clipping_style':'auto'}},settings=Settings(),prior={'ingest':{'probe':{'width':1920,'height':1080}},'score':{'clips':[{'start':100,'end':101}]}})
    result=CameraStage().run(ctx)
    assert result['device']=='cached evidence'
    assert json.loads(Path(result['trajectories']['0']).read_text())['meta']['no_models']


def test_style_config_rejects_arbitrary_execution():
    with pytest.raises(ValueError):generation_config.validate_config({'layout':{'clipping_style':'javascript'}})
    with pytest.raises(ValueError):generation_config.validate_config({'layout':{'render_profile':'huge'}})


def test_fast_timeline_from_cached_evidence_only(tmp_path):
    media=tmp_path/'source.mp4';media.write_bytes(b'fixture')
    data={'ingest':{'media_path':r'C:\old\jobs\source\source.mp4','probe':{'width':1920,'height':1080,'duration_sec':3000}},'diarize':{'segments':[{'start':100,'end':120,'speaker':'A','words':[{'word':'software','start':103,'end':103.3}]}]},'source_analysis':{'story_semantics':{}},'curves':{'rms':[.1]*4000,'grid_sec':1}}
    for name,value in data.items():(tmp_path/f'{name}.json').write_text(json.dumps({'data':value}))
    before={p.name:p.read_bytes() for p in tmp_path.glob('*.json')}
    t,w,e,timings=construct_timeline(tmp_path,{'start':100,'end':120,'clip_plan':{'hook_text':'Build Useful Software'}},'talking_head')
    assert t['canvas']['width']==1080 and t['tracks']['headline']
    assert t['tracks']['video'][0]['camera']['meta']['no_models']
    assert before=={p.name:p.read_bytes() for p in tmp_path.glob('*.json')}
    assert w[0].start==3
    styles.apply_layout_plan(t,plan(tmp_path),fast=False)
    assert renderer.OUT_W==2160


def test_renderer_falls_back_once_without_losing_speech(tmp_path,monkeypatch):
    media=tmp_path/'source.mp4';media.write_bytes(b'fixture')
    from ideogen_pipeline import edit_timeline
    t=edit_timeline.resolve_timeline(config=generation_config.system_default_config(),media_path=str(media),clip_start=100,clip_end=120,retained_ranges=[(100,120)],words=[],events=[],trajectory=styles.cached_camera({},[(100,120)],1920,1080),source_job_id='fixture',generation_run_id=None)
    styles.apply_layout_plan(t,plan(tmp_path,'split_broll',[asset(tmp_path)]),fast=True)
    calls=[]
    def render(*args,**kwargs):
        calls.append(copy.deepcopy(kwargs['edit_timeline']))
        if len(calls)==1:raise RuntimeError('Missing secondary video stream')
    monkeypatch.setattr(renderer,'verify_clipping_output',lambda *_:{'ok':True})
    monkeypatch.setattr(renderer,'render_clip',render)
    renderer.render_timeline(t,tmp_path/'out.mp4',None,None)
    assert len(calls)==2 and t['layout_plan']['style_id']=='talking_head'
    assert calls[0]['tracks']['audio']==calls[1]['tracks']['audio']
    assert t['layout_plan']['fallback_reasons']


def test_caption_position_changes_only_during_split(tmp_path):
    from ideogen_pipeline import edit_timeline
    from ideogen_pipeline.captions.ass import build_ass
    words=[Word('Before',1,1.2),Word('software',4,4.3),Word('After',9,9.2)]
    t=edit_timeline.resolve_timeline(config=generation_config.system_default_config(),media_path='source',clip_start=100,clip_end=120,retained_ranges=[(100,120)],words=words,events=[],trajectory=styles.cached_camera({},[(100,120)],1920,1080),source_job_id='fixture',generation_run_id=None)
    cap=t['tracks']['captions'][0]['style'];original=cap['position'].copy()
    styles.apply_layout_plan(t,plan(tmp_path,'split_broll',[asset(tmp_path)]),fast=True)
    assert cap['position']==original
    document=build_ass(words,[],style=cap)
    lines=[line for line in document.splitlines() if line.startswith('Dialogue:')]
    assert '\\pos(540,1018)' in next(line for line in lines if 'software' in line.casefold())
    assert '\\pos(540,1018)' not in next(line for line in lines if 'before' in line.casefold())


def test_split_boundary_never_duplicates_overlapping_caption(tmp_path):
    from ideogen_pipeline import edit_timeline
    from ideogen_pipeline.captions.ass import build_ass
    cap=edit_timeline.resolve_caption_style({'captions':{'preset_id':'documentary'}})
    cap['position_explicit']=True;cap['layout_positions']=[{'start_s':3,'end_s':5,'position':{'x':.5,'y':.53}}]
    document=build_ass([Word('crossing',2.8,3.3)],[],style=cap)
    lines=[line for line in document.splitlines() if line.startswith('Dialogue:')]
    assert len(lines)==2 and lines[0].split(',')[2]==lines[1].split(',')[1]


def test_layout_graph_preserves_video_asset_time_and_source_audio(tmp_path):
    from ideogen_pipeline import edit_timeline
    t=edit_timeline.resolve_timeline(config={},media_path='source',clip_start=100,clip_end=120,retained_ranges=[(100,120)],words=[],events=[],trajectory=styles.cached_camera({},[(100,120)],1920,1080),source_job_id='fixture',generation_run_id=None)
    p=plan(tmp_path,'educational',[asset(tmp_path)]);p['events'][1]['secondary_media']['kind']='video'
    graph,_,assets=renderer._layout_video_graph(t,[p['events'][1]],['raw'],'base',1,1080,1920,1920,1080)
    assert 'PTS-STARTPTS+4.000/TB' in ','.join(graph)
    assert 'boxblur' in ','.join(graph) and len(assets)==1


def test_actual_fixed_layouts_render_with_image_and_video(tmp_path,monkeypatch):
    import subprocess
    from PIL import Image
    from ideogen_pipeline import edit_timeline
    from ideogen_pipeline.render.ffmpeg_bin import ffmpeg
    source=tmp_path/'source.mp4'
    subprocess.run([ffmpeg(),'-v','error','-y','-f','lavfi','-i','testsrc2=size=320x180:rate=25:duration=2','-f','lavfi','-i','sine=frequency=440:duration=2','-c:v','libx264','-preset','ultrafast','-pix_fmt','yuv420p','-c:a','aac','-shortest',str(source)],check=True)
    image=tmp_path/'local.jpg';Image.new('RGB',(320,180),'gold').save(image)
    monkeypatch.setattr(renderer,'OUT_W',360);monkeypatch.setattr(renderer,'OUT_H',640)
    monkeypatch.setattr(renderer,'cuda_scale_available',lambda:False);monkeypatch.setattr(renderer,'nvenc_available',lambda:False);monkeypatch.setattr(renderer,'videotoolbox_available',lambda:False)
    for layout,kind in [('split_top_broll','image'),('split_bottom_broll','video'),('full_broll','image'),('wide_source',None)]:
        timeline=edit_timeline.resolve_timeline(config={},media_path=str(source),clip_start=0,clip_end=2,retained_ranges=[(0,2)],words=[],events=[],trajectory=styles.cached_camera({},[(0,2)],320,180),source_job_id='fixture',generation_run_id=None,source_width=320,source_height=180)
        secondary={'asset':str(image if kind=='image' else source),'kind':kind,'source_start_s':0,'provenance':{'origin':'fixture'}} if kind else None
        p={'schema_version':1,'style_id':'educational','caption_preset_id':'creator','fallback_reasons':[], 'events':[{'start_s':0,'end_s':2,'layout_id':layout,'primary_media':{'asset':str(source)},'secondary_media':secondary}]}
        styles.apply_layout_plan(timeline,p)
        output=tmp_path/f'{layout}.mp4';renderer.render_timeline(timeline,output,None,None)
        assert renderer.verify_clipping_output(output,2)['ok']
        assert timeline['layout_plan']['style_id']=='educational',timeline['layout_plan']['fallback_reasons']


def test_quality_gate_detects_black_media_with_title_matte(tmp_path):
    import subprocess
    from ideogen_pipeline.render.ffmpeg_bin import ffmpeg
    p=tmp_path/'black.mp4'
    subprocess.run([ffmpeg(),'-v','error','-y','-f','lavfi','-i','color=black:size=360x640:duration=1','-f','lavfi','-i','sine=frequency=440:duration=1','-c:v','libx264','-preset','ultrafast','-c:a','aac','-shortest',str(p)],check=True)
    check=renderer.verify_clipping_output(p,1)
    assert not check['ok'] and check['black_intervals']

def test_manual_caption_font_and_appearance_survive_split_style(tmp_path):
    from ideogen_pipeline import edit_timeline
    cfg=generation_config.system_default_config()
    cfg['user_overrides']={'manual_choices':{'caption':True,'font':True},'caption_settings':{'font':'Anton','text':'#ffffff','backgroundStyle':'none'}}
    t=edit_timeline.resolve_timeline(config=cfg,media_path='source',clip_start=100,clip_end=120,retained_ranges=[(100,120)],words=[Word('software',4,4.3)],events=[],trajectory=styles.cached_camera({},[(100,120)],1920,1080),source_job_id='fixture',generation_run_id=None)
    before=copy.deepcopy(t['tracks']['captions'][0]['style'])
    styles.apply_layout_plan(t,plan(tmp_path,'split_broll',[asset(tmp_path)]),fast=True)
    assert t['tracks']['captions'][0]['style']==before
    assert t['layout_plan']['caption_preset_id']==before['preset_id']
