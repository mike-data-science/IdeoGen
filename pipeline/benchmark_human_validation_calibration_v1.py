"""Bounded saved-review calibration: cached projections only; never submits a review."""
from pathlib import Path
import argparse,json,time,sqlite3
from collections import Counter
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry,sha256_file
from ideogen_pipeline.video_intelligence.calibration import baseline_result,reviewable_predictions,digest,validated_view
from ideogen_pipeline.video_intelligence.human_validation_calibration_v1 import normalize_reviews,metrics,boundaries,error_patterns
from ideogen_pipeline.video_intelligence.automated.assets import Assets
from ideogen_pipeline.video_intelligence.automated.integrity import atomic_json
from ideogen_pipeline.reverse_edit.canonical_editing_timeline_v1 import reference_timeline,review_predictions
from ideogen_pipeline.reverse_edit.human_timeline_calibration_v1 import VERSION
from ideogen_pipeline.reverse_edit.media_fingerprint import persist_knowledge

ROOT=Path(__file__).resolve().parents[1]


def collection_digest():
 path=Path('/data/ideogen/db.sqlite3')
 if not path.exists():return None
 with sqlite3.connect('file:'+str(path)+'?mode=ro',uri=True) as db:
  return digest(list(db.execute('select document from analysis_collection_items_v1 where collection_id=?',('analysis_collection_928f7302bcae4be9',))))


def main():
 parser=argparse.ArgumentParser();parser.add_argument('--registry',type=Path,default=ROOT/'data/dataset_registry/ideogen_dataset');parser.add_argument('--output',type=Path,default=ROOT/'artifacts/human_validation_calibration_v1');args=parser.parse_args()
 reg=DatasetRegistry(args.registry);out=args.output;out.mkdir(parents=True,exist_ok=True);baselines=reg.read('calibration_baselines');reviews=reg.read('observation_reviews')
 protected={str(p):sha256_file(p) for p in reg.root.glob('*_v1.jsonl') if p.name not in {'media_knowledge_v1.jsonl','local_cache_index_v1.jsonl'}};collection_before=collection_digest()
 normalized=normalize_reviews(baselines,reviews);latest=[r for r in normalized if r['latest']];assert all(r['prediction_hash_valid'] for r in normalized),'Review prediction integrity failure'
 rules=[{'rule_id':'sparse_bottom_text_ownership','state':'ACCEPT','scope':'GENERAL_CONSERVATIVE_GUARD',
   'review_ids':[r['review_id'] for r in latest if r['modality']=='Captions' and r['human_verdict']=='INCORRECT' and (r.get('corrected_label') or '').strip() in {'center','other'}],
   'behavior':'Single-box deep-bottom text without lexical support stays ownership-unknown unless explicit human position correction exists','risk':'May hold real sparse captions; never invent centered geometry'},
  {'rule_id':'human_caption_system_constraints','state':'ACCEPT','scope':'REFERENCE_SPECIFIC_HUMAN_LAYER','behavior':'Use explicit caption position/range corrections, reconcile compatible human-corrected extents, keep unseen geometry/frames unknown'},
  {'rule_id':'human_layout_constraints','state':'ACCEPT','scope':'REFERENCE_SPECIFIC_HUMAN_LAYER','behavior':'Apply explicit label/range constraints; discarded tails and conflicts unknown; split still requires panels'},
  {'rule_id':'human_source_native_visual','state':'ACCEPT','scope':'REFERENCE_SPECIFIC_HUMAN_LAYER','behavior':'Five explicit source-native corrections leave candidate B-roll review; no matcher/source identity promotion'},
  {'rule_id':'disputed_source_fact_gate','state':'ACCEPT','scope':'GENERAL_LEARNING_SAFETY','behavior':'A disputed source operation cannot reappear as a trusted fact through a raw/older projection; KEEP/REMOVE/MOVE unchanged'},
  {'rule_id':'global_timing_offset','state':'REJECT','reason':'Corrections have mixed direction, population and meaning'},
  {'rule_id':'headline_relabel_all','state':'REJECT','reason':'Same text/geometry has conflicting human role judgments; hook purpose is not established by OCR'},
  {'rule_id':'motion_direction_flip','state':'REJECT','reason':'One explicit direction correction; insufficient replication'},
  {'rule_id':'sfx_threshold_change','state':'REJECT','reason':'Only three standalone SFX labels; two negatives do not identify a safe detector threshold'},
  {'rule_id':'music_recalibration','state':'KEEP_CURRENT','reason':'All seven reviewed beds correct; no evidence supports a change'},
  {'rule_id':'broll_global_boundary_extension','state':'REJECT','reason':'Mixed shorten/extend corrections and incomplete identity evidence'}]
 for rule in rules:
  if rule['state']!='ACCEPT':continue
  key=rule['rule_id']
  selected=[r for r in latest if r['projection']=='canonical_v1' and (
   key=='sparse_bottom_text_ownership' and r['review_id'] in rule.get('review_ids',[]) or
   key=='human_caption_system_constraints' and r['modality']=='Captions' and r['human_verdict'] in {'PARTIAL','INCORRECT'} and (r['corrected_start_ms'] is not None or (r['corrected_label'] or '').strip() in {'center','end','top','bottom','near_end'}) or
   key=='human_layout_constraints' and r['modality']=='Layout' and r['human_verdict'] in {'PARTIAL','INCORRECT'} or
   key=='human_source_native_visual' and r['modality']=='B-roll / inserted visuals' and r['human_verdict']=='INCORRECT' and (r['corrected_label'] or '').strip() in {'original source','source video'} or
   key=='disputed_source_fact_gate' and r['modality']=='Source edits' and r['human_verdict']!='CORRECT')]
  rule.update(review_ids=[r['review_id'] for r in selected],support_count=len(selected),reference_count=len({r['reference_id'] for r in selected}))
 queue=[];cases=[];runtime={};assets=Assets(reg);matched=[]
 for b in baselines:
  r=baseline_result(reg,b);old=reference_timeline(reg,r);start=time.perf_counter();new=reference_timeline(reg,r,calibrated=True,reviews=reviews);ms=(time.perf_counter()-start)*1000
  start=time.perf_counter();repeat=reference_timeline(reg,r,calibrated=True,reviews=reviews);repeat_ms=(time.perf_counter()-start)*1000;assert digest(new)==digest(repeat)
  before=review_predictions(old);after=review_predictions(new);available={o['observation_id']:o for o in reviewable_predictions(r,reg)}
  assert [{k:o.get(k) for k in ('type','start_ms','end_ms','source_span','verification_state')} for o in old['source_operations']]==[{k:o.get(k) for k in ('type','start_ms','end_ms','source_span','verification_state')} for o in new['source_operations']]
  assert all(a['end_ms']==b['start_ms'] for a,b in zip(new['layout_track'],new['layout_track'][1:]))
  own=[row for row in latest if row['reference_id']==b['reference_id']]
  resolved=sum(row['observation_id'] in available and available[row['observation_id']]['prediction_sha256']==row['prediction_sha256'] for row in own);matched.append(resolved==len(own))
  after_ids={o['observation_id'] for o in after};unchanged=sum(o['observation_id'] in after_ids for o in before)
  artifact=persist_knowledge(assets,media_hash=b['media']['sha256'],kind='temporal_fusion',version=VERSION,value=new,input_sha256=digest([r,reviews]))
  v=validated_view(b,r,reviews,reg)
  row={'reference_id':b['reference_id'],'title':b['title'],'before_queue_count':len(before),'after_queue_count':len(after),'unchanged_observation_ids':unchanged,
   'changed_or_new_observations_require_review':len(after)-unchanged,'old_review_identities_resolve':resolved==len(own),'reviewed_count':len(own),
   'source_operation_semantics_unchanged':True,'canonical_primary_states_contiguous':True,
   'canonical_reference_complete':{o['observation_id'] for o in before}<={row['observation_id'] for row in own},
   'caption_tracks_before':len(old['caption_tracks']),'caption_tracks_after':len(new['caption_tracks']),
   'broll_candidates_before':len(old['visual_replacements']),'broll_candidates_after':len(new['visual_replacements']),
   'human_source_native_regions':len(new['human_visual_identity_regions']),'layout_before':old['layout_track'],'layout_after':new['layout_track'],
   'high_trust_source_facts_after_dispute_gate':len(v['high_trust_source_facts']),'calibrated_artifact':artifact}
  cases.append(row);queue += [{'reference_id':b['reference_id'],**o} for o in after]
  runtime[b['reference_id']]={'title':b['title'],'projection_ms':ms,'repeat_ms':repeat_ms,'artifact_bytes':assets.path(artifact).stat().st_size,'asr_calls':0,'vision_model_calls':0,'llm_calls':0}
  atomic_json(out/(b['reference_id']+'.timeline_v1_1.json'),new)
 integrity={'reviews_and_original_registry_unchanged':all(sha256_file(p)==h for p,h in protected.items()),'collection_unchanged':collection_digest()==collection_before,'all_saved_review_ids_resolve':all(matched),'human_reviews_submitted':0}
 assert all(integrity[k] for k in ('reviews_and_original_registry_unchanged','collection_unchanged','all_saved_review_ids_resolve'))
 summary={'schema_version':'human_validation_calibration_v1','baseline_count':len(baselines),'review_history_count':len(normalized),'latest_review_count':len(latest),'review_snapshot_sha256':digest(reviews),
  'review_snapshot_file_sha256':protected.get(str(reg.path('observation_reviews'))),'canonical_review_count':sum(r['projection']=='canonical_v1' for r in latest),
  'complete_reference_count':sum(c['canonical_reference_complete'] for c in cases),'integrity':integrity,'normalized_evaluation_table':normalized,
  'decision':{'editing_dna_ready':False,'one_remaining_task':'Bounded visual evidence repair for reviewed layout/caption cases, followed by independent validation of changed observations',
   'safe_future_inputs':'Explicit confirmed unchanged observations and reviewed corrections with lineage; held/disputed/source-uncertain facts excluded; no global style claims'}}
 for name,value in [('review_summary',summary),('modality_metrics',metrics(normalized)),('error_patterns',error_patterns(normalized)),('boundary_analysis',boundaries(latest)),
  ('calibration_rules',{'rules':rules,'production_match_thresholds_unchanged':True,'new_precision_not_claimed':'Calibrated events need independent review; replay is not a held-out accuracy benchmark'}),
  ('before_after_queue',{'before_count':sum(c['before_queue_count'] for c in cases),'after_count':sum(c['after_queue_count'] for c in cases),'cases':cases,'queue':queue}),
  ('regression_cases',{'cases':cases,'integrity':integrity}),('runtime',runtime)]:atomic_json(out/(name+'.json'),value)
 print(json.dumps({'review_count':len(latest),'integrity':integrity,'before':sum(c['before_queue_count'] for c in cases),'after':sum(c['after_queue_count'] for c in cases),'max_ms':max(t['projection_ms'] for t in runtime.values())}))

if __name__=='__main__':main()
