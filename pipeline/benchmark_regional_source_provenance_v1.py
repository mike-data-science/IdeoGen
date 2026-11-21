"""Calibration then one prospective holdout pass. Does not submit human reviews."""
from pathlib import Path
import argparse,json,time,resource,sqlite3
from statistics import mean
from collections import Counter
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry,sha256_file
from ideogen_pipeline.video_intelligence.calibration import baseline_result,digest,asset
from ideogen_pipeline.video_intelligence.automated.assets import Assets
from ideogen_pipeline.video_intelligence.automated.integrity import atomic_json
from ideogen_pipeline.reverse_edit.canonical_editing_timeline_v1 import reference_timeline
from ideogen_pipeline.reverse_edit.regional_source_provenance_v1 import build_provenance,CONFIG,VERSION
from ideogen_pipeline.reverse_edit.text_tracks_v2 import intersection,union
from ideogen_pipeline.video_intelligence.visual_revalidation_v1 import truth,iou

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/regional_source_provenance_v1';REG=ROOT/'data/dataset_registry/ideogen_dataset'


def rules_hash():
 paths=[Path(__file__),ROOT/'pipeline/ideogen_pipeline/reverse_edit/regional_source_provenance_v1.py',ROOT/'pipeline/ideogen_pipeline/video_intelligence/visual_revalidation_v1.py']
 return digest({str(p.relative_to(ROOT)):sha256_file(p) for p in paths})


def collection_digest():
 path=Path('/data/ideogen/db.sqlite3')
 if not path.exists():return None
 with sqlite3.connect('file:'+str(path)+'?mode=ro',uri=True) as db:return digest(list(db.execute('select document from analysis_collection_items_v1 where collection_id=? order by item_id',('analysis_collection_928f7302bcae4be9',))))


def evaluate(review,tracks):
 t=truth(review);span=t['span'];expected={'SOURCE_NATIVE_VISUAL':'SOURCE_MATCH','INSERTED_VISUAL_CANDIDATE':'INSERTED_VISUAL'}.get(t['expected']);p=review['prediction'];split=p.get('mode')=='SPLIT' or 'split' in (review.get('corrected_label') or '').lower()
 names=['top','bottom'] if 'HORIZONTAL' in p.get('layout','') or not 'VERTICAL' in p.get('layout','') else ['left','right']
 if not split:names=['canvas']
 sets={name:{state:union([r for r in tracks.get(name,[]) if r['provenance']==state]) for state in ('SOURCE_MATCH','INSERTED_VISUAL')} for name in names};n=max(1,span['end_ms']-span['start_ms'])
 inserted=union([r for name in names for r in sets[name]['INSERTED_VISUAL']]);insert_ratio=intersection(inserted,[span])/n
 source_ratio=min(intersection(sets[name]['SOURCE_MATCH'],[span])/n for name in names)
 predicted='INSERTED_VISUAL' if insert_ratio>=.5 else 'SOURCE_MATCH' if source_ratio>=.5 else 'UNKNOWN'
 intervals=inserted if predicted=='INSERTED_VISUAL' else union([r for name in names for r in sets[name]['SOURCE_MATCH']]) if predicted=='SOURCE_MATCH' else []
 best=max([r for r in intervals if intersection([r],[span])>0],key=lambda r:iou(r,span),default=None)
 return {'review_id':review['review_id'],'reference_id':review['reference_id'],'human_verdict':review['human_verdict'],'expected':expected,'prediction':predicted,'agreement':predicted==expected if expected else None,
  'scope':'UNSPECIFIED_PANEL' if split else 'CANVAS','regional_panel_ground_truth_available':False,'human_span':span,'predicted_span':best,
  'temporal_iou':iou(best,span) if best and expected else 0 if expected else None,'corrected_boundary_available':t['corrected_timestamps'],
  'start_error_ms':abs(best['start_ms']-span['start_ms']) if best and t['corrected_timestamps'] else None,'end_error_ms':abs(best['end_ms']-span['end_ms']) if best and t['corrected_timestamps'] else None,
  'missing_corrected_boundary':bool(t['corrected_timestamps'] and best is None),'source_coverage_ratio':source_ratio,'inserted_coverage_ratio':insert_ratio}


def metrics(rows):
 valid=[r for r in rows if r['expected']];source=[r for r in valid if r['expected']=='SOURCE_MATCH'];inserted=[r for r in valid if r['expected']=='INSERTED_VISUAL']
 def rate(n,den):return {'numerator':n,'denominator':den,'value':n/den if den else None}
 def average(key):
  vs=[r[key] for r in valid if r[key] is not None];return {'count':len(vs),'value':mean(vs) if vs else None}
 return {'review_count':len(rows),'scorable':len(valid),'unscorable':len(rows)-len(valid),'agreement':rate(sum(r['agreement'] for r in valid),len(valid)),
  'source_agreement':rate(sum(r['agreement'] for r in source),len(source)),'inserted_agreement':rate(sum(r['agreement'] for r in inserted),len(inserted)),
  'false_source_match_rate':rate(sum(r['prediction']=='SOURCE_MATCH' for r in inserted),len(inserted)),'false_inserted_visual_rate':rate(sum(r['prediction']=='INSERTED_VISUAL' for r in source),len(source)),
  'abstentions':sum(r['prediction']=='UNKNOWN' for r in valid),'temporal_iou':average('temporal_iou'),'start_boundary_mae_ms':average('start_error_ms'),'end_boundary_mae_ms':average('end_error_ms'),
  'missing_corrected_boundaries':sum(r['missing_corrected_boundary'] for r in valid),'regional_panel_accuracy':None,'regional_panel_accuracy_reason':'No explicit independently reviewed per-panel boxes in the saved reviews','recall':None}


def old_tracks(ref):
 p=ROOT/'artifacts/visual_evidence_repair_v1'/(ref+'.candidate.json');value=json.loads(p.read_text());groups={n:[] for n in ('canvas','top','bottom','left','right')}
 for r in value.get('visual_provenance_track',[]):
  if r['panel_id'] in groups:groups[r['panel_id']].append({**r,'provenance':{'SOURCE_NATIVE_VISUAL':'SOURCE_MATCH','INSERTED_VISUAL_CANDIDATE':'INSERTED_VISUAL'}.get(r['state'],'UNKNOWN')})
 return groups


def main():
 ap=argparse.ArgumentParser();ap.add_argument('--phase',choices=['calibration','freeze-rules','holdout'],required=True);args=ap.parse_args();spec=json.loads((OUT/'benchmark_split.json').read_text());reg=DatasetRegistry(REG);reviews=reg.read('observation_reviews')
 assert digest(reviews)==spec['review_snapshot_sha256'] and all(digest(r['prediction'])==r['prediction_sha256'] for r in reviews)
 if args.phase=='freeze-rules':
  assert json.loads((OUT/'calibration_results.json').read_text())['rules_sha256']==rules_hash(),'Calibrate current rules before freezing'
  old={e['baseline']['reference_id']:sha256_file(ROOT/'artifacts/visual_evidence_repair_v1'/(e['baseline']['reference_id']+'.candidate.json')) for e in spec['entries']}
  value={'rules_sha256':rules_hash(),'split_sha256':sha256_file(OUT/'benchmark_split.json'),'previous_experiment_sha256':old,'config':CONFIG,'version':VERSION,'frozen_at':time.time()};path=OUT/'rules_frozen.json'
  if path.exists():assert json.loads(path.read_text())['rules_sha256']==value['rules_sha256']
  else:atomic_json(path,value)
  print(json.dumps(value));return
 if args.phase=='holdout':
  frozen=json.loads((OUT/'rules_frozen.json').read_text());assert frozen['rules_sha256']==rules_hash() and frozen['split_sha256']==sha256_file(OUT/'benchmark_split.json');assert not (OUT/'holdout_results.json').exists(),'Holdout already evaluated; do not tune on it'
  assert all(sha256_file(ROOT/'artifacts/visual_evidence_repair_v1'/(k+'.candidate.json'))==v for k,v in frozen['previous_experiment_sha256'].items())
 protected={str(p):sha256_file(p) for p in REG.glob('*_v1.jsonl') if p.name not in {'local_cache_index_v1.jsonl','media_knowledge_v1.jsonl'}};live_before=collection_digest();assets=Assets(reg)
 import cv2
 cv2.setNumThreads(2)
 rows=[];old=[];runtime={};results=[]
 for e in spec['entries']:
  if e['subset']!=args.phase:continue
  b=e['baseline'];ref=b['reference_id'];raw=baseline_result(reg,b);layout=reference_timeline(reg,raw)['layout_track'];cpu_start=time.process_time();children_start=resource.getrusage(resource.RUSAGE_CHILDREN);value,timing=build_provenance(assets,e,raw,layout);_,warm=build_provenance(assets,e,raw,layout);children_end=resource.getrusage(resource.RUSAGE_CHILDREN)
  runtime[ref]={'title':b['title'],'run':timing,'warm':warm,'sampling':value['sampling'],'cli_cpu_ms_including_warm':(time.process_time()-cpu_start)*1000,'child_cpu_ms_including_warm':1000*(children_end.ru_utime+children_end.ru_stime-children_start.ru_utime-children_start.ru_stime),'peak_cli_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,'asr_calls':0,'llm_vlm_calls':0,'gpu_used':False}
  atomic_json(OUT/(ref+'.json'),value);results.append({'reference_id':ref,'title':b['title'],'source_match_verdict':e['source_match_verdict'],'regional_state_counts':dict(Counter(r['provenance'] for rs in value['regional_tracks'].values() for r in rs)),'sampling':value['sampling']})
  anchors=asset(reg,e['alignment_ref']).get('alignment',[]) if e.get('alignment_ref') else []
  spans=[{'start_ms':a['final_start_ms'],'end_ms':a['final_end_ms']} for a in anchors if a['decision'] in {'KEEP','MOVE'} and a.get('source_start_ms') is not None]
  for r in reviews:
   if r['reference_id']==ref and r['modality']=='B-roll':
    span=truth(r)['span'];coverage=intersection(spans,[span])/max(1,span['end_ms']-span['start_ms']);new=evaluate(r,value['regional_tracks']);prior=evaluate(r,old_tracks(ref))
    for row in (new,prior):row.update(aligned_input_coverage=coverage,source_input_available=bool(e.get('source_media')),anchored_input_eligible=bool(e.get('source_media') and coverage>=.5))
    rows.append(new);old.append(prior)
  print(json.dumps({'phase':args.phase,'title':b['title'],'ms':round(timing['wall_ms']),'samples':value['sampling'],'cascade':value['cascade']}),flush=True)
 integrity={'reviews_and_original_registry_unchanged':all(sha256_file(p)==h for p,h in protected.items()),'all_prediction_hashes_valid':True,'collection_before_sha256':live_before,'collection_after_sha256':collection_digest(),'canonical_v1_1_not_replaced':True,'human_labels_in_inference':False};assert integrity['reviews_and_original_registry_unchanged']
 output={'phase':args.phase,'rules_sha256':rules_hash(),'metrics':metrics(rows),'previous_failed_experiment_same_cohort':metrics(old),'anchored_input_cohort':metrics([r for r in rows if r['anchored_input_eligible']]),'previous_anchored_input_cohort':metrics([r for r in old if r['anchored_input_eligible']]),'cases':rows,'previous_cases':old,'integrity':integrity,'independence_scope':spec['independence_scope']}
 atomic_json(OUT/(args.phase+'_results.json'),output);atomic_json(OUT/(args.phase+'_runtime.json'),runtime);atomic_json(OUT/(args.phase+'_per_reference_results.json'),results)
 if args.phase=='holdout':
  a=output['previous_failed_experiment_same_cohort'];b=output['metrics'];improved=b['agreement']['numerator']-a['agreement']['numerator']>=2 and b['agreement']['value']-a['agreement']['value']>=.10 and b['false_source_match_rate']['value']<=a['false_source_match_rate']['value'] and b['false_inserted_visual_rate']['value']<=a['false_inserted_visual_rate']['value']
  output.update(material_improvement=bool(improved),canonical_integration='NOT_AUTOMATIC; retain v1.1; review evidence sufficiency even if metrics improve',human_reviews_submitted=0);atomic_json(OUT/'holdout_results.json',output)
  atomic_json(OUT/'failure_cases.json',{'cases':[r for r in rows if r['agreement'] is not True],'cause_policy':'Report only demonstrable causes; unknown cause is not guessed'})
  print(json.dumps({'metrics':b,'before':a,'material_improvement':bool(improved)}),flush=True)

if __name__=='__main__':main()
