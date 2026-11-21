"""Bounded frozen calibration benchmark; no collection control or analysis/model calls."""
from collections import Counter
from pathlib import Path
import json
import sqlite3
import time
import cv2
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry,sha256_file
from ideogen_pipeline.video_intelligence.automated.assets import Assets
from ideogen_pipeline.video_intelligence.automated.integrity import atomic_json
from ideogen_pipeline.video_intelligence.calibration import baseline_result,predictions,digest,fused_predictions
from ideogen_pipeline.reverse_edit.media_fingerprint import build,descriptor,visual_compare,visual_origin,audio_continuity,record_assets,persist_knowledge,VERSION
from ideogen_pipeline.reverse_edit.temporal_fusion import fuse,review_predictions,geometry_motion,VERSION as FUSION_VERSION
from ideogen_pipeline.reverse_edit.font_matching import inventory,shortlist,synthetic

ROOT=Path(__file__).resolve().parents[1];REG=ROOT/'data/dataset_registry/ideogen_dataset'
OUT=ROOT/'artifacts/media_fingerprint_temporal_fusion_v1'


def run():
    OUT.mkdir(parents=True,exist_ok=True);reg=DatasetRegistry(REG);assets=Assets(reg)
    protected={str(p):sha256_file(p) for p in REG.glob('*_v1.jsonl') if p.name not in {'local_cache_index_v1.jsonl','media_knowledge_v1.jsonl'}}
    with sqlite3.connect('file:/data/ideogen/db.sqlite3?mode=ro',uri=True) as db:
        rows=[json.loads(r[0]) for r in db.execute('select document from analysis_collection_items_v1 where collection_id=?',('analysis_collection_928f7302bcae4be9',))]
    native_before=digest(rows);by_id={r.get('record_id'):r for r in rows};sources={s['source_id']:s for s in reg.read('sources')};sources_by_hash={s['media']['sha256']:s for s in reg.read('sources')}
    frozen=reg.read('calibration_baselines');report=[];broll={};layouts={};captions={};motions={};maps={};fingerprints=[];sizes=[]
    for baseline in frozen:
        start=time.perf_counter();result=baseline_result(reg,baseline);name=next((n for n in ['anton','boxer','lacy',*[f'dc_{i}' for i in range(1,10)]] if (OUT.parent/'analyzer_multimodal_v2'/f'{n}.result.json').is_file() and json.loads((OUT.parent/'analyzer_multimodal_v2'/f'{n}.result.json').read_text())['reference_id']==baseline['reference_id']),baseline['reference_id'])
        row=by_id.get(baseline['reference_id'],{});sig={}
        if row.get('artifact_refs',{}).get('signature'):sig=assets.read(row['artifact_refs']['signature'])
        binding=result['dna'].get('provenance',{}).get('source_media_binding') or {}
        cached_reverse={};reverse_hash=result['provenance']['input_refs'].get('reverse_alignment')
        if reverse_hash:cached_reverse=json.loads((REG/'objects'/reverse_hash[:2]/reverse_hash).read_text())
        preparation=cached_reverse.get('preparation') or {}
        if not sig and preparation.get('short_signature_artifact'):
            sig=json.loads(Path(preparation['short_signature_artifact']).read_text()).get('signature',{})
        words=sig.get('transcript_words',[])
        if not words:
            h=result['provenance']['input_refs'].get('transcript') or result['provenance']['input_refs'].get('asr')
            if h:
                transcript=json.loads((REG/'objects'/h[:2]/h).read_text())
                from ideogen_pipeline.reverse_edit.signatures import words_from_segments
                words=words_from_segments(transcript.get('segments',[]))
        payload,meta=build(assets,media_ref=baseline['media'],media_id=baseline['reference_id'],duration_ms=result['duration_ms'],words=words,signature=sig)
        _,cached=build(assets,media_ref=baseline['media'],media_id=baseline['reference_id'],duration_ms=result['duration_ms'],words=words,signature=sig)
        assert cached['cache_hit'];fp=descriptor(payload,meta['payload_ref'],baseline['reference_id'])
        persist_knowledge(assets,media_hash=payload['media_hash'],kind='fingerprint',version=VERSION,value=fp,input_sha256=payload['stage_key'])
        known=record_assets(assets,baseline['media'],baseline['reference_id'],payload['visual'])
        persist_knowledge(assets,media_hash=payload['media_hash'],kind='known_visual_asset',version=VERSION,value={'schema_version':'known_visual_asset_index_v1','assets':known},input_sha256=payload['stage_key'])
        origins=[];source_ms=0
        source_id=result['dna']['identity'].get('source_id');source=sources_by_hash.get(binding.get('source_sha256')) if binding.get('state')=='verified' else sources.get(source_id);source_row=by_id.get((source or {}).get('source_id'),{})
        source_signature={}
        if source_row.get('artifact_refs',{}).get('signature'):source_signature=assets.read(source_row['artifact_refs']['signature'])
        elif preparation.get('source_signature_artifact'):source_signature=json.loads(Path(preparation['source_signature_artifact']).read_text()).get('signature',{})
        if not source and binding.get('state')=='verified' and source_signature:
            h=binding['source_sha256']
            if (REG/'objects'/h[:2]/h).is_file():
                source={'source_id':'bound_source_'+h[:16],'duration_s':source_signature['duration_ms']/1000,
                        'media':{'uri':'artifact:sha256:'+h,'sha256':h,'kind':'source_media','object_uri':None}}
        if result['operations'].get('source_pair_verified') and source:
            align=[o for o in result['operations']['operations'] if o['type']=='KEEP_SOURCE' and o.get('source_span') and o['end_ms']>o['start_ms']]
            mapped=[]
            for frame in payload['visual']:
                op=next((o for o in align if o['start_ms']<=frame['start_ms']<o['end_ms']),None)
                if op:
                    span=op['source_span'];t=round(span['start_ms']+(frame['start_ms']-op['start_ms'])*(span['end_ms']-span['start_ms'])/(op['end_ms']-op['start_ms']))
                    if 0<=t<source['duration_s']*1000:mapped.append((frame,t,op))
            if mapped:
                t0=time.perf_counter();sp,sm=build(assets,media_ref=source['media'],media_id=source_id,duration_ms=round(source['duration_s']*1000),sample_times=[m[1] for m in mapped]);source_ms=(time.perf_counter()-t0)*1000
                sf={r['start_ms']:r for r in sp['visual']}
                for frame,t,op in mapped:
                    if t not in sf:continue
                    kinds={e.get('kind','') for e in op.get('evidence',[])}
                    a=frame['start_ms']//250;b=t//250
                    local_audio=audio_continuity(sig.get('audio_frames',[])[a:a+4],source_signature.get('audio_frames',[])[b:b+4])
                    audio=local_audio['state']=='SUPPORTED'
                    asr=any('asr' in k for k in kinds)
                    comp=visual_compare(frame['visual'],sf[t]['visual'])
                    visual_proof=next((e for e in op.get('evidence',[]) if e.get('kind')=='visual_local_feature_match'
                        and e.get('final_start_ms',-1)<=frame['start_ms']<e.get('final_end_ms',-1)
                        and e.get('sampled_frames',0)>=2),None)
                    if visual_proof:
                        comp={**comp,'perceptual_state':comp['state'],'state':'MATCH_CANDIDATE',
                              'method':'existing_accepted_local_ORB_RANSAC','cached_visual_evidence':visual_proof}
                    origin=visual_origin(frame['start_ms'],frame['end_ms'],verified_pair=True,comparison=comp,audio_supported=audio,asr_supported=asr,mixed=any(l['start_ms']<=frame['start_ms']<l['end_ms'] and l['layout']=='split' for l in result['timeline']['tracks']['layout']))
                    origin['local_audio_evidence']=local_audio
                    origin['source_fingerprint_ref']=sm['payload_ref']
                    origin['evidence_refs'] += [op['event_id'],fp['fingerprint_payload_ref']['sha256'],sm['payload_ref']['sha256']]
                    origins.append(origin)
        # Explicit gaps in sparse source alignment remain unknown, not inserted.
        for frame in payload['visual']:
            if not any(o['start_ms']==frame['start_ms'] for o in origins):origins.append(visual_origin(frame['start_ms'],frame['end_ms'],verified_pair=False,comparison={'state':'UNKNOWN'}))
        origins.sort(key=lambda o:o['start_ms']);t0=time.perf_counter();grammar_hash=result['provenance']['input_refs'].get('visual_grammar');grammar=json.loads((REG/'objects'/grammar_hash[:2]/grammar_hash).read_text()) if grammar_hash else {};fused=fuse(result,origins,grammar.get('transform_pairs',[]));fusion_ms=(time.perf_counter()-t0)*1000
        fused_ref=persist_knowledge(assets,media_hash=payload['media_hash'],kind='temporal_fusion',version=FUSION_VERSION,value=fused,input_sha256=digest(result))
        # The actual review projection uses frozen detector evidence; origin-map enrichment is separately versioned.
        reviewable=fused_predictions(result,reg)
        font_results=[];cap=cv2.VideoCapture(str(assets.path(baseline['media'])))
        try:
            text=[r for r in result['text']['observations'] if r.get('text') and r.get('bbox') and r.get('role')=='CAPTIONS'][:4]
            for row_text in text:
                cap.set(cv2.CAP_PROP_POS_MSEC,row_text['start_ms']);ok,im=cap.read()
                if not ok:continue
                h,w=im.shape[:2];box=row_text['bbox'];x,y=int(box['x']*w),int(box['y']*h);x2,y2=int((box['x']+box['width'])*w),int((box['y']+box['height'])*h)
                font_results.append({'event_id':row_text['event_id'],'text':row_text['text'],**shortlist(im[max(0,y):min(h,y2),max(0,x):min(w,x2)],row_text['text'])})
        finally:cap.release()
        case={'case':name,'reference_id':baseline['reference_id'],'duration_ms':result['duration_ms'],
              'fingerprint_build_ms':meta['wall_ms'],'fingerprint_cache_hit':meta['cache_hit'],'fingerprint_lookup_ms':cached['wall_ms'],
              'source_sparse_sampling_ms':source_ms,'fusion_ms':fusion_ms,'raw_observations':len(predictions(result)),
              'fused_review_items':len(reviewable),'fingerprint_payload_bytes':assets.path(meta['payload_ref']).stat().st_size,
              'source_pair_verified':result['operations'].get('source_pair_verified'),'origin_counts':dict(Counter(o['origin'] for o in origins)),
              'new_model_calls':0,'new_asr_calls':0,'new_reverse_edit_calls':0,'new_matching_calls':0}
        report.append(case);print(json.dumps(case),flush=True);fingerprints.append(fp);sizes.append((result['duration_ms'],case['fingerprint_payload_bytes']))
        atomic_json(OUT/f'{name}.temporal_fusion_v1.json',fused);atomic_json(OUT/f'{name}.review_projection_v3.json',reviewable)
        broll[name]={'before':result['broll']['observations'],'after':fused['editing_regions']}
        layouts[name]={'before':result['timeline']['tracks']['layout'],'after':fused['layout_regions']}
        captions[name]={'tracks':fused['caption_tracks'],'text_tracks':fused['text_tracks'],'font_shortlists':font_results}
        motions[name]={'events':fused['events'],'taxonomy_counts':dict(Counter(e['event_family'] for e in fused['events']))};maps[name]=fused['visual_origin_map']
    with sqlite3.connect('file:/data/ideogen/db.sqlite3?mode=ro',uri=True) as db:
        after=[json.loads(r[0]) for r in db.execute('select document from analysis_collection_items_v1 where collection_id=?',('analysis_collection_928f7302bcae4be9',))]
    integrity={'canonical_records_unchanged':all(sha256_file(p)==h for p,h in protected.items()),'collection_items_unchanged':native_before==digest(after),'protected_hashes':protected}
    seconds=sum(d for d,_ in sizes)/1000;totalbytes=sum(b for _,b in sizes);datasetseconds=sum(r.get('duration_s') or 0 for r in rows)
    storage={'measured_reference_seconds':seconds,'measured_payload_bytes':totalbytes,'bytes_per_minute':totalbytes/seconds*60,'bytes_per_hour':totalbytes/seconds*3600,
             'collection_duration_seconds':datasetseconds,'projected_211_item_payload_bytes':totalbytes/seconds*datasetseconds,
             'basis':'Linear estimate from these 12 references, including reused spectral vectors where available; not a measured full-catalog index',
             'source_sparse_payloads_not_full_source_indices':True,'frame_images_stored':0}
    atomic_json(OUT/'fingerprint_benchmark.json',{'cases':report,'fingerprints':fingerprints,'integrity':integrity})
    atomic_json(OUT/'fusion_before_after.json',report);atomic_json(OUT/'storage_projection.json',storage)
    for name,value in [('broll_cases',broll),('layout_cases',layouts),('caption_tracks',captions),('motion_cases',motions),('visual_origin_maps',maps)]:atomic_json(OUT/(name+'.json'),value)
    decisions={'existing ASR':('REUSE','Cached normalized words, timestamps and ordered ngrams; no transcription'),
      'existing audio matching':('REUSE','Existing 250ms spectral vectors + hashes; independent alignment remains authoritative'),
      'Chromaprint':('REJECT','Redundant for current aligned speech use; no measured gain justifies an extra library'),
      'PDQ':('PROTOTYPE','No installed PDQ bindings; local DCT pHash full/center/panes is the measured baseline, not PDQ compatibility'),
      'vPDQ':('REJECT','Requires PDQ dependency; temporal alignment already exists'),
      'TMK':('REJECT','Whole-video descriptor adds dependency/complexity for sparse per-region use'),
      'SSCD':('REJECT','Optional hard-case prototype deferred: no local model; archived repository and weights/license require review; no download or invocation'),
      'OpenCV motion':('REUSE','Existing ORB/RANSAC and face trajectories; conservative scale/translation classification')}
    atomic_json(OUT/'technology_audit.json',{'decisions':{k:{'decision':v[0],'reason':v[1]} for k,v in decisions.items()},'new_dependencies':[],
       'sources':['https://github.com/facebook/ThreatExchange/blob/main/vpdq/README.md','https://github.com/facebookresearch/sscd-copy-detection','https://acoustid.org/chromaprint'],
       'supported_fonts':inventory(),'embedding_feature_enabled':False})
    assert integrity['canonical_records_unchanged'] and integrity['collection_items_unchanged']

if __name__=='__main__':run()
