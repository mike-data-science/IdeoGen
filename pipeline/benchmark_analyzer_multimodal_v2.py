"""Bounded cached references only. No collection writes, ASR, matching or downloads."""
from __future__ import annotations
import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import sqlite3
import time
from PIL import Image,ImageDraw
from ideogen_pipeline.reverse_edit.multimodal_cache import enrich,project_cached
from ideogen_pipeline.video_intelligence.automated.assets import Assets
from ideogen_pipeline.video_intelligence.automated.integrity import atomic_json
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry,sha256_file
from ideogen_pipeline.reverse_edit.visual_grammar import sample_frames

ROOT=Path(__file__).resolve().parents[1];REG=ROOT/'data/dataset_registry/ideogen_dataset';OUT=ROOT/'artifacts/analyzer_multimodal_v2'
CID='analysis_collection_928f7302bcae4be9'


def collection_rows():
    with sqlite3.connect('file:/data/ideogen/db.sqlite3?mode=ro',uri=True) as db:
        return [json.loads(r[0]) for r in db.execute('SELECT document FROM analysis_collection_items_v1 WHERE collection_id=?',(CID,))]


def audit():
    names={'TransNetV2':('REJECT_FOR_NOW','No installed TransNet model/integration found; production currently uses PySceneDetect'),
      'PySceneDetect':('ALREADY_USED','Reuse cached shot boundaries; detect only if reference grammar missing'),
      'AutoShot':('REJECT_FOR_NOW','No installed package/weights; cannot honestly benchmark without adding stack'),
      'PaddleOCR':('ALREADY_USED','PP-OCRv3 through existing RapidOCR ONNX, not a new Paddle runtime'),
      'docTR':('REJECT_FOR_NOW','Existing OCR geometry/text is sufficient for this increment'),
      'PANNs':('ALREADY_USED','Normalize cached AudioSet labels; do not rerun valid audio'),
      'librosa':('ALREADY_USED','Reuse cached RMS/flux/beat observations'),
      'Beat This':('REJECT_FOR_NOW','No new beat model justified; cached beats remain candidate'),
      'Demucs':('ALREADY_USED','Existing optional reverse vocal separation; no batch stems or source reruns'),
      'CLIP':('PROTOTYPE','Existing cached ViT-B/32: optional bounded CPU/offline sparse embedding path'),
      'SigLIP':('REJECT_FOR_NOW','No replacement model needed while cached CLIP can be evaluated'),
      'OpenCV':('ALREADY_USED','Reuse ORB/RANSAC geometry and cached affine metrics'),
      'optical flow':('PROTOTYPE','Not enabled: sparse references do not establish shake/editorial origin reliably')}
    return {'schema_version':'analyzer_v2_technology_audit','decisions':{name:{'decision':value[0],'evidence':value[1]} for name,value in names.items()},
        'research_inputs':['claude.txt','gemini.txt','gemini_deep.txt','perplexity.md'],'new_dependencies':[],
        'available_modules':{name:importlib.util.find_spec(name) is not None for name in ['autoshot','transnetv2','paddleocr','doctr','rapidocr_onnxruntime','librosa','demucs','transformers','cv2']},
        'shot_benchmark':{'status':'NOT_RUN','reason':'AutoShot/TransNetV2 stack/weights absent; no fabricated comparison','production_replaced':False},
        'audio_reference_library':{'schema_version':'audio_reference_library_v1','required':False,'categories':['IMPACT','WHOOSH','RISER','POP','CLICK','NOTIFICATION','MEME'],
            'asset_fields':['sha256','licensed_origin','category','fingerprint_ref','embedding_ref','sample_rate','duration_ms'],'automatic_asset_download':False}}


def debug_sheet(name,row,result,assets):
    # One bounded sparse final-video decode for debug; never source analysis.
    frames,step=sample_frames(assets.path(row['media']),round(row['duration_s']*1000))
    chosen=sorted({0,len(frames)-1,*[min(len(frames)-1,round(r['start_ms']/step)) for r in result['timeline']['tracks']['scene']]})
    if len(chosen)>8:chosen=[chosen[round(i*(len(chosen)-1)/7)] for i in range(8)]
    board=Image.new('RGB',(960,650),'#f6f5f8');draw=ImageDraw.Draw(board)
    for j,i in enumerate(chosen):
        image=Image.fromarray(frames[i][:,:,::-1]);image.thumbnail((220,275));x=(j%4)*240;y=(j//4)*320
        board.paste(image,(x+(240-image.width)//2,y+24));draw.text((x+8,y+4),f'{name[:20]}  {i*step/1000:.1f}s',fill='#302d36')
        active=[r['layout'] for r in result['timeline']['segments'] if r['start_ms']<=i*step<r['end_ms']]
        draw.text((x+8,y+300),','.join(active)[:30],fill='#524868')
    board.save(OUT/(name+'.contact_sheet.jpg'))


def select(rows,assets):
    references=[r for r in rows if r['role']=='reference' and r.get('media') and r.get('artifact_refs',{}).get('visual_grammar')]
    chosen=[]
    for verdict,n in [('EXACT_SOURCE',3),('PROBABLE_SOURCE',3),('NO_MATCH',2)]:
        group=sorted([r for r in references if (r.get('match') or {}).get('verdict')==verdict],key=lambda r:(not bool(r.get('reference_dna')),r['item_id']))
        chosen+=group[:n]
    complexity=[]
    for r in references:
        if r in chosen or not 10<(r.get('duration_s') or 0)<90:continue
        try:
            g=assets.read(r['artifact_refs']['visual_grammar']);a=assets.read(r['artifact_refs']['audio']) if r['artifact_refs'].get('audio') else {}
            score=len(g.get('cuts_ms',[]))+3*len(g.get('motion_observations',[]))+4*len(g.get('broll_observations',[]))+len(g.get('text_observations',[]))/10+len(a.get('sfx_events',[]))
            complexity.append((score,r['item_id'],r))
        except (OSError,ValueError):continue
    if complexity:chosen.append(max(complexity,key=lambda x:(x[0],x[1]))[2])
    return chosen


def gold_rows(assets):
    from benchmark_reference_video import load_case,CASES
    rows=[]
    for case in CASES[:3]:
        name,short,reverse,observations,binding,source,validated,paths=load_case(case)
        media=Path(short['media']['uri']);ref=assets.put(media,'media')
        base=ROOT/'artifacts/reference_visual_grammar_v1';dna=json.loads((base/(name+'.reference_dna_v1.json')).read_text())
        grammar=json.loads((base/(name+'.visual_grammar_v1.json')).read_text())
        prep=reverse['preparation'];transcript=json.loads(Path(prep['short_asr_artifact']).read_text())['data']
        audio=observations.get('audio_intelligence') or {}
        values={'reference_dna':dna,'visual_grammar':grammar,'reverse_alignment':reverse,'validated_gaps':validated,'transcript':transcript,'audio':audio,'observations':observations}
        row={'item_id':name,'record_id':short['short_id'],'role':'reference','media':ref,'duration_s':short['duration_s'],'origin':short['origin'],
             'matched_source_id':source['source_id'],'match':{'verdict':'EXACT_SOURCE'},'artifact_refs':{k:assets.json(v,k) for k,v in values.items() if v is not None}}
        rows.append((name,row,source))
    return rows


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--visual-embeddings',action='store_true');parser.add_argument('--reuse-debug',action='store_true');args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True);assets=Assets(DatasetRegistry(REG));allrows=collection_rows()
    protected={str(p):sha256_file(p) for p in REG.glob('*_v1.jsonl') if p.name!='local_cache_index_v1.jsonl'}
    chosen=json.loads((OUT/'selected_items_snapshot.json').read_text()) if (OUT/'selected_items_snapshot.json').is_file() else select(allrows,assets);atomic_json(OUT/'selected_items_snapshot.json',chosen)
    sources={r['source_id']:r for r in assets.registry.read('sources')}
    cases=[(f'dc_{i+1}',r,sources.get(r.get('matched_source_id'))) for i,r in enumerate(chosen)]+gold_rows(assets)
    benchmark=[];timings={};coverage={}
    for name,row,source in cases:
        pair=(row.get('match') or {}).get('verdict')=='EXACT_SOURCE'
        mode='DEEP' if pair or name=='dc_9' else 'FAST'
        # Explicit bounded sample only; never enables embeddings on the collection worker.
        embedding=args.visual_embeddings and name in {'dc_9','lacy'}
        before=assets.read(row['artifact_refs']['visual_grammar'])
        started=time.perf_counter();result,meta=enrich(REG,row=row,source=source,mode=mode,visual_embeddings=embedding,deep_requested=name=='dc_9')
        wall=(time.perf_counter()-started)*1000
        cache_started=time.perf_counter();_,repeat=enrich(REG,row=row,source=source,mode=mode,visual_embeddings=embedding,deep_requested=name=='dc_9')
        cache_ms=(time.perf_counter()-cache_started)*1000;assert repeat['cache_hit']
        for key,filename in [('dna','reference_dna_v2'),('timeline','multimodal_editing_timeline_v2'),('operations','observed_edit_operations_v1')]:atomic_json(OUT/f'{name}.{filename}.json',result[key])
        atomic_json(OUT/f'{name}.result.json',result)
        record={'case':name,'item_id':row['item_id'],'title':row.get('title') or name,'verdict':(row.get('match') or {}).get('verdict'),'duration_s':row['duration_s'],
            'text_intervals':len(result['text']['observations']),'motion_events':len(result['motion']['observations']),
            'broll_intervals':len(result['broll']['observations']),'music_regions':len(result['audio']['music_regions']),
            'sfx_types':dict(Counter(r['type'] for r in result['audio']['sfx_events'])),'operations':dict(Counter(r['type'] for r in result['operations']['operations'])),
            'wall_ms':wall,'cache_hit':meta['cache_hit'],'repeat_cache_ms':cache_ms,'embedding':result.get('visual_semantics',{}).get('status','NOT_REQUESTED')}
        benchmark.append(record);timings[name]={**result['timing_ms'],'wall_ms':wall,'repeat_cache_ms':cache_ms,'device':'CPU; no GPU use',
            'reused_scene_evidence':True,'reused_audio':bool(row['artifact_refs'].get('audio')),'new_asr_calls':0}
        old_dna=assets.read(row['artifact_refs']['reference_dna']) if row['artifact_refs'].get('reference_dna') else {}
        coverage[name]={'before':before.get('coverage'), 'before_native':row.get('coverage'),
            'before_audio_dna':old_dna.get('audio'), 'after':result['coverage']}
        if not args.reuse_debug or not (OUT/(name+'.contact_sheet.jpg')).is_file():debug_sheet(name,row,result,assets)
        print(json.dumps(record),flush=True)
    unchanged=all(sha256_file(path)==h for path,h in protected.items())
    atomic_json(OUT/'benchmark.json',{'schema_version':'analyzer_multimodal_benchmark_v2','cases':benchmark,'native_records_unchanged':unchanged,
        'native_record_hashes_before':protected,'collection_control_writes':0,'new_asr_calls':0,'new_match_calls':0,'new_reverse_alignment_calls':0})
    atomic_json(OUT/'technology_audit.json',audit());atomic_json(OUT/'coverage.json',coverage);atomic_json(OUT/'stage_timings.json',timings)
    if not unchanged:raise RuntimeError('Native records changed during active run; inspect independently before attributing writes')


if __name__=='__main__':main()
