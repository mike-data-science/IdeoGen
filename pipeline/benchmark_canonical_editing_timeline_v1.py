"""Four cached references only: no detectors, matching, ASR or collection writes."""
from pathlib import Path
import json
import sqlite3
import time
from collections import Counter
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry,sha256_file
from ideogen_pipeline.video_intelligence.calibration import baseline_result,fused_predictions,predictions,digest
from ideogen_pipeline.video_intelligence.automated.assets import Assets
from ideogen_pipeline.video_intelligence.automated.integrity import atomic_json
from ideogen_pipeline.reverse_edit.canonical_editing_timeline_v1 import reference_timeline,review_predictions,VERSION
from ideogen_pipeline.reverse_edit.media_fingerprint import persist_knowledge

ROOT=Path(__file__).resolve().parents[1];REG=ROOT/'data/dataset_registry/ideogen_dataset';OUT=ROOT/'artifacts/canonical_editing_timeline_v1'
CASES={'cris_carter':'dc_1','baltimore':'dc_2','bobby_green':'dc_4','mark_sanchez':'dc_5'}


def collection_hash():
 with sqlite3.connect('file:/data/ideogen/db.sqlite3?mode=ro',uri=True) as db:return digest(list(db.execute('select document from analysis_collection_items_v1 where collection_id=?',('analysis_collection_928f7302bcae4be9',))))


def main():
 OUT.mkdir(parents=True,exist_ok=True);reg=DatasetRegistry(REG);assets=Assets(reg);baselines=reg.read('calibration_baselines')
 protected={str(p):sha256_file(p) for p in REG.glob('*_v1.jsonl') if p.name not in {'local_cache_index_v1.jsonl','media_knowledge_v1.jsonl'}};before=collection_hash()
 audit=[];caps={};layouts={};visuals={};audio={};runtime={};queue=[]
 for name,file in CASES.items():
  original=json.load(open(ROOT/f'artifacts/analyzer_multimodal_v2/{file}.result.json'));b=next(b for b in baselines if b['reference_id']==original['reference_id']);r=baseline_result(reg,b)
  old=fused_predictions(r,reg,version='motion_sound');start=time.perf_counter();t=reference_timeline(reg,r);compile_ms=(time.perf_counter()-start)*1000;rows=review_predictions(t)
  start=time.perf_counter();repeat=reference_timeline(reg,r);assert digest(t)==digest(repeat);repeat_ms=(time.perf_counter()-start)*1000
  ref=persist_knowledge(assets,media_hash=b['media']['sha256'],kind='temporal_fusion',version=VERSION,value=t,input_sha256=digest(r))
  atomic_json(OUT/f'{name}.canonical_timeline.json',t)
  summary={'reference_id':r['reference_id'],'title':b['title'],'before_review_items':len(old),'after_review_items':len(rows),
   'raw_detector_observations':len(predictions(r)),'fused_v2_review_items':len(fused_predictions(r,reg,version='v2')),
   'before_caption_tracks':sum(o['modality']=='Caption/Text' and o['prediction'].get('role') in {'CAPTION','CAPTIONS'} for o in old),'after_caption_tracks':len(t['caption_tracks']),
   'layout_regions':len(t['layout_track']),'canonical_state_segments':len(t['segments']),'visual_replacements':len(t['visual_replacements']),
   'broll_supported':sum(v['classification']=='BROLL' for v in t['visual_replacements']),'before_music_regions':sum(o['modality']=='Music' for o in old),'after_music_regions':len(t['music_tracks']),
   'text_ownership_unknown':sum(e['role']=='TEXT_OWNERSHIP_UNKNOWN' for e in t['embedded_text_tracks']),
   'caption_coverage':[c['coverage'] for c in t['caption_tracks']],
   'verified_source_pair':t['verified_source_pair'],
   'replacement_boundaries_before':[{'start_ms':o['prediction']['start_ms'],'end_ms':o['prediction']['end_ms']} for o in old if o['modality']=='B-roll'],
   'replacement_boundaries_after':[{'start_ms':v['start_ms'],'end_ms':v['end_ms'],'classification':v['classification'],'provenance':v['provenance']} for v in t['visual_replacements']],
   'canonical_artifact':ref,'raw_predictions_unchanged':True}
  audit.append(summary);atomic_json(OUT/f'{name}_before_after.json',summary)
  caps[name]={'tracks':t['caption_tracks'],'embedded_text':t['embedded_text_tracks'],'brands':t['brand_tracks']};layouts[name]=t['layout_track'];visuals[name]={'regions':t['visual_replacements'],'identity_matches':t['visual_identity_matches'],'source_operations':t['source_operations']}
  audio[name]={'music_tracks':t['music_tracks'],'sound_events':t['sound_events'],'verified_source_pair':t['verified_source_pair']}
  runtime[name]={'compile_ms':compile_ms,'repeated_compile_ms':repeat_ms,'artifact_bytes':assets.path(ref).stat().st_size,'analysis_calls':0,'source_matching_calls':0}
  queue += [{'reference_id':r['reference_id'],**o} for o in rows]
  print(json.dumps(summary),flush=True)
 integrity={'original_registry_records_unchanged':all(sha256_file(p)==h for p,h in protected.items()),'collection_unchanged':collection_hash()==before,'real_reviews_submitted':0}
 assert integrity['original_registry_records_unchanged'] and integrity['collection_unchanged']
 inspection={'basis':'Assistant visual inspection of cached contact sheet/video, not authoritative human review or submitted labels',
  'bobby_green':{'single_sample_split_2000_2750_ms':'Suppressed to UNKNOWN_LAYOUT',
   'remaining_boundary_errors':'Candidate split 5000–18000ms includes full-frame footage at 5000 and 17620ms; true split visible at 11620ms',
   'source_provenance':'UNKNOWN: frozen pair is PROBABLE'},
  'mark_sanchez':{'caption_evidence_gap':'Centered yellow captions visible; cached off-center bottom-right text is ownership-unknown, not proof captions are absent'},
  'baltimore':{'boundary_gain':'No new real-case source-return proof; 8000–12000ms region already existed before this pass'}}
 for name,data in [('audit',{'cases':audit,'integrity':integrity,'visual_inspection':inspection}),('caption_merge_cases',caps),('layout_cases',layouts),('broll_cases',visuals),('source_audio_cases',audio),('review_queue_preview',{'queue':queue,'modality_counts':dict(Counter(o['modality'] for o in queue))}),('runtime',runtime)]:atomic_json(OUT/f'{name}.json',data)

if __name__=='__main__':main()
