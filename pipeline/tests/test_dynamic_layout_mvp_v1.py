import json
from pathlib import Path
import pytest
from ideogen_pipeline import clipping_styles,clip_styles,edit_timeline
from ideogen_pipeline.captions.ass import Word
from ideogen_pipeline.layout_placement import caption_position,logo_position
from ideogen_pipeline.candidates.selection import resolve_target_clip_count,select_portfolio


def plan(tmp_path, style='talking_head', assets=(), **options):
    return clipping_styles.build_layout_plan(requested=style,media=tmp_path/'source.mp4',ranges=[(100,130)],segments=[{'start':100,'end':130,'speaker':'A'}],analysis={},words=[Word('software',6,6.3)],events=[],assets=assets,**options)


@pytest.mark.parametrize('style_id',[s for s in clip_styles.PRESETS if s!='split_broll'])
def test_every_style_has_related_broll_and_return_without_new_assets(tmp_path,style_id):
    asset=tmp_path/'source_ui.jpg';asset.write_bytes(b'fixture')
    descriptor={'asset_id':'recorded-ui','asset':str(asset),'kind':'image','tags':['software'],'provenance':{'origin':'source_alternate','source_timestamp_s':106}}
    p=plan(tmp_path,clip_styles.PRESETS[style_id]['dynamic_layout'],[descriptor])
    clipping_styles.validate_layout_plan(p,30)
    assert p['events'][0]['layout']=='speaker_full' and p['events'][-1]['layout']=='speaker_full'
    inserts=[e for e in p['events'] if e.get('secondary_media')]
    assert len(inserts)==1 and inserts[0]['secondary_media']==descriptor
    assert inserts[0]['secondary_asset_id']=='recorded-ui'
    assert 4<=inserts[0]['end_s']-inserts[0]['start_s']<=10


def test_missing_unrelated_unprovenanced_assets_and_explicit_off_stay_speaker(tmp_path):
    asset=tmp_path/'asset.jpg';asset.write_bytes(b'fixture')
    descriptors=[{'asset':str(asset),'tags':['unrelated'],'provenance':{'origin':'fixture'}},{'asset':str(asset),'tags':['software']}]
    assert all(e['layout']=='speaker_full' for e in plan(tmp_path,assets=descriptors)['events'])
    related={'asset':str(asset),'tags':['software'],'provenance':{'origin':'fixture'}}
    for settings in [{'allow_broll':False},{'behavior':'speaker'},{'behavior':'return_to_speaker'}]:
        assert all(e['layout']=='speaker_full' for e in plan(tmp_path,assets=[related],**settings)['events'])


def test_caption_semantics_use_media_not_canvas_bottom():
    square={'position':{'x':.5,'y':.5},'width':1,'height':.5625}
    center=caption_position('center',square,height=.08)
    near=caption_position('near_end',square,height=.08)
    end=caption_position('end',square,height=.08)
    assert center['y']==pytest.approx(.54)
    assert near['y']==pytest.approx(.75625)
    assert .78125 < end['y'] < .92 and end['y']-.08>.78125
    assert caption_position('end',{'position':{'x':.5,'y':.5},'width':1,'height':1})==caption_position('near_end',{'position':{'x':.5,'y':.5},'width':1,'height':1})
    split=caption_position('near_end',square,'split_top_broll')
    assert .55 < split['y'] <=.83


@pytest.mark.parametrize('vertical',['start','center','end'])
@pytest.mark.parametrize('horizontal',['start','center','end'])
def test_logo_nine_positions_safe_and_deterministic(vertical,horizontal):
    position=logo_position({'vertical':vertical,'horizontal':horizontal},1,2)
    assert .12<=position['x']<=.88 and position['y']-.0225>=.055-1e-9 and position['y']+.0225<=.83+1e-9
    assert position==logo_position({'vertical':vertical,'horizontal':horizontal},1,2)
    if vertical=='center':assert position['y']==.5
    if horizontal=='center':assert position['x']==.5


def test_dynamic_intent_stored_and_manual_crop_kept(tmp_path):
    config=clip_styles.apply_clip_style({'layout':{'clip_style_preset_id':'ideogen_square'},'user_overrides':{'caption_placement':'end'}},1920,1080)
    config['source_crop']['x']=.3;config['user_overrides']['manual_choices']={'crop':True,'layout':True}
    t=edit_timeline.resolve_timeline(config=config,media_path='fixture',clip_start=100,clip_end=130,retained_ranges=[(100,130)],words=[],events=[],trajectory={'fps':25,'frames':[[0,0,1920,1080]]},source_job_id='fixture',generation_run_id=None,source_width=1920,source_height=1080)
    asset=tmp_path/'asset.jpg';asset.write_bytes(b'fixture')
    p=plan(tmp_path,assets=[{'asset':str(asset),'tags':['software'],'provenance':{'origin':'fixture'}}])
    clipping_styles.apply_layout_plan(t,p)
    assert [e['layout'] for e in t['dynamic_layout_plan']['events']]==['speaker_full','split','speaker_full']
    assert t['tracks']['video'][0]['source_crop']['x']==.3
    assert len(t['tracks']['captions'][0]['style']['layout_positions'])==3
    assert t['tracks']['captions'][0]['style']['layout_positions'][1]['position']!=t['tracks']['captions'][0]['style']['layout_positions'][0]['position']


def test_automatic_returns_more_than_three_good_independent_moments_and_style_never_changes_count():
    maximum=resolve_target_clip_count(None,1500)
    moments=[{'candidate_id':str(i),'score':.9,'start_ms':i*60000,'end_ms':i*60000+25000,'story_id':str(i),'quality_bucket':'strong'} for i in range(7)]
    selected,rejected=select_portfolio(moments,maximum=maximum)
    assert len(selected)==7 and not rejected
    for style in clip_styles.PRESETS:
        cfg=clip_styles.apply_clip_style({'layout':{'clip_style_preset_id':style}},1920,1080)
        assert 'target_clip_count' not in cfg
    assert resolve_target_clip_count(2,1500)==2


def test_static_legacy_positions_not_rewritten():
    t=edit_timeline.resolve_timeline(config={'captions':{'preset_id':'clean'},'user_overrides':{'positions':{'caption':{'x':50,'y':68}},'caption_settings':{'autoPosition':False}}},media_path='fixture',clip_start=0,clip_end=10,retained_ranges=[(0,10)],words=[],events=[],trajectory={'fps':25,'frames':[[0,0,1920,1080]]},source_job_id='fixture',generation_run_id=None)
    assert t['tracks']['captions'][0]['style']['position']=={'x':.5,'y':.68}


def test_gallery_excludes_split_broll_but_legacy_preset_stays_supported():
    document=json.loads(Path(clip_styles.__file__).with_name('clip_styles_v1.json').read_text())
    assert 'split_broll' not in document['gallery_presets'] and 'split_broll' in clip_styles.PRESETS
