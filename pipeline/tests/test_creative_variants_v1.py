from copy import deepcopy
from pathlib import Path

from ideogen_pipeline.creative_variants import apply_variant, plan_variant
from ideogen_pipeline.edit_timeline import resolve_timeline
from ideogen_pipeline.generation_config import validate_config

CONFIG={'layout':{'clip_style_preset_id':'automatic'},'captions':{'enabled':True},'title_hook':{'enabled':True,'mode':'generated'},'broll':{'mode':'balanced'}}
CLIP={'candidate_id':'c1','start':0,'end':24,'clip_plan':{'hook_text':'Why this result matters'}}


def evidence(text):return [{'start':0,'end':24,'text':text,'speaker':'speaker_0','words':[]}]


def test_deterministic_content_styles():
    expected={'This disappointed me.':'ideogen_clean','Compare these benchmark scores.':'ideogen_square','The reason is context.':'ideogen_portrait','The developer compiled code.':'educational','A neutral sentence.':'ideogen_clean'}
    for text,style in expected.items():
        a=plan_variant(CONFIG,CLIP,segments=evidence(text))
        assert a==plan_variant(CONFIG,CLIP,segments=evidence(text))
        assert a['style_id']==style
        assert a['provenance']['available_asset_refs']==[]


def test_explicit_and_manual_choices():
    cfg=deepcopy(CONFIG);cfg['layout']['clip_style_preset_id']='podcast_focus'
    cfg.update(captions={'preset_id':'karaoke_pop'})
    cfg['user_overrides']={'logo':{'enabled':True,'asset':'my-logo.png'},'manual_choices':{'caption':True,'font':True},'caption_settings':{'font':'Anton'},'positions':{'logo':{'x':80,'y':10}},'scales':{'logo':.8}}
    resolved,plan=apply_variant(cfg,CLIP,1920,1080,segments=evidence('software benchmark'))
    assert plan['style_id']=='podcast_focus' and plan['caption_preset']=='karaoke_pop'
    assert plan['logo_placement']['enabled'] and resolved['user_overrides']['logo']==cfg['user_overrides']['logo'] and resolved['user_overrides']['positions']['logo']=={'x':80,'y':10}
    assert resolved['user_overrides']['caption_settings']['font']=='Anton'
    assert cfg['layout']['clip_style_preset_id']=='podcast_focus'


def test_normalized_setup_defaults_do_not_override_auto_caption():
    cfg=deepcopy(CONFIG);cfg['user_overrides']={'caption_settings':{'font':'Inter','size':12,'text':'#ffffff'},'manual_choices':{'font':True},'caption_settings_manual_fields':['font']}
    resolved,plan=apply_variant(cfg,CLIP,1920,1080,segments=evidence('This disappointed me.'))
    assert plan['caption_preset']=='punch'
    assert resolved['user_overrides']['caption_settings']=={'font':'Inter'}


def test_geometry_and_timeline():
    for text,ratio in [('I was disappointed.','9:16'),('benchmark scores','1:1'),('the reason is context','3:4')]:
        cfg,plan=apply_variant(CONFIG,CLIP,1920,1080,segments=evidence(text))
        assert plan['format']==ratio
        assert cfg['source_crop']['preset']==ratio
        timeline=resolve_timeline(config=cfg,media_path='/tmp/source.mp4',clip_start=0,clip_end=24,words=[],events=[],trajectory=[],retained_ranges=[(0,24)],source_job_id='fixture',generation_run_id=None,source_width=1920,source_height=1080,clip_plan=CLIP['clip_plan'])
        assert timeline['tracks']['headline'][0]['position']['y']==plan['headline_position']['y']/100
        assert timeline['creative_variant_plan']==plan
        assert timeline['generation_config_snapshot']['user_overrides']['creative_variant_plan']==plan
        if ratio!='9:16':assert plan['headline_position']['y']/100 < (1-timeline['tracks']['video'][0]['viewport']['height'])/2


def test_no_invented_assets_and_old_configs():
    plan=plan_variant(CONFIG,CLIP,assets=[{'asset':'/missing/foo.mp4'}])
    assert plan['provenance']['available_asset_refs']==[]
    old={'captions':{'preset_id':'clean'}}
    cfg,plan=apply_variant(old,CLIP,1920,1080)
    assert cfg['captions']==old['captions'] and plan is None
    validate_config(CONFIG)


def test_manual_crop_and_headline_preserved():
    cfg=deepcopy(CONFIG);cfg['source_crop']={'crop_version':1,'preset':'1:1','x':.2,'y':0,'width':.5625,'height':1,'rotation_deg':0}
    cfg['layout']['frame_aspect_ratio']='1:1'
    cfg['title_hook']={'enabled':True,'mode':'manual','manual_text':'My own headline'}
    cfg['user_overrides']={'manual_choices':{'crop':True,'layout':True,'headline':True},'positions':{'headline':{'x':45,'y':20}}}
    result,plan=apply_variant(cfg,CLIP,1920,1080)
    assert result['source_crop']==cfg['source_crop'] and result['title_hook']==cfg['title_hook']
    assert plan['headline_position']=={'x':45,'y':20} and plan['headline_text']=='My own headline'


def test_removed_content_never_drives_presentation():
    clip={**CLIP,'clip_plan':{'retained_spans':[{'source_start':0,'source_end':5}]}}
    segments=[{'start':0,'end':24,'speaker':'speaker_0','words':[{'start':1,'word':'ordinary'},{'start':12,'word':'software'}]}]
    assert plan_variant(CONFIG,clip,segments=segments)['style_id']=='ideogen_clean'

def test_conversation_and_pop_are_evidence_driven():
    segments=[{'start':0,'end':10,'speaker':'A','text':'Hello there'}, {'start':10,'end':24,'speaker':'B','text':'Thanks for asking'}]
    assert plan_variant(CONFIG,CLIP,segments=segments)['style_id']=='podcast_focus'
    assert plan_variant(CONFIG,CLIP,segments=evidence('This wins and it is not even close'))['caption_preset']=='karaoke_pop'
