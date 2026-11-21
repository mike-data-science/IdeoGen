"""Prospectively freeze rules after calibration; label-blind held-out candidate build."""
from pathlib import Path
import argparse,json,time,hashlib,resource,sqlite3
from collections import Counter
import cv2
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry,sha256_file
from ideogen_pipeline.video_intelligence.calibration import baseline_result,digest
from ideogen_pipeline.video_intelligence.automated.assets import Assets
from ideogen_pipeline.video_intelligence.automated.integrity import atomic_json
from ideogen_pipeline.reverse_edit.canonical_editing_timeline_v1 import reference_timeline
from ideogen_pipeline.reverse_edit.visual_evidence_repair_v1 import build_evidence,candidate_projection,changed_review_items,CONFIG,VERSION
from ideogen_pipeline.reverse_edit.media_fingerprint import persist_knowledge
from ideogen_pipeline.video_intelligence.visual_revalidation_v1 import score,aggregate

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/visual_evidence_repair_v1';REG=ROOT/'data/dataset_registry/ideogen_dataset'


def collection_digest():
 path=Path('/data/ideogen/db.sqlite3')
 if not path.exists():return None
 with sqlite3.connect('file:'+str(path)+'?mode=ro',uri=True) as db:
  return digest(list(db.execute('select document from analysis_collection_items_v1 where collection_id=? order by item_id',('analysis_collection_928f7302bcae4be9',))))


def rules_hash():
 paths=[Path(__file__),ROOT/'pipeline/ideogen_pipeline/reverse_edit/visual_evidence_repair_v1.py',ROOT/'pipeline/ideogen_pipeline/video_intelligence/visual_revalidation_v1.py']
 return digest({str(p.relative_to(ROOT)):sha256_file(p) for p in paths})


def compare(rows,baselines,candidates):
 detail=[]
 for r in rows:
  ref=r['reference_id'];before=score(baselines[ref],r);after=score(candidates[ref],r);detail.append({'review_id':r['review_id'],'reference_id':ref,'before_v1_1':before,'candidate':after})
 groups={}
 for kind in ('Layout','Captions','Provenance'):
  own=[r for r in detail if r['candidate']['kind']==kind]
  groups[kind]={'before_v1_1':aggregate([r['before_v1_1'] for r in own]),'candidate':aggregate([r['candidate'] for r in own])}
 return groups,detail


def main():
 ap=argparse.ArgumentParser();ap.add_argument('--phase',choices=['calibration','freeze-rules','revalidate'],required=True);args=ap.parse_args();OUT.mkdir(parents=True,exist_ok=True)
 spec=json.loads((OUT/'frozen_split.json').read_text());reg=DatasetRegistry(REG);reviews=reg.read('observation_reviews');baselines=reg.read('calibration_baselines');assert digest(reviews)==spec['review_snapshot_sha256'],'Review snapshot changed; preserve frozen experiment'
 if args.phase=='freeze-rules':
  assert (OUT/'calibration_results.json').exists(),'Run calibration first'
  assert json.loads((OUT/'calibration_results.json').read_text())['rules_sha256']==rules_hash(),'Calibration results must match the rules being frozen'
  path=OUT/'rules_frozen.json';value={'rules_sha256':rules_hash(),'config':CONFIG,'candidate_version':VERSION,'split_sha256':sha256_file(OUT/'frozen_split.json'),'frozen_at':time.time(),'threshold_changes_to_matching':False}
  if path.exists():assert json.loads(path.read_text())['rules_sha256']==value['rules_sha256'],'Rules already frozen; use a new experiment for any changes'
  else:atomic_json(path,value)
  print(json.dumps(value));return
 if args.phase=='revalidate':
  locked=json.loads((OUT/'rules_frozen.json').read_text());assert locked['rules_sha256']==rules_hash() and locked['config']==CONFIG and locked['split_sha256']==sha256_file(OUT/'frozen_split.json'),'Frozen experiment changed'
  assert not (OUT/'independent_revalidation.json').exists(),'Held-out evaluation already exists; do not retune/re-evaluate the same holdout'
 subset='calibration' if args.phase=='calibration' else 'revalidation';selected={r['reference_id'] for r in spec[subset]};own_reviews=[r for r in reviews if r['review_id'] in set(spec[subset+'_review_ids'])]
 protected={str(p):sha256_file(p) for p in REG.glob('*_v1.jsonl') if p.name not in {'local_cache_index_v1.jsonl','media_knowledge_v1.jsonl'}}
 live_before=collection_digest();cv2.setRNGSeed(0);assets=Assets(reg);before={};candidates={};runtime={};cases=[];queue=[]
 for b in baselines:
  if b['reference_id'] not in selected:continue
  result=baseline_result(reg,b);raw=reference_timeline(reg,result)
  evidence,timing=build_evidence(assets,b,result,raw);start=time.perf_counter();candidate=candidate_projection(raw,evidence);projection_ms=(time.perf_counter()-start)*1000
  # Scoring baseline may contain historical human constraints. None enter candidate extraction/projection.
  baseline=reference_timeline(reg,result,calibrated=True,reviews=reviews);before[b['reference_id']]=baseline;candidates[b['reference_id']]=candidate
  ref=persist_knowledge(assets,media_hash=b['media']['sha256'],kind='temporal_fusion',version='canonical_editing_timeline_v1.2_candidate',value=candidate,input_sha256=evidence['stage_key'])
  index=REG/'analysis_work/visual_evidence_repair_v1/candidates'/f'{digest(result)}.json';atomic_json(index,ref)
  _,warm=build_evidence(assets,b,result,raw);runtime[b['reference_id']]={'title':b['title'],'run':timing,'warm':warm,'projection_ms':projection_ms,'sampling':evidence['sampling'],
   'process_peak_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,'memory_scope':'Cumulative CLI-process peak; ffmpeg subprocess memory is separate','asr_calls':0,'llm_calls':0,'expensive_vision_model_calls':0,'existing_ocr_calls_executed':0 if timing['cache_hit'] else evidence['ocr_calls'],'existing_ocr_calls_in_cached_evidence':evidence['ocr_calls']}
  atomic_json(OUT/(b['reference_id']+'.evidence.json'),evidence);atomic_json(OUT/(b['reference_id']+'.candidate.json'),candidate)
  confirmed={r['prediction'].get('event_id') or r['prediction'].get('region_id') for r in own_reviews if r['reference_id']==b['reference_id'] and r['human_verdict']=='CORRECT'}
  q=changed_review_items(baseline,candidate,confirmed);queue += [{'reference_id':b['reference_id'],**r} for r in q]
  cases.append({'reference_id':b['reference_id'],'title':b['title'],'before':baseline,'candidate':candidate,'candidate_artifact':ref})
  print(json.dumps({'subset':subset,'title':b['title'],'ms':round(timing['wall_ms']),'reference_frames':evidence['sampling']['reference_frames'],'source_frames':evidence['sampling']['source_frames'],'layout_regions':len(evidence['layout_track']),'caption_tracks':len(evidence['caption_tracks']),'provenance_tracks':len(evidence['visual_provenance_track'])}),flush=True)
 groups,detail=compare(own_reviews,before,candidates)
 integrity={'original_registry_and_reviews_unchanged':all(sha256_file(p)==h for p,h in protected.items()),'collection_before_sha256':live_before,'collection_after_sha256':collection_digest(),'candidate_used_review_labels':False,'matching_policy_unchanged':True,'source_operation_semantics_unchanged':all(c['candidate']['source_operations']==reference_timeline(reg,baseline_result(reg,next(b for b in baselines if b['reference_id']==c['reference_id'])))['source_operations'] for c in cases)}
 assert integrity['original_registry_and_reviews_unchanged'] and integrity['source_operation_semantics_unchanged']
 payload={'subset':subset,'rules_sha256':rules_hash(),'groups':groups,'cases':detail,'integrity':integrity,'historical_baseline_label_leakage':True,'independence_scope':spec['independence_scope']}
 atomic_json(OUT/(subset+'_results.json'),payload);atomic_json(OUT/(subset+'_runtime.json'),runtime);atomic_json(OUT/(subset+'_queue.json'),{'items':queue,'count':len(queue)})
 for name,field in [('layout_before_after','layout_track'),('caption_before_after','caption_tracks'),('provenance_before_after','visual_provenance_track')]:
  path=OUT/(name+'.json');existing=json.loads(path.read_text()) if path.exists() else {};existing[subset]=[{'reference_id':c['reference_id'],'title':c['title'],'before':c['before'].get(field,[]),'candidate':c['candidate'][field]} for c in cases];atomic_json(path,existing)
 if args.phase=='revalidate':
  checks=[]
  for kind,g in groups.items():
   metric='exact_label_agreement' if kind!='Captions' else 'compatible_agreement';a=g['before_v1_1'][metric]['value'];b=g['candidate'][metric]['value'];checks.append({'kind':kind,'metric':metric,'before':a,'candidate':b,'no_regression':a is not None and b is not None and b>=a})
   extra=['placement_agreement','coverage_ratio'] if kind=='Captions' else ['false_inserted'] if kind=='Provenance' else []
   for metric in extra:
    a=g['before_v1_1'][metric]['value'];b=g['candidate'][metric]['value'];checks.append({'kind':kind,'metric':metric,'before':a,'candidate':b,'no_regression':a is None or b is not None and (b<=a if metric=='false_inserted' else b>=a)})
   a=g['before_v1_1']['missing_corrected_boundary_matches'];b=g['candidate']['missing_corrected_boundary_matches'];checks.append({'kind':kind,'metric':'missing_corrected_boundary_matches','before':a,'candidate':b,'no_regression':b<=a})
   paired=[r for r in detail if r['candidate']['kind']==kind and r['before_v1_1']['boundary_mae_ms'] is not None and r['candidate']['boundary_mae_ms'] is not None]
   if paired:
    a=sum(r['before_v1_1']['boundary_mae_ms'] for r in paired)/len(paired);b=sum(r['candidate']['boundary_mae_ms'] for r in paired)/len(paired);checks.append({'kind':kind,'metric':'paired_boundary_mae_ms','before':a,'candidate':b,'no_regression':b<=a})
  gate=all(c['no_regression'] for c in checks) and any(c['candidate']>c['before'] for c in checks if c['metric'] in {'exact_label_agreement','compatible_agreement','placement_agreement','coverage_ratio'} and c['candidate'] is not None and c['before'] is not None)
  payload.update(promotion_checks=checks,promoted=gate,decision='PROMOTE_ONLY_AFTER_MANUAL_AUDIT' if gate else 'KEEP_CANONICAL_V1_1',new_independent_reviews_submitted=0)
  atomic_json(OUT/'independent_revalidation.json',payload)
  atomic_json(OUT/'failure_cases.json',{'cases':[r for r in detail if r['candidate']['exact_label_agreement'] is False or r['candidate']['ground_truth_incomplete']]})
  atomic_json(OUT/'boundary_metrics.json',{'cases':[{k:r[k] for k in ('review_id','reference_id','before_v1_1','candidate')} for r in detail if r['before_v1_1']['boundary_mae_ms'] is not None or r['candidate']['boundary_mae_ms'] is not None], 'no_global_offset':True,'resolution_ms':250,'missing_matches_are_not_zero_error':True})
  atomic_json(OUT/'runtime.json',{'calibration':json.loads((OUT/'calibration_runtime.json').read_text()),'revalidation':runtime})
  print(json.dumps({'decision':payload['decision'],'promotion_checks':checks,'candidate_review_count':len(queue)}),flush=True)

if __name__=='__main__':main()
