"""Human calibration endpoints: frozen reads and explicit append-only judgments."""
from fastapi import APIRouter,HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field,ConfigDict
from typing import Literal
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry,sha256_file
from ideogen_pipeline.video_intelligence.calibration import report,baseline_result,predictions,latest_reviews,submit_review,validated_view,persist_profiles,reviewable_predictions,fused_predictions

router=APIRouter(prefix='/learning/calibration')
PROJECTION_VERSIONS={'regions':'review_projection_v7','regions_v6':'review_projection_v6','regions_v5':'review_projection_v5','regions_v2':'review_projection_v4','regions_v1':'review_projection_v3','raw':'raw_observations_v1'}
def registry():
    if __package__:from .video_intelligence_api import _paths
    else:from video_intelligence_api import _paths
    return DatasetRegistry(_paths()[1])

def baseline(reg,reference_id):
    row=next((r for r in reversed(reg.read('calibration_baselines')) if r['reference_id']==reference_id),None)
    if not row:raise HTTPException(404,'This reference is not in the frozen calibration set')
    return row

@router.get('')
def summary():
    try:return report(registry())
    except (OSError,ValueError,KeyError):raise HTTPException(409,'Frozen calibration evidence failed integrity validation') from None

@router.get('/teaching')
def teaching_queue(projection:Literal["raw","regions","regions_v1","regions_v2","regions_v5","regions_v6"]="raw"):
    """Read-only review progress; no detector, label or learning-rule changes."""
    reg=registry();latest=latest_reviews(reg.read('observation_reviews'));queue=[]
    try:
        for b in reg.read('calibration_baselines'):
            result=baseline_result(reg,b)
            if projection in {'regions','regions_v1','regions_v2','regions_v5','regions_v6'}:
                observations=fused_predictions(result,reg,version='v1' if projection=='regions_v1' else 'v2' if projection=='regions_v2' else 'motion_sound' if projection=='regions_v5' else 'canonical' if projection=='regions_v6' else 'canonical_1_1')
            else:observations=predictions(result)
            reviewed=[o for o in observations if (latest.get((b['baseline_id'],o['observation_id'])) or {}).get('prediction_sha256')==o['prediction_sha256']]
            queue.append({'reference_id':b['reference_id'],'title':b['title'],'population':b['population'],
                'total':len(observations),'reviewed':len(reviewed),
                'confirmed':sum(latest[(b['baseline_id'],o['observation_id'])]['human_verdict']=='CORRECT' for o in reviewed)})
        return {'queue':queue,'projection_version':PROJECTION_VERSIONS[projection]}
    except (OSError,ValueError,KeyError):raise HTTPException(409,'Review evidence could not be verified') from None

@router.get('/styles')
def styles():
    from ideogen_pipeline.video_intelligence.style_learning import style_catalog
    try:return {'styles':style_catalog(registry())}
    except (OSError,ValueError,KeyError):raise HTTPException(409,'Learned style evidence failed integrity validation') from None

@router.post('/styles/rebuild')
def rebuild():
    from ideogen_pipeline.video_intelligence.style_learning import rebuild_styles
    try:return {'styles':rebuild_styles(registry())}
    except (OSError,ValueError,KeyError):raise HTTPException(409,'Learned style evidence failed integrity validation') from None

@router.get('/references/{reference_id}')
def detail(reference_id:str,projection:Literal["raw","regions","regions_v1","regions_v2","regions_v5","regions_v6"]="raw"):
    reg=registry();b=baseline(reg,reference_id)
    try:
        result=baseline_result(reg,b);reviews=reg.read('observation_reviews');latest=latest_reviews(reviews)
        from ideogen_pipeline.video_intelligence.reference_style import reference_style_blueprint
        validated=validated_view(b,result,reviews,reg)
        observations=predictions(result)
        if projection in {'regions','regions_v1','regions_v2','regions_v5','regions_v6'}:
            observations=fused_predictions(result,reg,version='v1' if projection=='regions_v1' else 'v2' if projection=='regions_v2' else 'motion_sound' if projection=='regions_v5' else 'canonical' if projection=='regions_v6' else 'canonical_1_1')
        from ideogen_pipeline.reverse_edit.motion_sound_v1 import VERSION as ms_version,MOTION_VERSION,AUDIO_VERSION
        from ideogen_pipeline.reverse_edit.human_timeline_calibration_v1 import VERSION as canonical_version
        return {'enrichment_versions':[canonical_version,ms_version,MOTION_VERSION,AUDIO_VERSION] if projection=='regions' else [],'projection_version':PROJECTION_VERSIONS[projection],'baseline':b,'observations':[{**r,'review':latest.get((b['baseline_id'],r['observation_id']))} for r in observations],
                'raw_observation_count':len(predictions(result)),
                'layout_timeline':[{'observation_id':o['observation_id'],**{k:o['prediction'].get(k) for k in ('start_ms','end_ms','layout_state')}} for o in observations if o['modality']=='Layout' or o['prediction'].get('layout_state')=='END_CARD'] if projection=='regions' else [],
                'event_schema_versions':['canonical_editing_timeline_v1','motion_event_v1','sound_design_event_v1','editorial_beat_v1'] if projection=='regions' else [],
                'validated':validated,'style_blueprint':reference_style_blueprint(b,result,validated)}
    except (OSError,ValueError,KeyError):raise HTTPException(409,'Frozen calibration evidence failed integrity validation') from None

class ReviewInput(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    baseline_id:str=Field(max_length=100)
    observation_id:str=Field(max_length=250)
    prediction_sha256:str=Field(pattern='^[a-f0-9]{64}$')
    human_verdict:Literal['CORRECT','INCORRECT','PARTIAL','UNVERIFIABLE']
    reviewer:str=Field(min_length=1,max_length=120)
    corrected_label:str|None=Field(None,max_length=120)
    corrected_start_ms:int|None=Field(None,ge=0,strict=True)
    corrected_end_ms:int|None=Field(None,ge=0,strict=True)
    notes:str=Field('',max_length=2000)
    false_positive_cause:str|None=Field(None,max_length=100)

@router.post('/references/{reference_id}/reviews',status_code=201)
def review(reference_id:str,body:ReviewInput):
    reg=registry();b=baseline(reg,reference_id)
    if body.baseline_id!=b['baseline_id']:raise HTTPException(409,'Frozen baseline changed; reload before reviewing')
    try:
        observation=next((r for r in reviewable_predictions(baseline_result(reg,b),reg) if r['observation_id']==body.observation_id),None)
        if not observation or observation['prediction_sha256']!=body.prediction_sha256:raise ValueError('Prediction hash mismatch; reload before reviewing')
        saved=submit_review(reg,b,**body.model_dump(exclude={'baseline_id','prediction_sha256'}))
    except (OSError,ValueError,KeyError):raise HTTPException(422,'Review not saved: check prediction, reviewer and corrected boundaries') from None
    try:
        projection=report(reg)
        persist_profiles(reg,[p for p in projection['profiles'] if p['population']==b['population']],review_ids=projection['review_snapshot_ids'])
        saved['profile_persistence']='SAVED'
    except (OSError,ValueError,KeyError):
        saved['profile_persistence']='PENDING; review is durable and profile can be rebuilt'
    return saved

@router.get('/references/{reference_id}/media')
def media(reference_id:str):
    reg=registry();b=baseline(reg,reference_id);ref=b['media'];path=reg.root/'objects'/ref['sha256'][:2]/ref['sha256']
    if not path.is_file():raise HTTPException(404,'Frozen reference media is unavailable')
    # Immutable CAS identity is fixed by the baseline; never accept remote/local paths from requests.
    return FileResponse(path,media_type='video/mp4')
