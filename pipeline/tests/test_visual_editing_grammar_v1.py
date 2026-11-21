import copy
import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from ideogen_pipeline.reverse_edit.visual_alignment import describe_frame
from ideogen_pipeline.reverse_edit.visual_grammar import (
    estimate_transform, motion_events, text_geometry, visual_state, stabilize_states,
    broll_intervals, pattern_interrupts, pattern_metrics, enrich_visual_timeline,
    apply_visual_grammar, analyze_visual_grammar, confirm_panel_seams,
)
from ideogen_pipeline.edit_receipt import sha256


def textured():
    image = np.zeros((320,480),np.uint8)
    rng = np.random.default_rng(441)
    for _ in range(180):
        x,y=rng.integers(10,470),rng.integers(10,310)
        cv2.circle(image,(int(x),int(y)),int(rng.integers(2,10)),int(rng.integers(60,255)),1)
    return image


def state(a,b,layout='unknown',faces=None):
    return dict(start_ms=a,end_ms=b,layout=layout,faces=faces,dominant_face_count=len(faces) if faces is not None else None,
        text_zones=[],text_regions=[],evidence_refs=[f'frame:{a}'])


def dna():
    return {'reference_id':'reference','edit':{'final_duration_s':10},'story':{'observations':[]},
        'presentation':{'layout':{}},'motion':{},'broll':{'observations':[]},'attention':{},
        'eligibility':{'retention_reference':{'eligible':False}},
        'provenance':{'evidence_mode':'final_video_only','evidence_refs':[{'sha256':'a'*64}]}}


def grammar():
    return {'schema_version':'reference_visual_grammar_v1','reference_id':'reference','duration_ms':10000,
        'visual_states':[state(0,10000,'full_visual')],'motion_observations':[], 'text_observations':[],
        'broll_observations':[],'pattern_interrupts':[], 'attention':{},'cuts_ms':[],
        'coverage':{},'runtime_ms':{},'provenance':{}}


def test_hard_cut_has_explicit_scene_evidence():
    previous=describe_frame(np.zeros((320,480),np.uint8))
    current=describe_frame(np.full((320,480),255,np.uint8))
    assert estimate_transform(previous,current,cut=True)['type']=='hard_cut'


def test_static_sequence_does_not_invent_zoom():
    f=describe_frame(textured())
    pairs=[{**estimate_transform(f,f),'start_ms':i*500,'end_ms':(i+1)*500} for i in range(2)]
    assert all(p['type']=='static' for p in pairs)
    assert motion_events(pairs,[state(i*500,(i+1)*500) for i in range(3)])==[]


def test_consistent_scale_growth_supports_zoom():
    image=textured();frames=[]
    for scale in (1,1.05,1.10):
        transform=cv2.getRotationMatrix2D((240,160),0,scale)
        frames.append(describe_frame(cv2.warpAffine(image,transform,(480,320))))
    pairs=[{**estimate_transform(a,b),'start_ms':i*500,'end_ms':(i+1)*500} for i,(a,b) in enumerate(zip(frames,frames[1:]))]
    events=motion_events(pairs,[state(i*500,(i+1)*500) for i in range(3)])
    assert any(e['type']=='zoom_in' for e in events),pairs


def test_isolated_small_scale_change_is_not_motion():
    pairs=[dict(type='zoom_in',confidence=.8,metrics={'scale':1.05},start_ms=0,end_ms=500)]
    assert motion_events(pairs,[state(0,500),state(500,1000)])==[]


def test_screen_space_pan_keeps_existing_motion_contract():
    pairs=[dict(type='pan_right',confidence=.8,metrics={'scale':1},start_ms=i*500,end_ms=(i+1)*500) for i in range(2)]
    rows=motion_events(pairs,[state(i*500,(i+1)*500) for i in range(3)])
    assert rows[0]['type']=='pan' and rows[0]['direction']=='right'


def test_consistent_face_motion_supports_candidate_reframe():
    states=[state(i*500,(i+1)*500,faces=[dict(x=.1+i*.1,y=.2,width=.2,height=.2)]) for i in range(3)]
    pairs=[dict(type='unknown',confidence=None,metrics=None,start_ms=i*500,end_ms=(i+1)*500) for i in range(2)]
    events=motion_events(pairs,states)
    assert events[0]['type']=='reframe' and events[0]['status']=='candidate'


def test_failed_transform_is_unknown():
    f=describe_frame(np.zeros((320,480),np.uint8))
    assert estimate_transform(f,f)['type']=='unknown'


def test_caption_geometry_without_ocr_text():
    image=np.zeros((640,360,3),np.uint8)
    cv2.putText(image,'BIG NEWS',(45,500),cv2.FONT_HERSHEY_SIMPLEX,.9,(255,255,255),2)
    rows=text_geometry(image,dict(x=0,y=0,width=1,height=1))
    assert rows and any(r['zone']=='near_end' for r in rows)
    assert all(r['text'] is None for r in rows)


def test_multiple_text_lines_are_measured():
    image=np.zeros((640,360,3),np.uint8)
    for text,y in [('THE BIG NEWS',70),('IS HERE TODAY',96)]:
        cv2.putText(image,text,(40,y),cv2.FONT_HERSHEY_SIMPLEX,.65,(255,255,255),2)
    rows=text_geometry(image,dict(x=0,y=0,width=1,height=1))
    assert any(r['line_count']==2 for r in rows),rows


def test_two_large_framed_panes_support_split_geometry():
    image=np.zeros((640,360,3),np.uint8)
    image[30:290]=cv2.cvtColor(cv2.resize(cv2.add(textured(),60),(360,260)),cv2.COLOR_GRAY2BGR)
    image[310:600]=cv2.cvtColor(cv2.resize(cv2.add(textured(),60),(360,290)),cv2.COLOR_GRAY2BGR)
    assert visual_state(image,0,500)['layout']=='split'


def test_weak_pane_seam_requires_temporal_and_scene_support():
    states=[{**state(i*500,(i+1)*500,'full_visual'),'panel_evidence':{'seam_candidate_y':.5}} for i in range(3)]
    confirm_panel_seams(states,[])
    assert all(s['layout']=='full_visual' for s in states)
    confirm_panel_seams(states,[500])
    assert states[1]['layout']=='split'


def test_real_scene_detector_finds_controlled_cut(tmp_path):
    from ideogen_pipeline.candidates.stage import detect_scenes
    path=tmp_path/'cut.avi'
    writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'MJPG'),25,(160,120))
    assert writer.isOpened()
    for i in range(100):
        frame=np.zeros((120,160,3),np.uint8);frame[:]=(0,0,255) if i<50 else (255,0,0)
        writer.write(frame)
    writer.release()
    cuts=detect_scenes(str(path))
    assert any(abs(c-2)<.1 for c in cuts)


def test_no_faces_does_not_assert_speaker_count():
    s=visual_state(np.zeros((640,360,3),np.uint8),0,500)
    assert s['dominant_face_count'] is None and s['subject_count'] is None
    assert s['layout'] not in {'speaker_full','speaker_framed'}


def test_final_only_broll_is_candidate_not_source_fact():
    states=[state(0,2000,'speaker_full',[dict(x=.2,y=.2,width=.3,height=.3)]),state(2000,5000,'full_visual',[])]
    rows=broll_intervals(states,[2000],[(0,5000)])
    assert rows[0]['status']=='candidate' and rows[0]['source_relation']=='unknown'
    assert rows[0]['semantic_relation']=='unknown'


def test_visual_change_alone_is_not_broll():
    states=[state(0,2000,'full_visual'),state(2000,5000,'full_visual')]
    assert broll_intervals(states,[2000],[(0,5000)])==[]


def test_paired_evidence_can_support_broll_without_proving_origin():
    d=dna();d['provenance']['evidence_mode']='verified_source_and_final'
    d['broll']['observations']=[dict(start_ms=2000,end_ms=5000,status='supporting_evidence',audio_alignment_refs=['audio'],visual_mismatch=True,evidence_refs=['source-match'])]
    g=grammar();g['broll_observations']=[dict(start_ms=2000,end_ms=5000,status='candidate',mode='full',source_relation='unknown')]
    out=apply_visual_grammar(d,g)
    assert out['broll']['grammar_observations'][0]['status']=='supported'
    assert out['broll']['grammar_observations'][0]['source_relation']=='unknown'
    assert out['eligibility']==d['eligibility']


def test_verified_source_insert_evidence_is_preserved():
    d=dna();d['provenance']['evidence_mode']='verified_source_and_final'
    d['broll']['observations']=[dict(start_ms=2000,end_ms=5000,status='verified',source_relation='inserted_visual',evidence_refs=['reviewed-insert'])]
    g=grammar();g['broll_observations']=[dict(start_ms=2000,end_ms=5000,status='candidate',mode='full',source_relation='unknown')]
    assert apply_visual_grammar(d,g)['broll']['grammar_observations'][0]['source_relation']=='inserted_visual'


def test_pattern_metrics_are_deterministic_and_deduplicate_onsets():
    events=pattern_interrupts([4000,1000],[],[],[],[])
    assert pattern_metrics(events,10000)==pattern_metrics(events[::-1],10000)
    assert pattern_metrics(events,10000)['median_visual_change_interval_ms']==3000


def test_timeline_avoids_per_sample_segments():
    states=[state(i*100,(i+1)*100,'full_visual') for i in range(100)]
    g=grammar();g['visual_states']=stabilize_states(states)
    assert len(enrich_visual_timeline(dna(),g)['segments'])==1


def test_model_free_analysis_and_dataset_immutability(tmp_path,monkeypatch):
    from ideogen_pipeline.reverse_edit import visual_grammar
    from ideogen_pipeline.scoring import llm
    from ideogen_pipeline.source_analysis.stage import SourceAnalysisStage
    from ideogen_pipeline.models import registry
    def forbidden(*args,**kwargs):raise AssertionError('Model/source analysis invoked')
    monkeypatch.setattr(llm,'make_client',forbidden)
    monkeypatch.setattr(SourceAnalysisStage,'run',forbidden)
    monkeypatch.setattr(registry,'ensure',forbidden)
    image=cv2.cvtColor(textured(),cv2.COLOR_GRAY2BGR)
    monkeypatch.setattr(visual_grammar,'sample_frames',lambda *args:([image,image,image],500))
    media=tmp_path/'fixture.bin';media.write_bytes(b'fixture')
    root=Path(__file__).resolve().parents[2]/'data/dataset_registry/ideogen_dataset'
    before={str(p):sha256(p) for p in root.glob('*') if p.is_file()}
    result,_=analyze_visual_grammar(media,reference_id='fixture',duration_ms=1500,cached_cuts=[])
    assert result['provenance']['model_calls']==0
    assert before=={str(p):sha256(p) for p in root.glob('*') if p.is_file()}


def test_enrichment_does_not_mutate_inputs():
    d=dna();g=grammar();old=copy.deepcopy((d,g));apply_visual_grammar(d,g)
    assert (d,g)==old


def test_foreign_media_grammar_is_rejected():
    g=grammar();g['provenance']['media_sha256']='b'*64
    with pytest.raises(ValueError,match='media differs'):
        apply_visual_grammar(dna(),g)


def test_existing_reference_factory_accepts_cached_visual_grammar():
    from ideogen_pipeline.dataset_factory.reference_dna import build_reference_dna
    short={'short_id':'reference','source_id':None,'duration_s':10,'origin':'human','media':{'sha256':'a'*64}}
    out=build_reference_dna(short,visual_grammar=grammar())
    assert out['visual_states'] and out['reference_timeline']['visual_grammar_version']=='reference_visual_grammar_v1'
    assert not out['eligibility']['retention_reference']['eligible']
