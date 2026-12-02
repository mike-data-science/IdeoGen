"""Content/version cache over existing Dataset assets; collection state is read only."""
from __future__ import annotations
from contextlib import contextmanager
from copy import deepcopy
from ideogen_pipeline.file_locks import acquire_file_lock
import json
from pathlib import Path
import time
from . import multimodal_v2 as core
from ..video_intelligence.automated.integrity import atomic_json
from ..video_intelligence.automated.assets import Assets
from ..dataset_factory.registry import DatasetRegistry, sha256_file

INPUTS={'transcript','asr','diarize','events','audio','observations','visual_grammar','reverse_alignment','validated_gaps','reference_dna','source_match'}


def identity(row):
    return core.digest({'media':(row.get('media') or {}).get('sha256'),'record_id':row.get('record_id'),
        'duration_s':row.get('duration_s'),'refs':{k:v.get('sha256') for k,v in row.get('artifact_refs',{}).items() if k in INPUTS and isinstance(v,dict)},
        'verdict':(row.get('match') or {}).get('verdict'),'matched_source_id':row.get('matched_source_id')})


def directory(registry):return Path(registry)/'analysis_work/analyzer_multimodal_v2'


def project_summary(registry,row):
    try:
        value=json.loads((directory(registry)/'index'/f'{identity(row)}.json').read_text())
        return value.get('summary') if value.get('version')==core.VERSION and value.get('input_identity')==identity(row) else None
    except (OSError,ValueError,KeyError):return None


def publish_index(root,base,key,ref,result):
    target=root/'index'/f'{base}.json';mode=(result['provenance'].get('config') or {}).get('mode','FAST')
    rank=0 if result['provenance'].get('input_errors') else (2 if mode=='DEEP' else 1)+int(bool(result.get('visual_semantics')))
    try:
        existing=json.loads(target.read_text())
        if existing.get('version')==core.VERSION and existing.get('profile_rank',0)>rank:return
    except (OSError,ValueError):pass
    atomic_json(target,{'version':core.VERSION,'input_identity':base,'stage_key':key,'result_ref':ref,'profile_rank':rank,
        'summary':{'coverage':result['coverage'],'attention':result['attention'],'reference_id':result['reference_id'],'mode':mode}})


def project_cached(registry,row):
    """No inference, no writes; verify sidecar content hash before serving it."""
    base=identity(row);index=directory(registry)/'index'/f'{base}.json'
    if not index.is_file():return None
    try:
        record=json.loads(index.read_text());ref=record['result_ref'];path=Path(registry)/'objects'/ref['sha256'][:2]/ref['sha256']
        if record.get('version')!=core.VERSION or record.get('input_identity')!=base or sha256_file(path)!=ref['sha256']:return None
        result=json.loads(path.read_text())
        if result['provenance']['version']!=core.VERSION:return None
        return result
    except (OSError,ValueError,KeyError,TypeError):return None


def read_inputs(assets,row):
    evidence={};errors={}
    for name,ref in row.get('artifact_refs',{}).items():
        if name not in INPUTS:continue
        try:
            document=assets.read(ref)
            if not isinstance(document,dict):raise ValueError('Expected an observation object')
            evidence[name]=document
        except (OSError,ValueError,KeyError) as error:errors[name]=type(error).__name__
    return evidence,errors


def paired(row,evidence,source=None):
    reverse=evidence.get('reverse_alignment') or {};source_id=row.get('matched_source_id')
    identities=reverse.get('identities') or {}
    return bool((row.get('match') or {}).get('verdict')=='EXACT_SOURCE' and source_id
        and source and source.get('source_id')==source_id and (source.get('media') or {}).get('sha256')
        and reverse.get('mode')=='exact_source' and (reverse.get('source_resolution') or {}).get('status')=='exact_source'
        and identities.get('source_asset_id')==source_id and identities.get('edited_short_id')==row.get('record_id'))


def enrich(registry,*,row,mode='FAST',visual_embeddings=False,deep_requested=False,source=None,analyze_missing=False):
    """Explicit missing-only enrichment. Never runs source analysis, ASR or matching."""
    if row.get('role')!='reference':raise ValueError('Only edited references use this bounded enrichment')
    if mode not in {'FAST','DEEP'}:raise ValueError('Unknown enrichment mode')
    if visual_embeddings and mode!='DEEP':raise ValueError('Frame embeddings require DEEP mode')
    registry=Path(registry);assets=Assets(DatasetRegistry(registry));evidence,errors=read_inputs(assets,row)
    pair=paired(row,evidence,source)
    if mode=='DEEP' and not (pair or deep_requested or row.get('deep_requested') or row.get('training_selected')):
        raise ValueError('DEEP requires verified pair or explicit human selection')
    inputs={k:v.get('sha256') for k,v in row.get('artifact_refs',{}).items() if k in INPUTS}
    configuration={'mode':mode,'visual_embeddings':visual_embeddings,'analyze_missing':analyze_missing,'sampling':'existing-grammar-or-bounded-160','embedding_frames':8}
    model_versions=None
    if visual_embeddings:
        from .visual_embeddings import model_version
        model_versions=model_version()
    base=identity(row);stage_key=core.digest({'media_hash':row['media']['sha256'],'version':core.VERSION,'inputs':inputs,
        'config_hash':core.digest(configuration),'model_versions':model_versions,'source_hash':(source or {}).get('media',{}).get('sha256')})
    root=directory(registry);root.mkdir(parents=True,exist_ok=True);runfile=root/'stages'/stage_key/'result_ref.json'
    lock=root/(stage_key+'.lock')
    with lock.open('a') as stream:
        acquire_file_lock(stream)
        if runfile.is_file():
            ref=json.loads(runfile.read_text())
            try:
                result=assets.read(ref)
                if result['provenance'].get('input_errors',{})==errors:
                    publish_index(root,base,stage_key,ref,result)
                    return result,{'cache_hit':True,'stage_key':stage_key,'result_ref':ref,'new_model_calls':0}
            except (OSError,ValueError,KeyError):pass
        started=time.perf_counter();frames=[];new_stages={};grammar=evidence.get('visual_grammar') or {}
        transcript=evidence.get('transcript') or evidence.get('asr') or {}
        observations=evidence.get('observations') or {}
        if not grammar and analyze_missing:
            from .visual_grammar import analyze_visual_grammar
            cuts=(observations.get('source_editing') or {}).get('cuts')
            geometry_key=core.digest({'media':row['media']['sha256'],'reference':row['record_id'],'observations':inputs.get('observations'),'transcript':inputs.get('transcript') or inputs.get('asr'),'version':'reference_visual_grammar_v1'})
            geometry_file=root/'geometry'/f'{geometry_key}.json'
            if geometry_file.is_file():
                try:grammar=assets.read(json.loads(geometry_file.read_text()))
                except (ValueError,OSError,KeyError):pass
            if not grammar:
                grammar,frames=analyze_visual_grammar(assets.path(row['media']),reference_id=row['record_id'],duration_ms=round(row['duration_s']*1000),
                    cached_analysis=observations,cached_cuts=[r['start_ms'] for r in cuts] if cuts is not None else None,
                    speech_spans=[(round(s['start']*1000),round(s['end']*1000)) for s in transcript.get('segments',[])])
                new_stages['visual_grammar']=grammar['runtime_ms']
                grammar_ref=assets.json(grammar,'visual_editing_grammar_v1');atomic_json(geometry_file,grammar_ref)
        dna=evidence.get('reference_dna') or {}
        if not dna:
            from ..dataset_factory.reference_dna import build_reference_dna
            short={'short_id':row['record_id'],'source_id':row.get('matched_source_id') if pair else None,'media':row['media'],
                   'duration_s':row['duration_s'],'origin':row.get('origin') or 'unknown','provenance':{}}
            reverse=evidence.get('reverse_alignment') or {}
            binding={'schema_version':'reference_media_binding_v1','state':'verified','source_id':source['source_id'],
                'short_id':row['record_id'],'source_sha256':source['media']['sha256'],'final_sha256':row['media']['sha256'],
                'evidence_refs':[row.get('artifact_refs',{}).get('source_match')],'method':'existing_exact_match'} if pair else None
            dna=build_reference_dna(short,source=source if pair else None,analysis=reverse,final_analysis=observations,
                source_binding=binding,validated_gaps=evidence.get('validated_gaps'),visual_grammar=grammar)
        result=core.analyze(reference_id=row['record_id'],media_sha256=row['media']['sha256'],duration_ms=round(row['duration_s']*1000),
            transcript=transcript,audio=evidence.get('audio'),grammar=grammar,observations=observations,dna=dna,
            reverse=evidence.get('reverse_alignment'),validated_gaps=evidence.get('validated_gaps'),pair_verified=pair,input_refs=inputs,diarization=evidence.get('diarize'))
        embedding_ref=None;embedding_ran=False
        if visual_embeddings:
            from .visual_embeddings import embed_sparse,model_version
            embedding_key=core.digest({'media_hash':row['media']['sha256'],'model_version':model_version(),'frames':8,'stage':'visual_semantic_embeddings_v1'})
            embedding_file=root/'embeddings'/f'{embedding_key}.json'
            t=time.perf_counter();embedded=None
            if embedding_file.is_file():
                try:
                    embedding_ref=json.loads(embedding_file.read_text());embedded=assets.read(embedding_ref)
                except (OSError,ValueError,KeyError):pass
            if embedded is None:
                embedding_ran=True
                embedded=embed_sparse(assets.path(row['media']),frames=frames,duration_ms=round(row['duration_s']*1000))
                embedded['media_sha256']=row['media']['sha256']
                embedding_ref=assets.json(embedded,'visual_semantic_embeddings_v1')
                if embedded.get('status')=='AVAILABLE':atomic_json(embedding_file,embedding_ref)
            result['timing_ms']['visual_embeddings_ms']=(time.perf_counter()-t)*1000
            result['visual_semantics']={k:v for k,v in embedded.items() if k not in {'vectors'}}
            result['visual_semantics']['artifact_ref']=embedding_ref
        for name in errors:
            modality={'visual_grammar':'visual','audio':'audio','transcript':'transcript','asr':'transcript'}.get(name)
            if modality:result['coverage'][modality].update(status='FAILED',ratio=None,basis='Cached artifact unavailable; not silently rerun')
        refs={}
        for name,kind in [('timeline','multimodal_editing_timeline_v2'),('operations','observed_edit_operations_v1'),('text','text_grammar_v2'),('audio','audio_observations_v2'),('motion','motion_observations_v2'),('broll','broll_observations_v2'),('graphics','graphic_observations_v1')]:
            refs[name]=assets.json(result[name],kind)
        if embedding_ref:refs['visual_embeddings']=embedding_ref
        result['dna']['provenance'].update(artifact_refs=deepcopy(refs),analyzer_stage_key=stage_key)
        refs['dna']=assets.json(result['dna'],'reference_dna_v2')
        result['artifact_refs']=refs;result['provenance'].update(stage_key=stage_key,config=configuration,input_errors=errors,
            cache_reused={name:name in evidence for name in ['asr','diarize','events','audio','visual_grammar','reverse_alignment']},new_stages=new_stages,
            total_ms=(time.perf_counter()-started)*1000)
        ref=assets.json(result,'analyzer_multimodal_result_v2');atomic_json(runfile,ref)
        publish_index(root,base,stage_key,ref,result)
        return result,{'cache_hit':False,'stage_key':stage_key,'result_ref':ref,'new_model_calls':1 if embedding_ran and result.get('visual_semantics',{}).get('status')=='AVAILABLE' else 0}


def main():
    """Bounded operational enrichment, independent of collection worker scheduling."""
    import argparse
    import sqlite3
    from .. import config
    parser=argparse.ArgumentParser(description='Enrich selected cached references; no ASR, matching or collection writes')
    parser.add_argument('--db',type=Path,default=config.db_path());parser.add_argument('--registry',type=Path,default=Path(__file__).resolve().parents[3]/'data/dataset_registry/ideogen_dataset')
    parser.add_argument('--collection-id',required=True);parser.add_argument('--item-id',action='append',required=True)
    parser.add_argument('--deep',action='store_true');parser.add_argument('--visual-embeddings',action='store_true');parser.add_argument('--analyze-missing',action='store_true')
    args=parser.parse_args()
    if len(args.item_id)>12:parser.error('At most 12 explicit references per invocation')
    with sqlite3.connect(args.db.resolve().as_uri()+'?mode=ro',uri=True) as db:
        rows=[json.loads(r[0]) for r in db.execute('SELECT document FROM analysis_collection_items_v1 WHERE collection_id=?',(args.collection_id,))]
    sources={r['source_id']:r for r in DatasetRegistry(args.registry).read('sources')}
    results=[]
    for item_id in args.item_id:
        row=next((r for r in rows if r['item_id']==item_id),None)
        if row is None:parser.error('Reference not in requested collection')
        result,cached=enrich(args.registry,row=row,source=sources.get(row.get('matched_source_id')),
            mode='DEEP' if args.deep else 'FAST',deep_requested=args.deep,visual_embeddings=args.visual_embeddings,analyze_missing=args.analyze_missing)
        results.append({'item_id':item_id,'coverage':result['coverage'],**cached})
    print(json.dumps(results,indent=2))


if __name__=='__main__':main()
