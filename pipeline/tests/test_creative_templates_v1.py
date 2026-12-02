import copy,json
from pathlib import Path
from types import SimpleNamespace

import pytest
from ideogen_pipeline.creative_templates import TEMPLATES,apply_template,render_variants,fit_hook
from ideogen_pipeline.edit_timeline import resolve_timeline
from ideogen_pipeline.generation_config import validate_config
from ideogen_pipeline.captions import ass
from ideogen_pipeline.captions.styles import font_metrics


def resolved(template):
    return resolve_timeline(config={'layout':{'template_id':template},'user_overrides':{'positions':{'headline':{'x':90,'y':90}},'scales':{'headline':2}}},media_path='/fixture.mp4',clip_start=0,clip_end=20,retained_ranges=[(0,20)],words=[ass.Word('million',1,2,True)],events=[],trajectory={},source_job_id='fixture',generation_run_id=None,source_width=1920,source_height=1080,clip_plan={'hook_text':'300 million monthly visitors'})


@pytest.mark.parametrize('template',list(TEMPLATES))
def test_shared_template_geometry_and_fixed_type(template):
    t=resolved(template);rules=TEMPLATES[template];media=rules['media'];v=t['tracks']['video'][0]['viewport']
    assert t['template_plan']['template_id']==template
    assert v['width']==media['width'] and v['height']==media['height'] and v['corner_radius']==media['radius']
    assert v['position']=={'x':media['left']+media['width']/2,'y':media['top']+media['height']/2}
    assert t['tracks']['headline'][0]['position']=={k:rules['hook'][k] for k in ('x','y')}
    assert t['tracks']['headline'][0]['scale']==1
    assert t['tracks']['captions'][0]['style']['position']=={k:rules['caption'][k] for k in ('x','y')}
    text=ass.build_ass([ass.Word('million',1,2,True)],[],style=t['tracks']['captions'][0]['style'],headline=t['tracks']['headline'][0])
    if rules['hook']['card']:assert r'\p1\bord0' in text and 'b ' in text
    if rules['hook']['accent_words']:assert ass._ass_color(rules['hook']['accent']) in text


@pytest.mark.parametrize('template',list(TEMPLATES))
def test_hook_fits_safe_box(template):
    hook=TEMPLATES[template]['hook']
    for text in ['300 million visits per month','A longer headline with important context about the outcome and what actually happened', 'word '*200]:
        wrapped,size=fit_hook(text,hook);lines=wrapped.splitlines()
        assert len(lines)<=hook['max_lines']
        assert len(lines)*size*1.2<=hook['max_height']*1920
        assert all(font_metrics(hook['font'],size).getlength(line)<=hook['max_width']*1080 for line in lines)


def test_fanout_is_deterministic_and_does_not_select_moments():
    clips=[{'candidate_id':'a'},{'candidate_id':'b'}];before=copy.deepcopy(clips)
    cfg={'layout':{'template_id':'ideogen'}}
    variants=render_variants(cfg,clips)
    assert len(variants)==8 and variants==render_variants(cfg,clips)
    assert clips==before and [v[0] for v in variants]==[0]*4+[1]*4
    assert len(render_variants({'layout':{'template_id':'minimal_punch'}},clips))==2
    assert len(render_variants({},clips))==2
    validate_config(cfg)
    with pytest.raises(ValueError):validate_config({'layout':{'template_id':'bad'}})


def test_legacy_configs_and_manual_brand_are_preserved():
    old={'layout':{'frame_aspect_ratio':'1:1'},'user_overrides':{'positions':{'headline':{'x':70,'y':25}},'caption_settings':{'font':'Anton'},'manual_choices':{'font':True},'logo':{'asset':'my.png','enabled':True}}}
    assert apply_template(old)==old
    new=copy.deepcopy(old);new['layout']['template_id']='bold_black_header';cfg=apply_template(new,1920,1080)
    assert cfg['user_overrides']['logo']==old['user_overrides']['logo']
    assert cfg['user_overrides']['caption_settings']['font']=='Anton'
    assert cfg['user_overrides']['positions']['headline']=={'x':50,'y':20.5}
    assert old['user_overrides']['positions']['headline']=={'x':70,'y':25}


def test_production_renderer_fans_out_same_moments_and_persists_all(tmp_path,monkeypatch):
    from ideogen_pipeline.render.stage import RenderStage
    from ideogen_pipeline.render import renderer,ffmpeg_bin
    from ideogen_pipeline.config import Settings
    monkeypatch.setattr(ffmpeg_bin,'supports_captions',lambda:True)
    monkeypatch.setattr(ass,'emoji_probe',lambda:False)
    for name in ['cuda_scale_available','nvenc_available','videotoolbox_available']:monkeypatch.setattr(renderer,name,lambda:False)
    captured=[]
    def render(timeline,path,*args,**kwargs):captured.append(copy.deepcopy(timeline));Path(path).write_bytes(b'fixture')
    monkeypatch.setattr(renderer,'render_timeline',render)
    audio_calls=[]
    def normalize(path, target, peak):
        audio_calls.append((path, target, peak))
        return {'status':'fixture_final_mix'}
    monkeypatch.setattr('ideogen_pipeline.render.loudness.normalize_final_mix',normalize)
    monkeypatch.setattr('ideogen_pipeline.sound_design.ensure_sfx_assets',lambda **_: {})
    monkeypatch.setattr(renderer,'verify_output',lambda path,duration:{'ok':True,'duration':duration,'width':1080,'height':1920})
    curves=tmp_path/'curves.json';curves.write_text(json.dumps({'rms':[.4]*600,'grid_sec':.1}))
    trajectories={}
    for i in range(2):
        path=tmp_path/f'trajectory{i}.json';path.write_text(json.dumps({'frames':[[0,0,1920,1080]]*500,'fps':25}));trajectories[str(i)]=str(path)
    clips=[{'candidate_id':str(i),'start':i*30,'end':i*30+20,'score':.9,'best_platform':'TikTok','clip_plan':{'hook_text':'300 million visits per month'}} for i in range(2)]
    (tmp_path/'source.mp4').write_bytes(b'metadata sentinel')
    assets=tmp_path/'creative_assets';assets.mkdir()
    logo=assets/'logo.png';logo.write_bytes(b'image sentinel')
    bed=assets/'bed.wav';bed.write_bytes(b'audio sentinel')
    logo_ref=r'C:\old\jobs\original\creative_assets\logo.png'
    prior={'ingest':{'media_path':'source.mp4','probe':{'width':1920,'height':1080,'duration_sec':80}},'diarize':{'segments':[]},'events':{'timeline':[],'curves_path':str(curves)},'score':{'clips':clips},'camera':{'trajectories':trajectories}}
    cfg={'layout':{'template_id':'ideogen','clipping_style':'talking_head','render_profile':'fast'},
         'user_overrides':{'logo':{'enabled':True,'asset':logo_ref},'music_asset':'creative_assets/bed.wav'}}
    ctx=SimpleNamespace(prior=prior,job_dir=tmp_path,job=SimpleNamespace(id='fixture'),settings=Settings(),generation_config=cfg,generation_config_run_id=None,emit=lambda *args,**kwargs:None)
    result=RenderStage().run(ctx)
    assert len(result['outputs'])==8 and len(captured)==8 and len(clips)==2
    assert len(audio_calls)==8 and all(target==-14 and peak==-1 for _,target,peak in audio_calls)
    assert all(t['tracks']['logo'][0]['asset']==str(logo.resolve()) for t in captured)
    assert all(t['tracks']['music'][0]['asset']==str(bed.resolve()) for t in captured)
    assert all(t['generation_config_snapshot']['user_overrides']['logo']['asset']==logo_ref for t in captured)
    assert len({o['output_variant_id'] for o in result['outputs']})==8
    assert [o['source_clip_index'] for o in result['outputs']]==[0]*4+[1]*4
    for o,t in zip(result['outputs'],captured):assert o['template_id']==t['template_plan']['template_id']
    trace=json.loads((tmp_path/'selection_trace.json').read_text())
    assert trace['selected_moments_to_render']==2 and trace['sent_to_render']==trace['persisted']==8


def test_variant_source_mapping_and_editor_context(tmp_path):
    from ideogen_pipeline.creative_templates import source_index_for_output
    from ideogen_pipeline.edits.render_clip import context_for_clip
    curves=tmp_path/'curves.json';curves.write_text(json.dumps({'rms':[.2]*800,'grid_sec':.1}))
    trajectory=tmp_path/'camera_1.json';trajectory.write_text(json.dumps({'frames':[[0,0,1920,1080]],'fps':25}))
    stages={'render':{'outputs':[{'clip':7,'source_clip_index':1,'template_id':'mid_card_overlay'}]},'ingest':{'media_path':'source.mp4','probe':{'duration_sec':80,'width':1920,'height':1080}},'score':{'clips':[{'start':0,'end':20},{'start':30,'end':50}]},'diarize':{'segments':[]},'events':{'timeline':[],'curves_path':str(curves)},'camera':{'trajectories':{'1':str(trajectory)}}}
    for name,data in stages.items():(tmp_path/f'{name}.json').write_text(json.dumps({'data':data}))
    assert source_index_for_output(tmp_path,7)==1
    context=context_for_clip(tmp_path,7)
    assert context['edit']['start']==30 and context['edit']['end']==50
    assert context['trajectory']['frames']==[[0,0,1920,1080]]
    assert source_index_for_output(tmp_path,0)==0
