"""Observational enrichment never calls ASR, matching or CREATE."""
from copy import deepcopy
import json
import pytest
from ideogen_pipeline.reverse_edit import multimodal_v2 as m


def inputs():
 return {'reference_id':'r','media_sha256':'a'*64,'duration_ms':10000,'transcript':{'segments':[{'start':0,'end':10,'text':'The new product is useful','speaker':'A'}]},
  'audio':{'music_regions':[{'start_ms':0,'end_ms':9000,'confidence':.8}], 'sfx_events':[{'start_ms':2000,'end_ms':2300,'subtype':'impact/hit','confidence':.8}], 'evidence':{'panns_intelligence_available':True,'rms_sample_count':100}},
  'grammar':{'cuts_ms':[4000],'provenance':{'scene_method':'cached_scene_boundaries'},'coverage':{'sample_count':20,'transform_unknown_pct':0},
   'visual_states':[{'start_ms':0,'end_ms':4000,'layout':'speaker_framed','dominant_face_count':1},{'start_ms':4000,'end_ms':7000,'layout':'screen_demo','dominant_face_count':0},{'start_ms':7000,'end_ms':10000,'layout':'speaker_framed','dominant_face_count':1}],
   'text_observations':[{'start_ms':0,'end_ms':1500,'role':'caption_candidate','zone':'near_end','line_count':1,'text':None,'change_times_ms':[500,1000],'bbox':{'height':.05}}, {'start_ms':0,'end_ms':8000,'role':'headline_candidate','zone':'top','line_count':2,'text':'A useful product','box_presence':True}],
   'motion_observations':[{'start_ms':1000,'end_ms':2000,'type':'reframe','confidence':.7,'evidence_refs':['face:1']}]},
  'dna':{'identity':{'short_id':'r'},'trust':{'tier':'C'},'eligibility':{'retention_reference':{'eligible':False}},'provenance':{'original':'preserved'},'source_alignment':{'status':'unavailable'}},'reverse':{},'validated_gaps':{},'pair_verified':False,'input_refs':{'asr':'b'*64}}


def test_final_only_no_source_operations_or_verified_broll():
 x=inputs();x['reverse']={'alignment':[{'decision':'KEEP','source_start_ms':0,'source_end_ms':1000,'final_start_ms':0,'final_end_ms':1000}]}
 r=m.analyze(**x);assert not any(o['type'] in {'KEEP_SOURCE','REMOVE_SOURCE','MOVE_SOURCE'} for o in r['operations']['operations'])
 assert r['broll']['observations'] and all(o['origin']=='UNKNOWN' and o['verification_state']!='VERIFIED' for o in r['broll']['observations'])


def test_text_geometry_without_ocr_and_caption_headline_separation():
 r=m.analyze(**inputs());roles={x['role'] for x in r['text']['observations']};assert {'CAPTIONS','HEADLINE'}<=roles
 assert r['text']['observations'][0]['word_count'] is None
 assert r['graphics']['observations']


def test_audio_normalizes_music_impact_and_unknown():
 x=inputs();x['audio']['sfx_events'].append({'start_ms':5000,'end_ms':5200,'subtype':'unrecognized_noise','confidence':.5})
 r=m.analyze(**x);assert r['audio']['music_regions'][0]['speech_overlap_ratio']==1
 assert {e['type'] for e in r['audio']['sfx_events']}=={'IMPACT','UNKNOWN'}
 assert all(e['source_change']=='UNKNOWN' for e in r['audio']['sfx_events'])


def test_unknown_not_zero():
 x=inputs();x.update(audio={},grammar={},transcript={});r=m.analyze(**x)
 assert r['coverage']['audio']['status']=='UNKNOWN' and r['attention']['music_presence_ratio'] is None
 assert r['coverage']['broll']['ratio'] is None and r['attention']['broll_time_ratio'] is None
 assert r['attention']['sfx_events_per_10s'] is None


def test_reframe_static_not_fake_zoom():
 x=inputs();x['grammar']['motion_observations']=[];x['grammar']['transform_pairs']=[{'type':'static','start_ms':0,'end_ms':500}]*3
 assert not any(e['type'] in {'ZOOM_IN','ZOOM_OUT','PUNCH_IN'} for e in m.analyze(**x)['motion']['observations'])
 assert any(e['type']=='REFRAME' for e in m.analyze(**inputs())['motion']['observations'])


def test_pair_audio_plus_mismatch_strengthens_broll_not_proof():
 x=inputs();x['pair_verified']=True;x['dna']['broll']={'observations':[{'start_ms':4000,'end_ms':7000,'mode':'full','status':'supporting_evidence','hypothesis':'inserted_visual','audio_alignment_coverage_ratio':.9,'visual_mismatch':True,'evidence_refs':['paired:audio','paired:visual']}]}
 r=m.analyze(**x);assert any(e['status']=='SUPPORTED' and e['origin']=='INSERTED_VISUAL' and e['verification_state']!='VERIFIED' for e in r['broll']['observations'])
 x['dna']['broll']['observations'][0]['audio_alignment_coverage_ratio']=0
 assert not any(e['origin']=='INSERTED_VISUAL' for e in m.analyze(**x)['broll']['observations'])


def test_verified_gaps_only_and_deterministic_operations():
 x=inputs();x['pair_verified']=True;x['reverse']={'analysis_id':'analysis','alignment':[{'decision':'KEEP','source_start_ms':1000,'source_end_ms':5000,'final_start_ms':0,'final_end_ms':4000},{'decision':'KEEP','source_start_ms':7000,'source_end_ms':13000,'final_start_ms':4000,'final_end_ms':10000}]}
 x['reverse']['removed_ranges']=[{'id':'gap','source_start_ms':5000,'source_end_ms':7000}]
 x['validated_gaps']={'analysis_id':'analysis','short_id':'r','validated_gaps':[{'candidate_gap_id':'gap','source_start_ms':5000,'source_end_ms':7000,'status':'verified_removed_gap'}, {'source_start_ms':14000,'source_end_ms':15000,'status':'unresolved_gap'}]}
 r=m.analyze(**x);assert sum(e['type']=='REMOVE_SOURCE' for e in r['operations']['operations'])==1
 assert r['operations']==m.analyze(**x)['operations']
 x['validated_gaps']['short_id']='other';assert not any(e['type']=='REMOVE_SOURCE' for e in m.analyze(**x)['operations']['operations'])


def test_provenance_and_inputs_preserved():
 x=inputs();before=deepcopy(x);r=m.analyze(**x);assert x==before
 assert r['dna']['schema_version']=='reference_dna_v2' and r['dna']['provenance']['original']=='preserved'
 assert r['dna']['eligibility']==x['dna']['eligibility']
 assert r['provenance']['asr_calls']==0 and r['provenance']['matching_calls']==0


def test_timeline_bounded_not_one_per_caption_or_frame():
 x=inputs();x['grammar']['text_observations']=[{'start_ms':i*100,'end_ms':i*100+100,'role':'caption_candidate','zone':'near_end'} for i in range(100)]
 r=m.analyze(**x);segments=r['timeline']['segments'];assert len(segments)<=20
 assert segments[0]['start_ms']==0 and segments[-1]['end_ms']==10000
 assert all(a['end_ms']==b['start_ms'] for a,b in zip(segments,segments[1:]))


def test_slow_consistent_scale_accumulation_and_failed_fits_abstain():
 x=inputs();x['grammar']['motion_observations']=[]
 x['grammar']['transform_pairs']=[{'start_ms':i*500,'end_ms':(i+1)*500,'type':'static','metrics':{'inliers':30,'inlier_fraction':.9,'rotation_rad':0,'scale':1.015,'center_delta':[0,0]}} for i in range(4)]
 assert any(r['type']=='ZOOM_IN' for r in m.analyze(**x)['motion']['observations'])
 for r in x['grammar']['transform_pairs']:r['metrics']['inliers']=0
 assert not any(r['type'] in {'ZOOM_IN','ZOOM_OUT','PUNCH_IN'} for r in m.analyze(**x)['motion']['observations'])


@pytest.fixture
def cached_case(tmp_path):
 from ideogen_pipeline.video_intelligence.automated.assets import Assets
 from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
 root=tmp_path/'registry';assets=Assets(DatasetRegistry(root));x=inputs()
 file=tmp_path/'reference.mp4';file.write_bytes(b'no decode needed')
 row={'record_id':'r','role':'reference','media':assets.put(file,'media'),'duration_s':10,'artifact_refs':{}}
 for name,key in [('transcript','transcript'),('asr','transcript'),('diarize','transcript'),('audio','audio'),('visual_grammar','grammar'),('reference_dna','dna')]:row['artifact_refs'][name]=assets.json(x[key],name)
 (root/'human_labels_v1.jsonl').write_text('{"unchanged":"review"}\n')
 return root,row


def test_cached_asr_audio_scenes_reused_and_restart_no_model_or_decode(cached_case,monkeypatch):
 from ideogen_pipeline.reverse_edit.multimodal_cache import enrich,project_cached
 from ideogen_pipeline.reverse_edit import visual_grammar
 root,row=cached_case
 monkeypatch.setattr(visual_grammar,'analyze_visual_grammar',lambda *a,**k:pytest.fail('Existing geometry must be reused'))
 before=(root/'human_labels_v1.jsonl').read_bytes();r,meta=enrich(root,row=row)
 assert not meta['cache_hit'] and r['provenance']['cache_reused']['asr'] and r['provenance']['cache_reused']['audio']
 r2,meta2=enrich(root,row=row);assert meta2['cache_hit'] and r2==r
 assert project_cached(root,row)==r and (root/'human_labels_v1.jsonl').read_bytes()==before
 row['artifact_refs']['audio']['sha256']='f'*64
 assert project_cached(root,row) is None


def test_fast_deep_gating_and_probable_not_paired(cached_case):
 from ideogen_pipeline.reverse_edit.multimodal_cache import enrich,paired
 root,row=cached_case
 with pytest.raises(ValueError):enrich(root,row=row,mode='FAST',visual_embeddings=True)
 with pytest.raises(ValueError):enrich(root,row=row,mode='DEEP')
 assert not paired({**row,'match':{'verdict':'PROBABLE_SOURCE'}},{},None)
 result,_=enrich(root,row=row,mode='DEEP',deep_requested=True)
 assert result['provenance']['config']['mode']=='DEEP'


def test_corrupt_cached_v2_not_silently_served(cached_case):
 from ideogen_pipeline.reverse_edit.multimodal_cache import enrich,project_cached
 root,row=cached_case;r,meta=enrich(root,row=row)
 digest=meta['result_ref']['sha256'];(root/'objects'/digest[:2]/digest).write_bytes(b'{}')
 assert project_cached(root,row) is None


def test_read_projection_never_runs_enrichment_or_mutates_collection(cached_case,monkeypatch):
 from types import SimpleNamespace
 from ideogen_pipeline.reverse_edit import multimodal_cache as cache
 from ideogen_pipeline.video_intelligence.automated.assets import Assets
 from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
 from backend.video_intelligence_collection_views import cached_evidence
 root,row=cached_case;result,_=cache.enrich(root,row=row);before=deepcopy(row)
 monkeypatch.setattr(cache,'enrich',lambda *a,**kw:pytest.fail('GET must not run analysis'))
 engine=SimpleNamespace(registry=DatasetRegistry(root),assets=Assets(DatasetRegistry(root)))
 projected=cached_evidence(engine,row)
 assert projected['multimodal_v2']['reference_id']=='r' and row==before


def test_caption_cache_deduplicates_geometry_without_dropping_other_text():
 x=inputs();x['observations']={'caption_system':{'caption_tracks':[{'start_ms':0,'end_ms':1500,'text':'Exact words','bbox':{'x':0,'y':.75,'height':.05,'width':.6}}]}}
 x['grammar']['text_observations'][0]['bbox'].update(y=.75,x=0,width=.6)
 rows=m.analyze(**x)['text']['observations']
 assert sum(r['role']=='CAPTIONS' for r in rows)==1
 assert any(r['role']=='HEADLINE' for r in rows)


def test_embedding_flag_is_independently_cached(cached_case,monkeypatch):
 from ideogen_pipeline.reverse_edit import multimodal_cache as cache
 from ideogen_pipeline.reverse_edit import visual_embeddings as visual
 root,row=cached_case;calls=[]
 monkeypatch.setattr(visual,'model_version',lambda:{'model':'fixture','version':'fixed'})
 monkeypatch.setattr(visual,'embed_sparse',lambda *a,**kw:calls.append(1) or {'status':'AVAILABLE','model':'fixture','vectors':[[1,0]],'sample_count':1})
 result,meta=cache.enrich(root,row=row,mode='DEEP',deep_requested=True,visual_embeddings=True)
 assert calls==[1] and meta['new_model_calls']==1
 # Changing unrelated audio invalidates fusion, while the visual model key remains valid.
 from ideogen_pipeline.video_intelligence.automated.assets import Assets
 from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
 row['artifact_refs']['audio']=Assets(DatasetRegistry(root)).json({'status':'unavailable'},'audio')
 result2,meta2=cache.enrich(root,row=row,mode='DEEP',deep_requested=True,visual_embeddings=True)
 assert calls==[1] and meta2['new_model_calls']==0 and not meta2['cache_hit']
 assert cache.project_cached(root,row)['dna']==result2['dna']


def test_cached_speaker_turns_fill_only_unambiguous_missing_speaker():
 x=inputs();x['transcript']['segments'][0]['speaker']=None
 x['diarization']={'turns':[{'start':0,'end':10,'speaker':'cached-A'}]}
 result=m.analyze(**x)
 assert result['timeline']['tracks']['speech'][0]['speaker']=='cached-A'
 assert result['coverage']['speakers']['status']=='PARTIAL'
 assert result['provenance']['diarization_calls']==0


def test_real_cuts_keep_exact_boundaries_while_captions_remain_bounded():
 x=inputs();x['grammar']['cuts_ms']=[250,500,750]
 starts={s['start_ms'] for s in m.analyze(**x)['timeline']['segments']}
 assert {250,500,750}<=starts


def test_wholly_unknown_transforms_do_not_become_zero_motion_coverage():
 x=inputs();x['grammar']['coverage']['transform_unknown_pct']=100
 assert m.analyze(**x)['coverage']['motion']==m.coverage()


def test_fast_cache_does_not_replace_completed_deep_projection(cached_case):
 from ideogen_pipeline.reverse_edit.multimodal_cache import enrich,project_summary
 root,row=cached_case
 enrich(root,row=row,mode='DEEP',deep_requested=True)
 enrich(root,row=row,mode='FAST')
 assert project_summary(root,row)['mode']=='DEEP'


def test_scene_cuts_are_operations_without_duplicate_operation_ids():
 result=m.analyze(**inputs());operations=result['operations']['operations']
 assert any(r['type']=='VISUAL_TRANSITION' and r['start_ms']==4000 for r in operations)
 assert len({r['event_id'] for r in operations})==len(operations)


def test_missing_input_failure_is_explicit_and_repair_unblocks_cache(cached_case):
 from ideogen_pipeline.reverse_edit.multimodal_cache import enrich
 root,row=cached_case;ref=row['artifact_refs']['audio'];path=root/'objects'/ref['sha256'][:2]/ref['sha256'];original=path.read_bytes();path.write_bytes(b'')
 result,_=enrich(root,row=row)
 assert result['coverage']['audio']['status']=='FAILED' and result['dna']['audio']['coverage']['status']=='FAILED'
 path.write_bytes(original)
 repaired,meta=enrich(root,row=row)
 assert not meta['cache_hit'] and repaired['coverage']['audio']['status']=='PARTIAL'
 assert repaired['provenance']['asr_calls']==0
