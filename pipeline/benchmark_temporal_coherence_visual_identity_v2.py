"""Five explicit cached references; no collection control, ASR, matching or model calls."""
from pathlib import Path
from collections import Counter
import json
import sqlite3
import time
from PIL import Image,ImageDraw
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry,sha256_file
from ideogen_pipeline.video_intelligence.automated.assets import Assets
from ideogen_pipeline.video_intelligence.automated.integrity import atomic_json
from ideogen_pipeline.video_intelligence.calibration import baseline_result,predictions,digest
from ideogen_pipeline.reverse_edit.visual_identity_v2 import enrich,frames_at
from ideogen_pipeline.reverse_edit.temporal_coherence_v2 import fuse,review_predictions,VERSION
from ideogen_pipeline.reverse_edit.temporal_fusion import fuse as old_fuse,review_predictions as old_predictions
from ideogen_pipeline.reverse_edit.media_fingerprint import persist_knowledge
from ideogen_pipeline.reverse_edit.text_tracks_v2 import duration,union

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/temporal_coherence_visual_identity_v2';REG=ROOT/'data/dataset_registry/ideogen_dataset'
CASES=['dc_2','dc_4','dc_5','dc_6','dc_9']


def contacts(assets,baseline,name,result):
    # Debug stills only, selected from inferred regions; not additional inference.
    chosen=sorted({0,*[max(0,min(result['duration_ms']-1,(r['start_ms']+r['end_ms'])//2)) for r in result['layout_regions'] if r['region_type']=='SPLIT_LAYOUT_REGION'],
        *[max(0,min(result['duration_ms']-1,(r['start_ms']+r['end_ms'])//2)) for r in result['editing_regions']],
        *[max(0,min(result['duration_ms']-1,(r['start_ms']+r['end_ms'])//2)) for r in result['layout_regions'] if r.get('visual_kind')=='END_CARD']})
    if len(chosen)>6:chosen=[chosen[round(i*(len(chosen)-1)/5)] for i in range(6)]
    board=Image.new('RGB',(1080,480),'#f7f7f8');draw=ImageDraw.Draw(board)
    for i,(t,frame) in enumerate(frames_at(assets.path(baseline['media']),chosen)):
        if i>=6:break
        im=Image.fromarray(frame[:,:,::-1]);im.thumbnail((170,345));x=i*180;board.paste(im,(x+(180-im.width)//2,30));draw.text((x+6,8),f'{t/1000:.2f}s',fill='#232329')
        layout=next((r for r in result['layout_regions'] if r['start_ms']<=t<r['end_ms']),{})
        visual=next((r for r in result['editing_regions'] if r['start_ms']<=t<r['end_ms']),{})
        draw.text((x+4,386),layout.get('layout','UNKNOWN').replace('_',' ')[:23],fill='#232329')
        draw.text((x+4,410),visual.get('visual_kind') or layout.get('visual_kind') or '',fill='#544a63')
    board.save(OUT/f'{name}.contact_sheet.png')


def run():
    OUT.mkdir(parents=True,exist_ok=True);reg=DatasetRegistry(REG);assets=Assets(reg)
    protected={str(p):sha256_file(p) for p in REG.glob('*_v1.jsonl') if p.name not in {'local_cache_index_v1.jsonl','media_knowledge_v1.jsonl'}}
    with sqlite3.connect('file:/data/ideogen/db.sqlite3?mode=ro',uri=True) as db:rows=[json.loads(r[0]) for r in db.execute('select document from analysis_collection_items_v1 where collection_id=?',('analysis_collection_928f7302bcae4be9',))]
    initial=digest(rows);by_id={r.get('record_id'):r for r in rows};sources={r['media']['sha256']:r for r in reg.read('sources')};baselines=reg.read('calibration_baselines')
    summary=[];texts={};captions={};splits={};broll={};music={};origins={};runtime={};storage={}
    for name in CASES:
        frozen=json.load(open(ROOT/'artifacts/analyzer_multimodal_v2'/f'{name}.result.json'));baseline=next(b for b in baselines if b['reference_id']==frozen['reference_id']);result=baseline_result(reg,baseline)
        grammar_hash=result['provenance']['input_refs']['visual_grammar'];grammar=json.load(open(REG/'objects'/grammar_hash[:2]/grammar_hash))
        row=by_id.get(result['reference_id'],{});sigref=row.get('artifact_refs',{}).get('signature');sig=assets.read(sigref) if sigref else {}
        binding=result['dna'].get('provenance',{}).get('source_media_binding') or {};source=sources.get(binding.get('source_sha256'))
        source_row=by_id.get((source or {}).get('source_id'),{});ssref=source_row.get('artifact_refs',{}).get('signature');ssig=assets.read(ssref) if ssref else {}
        context,meta=enrich(assets,baseline,result,grammar,reference_signature=sig,source=source,source_signature=ssig)
        _,cached=enrich(assets,baseline,result,grammar,reference_signature=sig,source=source,source_signature=ssig);assert cached['cache_hit']
        start=time.perf_counter();f=fuse(result,context=context,transform_pairs=grammar.get('transform_pairs',[]),signature=sig);fusion_ms=(time.perf_counter()-start)*1000
        v1=old_fuse(result,transform_pairs=grammar.get('transform_pairs',[]));p1=old_predictions(result,grammar.get('transform_pairs',[]));p2=review_predictions(result,context=context,transform_pairs=grammar.get('transform_pairs',[]))
        persist_knowledge(assets,media_hash=baseline['media']['sha256'],kind='temporal_fusion',version=VERSION,value=f,input_sha256=digest(result));atomic_json(OUT/f'{name}.temporal_coherence_v2.json',f);atomic_json(OUT/f'{name}.review_projection_v2.json',p2)
        v1split=[r for r in v1['layout_regions'] if r['layout'].startswith('SPLIT')];v2split=[r for r in f['layout_regions'] if r['layout'].startswith('SPLIT')]
        oldcap=duration([s for c in v1['caption_tracks'] for s in c['active_intervals']]);newobserved=duration([s for c in f['caption_tracks'] for s in c['observed_intervals']]);newactive=duration([s for c in f['caption_tracks'] for s in c['active_intervals']])
        entry={'case':name,'reference_id':result['reference_id'],'duration_ms':result['duration_ms'],'raw_detector_observations':len(predictions(result)),
            'v1_fused_review_items':len(p1),'v2_fused_review_items':len(p2),'v1_split_regions':len(v1split),'v2_split_regions':len(v2split),
            'v1_split_ms':duration(v1split),'v2_split_ms':duration(v2split),'split_candidates_rejected':sum(not s['split_supported'] for s in context['samples'] if s.get('geometry_supported')),
            'duplicate_text_removed':f['text_deduplication']['removed'],'v1_caption_active_ms':oldcap,'v2_caption_observed_ms':newobserved,'v2_caption_active_ms':newactive,'caption_supported_bridge_ms':newactive-newobserved,
            'v1_music_regions':len(v1['music_regions']),'v2_music_beds':len(f['music_regions']),'endcard_regions':sum(r.get('visual_kind')=='END_CARD' for r in f['layout_regions']),
            'additional_fingerprints':len(context['samples'])-len(set(range(0,result['duration_ms'],1000))&{s['start_ms'] for s in context['samples']}),'new_asr_calls':0,'new_model_calls':0,'new_match_calls':0}
        summary.append(entry);print(json.dumps(entry),flush=True)
        texts[name]={'tracks':f['text_tracks'],'deduplication':f['text_deduplication'],'suppressed_low_level_unknown_tracks':len([t for t in f['text_tracks'] if t['role']=='OTHER_TEXT' and t['fragment_count']<3])}
        captions[name]={'v1':v1['caption_tracks'],'v2':f['caption_tracks'],'speech_active_ms':duration(f['speech_regions'])}
        splits[name]={'v1':v1split,'v2':v2split,'layout_regions':f['layout_regions'],'validation_samples':context['samples']}
        broll[name]={'v1':v1['editing_regions'],'v2':f['editing_regions'],'source_operations':f['source_operations']}
        music[name]={'raw_fragments':len(result['audio']['music_regions']),'v1':v1['music_regions'],'v2':f['music_regions']}
        origins[name]={'pair_verified':result['operations'].get('source_pair_verified'),'intervals':f['visual_origin_map'],'source_window_comparisons':context['source_window_comparisons']}
        runtime[name]={'candidate_visual_enrichment':meta,'original_build_ms':context['runtime_ms'],'fusion_ms':fusion_ms,'repeat_cached_lookup_ms':cached['wall_ms'],'cpu_only':True}
        storage[name]={'additional_bytes':len(json.dumps(context,sort_keys=True,separators=(',',':')).encode()),'additional_fingerprints':len(context['samples'])-len(set(range(0,result['duration_ms'],1000))&{s['start_ms'] for s in context['samples']}),'frame_images_stored_by_index':0,'reference_samples':len(context['samples']),'source_samples':context['source_window_comparisons']}
        if not (OUT/f'{name}.contact_sheet.png').exists():contacts(assets,baseline,name,f)
    with sqlite3.connect('file:/data/ideogen/db.sqlite3?mode=ro',uri=True) as db:after=[json.loads(r[0]) for r in db.execute('select document from analysis_collection_items_v1 where collection_id=?',('analysis_collection_928f7302bcae4be9',))]
    integrity={'original_registry_records_unchanged':all(sha256_file(p)==h for p,h in protected.items()),'collection_items_unchanged':digest(after)==initial,'real_reviews_submitted':0,'protected_hashes':protected}
    for name,value in [('before_after',{'cases':summary,'integrity':integrity}),('text_track_cases',texts),('caption_cases',captions),('split_cases',splits),('broll_cases',broll),('music_cases',music),('source_visual_cases',origins),('runtime',runtime),('storage',storage)]:atomic_json(OUT/(name+'.json'),value)
    assert integrity['original_registry_records_unchanged'] and integrity['collection_items_unchanged']

if __name__=='__main__':run()
