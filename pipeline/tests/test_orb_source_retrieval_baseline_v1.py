import inspect,json
from pathlib import Path
import pytest
from ideogen_pipeline.visual_provenance.orb_source_retrieval_v1 import schedule,retrieval_score,rank_rows,prior_schedule,seal_value,verify_seal
from ideogen_pipeline.visual_provenance.orb_source_retrieval_evaluation_v1 import score_rows

def hit(source,ms=0,count=30):return {'candidate_source_id':source,'candidate_timestamp_ms':ms,**retrieval_score(count,100,120)}
def test_score_is_tentative_and_transparent():
 s=retrieval_score(20,100,120);assert s['score']==.2 and s['good_match_count']==20
 assert not {'inliers','inlier_ratio','ransac'}&set(s)
 assert retrieval_score(0,0,0)['score']==0

def test_deterministic_sampling_and_ranking():
 assert schedule(31001,15000)==[0,15000,30000]
 assert schedule(200,15000)==[0]
 assert rank_rows([hit('b'),hit('a')])==rank_rows([hit('a'),hit('b')])

def test_no_prior_uses_no_hint_and_recorded_prior_is_not_human_time():
 q={'recorded_prior_ms':2000,'recorded_candidate_source_id':'a','exact_source_timestamp_ms':9000}
 assert prior_schedule(q,'NO_PRIOR',10000)==[]
 assert prior_schedule(q,'RECORDED_PRIOR',10000)==list(range(1000,3001,250))

def test_retrieval_never_imports_truth():
 from ideogen_pipeline.visual_provenance import orb_source_retrieval_v1 as worker
 s=inspect.getsource(worker)
 assert 'retrieval_truth' not in s and 'human_ground_truth' not in s

def test_metric_denominator_and_t2_excluded_from_point_error():
 rows=[{'query_id':'a','ranked_sources':[hit('x',1000)],'candidates':[hit('x',1000)],'state':'CANDIDATES'},
       {'query_id':'b','ranked_sources':[],'candidates':[],'state':'NO_RELIABLE_CANDIDATE'}]
 truth=[{'query_id':'a','source_video_id':'x','truth_level':'T4_FRAME_OR_REGION_EXACT','exact_source_timestamp_ms':1500,'eligible_metrics':{'source_video_recall':True,'timestamp_error':True}},
        {'query_id':'b','source_video_id':'x','truth_level':'T2_SOURCE_WINDOW_APPROXIMATE','exact_source_timestamp_ms':99999,'eligible_metrics':{'source_video_recall':True,'timestamp_error':False}}]
 m=score_rows(rows,truth)
 assert m['video_recall']['denominator']==2 and m['video_recall']['recall_at_1']==.5
 assert m['point_diagnostic']['eligible']==1 and m['point_diagnostic']['median_error_ms']==500
 assert m['no_candidate_rate']==.5

def test_seals_detect_tampering():
 v=seal_value({'rows':[]});verify_seal(v);v['rows'].append('bad')
 with pytest.raises(ValueError):verify_seal(v)

def test_evaluator_does_not_open_truth_before_prediction_seal(tmp_path,monkeypatch):
 from ideogen_pipeline.visual_provenance import orb_source_retrieval_evaluation_v1 as evaluator
 opened=[]
 monkeypatch.setattr(evaluator,'load_truth',lambda:opened.append(True))
 monkeypatch.setattr(evaluator,'check_inputs',lambda _: {})
 with pytest.raises(FileNotFoundError):evaluator.evaluate(tmp_path)
 assert opened==[]

def test_global_pool_is_all_registered_sources_without_human_filtering():
 from ideogen_pipeline.visual_provenance.orb_source_retrieval_v1 import ROOT,FOUNDATION
 pool=json.loads((FOUNDATION/'dataset_manifest.json').read_text())['sources']
 assert len(pool)==10 and sum(s.get('scope','').startswith('HOLDOUT_POOL_ONLY') for s in pool)==4
 assert len({s['source_id'] for s in pool})==10

def test_blank_query_has_no_tentative_matches():
 import numpy as np
 from ideogen_pipeline.reverse_edit.visual_alignment import describe_frame
 from ideogen_pipeline.visual_provenance.local_verify import tentative
 from ideogen_pipeline.visual_provenance.orb_source_retrieval_v1 import CONFIG
 blank=describe_frame(np.zeros((512,512),np.uint8));noise=describe_frame(np.random.default_rng(0).integers(0,256,(512,512),dtype=np.uint8))
 assert tentative(blank,noise)==[] and len(noise.points)<=CONFIG['orb_features']==900
 assert retrieval_score(0,len(blank.points),len(noise.points))['good_match_count']<CONFIG['min_tentative_matches']

def test_decoder_fails_closed_instead_of_silently_dropping_source(monkeypatch):
 from ideogen_pipeline.visual_provenance import orb_source_retrieval_v1 as worker
 class Failed:
  def set(self,*_):pass
  def read(self):return False,None
 class Result:returncode=1;stdout=b''
 monkeypatch.setattr(worker.subprocess,'run',lambda *a,**kw:Result())
 with pytest.raises(ValueError,match='cannot be decoded'):worker.decode_frame({'source_id':'a','path':'missing','frame_decoder':'OPENCV_FFMPEG'},Failed(),0)

def test_real_pool_hash_remains_stable_and_all_sources_present():
 from ideogen_pipeline.visual_provenance.orb_source_retrieval_v1 import OUT,check_inputs,sha,read
 a=check_inputs(OUT);b=check_inputs(OUT)
 assert a['source_pool_sha256']==b['source_pool_sha256']==sha(OUT/'source_pool.json')
 assert len(read(OUT/'source_pool.json')['sources'])==10

def test_recorded_prior_has_no_effect_on_global_sampling():
 from ideogen_pipeline.visual_provenance.orb_source_retrieval_v1 import schedule
 assert schedule(30001,15000)==[0,15000,30000]
 assert prior_schedule({'recorded_prior_ms':None},'RECORDED_PRIOR',30001)==[]

def test_point_diagnostic_uses_highest_ranked_correct_video_not_closest_truth():
 truth=[{'query_id':'x','source_video_id':'video','truth_level':'T4_FRAME_OR_REGION_EXACT','exact_source_timestamp_ms':1000,'eligible_metrics':{'source_video_recall':True,'timestamp_error':True}}]
 rows=[{'query_id':'x','state':'CANDIDATES','ranked_sources':[hit('video',9000)],'candidates':[hit('video',1000)]}]
 assert score_rows(rows,truth)['point_diagnostic']['median_error_ms']==8000

def test_ransac_inliers_cannot_change_retrieval_rank():
 low={**hit('low',count=10),'inliers':9999,'accepted':True}
 high={**hit('high',count=20),'inliers':0,'accepted':False}
 assert rank_rows([low,high])[0]['candidate_source_id']=='high'

def test_unknown_and_inserted_are_not_positive_recall_denominators():
 rows=[{'query_id':'u','ranked_sources':[],'candidates':[],'state':'NO_RELIABLE_CANDIDATE'}]
 truth=[{'query_id':'u','source_video_id':None,'truth_level':'T0_NO_TRUTH','exact_source_timestamp_ms':None,'eligible_metrics':{'source_video_recall':False,'timestamp_error':False}}]
 result=score_rows(rows,truth)
 assert result['video_recall']['denominator']==0 and result['video_recall']['recall_at_1'] is None
 assert result['point_diagnostic']['median_error_ms'] is None and result['no_candidate_rate']==1

def test_real_predictions_are_sealed_all_queries_search_full_pool_and_no_label_inputs():
 import gzip
 from ideogen_pipeline.visual_provenance.orb_source_retrieval_v1 import OUT,read,verify_seal,sha
 manifest=verify_seal(read(OUT/'prediction_manifest.json'))
 for name,h in manifest['files'].items():assert sha(OUT/name)==h
 pool={s['source_id'] for s in read(OUT/'source_pool.json')['sources']};queries=read(OUT/'query_manifest.json')['queries']
 forbidden={'pixel_provenance','exact_source_timestamp_ms','eligible_metrics','reviewer','source_window_start_ms'}
 assert all(not forbidden&set(q) for q in queries)
 modes={m:verify_seal(read(OUT/('predictions_'+m.lower()+'.json'))) for m in ['NO_PRIOR','RECORDED_PRIOR']}
 for p in modes.values():
  assert len(p['rows'])==80 and all(r['sources_searched']==10 for r in p['rows']) and p['labels_accessed'] is False
  seen={q['query_id']:set() for q in queries}
  with gzip.open(OUT/p['score_log']['path'],'rt') as f:
   for line in f:
    row=json.loads(line);seen[row['query_id']].add(row['candidate_source_id'])
    assert 'inliers' not in row and 'accepted' not in row
  assert all(s==pool for s in seen.values())
 a={r['query_id']:r for r in modes['NO_PRIOR']['rows']};b={r['query_id']:r for r in modes['RECORDED_PRIOR']['rows']}
 for q in queries:
  if q['recorded_prior_ms'] is None:
   assert a[q['query_id']]['ranked_sources']==b[q['query_id']]['ranked_sources']

def test_real_evaluation_join_occurs_after_sealing_and_t2_never_scored_as_point():
 from ideogen_pipeline.visual_provenance.orb_source_retrieval_v1 import OUT,read,verify_seal
 e=verify_seal(read(OUT/'sealed_evaluation.json'))
 assert e['prediction_sealed_at']<e['truth_accessed_at'] and e['promotion'] is False
 for mode in ['no_prior','recorded_prior']:
  m=read(OUT/('metrics_'+mode+'.json'))
  assert m['ALL']['video_recall']['denominator']==62 and m['ALL']['point_diagnostic']['eligible']==22
  assert m['DEVELOPMENT']['video_recall']['denominator']==35 and m['HOLDOUT']['video_recall']['denominator']==27
  assert m['ALL']['point_diagnostic']['source_window_recall'] is None
