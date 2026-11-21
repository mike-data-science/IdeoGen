"""Explicit selected cached references only. No collection control or model calls."""
import json
import sqlite3
import time
from collections import Counter
from pathlib import Path
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry,sha256_file
from ideogen_pipeline.video_intelligence.automated.assets import Assets
from ideogen_pipeline.video_intelligence.automated.integrity import atomic_json
from ideogen_pipeline.video_intelligence.calibration import baseline_result,digest,fused_predictions,asset
from ideogen_pipeline.reverse_edit.visual_identity_v2 import load_context
from ideogen_pipeline.reverse_edit.temporal_coherence_v2 import fuse
from ideogen_pipeline.reverse_edit.motion_sound_v1 import enrich,review_projection,priority
from ideogen_pipeline.reverse_edit.motion_intelligence_v1 import TAXONOMY

ROOT=Path(__file__).resolve().parents[1];REG=ROOT/'data/dataset_registry/ideogen_dataset';OUT=ROOT/'artifacts/motion_sound_design_intelligence_v1'
CASES=['dc_2','dc_4','dc_6','dc_7','dc_9','lacy']
AUDIT={
 'existing OpenCV feature matching':{'decision':'REUSE','reason':'Existing distributed ORB and affine RANSAC; dense local windows only'},
 'optical flow':{'decision':'REJECT','reason':'ORB trajectories already support this bounded pass; no reliable additional source/viewport evidence for dense flow'},
 'face tracks':{'decision':'REUSE','reason':'Tracking requires cached consistent subject identity and viewport/source trajectories; face motion alone never triggers crop tracking'},
 'existing camera tracks':{'decision':'REUSE','reason':'Contract supports existing subject/viewport evidence; frozen reference cache lacks these trajectories'},
 'PANNs':{'decision':'REUSE','reason':'Cached AudioSet labels only; no inference rerun'},
 'librosa':{'decision':'REUSE','reason':'Existing cached beat observations reused; vectorized NumPy FFT suffices for new bounded transient features'},
 'existing audio fingerprints':{'decision':'REUSE','reason':'Same local deterministic spectral philosophy; compact event-specific signatures and exact PCM hash'},
 'Demucs':{'decision':'REJECT','reason':'No need to rerun expensive separation before calibration; mixture ambiguity remains explicit'},
 'short-time envelope and spectral candidate pass':{'decision':'ADOPT','reason':'Installed NumPy/scipy; cheap audio-first candidate detection at10ms grid'},
 'speed ramp':{'decision':'PROTOTYPE','reason':'Experimental contract only; no exposed event without verified timing/flow evidence'}}


def collection_digest():
    with sqlite3.connect('file:/data/ideogen/db.sqlite3?mode=ro',uri=True) as db:return digest(list(db.execute('select document from analysis_collection_items_v1 where collection_id=?',('analysis_collection_928f7302bcae4be9',))))


def run():
    OUT.mkdir(parents=True,exist_ok=True);reg=DatasetRegistry(REG);assets=Assets(reg);baselines=reg.read('calibration_baselines');sources={s['media']['sha256']:s for s in reg.read('sources')}
    protected={str(p):sha256_file(p) for p in REG.glob('*_v1.jsonl') if p.name not in {'media_knowledge_v1.jsonl','local_cache_index_v1.jsonl'}};before=collection_digest()
    motions={};audio={};beats={};runtime={};storage={};queue=[]
    for name in CASES:
        frozen=json.load(open(ROOT/f'artifacts/analyzer_multimodal_v2/{name}.result.json'));b=next(b for b in baselines if b['reference_id']==frozen['reference_id']);r=baseline_result(reg,b)
        gsha=r['provenance']['input_refs']['visual_grammar'];grammar=asset(reg,{'sha256':gsha})
        context=load_context(REG,r);f=fuse(r,context=context,transform_pairs=grammar.get('transform_pairs',[]))
        source=sources.get((r['dna'].get('provenance',{}).get('source_media_binding') or {}).get('source_sha256'))
        value,meta=enrich(assets,b,r,f,grammar,source=source);cached,cache_meta=enrich(assets,b,r,f,grammar,source=source);assert digest(value)==digest(cached) and cache_meta['cache_hit']
        rows=review_projection(fused_predictions(r,reg),value)
        runtime[name]={**value['runtime'],'duration_ms':r['duration_ms'],'stage_wall_ms':meta['wall_ms'],'cache_hit':meta['cache_hit'],'cached_rerun_ms':cache_meta['wall_ms'],
            'motion_seconds_per_video_minute':value['runtime']['motion_ms']/r['duration_ms']*60,'sound_seconds_per_video_minute':value['runtime']['sound_ms']/r['duration_ms']*60}
        size=len(json.dumps(value,sort_keys=True,separators=(',',':')).encode());storage[name]={'bytes':size,'bytes_per_video_minute':size/r['duration_ms']*60000,'frame_images_stored':0}
        motions[name]={'reference_id':r['reference_id'],'title':b['title'],'events':value['motion_events'],'graphic_events':value['graphic_events'],'transitions':value['edit_transitions'],
            'source_comparisons':value['source_motion_comparisons'],'transform_count':len(value['motion_transforms']),'sample_count':value['visual_sample_count']}
        audio[name]={'reference_id':r['reference_id'],'events':value['sound_events'],'uncertain_review_candidates':value.get('review_sound_candidates',[]),'observed_sound_assets':value.get('known_sound_assets',[]),'music':value['music_regions'],'held_candidates':len(value['held_sound_events']),'candidate_count':len(value['sound_candidates']),
            'examples_unclassified':value['held_sound_events'][:4],'signal_evidence':value['audio_summary']}
        beats[name]=value['editorial_beats'];atomic_json(OUT/f'{name}.motion_sound_v1.json',value)
        for row in rows:queue.append({'reference_id':r['reference_id'],'title':b['title'],'observation_id':row['observation_id'],'modality':row['modality'],'label':row['label'],
            'start_ms':row['prediction']['start_ms'],'end_ms':row['prediction']['end_ms'],'priority_score':priority(row),'review_submitted':False})
        print(json.dumps({'case':name,'motion':Counter(e['type'] for e in value['motion_events']),'sound':Counter(e['type'] for e in value['sound_events']),'beats':len(value['editorial_beats']),'runtime':runtime[name]}),flush=True)
    # Pure cached projection regression only; no new media decode for Anton/Boxer.
    regression={}
    for name in ['anton','boxer','lacy']:
        path=ROOT/f'artifacts/analyzer_multimodal_v2/{name}.result.json';before_sha=sha256_file(path);r=json.load(open(path));f=fuse(r)
        assert all(all(after[k]==v for k,v in old.items()) for old,after in zip(r['operations']['operations'],f['source_operations']['operations']))
        regression[name]={'frozen_sha256':before_sha,'unchanged':sha256_file(path)==before_sha,'source_operations_unchanged':True}
    integrity={'collection_unchanged':collection_digest()==before,'registry_records_unchanged':all(sha256_file(p)==h for p,h in protected.items()),'real_reviews_submitted':0,'regression':regression}
    assert integrity['collection_unchanged'] and integrity['registry_records_unchanged']
    for name,data in [('technology_audit',{'taxonomy_version':'motion_sound_taxonomy_v1','taxonomy':TAXONOMY,'tools':AUDIT}),('motion_cases',motions),('audio_cases',audio),('editorial_beats',beats),('runtime',runtime),('storage',storage),('review_queue_preview',{'queue':sorted(queue,key=lambda q:(-q['priority_score'],q['reference_id'],q['start_ms'])),'integrity':integrity})]:atomic_json(OUT/f'{name}.json',data)

if __name__=='__main__':run()
