"""Read-only frozen foundation and pinned JPEGs. No decoder, model or job APIs."""
import json
from fastapi import APIRouter,FastAPI,HTTPException
from fastapi.responses import FileResponse
from ideogen_pipeline.visual_provenance.retrieval_foundation_store_v1 import OUT,ROOT,validate

router=APIRouter(prefix='/api/system-lab/visual-retrieval-v1',tags=['visual-retrieval-foundation-read-only'])


def bundle():
    try:
        status=validate(OUT)
        read=lambda name:json.loads((OUT/name).read_text())
        return status,read('retrieval_protocol_v1.json'),read('method_registry.json'),read('query_manifest.json'),read('dataset_manifest.json')
    except (ValueError,OSError,KeyError) as e:raise HTTPException(409,'Frozen foundation unavailable: '+str(e)) from None


@router.get('/foundation')
def foundation():
    status,protocol,methods,queries,dataset=bundle()
    titles={s['sample_id']:s['title'] for s in dataset['samples']}
    return {**status,'methods':methods['methods'],'faiss':methods['faiss'],'queries':[{**q,'title':titles[q['sample_id']]} for q in queries['queries']],
            'query_classes':queries['query_classes'],'mask_policies':protocol['mask_policies'],
            'metric_definitions':protocol['metric_definitions'],'metric_results':None,
            'dataset_summary':{'compatibility_counts':dataset['compatibility_counts'],'limitations':dataset['limitations'],
                               'holdout_query_count':0,'development_query_count':len(queries['queries'])},
            'future_decision_rules':protocol['future_decision_rules'],'human_labels_read':False}


@router.get('/frames/{frame_hash}')
def frame(frame_hash:str):
    _,_,_,queries,_=bundle();record=queries['assets'].get(frame_hash)
    if not record:raise HTTPException(404,'No pinned frame; no decoding fallback')
    path=(ROOT/record['path']).resolve()
    if not path.is_relative_to(ROOT.resolve()):raise HTTPException(409,'Pinned frame escaped repository')
    return FileResponse(path,media_type='image/jpeg',headers={'Cache-Control':'private, max-age=31536000, immutable'})


@router.get('/truth')
def retrieval_truth():
    from ideogen_pipeline.visual_provenance.retrieval_truth_bridge_v1 import projection
    try:return projection()
    except (ValueError,OSError,KeyError) as e:raise HTTPException(409,'Verified frozen retrieval truth unavailable: '+str(e)) from None


ORB=ROOT/'artifacts/orb_source_retrieval_baseline_v1'


def orb_bundle():
    from ideogen_pipeline.visual_provenance.retrieval_benchmark_v1 import digest,sha
    read=lambda name:json.loads((ORB/name).read_text())
    def sealed(name):
        value=read(name)
        if value['seal_sha256']!=digest({k:v for k,v in value.items() if k!='seal_sha256'}):raise ValueError('ORB seal mismatch: '+name)
        return value
    protocol=sealed('protocol.json')
    for name,key in [('source_pool.json','source_pool_sha256'),('query_manifest.json','query_manifest_sha256')]:
        if sha(ORB/name)!=protocol[key]:raise ValueError('ORB input changed: '+name)
    pool=read('source_pool.json');queries=read('query_manifest.json')['queries']
    result={'protocol_sha256':protocol['seal_sha256'],'source_pool_count':len(pool['sources']),'sources':pool['sources'],'queries':queries,
            'evaluation_available':False,'predictions_available':False,'retrieval_results_are_provenance_claims':False,
            'status':'Protocol frozen · predictions not sealed','modes':{},'metrics':None,'runtime':None}
    if not (ORB/'prediction_manifest.json').exists():return result
    manifest=sealed('prediction_manifest.json')
    if manifest['protocol_sha256']!=protocol['seal_sha256']:raise ValueError('Predictions belong to a different protocol')
    for name,h in manifest['files'].items():
        if sha(ORB/name)!=h:raise ValueError('ORB sealed predictions changed')
    result.update(predictions_available=True,status='Predictions sealed · evaluation not loaded',runtime=read('runtime.json'))
    result['modes']={mode:sealed('predictions_'+mode.lower()+'.json') for mode in ['NO_PRIOR','RECORDED_PRIOR']}
    if any(m['protocol_sha256']!=protocol['seal_sha256'] for m in result['modes'].values()):raise ValueError('Prediction mode protocol mismatch')
    if (ORB/'sealed_evaluation.json').exists():
        evaluation=sealed('sealed_evaluation.json')
        if evaluation['prediction_manifest_sha256']!=sha(ORB/'prediction_manifest.json'):raise ValueError('Evaluation belongs to different predictions')
        for name,h in evaluation['files'].items():
            if sha(ORB/name)!=h:raise ValueError('ORB evaluation artifact changed')
        result.update(evaluation_available=True,evaluation_truth_manifest_sha256=evaluation['truth_manifest_sha256'],status='Real ORB benchmark evaluated',metrics={mode:read('metrics_'+mode.lower()+'.json') for mode in ['NO_PRIOR','RECORDED_PRIOR']},ransac=read('ransac_ablation.json'))
    return result


@router.get('/orb-baseline')
def orb_baseline(include_truth:bool=False):
    try:
        value=orb_bundle()
        if include_truth:
            if not value['evaluation_available']:raise HTTPException(409,'Truth is unavailable until sealed evaluation exists')
            from ideogen_pipeline.visual_provenance.retrieval_truth_bridge_v1 import load
            from ideogen_pipeline.visual_provenance.retrieval_benchmark_v1 import sha
            if sha(ROOT/'artifacts/visual_retrieval_truth_v1/truth_manifest.json')!=value['evaluation_truth_manifest_sha256']:raise ValueError('Evaluation truth manifest differs')
            value['truth']=[{k:r[k] for k in ['query_id','truth_level','split','region_relation','source_video_id','exact_source_timestamp_ms','eligible_metrics']} for r in load()['records']]
            notes=ORB/'cases/inspection_notes.json'
            if notes.exists():value['inspection_case']={**json.loads(notes.read_text()),'image_url':'/api/system-lab/visual-retrieval-v1/orb-artwork-control'}
        return value
    except (ValueError,OSError,KeyError) as e:raise HTTPException(409,'ORB benchmark unavailable: '+str(e)) from None


@router.get('/orb-frames/{image_hash}')
def orb_frame(image_hash:str):
    from ideogen_pipeline.visual_provenance.retrieval_benchmark_v1 import sha
    try:
        value=orb_bundle()
        refs=[r for m in value['modes'].values() for r in m['previews'].values() if r['sha256']==image_hash]
        if not refs:raise HTTPException(404,'No recorded candidate preview')
        path=(ROOT/refs[0]['path']).resolve()
        if not path.is_relative_to((ORB/'frames').resolve()) or sha(path)!=image_hash:raise ValueError('Candidate preview mismatch')
        return FileResponse(path,media_type='image/jpeg',headers={'Cache-Control':'private, max-age=31536000, immutable'})
    except (ValueError,OSError,KeyError) as e:raise HTTPException(409,str(e)) from None


@router.get('/orb-artwork-control')
def orb_artwork_control():
    from ideogen_pipeline.visual_provenance.retrieval_benchmark_v1 import sha
    try:
        if not orb_bundle()['evaluation_available']:raise HTTPException(409,'No sealed evaluation')
        notes=json.loads((ORB/'cases/inspection_notes.json').read_text());path=ORB/'cases/mark_wrong_video_correspondences.png'
        if sha(path)!=notes['file_sha256']:raise ValueError('Recorded inspection panel changed')
        return FileResponse(path,media_type='image/png')
    except (ValueError,OSError,KeyError) as e:raise HTTPException(409,str(e)) from None


SSCD=ROOT/'artifacts/sscd_source_retrieval_baseline_v1'


def sscd_bundle(include_truth=False):
    from ideogen_pipeline.visual_provenance.retrieval_benchmark_v1 import digest,sha
    def read(name):return json.loads((SSCD/name).read_text())
    def sealed(name):
        value=read(name)
        if value['seal_sha256']!=digest({k:v for k,v in value.items() if k!='seal_sha256'}):raise ValueError('SSCD seal mismatch: '+name)
        return value
    protocol=sealed('protocol.json')
    for name,key in [('source_pool.json','source_pool_sha256'),('query_manifest.json','query_manifest_sha256')]:
        if sha(SSCD/name)!=protocol[key] or sha(SSCD/name)!=sha(ORB/name):raise ValueError('ORB/SSCD inputs differ')
    result={'status':'SSCD protocol frozen · predictions not sealed','queries':read('query_manifest.json')['queries'],
        'protocol_sha256':protocol['seal_sha256'],'model':read('model_manifest.json'),
        'evaluation_available':False,'modes':{},'metrics':None,'runtime':None,'orb':orb_bundle()}
    if not (SSCD/'prediction_manifest.json').exists():
        if include_truth:raise HTTPException(409,'Evaluated truth is not available yet')
        return result
    manifest=sealed('prediction_manifest.json')
    if manifest['protocol_sha256']!=protocol['seal_sha256']:raise ValueError('Prediction protocol mismatch')
    for n,h in manifest['files'].items():
        if sha(SSCD/n)!=h:raise ValueError('SSCD prediction artifact changed')
    result.update(status='Predictions sealed · evaluation not loaded',runtime=read('runtime.json'),
        modes={m:sealed('predictions_'+m.lower()+'.json') for m in ['NO_PRIOR','RECORDED_PRIOR']})
    if any(p['protocol_sha256']!=protocol['seal_sha256'] for p in result['modes'].values()):raise ValueError('Prediction mode protocol differs')
    if (SSCD/'sealed_evaluation.json').exists():
        evaluation=sealed('sealed_evaluation.json')
        if evaluation['prediction_manifest_sha256']!=sha(SSCD/'prediction_manifest.json'):raise ValueError('Evaluation uses other predictions')
        if evaluation['prediction_sealed_at']>=evaluation['truth_accessed_at']:raise ValueError('Truth access preceded sealing')
        for n,h in evaluation['files'].items():
            if sha(SSCD/n)!=h:raise ValueError('SSCD evaluation artifact changed')
        result.update(status='Real SSCD benchmark evaluated',evaluation_available=True,
            metrics={m:read('metrics_'+m.lower()+'.json') for m in ['NO_PRIOR','RECORDED_PRIOR']},ransac=read('ransac_ablation.json'))
        if include_truth:
            from ideogen_pipeline.visual_provenance.retrieval_truth_bridge_v1 import load
            if sha(ROOT/'artifacts/visual_retrieval_truth_v1/truth_manifest.json')!=evaluation['truth_manifest_sha256']:raise ValueError('Truth manifest changed')
            result['truth']=[{k:r[k] for k in ['query_id','truth_level','split','region_relation','source_video_id','exact_source_timestamp_ms','eligible_metrics']} for r in load()['records']]
            result['comparison']=read('orb_vs_sscd.json')
            result['failures']=read('failure_analysis.json')
            result['disagreements']=read('disagreement_matrix.json')
            result['branding']=read('cases/mark_wrong_video_sscd_diagnostic.json')
    if include_truth and not result['evaluation_available']:raise HTTPException(409,'Evaluated truth is not available yet')
    return result


@router.get('/sscd-baseline')
def sscd_baseline(include_truth:bool=False):
    try:return sscd_bundle(include_truth)
    except (ValueError,OSError,KeyError) as e:raise HTTPException(409,'SSCD benchmark unavailable: '+str(e)) from None


@router.get('/sscd-frames/{image_hash}')
def sscd_frame(image_hash:str):
    from ideogen_pipeline.visual_provenance.retrieval_benchmark_v1 import sha
    try:
        value=sscd_bundle()
        refs=[r for m in value['modes'].values() for r in m['previews'].values() if r['sha256']==image_hash]
        if not refs:raise HTTPException(404,'No recorded SSCD candidate preview')
        path=(ROOT/refs[0]['path']).resolve()
        allowed=(ROOT/'data/experiments/sscd_source_retrieval_baseline_v1/frames').resolve()
        if not path.is_relative_to(allowed) or sha(path)!=image_hash:raise ValueError('SSCD preview mismatch')
        return FileResponse(path,media_type='image/png',headers={'Cache-Control':'private, max-age=31536000, immutable'})
    except (ValueError,OSError,KeyError) as e:raise HTTPException(409,str(e)) from None


TEMPORAL=ROOT/'artifacts/bounded_temporal_localization_v1'


def temporal_bundle(include_truth=False):
    from ideogen_pipeline.visual_provenance.retrieval_benchmark_v1 import digest,sha
    def read(name):return json.loads((TEMPORAL/name).read_text())
    def sealed(name):
        value=read(name)
        if value['seal_sha256']!=digest({k:v for k,v in value.items() if k!='seal_sha256'}):raise ValueError('Temporal seal mismatch')
        return value
    protocol=sealed('protocol.json')
    if sha(TEMPORAL/'query_manifest.json')!=protocol['local_query_manifest_sha256']:raise ValueError('Query manifest changed')
    value={'status':'Protocol frozen · predictions not sealed','queries':read('query_manifest.json')['queries'],
        'protocol_sha256':protocol['seal_sha256'],'variants':{},'evaluation_available':False,'metrics':None,'runtime':None}
    if not (TEMPORAL/'prediction_manifest.json').exists():
        if include_truth:raise HTTPException(409,'Truth requires a sealed temporal evaluation')
        return value
    manifest=sealed('prediction_manifest.json')
    if manifest['protocol_sha256']!=protocol['seal_sha256']:raise ValueError('Prediction protocol mismatch')
    for n,h in manifest['files'].items():
        if sha(TEMPORAL/n)!=h:raise ValueError('Temporal prediction artifact changed')
    predictions=sealed('predictions.json')
    value.update(status='Predictions sealed · waiting for evaluation',variants=predictions['variants'],previews=predictions['previews'],runtime=read('runtime.json'))
    cold_prefix='attempt_01_integrity_hash_scope/'
    if (TEMPORAL/cold_prefix/'prediction_manifest.json').exists():
        cold_manifest=sealed(cold_prefix+'prediction_manifest.json')
        if sha(TEMPORAL/cold_prefix/'runtime.json')!=cold_manifest['files']['runtime.json']:raise ValueError('Cold cache timing artifact changed')
        cold=read(cold_prefix+'runtime.json')
        value['runtime'].update(cold_source_decode_phases=cold['source_decode_phases'],cold_cache_attempt_wall_seconds=cold['wall_seconds'],
            cache_attempt_note='Cache-build attempt preserved, never truth-evaluated; corrected candidate-only worker replayed from these caches.')
    if (TEMPORAL/'sealed_evaluation.json').exists():
        evaluation=sealed('sealed_evaluation.json')
        if evaluation['prediction_manifest_sha256']!=sha(TEMPORAL/'prediction_manifest.json') or evaluation['prediction_sealed_at']>=evaluation['truth_accessed_at']:raise ValueError('Truth/prediction boundary changed')
        for n,h in evaluation['files'].items():
            if sha(TEMPORAL/n)!=h:raise ValueError('Temporal evaluation artifact changed')
        metrics=read('metrics.json');comparison=read('comparison.json')
        value.update(status='Bounded temporal experiment evaluated',evaluation_available=True,
            metrics={v:{split:{selection:({k:x for k,x in m.items() if k!='point_rows'} if m else None) for selection,m in result.items()}
                        for split,result in groups.items()} for v,groups in metrics['variants'].items()},
            best_visual_by_development=comparison['best_visual_by_development'],
            geometry={v:{k:x for k,x in g.items() if k!='rows'} for v,g in comparison['geometry'].items()})
        if include_truth:
            from ideogen_pipeline.visual_provenance.retrieval_truth_bridge_v1 import load
            if sha(ROOT/'artifacts/visual_retrieval_truth_v1/truth_manifest.json')!=evaluation['truth_manifest_sha256']:raise ValueError('Evaluation truth differs')
            value['truth']=[{k:r[k] for k in ['query_id','truth_level','split','region_relation','source_video_id','exact_source_timestamp_ms','eligible_metrics']} for r in load()['records']]
            value['failure_cases']=read('failure_analysis.json')['cases']
    if include_truth and not value['evaluation_available']:raise HTTPException(409,'Truth requires a sealed temporal evaluation')
    return value


@router.get('/temporal-localization')
def temporal_localization(include_truth:bool=False):
    try:return temporal_bundle(include_truth)
    except (ValueError,OSError,KeyError) as e:raise HTTPException(409,'Temporal experiment unavailable: '+str(e)) from None


@router.get('/temporal-frames/{image_hash}')
def temporal_frame(image_hash:str):
    from ideogen_pipeline.visual_provenance.retrieval_benchmark_v1 import sha
    try:
        value=temporal_bundle()
        refs=[r for r in value.get('previews',{}).values() if r['sha256']==image_hash]
        if not refs:raise HTTPException(404,'No recorded temporal candidate preview')
        path=(ROOT/refs[0]['path']).resolve()
        allowed=[ROOT/'data/experiments/bounded_temporal_localization_v1/frames',ROOT/'data/experiments/sscd_source_retrieval_baseline_v1/frames']
        if not any(path.is_relative_to(p.resolve()) for p in allowed) or sha(path)!=image_hash:raise ValueError('Temporal preview mismatch')
        return FileResponse(path,media_type='image/png',headers={'Cache-Control':'private, max-age=31536000, immutable'})
    except (ValueError,OSError,KeyError) as e:raise HTTPException(409,str(e)) from None


app=FastAPI(title='Visual source retrieval foundation · read-only')
app.include_router(router)
