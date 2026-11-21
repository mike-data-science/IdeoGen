import copy
import json
from types import SimpleNamespace

import pytest

from ideogen_pipeline import edit_timeline, generation_config
from ideogen_pipeline.clip_styles import PRESETS, apply_clip_style
from ideogen_pipeline.source_crop import crop_pixels, centered_crop
from ideogen_pipeline.captions.ass import Word
from ideogen_pipeline.dataset_factory.contracts import SourceRecord, ShortRecord, HumanLabel, HumanLabelRecord
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry, artifact_ref
from ideogen_pipeline.dataset_factory.reference_profiles import learning_eligibility, reference_edit_profiles, editorial_hints
from ideogen_pipeline.cached_source import SOURCE_STAGES, read_cached_source, seed_cached_source, cached_prior


def resolve(style):
    cfg={'layout':{'clip_style_preset_id':style},'captions':{'enabled':True}}
    return edit_timeline.resolve_timeline(config=cfg,media_path='/fixture.mp4',clip_start=0,clip_end=5,
        retained_ranges=[(0,5)],words=[Word('context',0,1)],events=[],trajectory={},source_job_id='fixture',
        generation_run_id=None,source_width=1920,source_height=1080,clip_plan={'hook_text':'A grounded source headline'})


@pytest.mark.parametrize('style,ratio,box,height',[
    ('ideogen_clean','9:16',[656,0,606,1080],1),
    ('ideogen_square','1:1',[420,0,1080,1080],.5625),
    ('ideogen_portrait','3:4',[554,0,810,1080],.75)])
def test_style_geometry_no_title_shrink(style,ratio,box,height):
    t=resolve(style);v=t['tracks']['video'][0]
    assert v['camera']['frames']==[box]
    assert v['viewport']['aspect_ratio']==ratio
    assert v['viewport']['width']==1 and v['viewport']['height']==height
    assert v['viewport']['position']=={'x':.5,'y':.5}
    assert v['viewport']['fit_mode']=='fit' and 'title_space_reserved' not in v['viewport']
    assert v['source_crop']['height']==1
    from ideogen_pipeline.render.renderer import _timeline_video_graph
    graph=';'.join(_timeline_video_graph(t,mask_input=1,output_size=(1080,1920))[0])
    assert 'pad=' not in graph and 'crop=' not in graph
    if style=='ideogen_clean':assert 'scale=1080:1920' in graph


def test_exact_six_styles_and_old_configs():
    assert len(PRESETS)==6
    old={'source_crop':centered_crop(1920,1080,'1:1'),'layout':{'frame_aspect_ratio':'1:1'},'user_overrides':{'caption_settings':{'font':'Anton'}}}
    assert apply_clip_style(old)==old
    generation_config.validate_config(old)
    with pytest.raises(ValueError):generation_config.validate_config({'layout':{'clip_style_preset_id':'renderer_code'}})


def test_manual_choices_win():
    cfg={'source_crop':{**centered_crop(1920,1080,'1:1'),'x':.3},'layout':{'frame_aspect_ratio':'1:1'},
         'captions':{'preset_id':'gaming'},'title_hook':{'mode':'manual','manual_text':'My title'},
         'user_overrides':{'manual_choices':{'crop':True,'layout':True,'font':True,'headline':True},
         'caption_settings':{'font':'Anton'},'side_inset':4,'corner_radius':'round','logo':{'enabled':True}}}
    original=copy.deepcopy(cfg);cfg['layout']['clip_style_preset_id']='ideogen_clean'
    out=apply_clip_style(cfg,1920,1080)
    assert out['source_crop']==original['source_crop']
    assert out['layout']['frame_aspect_ratio']=='1:1'
    assert out['captions']==original['captions'] and out['title_hook']==original['title_hook']
    assert out['user_overrides']==original['user_overrides']


def registry(tmp_path):
    r=DatasetRegistry(tmp_path/'registry')
    source=tmp_path/'source.mp4';source.write_bytes(b'fixture source')
    r.append('sources',SourceRecord('source_record_v1','source',artifact_ref(source,'source_video'),3000,30,[1920,1080],'en',None,{},'2026-01-01'))
    for n,status in enumerate(['approved','needs_fix','rejected','unreviewed']):
        media=tmp_path/f'{status}.mp4';media.write_bytes(status.encode())
        short=ShortRecord('short_record_v1',status,'source',artifact_ref(media,'short_video'),5,'human',None,None,None,None,'ingested_unanalyzed','2026-01-01')
        r.append('shorts',short)
        if status!='unreviewed':r.append('human_labels',HumanLabelRecord('human_label_record_v1',f'label_{n}',status,HumanLabel(status,[],[],None,'2026-01-01')))
        doc=tmp_path/f'{status}.json';doc.write_text(json.dumps({'provenance':{'render_sha256':short.media.sha256},
            'render':{'retained_source_spans_s':[[1,3],[5,8]],'planned_duration_s':5}}))
        ref=artifact_ref(doc,'generated_mapping');r.register_local_asset(ref,doc)
    return r


def test_explicit_approval_only_latest_record_wins(tmp_path):
    r=registry(tmp_path);items=learning_eligibility(r)
    assert [i['short_id'] for i in items if i['reference_eligible']]==['approved']
    assert all(i['selection_verdict'] is None and i['edit_verdict'] is None for i in items)
    p=reference_edit_profiles(r);assert len(p)==1 and p[0]['alignment_state']=='known_generation'
    assert len(p[0]['retained_source_spans'])==2 and p[0]['verified_removed_spans']==[]
    assert p[0]['persistent_headline'] is None and p[0]['manual_crop'] is None
    r.append('human_labels',HumanLabelRecord('human_label_record_v1','revoke','approved',HumanLabel('rejected',[],[],None,'2026-01-02')))
    assert not reference_edit_profiles(r)
    assert len(r.read('human_labels'))==4


def test_positive_prompt_hints_exclude_words_and_source_times(tmp_path):
    p=reference_edit_profiles(registry(tmp_path))[0]
    p['hook_wording']='Do not copy this unrelated phrase'
    hints=editorial_hints([p]);text=json.dumps(hints)
    assert hints[0]['retained_span_count']==2
    assert 'Do not copy' not in text and 'source_start_s' not in text
    for status in ['rejected','needs_fix','unreviewed']:
        with pytest.raises(ValueError):editorial_hints([{**p,'overall_human_review':status}])
    with pytest.raises(ValueError):editorial_hints([{**p,'approval':{'label':{'status':'rejected'}}}])


def test_selection_prompt_does_not_consume_editorial_profiles(tmp_path):
    from ideogen_pipeline.candidates.clip_plan import evaluate_selection, PROMPT
    profile=reference_edit_profiles(registry(tmp_path))[0]
    selection={'candidates':[{'candidate_id':'candidate','story_id':'story','semantic_unit_ids':['unit'],
                'start_ms':1000,'end_ms':21000,'start':1,'end':21,'score':1}], 'provenance':{}}
    story={'semantic_units':[{'semantic_unit_id':'unit','start_ms':1000,'end_ms':21000,
           'transcript':'A grounded explanation with a useful answer.'}], 'story_segments':[]}
    class Client:
        model='fixture';backend='fixture'
        def generate_json(self,prompt,schema):
            self.prompt=prompt
            return {'plans':[]}
        def generation_metadata(self):return {}
    client=Client();evaluate_selection(selection,story,client,[profile])
    assert 'APPROVED EDITORIAL EXAMPLES' not in client.prompt
    assert 'SOURCE MOMENT QUALITY' in PROMPT and 'FINAL EDIT POTENTIAL' in PROMPT
    assert 'reference_short_id": "approved"' not in client.prompt
    assert 'reference_short_id": "rejected"' not in client.prompt
    assert 'source_start_s' not in client.prompt


def test_repeat_candidate_cache_avoids_model_calls(tmp_path):
    from ideogen_pipeline.clipping_fast import select_cached
    plan=tmp_path/'plans.json';plan.write_text(json.dumps({'job_id':tmp_path.name,'portfolio':[{'candidate_id':'recorded'}]}))
    timing={};assert select_cached(tmp_path,{}, {},plan,timing=timing)==[{'candidate_id':'recorded'}]
    assert timing['candidate_cache']=='hit' and timing['ranking_ms']==0


def cache_job(tmp_path):
    source=tmp_path/'media.mp4';source.write_bytes(b'fixture')
    audio=tmp_path/'audio.wav';audio.write_bytes(b'fixture')
    docs={name:{'schema_version':123,'data':{}} for name in SOURCE_STAGES|{'curves'}}
    docs['ingest']['data']={'media_path':str(source),'audio_path':str(audio)}
    docs['source_analysis']['data']={'story_semantics':{'semantic_units':[{'semantic_unit_id':'u'}]}}
    for name,body in docs.items():(tmp_path/f'{name}.json').write_text(json.dumps(body))
    return SimpleNamespace(id='source_job',dir=tmp_path,source='https://fixture/source',source_provenance_json='{}')


def test_cached_source_read_only_and_tamper_fail_closed(tmp_path):
    parent=tmp_path/'parent';parent.mkdir();job=cache_job(parent)
    before={p.name:p.read_bytes() for p in parent.glob('*')}
    docs=read_cached_source(job,job.source)
    child=tmp_path/'child';child.mkdir();seed_cached_source(SimpleNamespace(dir=child),job,docs)
    assert set(cached_prior(child))==SOURCE_STAGES
    assert cached_prior(child)['events']['curves_path']==str(child/'curves.json')
    assert json.loads((child/'asr.json').read_text())['schema_version']==123
    assert before=={p.name:p.read_bytes() for p in parent.glob('*')}
    (child/'asr.json').write_text('{}')
    with pytest.raises(ValueError,match='changed'):cached_prior(child)
    with pytest.raises(ValueError,match='different'):read_cached_source(job,'https://unrelated/source')


def test_cached_runner_skips_source_stages(tmp_path,monkeypatch):
    from ideogen_pipeline import config
    from ideogen_pipeline.jobs import queue
    monkeypatch.setenv('IDEOGEN_HOME',str(tmp_path/'home'))
    parent=tmp_path/'parent';parent.mkdir();job=cache_job(parent)
    target=queue.create_job('url',job.source,json.dumps(config.Settings().to_json()))
    seed_cached_source(target,job,read_cached_source(job,job.source))
    class NeverRun(queue.Stage):
        def __init__(self,name):self.name=name
        def run(self,ctx):pytest.fail('Source analysis was rerun')
    result=queue.run_stages(target,[NeverRun(name) for name in SOURCE_STAGES],lambda *_:None)
    assert set(result)==SOURCE_STAGES


def test_speaker_position_changes_only_crop_location():
    cfg={'layout':{'clip_style_preset_id':'podcast_focus'}}
    out=apply_clip_style(cfg,1920,1080,faces=[{'timestamp':10,'faces':[{'confidence':.9,'bbox':{'x':.7,'width':.1}}]}],source_start=10)
    assert out['source_crop']['height']==1 and out['source_crop']['width']==.5625
    assert out['source_crop']['x']>.21875
    assert crop_pixels(out['source_crop'],1920,1080)[2:]==[1080,1080]
