"""Evaluator-only frozen truth join for bounded temporal candidates."""
from collections import Counter
from pathlib import Path
import numpy as np

from .bounded_temporal_localization_v1 import OUT,ROOT,SSCD,VARIANTS,read,check,now,write_new,verify_seal,seal_value
from .retrieval_benchmark_v1 import sha
from .retrieval_truth_bridge_v1 import load as load_truth
from ..regional_ground_truth.benchmark_v2 import verify_snapshot

THRESHOLDS_MS=(500,1000,2000,5000,15000)


def temporal_metrics(rows,truth,selection='raw_selected'):
    tm={t['query_id']:t for t in truth};eligible=[];errors=[];details=[]
    for r in rows:
        t=tm[r['query_id']]
        if not (t['truth_level']=='T4_FRAME_OR_REGION_EXACT' and t['eligible_metrics']['timestamp_error']):continue
        candidate=r.get(selection);same=r['source_id']==t['source_video_id']
        error=abs(candidate['timestamp_ms']-t['exact_source_timestamp_ms']) if candidate and same else None
        eligible.append(r)
        if error is not None:errors.append(error)
        details.append({'query_id':r['query_id'],'error_ms':error,'source_video_correct':same,'localized':candidate is not None})
    den=len(eligible)
    return {'eligible':den,'localized_correct_video':len(errors),'abstentions':sum(not d['localized'] for d in details),
        'wrong_video':sum(not d['source_video_correct'] for d in details),'coverage':len(errors)/den if den else None,
        'median_error_ms':float(np.median(errors)) if errors else None,'p75_error_ms':float(np.percentile(errors,75)) if errors else None,
        'p90_error_ms':float(np.percentile(errors,90)) if errors else None,
        'within_rates':{str(ms):sum(e<=ms for e in errors)/den if den else None for ms in THRESHOLDS_MS},
        'within_counts':{str(ms):sum(e<=ms for e in errors) for ms in THRESHOLDS_MS},'point_rows':details,
        'semantics':'Nominal T4 point diagnostics, not source-window recall or native PTS accuracy. Rates include abstentions/wrong videos as failures; quantiles use available correct-video errors with coverage explicit.'}


def geometry_diagnostics(rows,truth):
    tm={t['query_id']:t for t in truth};exact=[];near=[];changes=[];inliers=[];accepted=total=0
    for r in rows:
        t=tm[r['query_id']]
        for v in r['verification']:
            total+=1;accepted+=v['accepted']
            if v.get('inliers') is not None:inliers.append(v['inliers'])
            if t['eligible_metrics']['timestamp_error'] and t['truth_level']=='T4_FRAME_OR_REGION_EXACT' and r['source_id']==t['source_video_id']:
                gap=abs(v['timestamp_ms']-t['exact_source_timestamp_ms'])
                if gap==0:exact.append(v)
                if gap<=500:near.append(v)
        if t['eligible_metrics']['timestamp_error']:
            raw=r['raw_selected'];verified=r['verification_selected'];same=r['source_id']==t['source_video_id']
            a=abs(raw['timestamp_ms']-t['exact_source_timestamp_ms']) if raw and same else None
            b=abs(verified['timestamp_ms']-t['exact_source_timestamp_ms']) if verified and same else None
            changes.append({'query_id':r['query_id'],'raw_error_ms':a,'verified_error_ms':b})
    return {'tested_candidates':total,'accepted_candidates':accepted,'median_fit_inliers':float(np.median(inliers)) if inliers else None,
        'exact_nominal_point_candidates_tested':len(exact),'exact_nominal_point_candidates_rejected':sum(not v['accepted'] for v in exact),
        'exact_nominal_point_rejection_rate':sum(not v['accepted'] for v in exact)/len(exact) if exact else None,
        'near_500ms_candidates_tested':len(near),'near_500ms_candidates_rejected':sum(not v['accepted'] for v in near),
        'near_point_limit':'Proximity is not independently verified pixel/geometry truth. Even exact nominal points are not native PTS/pixel equality truth.',
        'timestamp_improved':sum(c['raw_error_ms'] is not None and c['verified_error_ms'] is not None and c['verified_error_ms']<c['raw_error_ms'] for c in changes),
        'timestamp_worsened':sum(c['raw_error_ms'] is not None and c['verified_error_ms'] is not None and c['verified_error_ms']>c['raw_error_ms'] for c in changes),
        'raw_within1s_but_verifier_abstained':sum(c['raw_error_ms'] is not None and c['raw_error_ms']<=1000 and c['verified_error_ms'] is None for c in changes),
        'raw_wrong_over1s_and_verifier_abstained':sum(c['raw_error_ms'] is not None and c['raw_error_ms']>1000 and c['verified_error_ms'] is None for c in changes),
        'rows':changes,'rankings_mutated':False,'rule':'Raw timestamp remains unchanged. First accepted top-ten candidate is separately evaluated; no posthoc truth-guided verification.'}


def evaluate():
    protocol=check();manifest=verify_seal(read(OUT/'prediction_manifest.json'))
    if manifest['protocol_sha256']!=protocol['seal_sha256']:raise ValueError('Prediction protocol mismatch')
    for n,h in manifest['files'].items():
        if sha(OUT/n)!=h:raise ValueError('Prediction/input seal changed: '+n)
    pred=verify_seal(read(OUT/'predictions.json'))
    if pred['protocol_sha256']!=protocol['seal_sha256'] or pred['labels_accessed'] is not False:raise ValueError('Prediction truth boundary invalid')
    if sha(ROOT/'artifacts/visual_retrieval_truth_v1/truth_manifest.json')!=protocol['truth_manifest_sha256']:raise ValueError('Truth freeze changed')
    accessed=now()
    if manifest['sealed_at']>=accessed:raise ValueError('Truth access must follow sealed predictions')
    for name,h in read(OUT/'input_audit.json')['protected_hashes'].items():
        if sha(ROOT/name)!=h:raise ValueError('Protected prior artifact changed: '+name)
    truth=load_truth()['records'];tm={t['query_id']:t for t in truth}
    human={r['item_id']:r['normalized'] for r in verify_snapshot(ROOT/'artifacts/regional_visual_provenance_v2')['records']}
    queries=read(OUT/'query_manifest.json')['queries'];qm={q['query_id']:q for q in queries}
    metrics={};failures=[];geometry={};breakdowns={}
    for variant in VARIANTS:
        rows=pred['variants'][variant]
        if len(rows)!=80 or {r['query_id'] for r in rows}!=set(tm):raise ValueError('Frozen query membership changed')
        metric={};breakdowns[variant]={}
        for split in ['ALL','DEVELOPMENT','HOLDOUT']:
            subset=[r for r in rows if split=='ALL' or tm[r['query_id']]['split']==split]
            raw=temporal_metrics(subset,truth);verified=temporal_metrics(subset,truth,'verification_selected') if variant!='PRIOR_ONLY_CONTROL' else None
            expected={'ALL':22,'DEVELOPMENT':17,'HOLDOUT':5}[split]
            if raw['eligible']!=expected:raise ValueError('Temporal metric denominator changed')
            metric[split]={'raw':raw,'verified':verified}
        metrics[variant]=metric;geometry[variant]=geometry_diagnostics(rows,truth)
        for dimension,key in [('region',lambda r:qm[r['query_id']]['query_region']['type']),('asset',lambda r:qm[r['query_id']]['title']),
                              ('composition',lambda r:human[r['query_id']]['composition']),('source_relation',lambda r:tm[r['query_id']]['region_relation'])]:
            groups={}
            for value in sorted({key(r) for r in rows}):groups[value]=temporal_metrics([r for r in rows if key(r)==value],truth)
            breakdowns[variant][dimension]=groups
        for r in rows:
            t=tm[r['query_id']];h=human[r['query_id']];flags=[];raw=r['raw_selected']
            if t['region_relation']=='inserted':flags.append('INSERTED_REGION')
            if t['region_relation']=='unknown':flags.append('UNKNOWN_TRUTH')
            if t['region_relation']=='transformed':flags.append('CROP_OR_TRANSFORM_CONTEXT')
            if t['region_relation']=='mixed' or h['composition'] in ['SPLIT_SCREEN','PICTURE_IN_PICTURE']:flags.append('SPLIT_OR_MIXED_CONTEXT')
            if not raw or not r['support_gate_passed']:flags.append('INSUFFICIENT_VISUAL_EVIDENCE' if variant!='PRIOR_ONLY_CONTROL' else 'PRIOR_UNAVAILABLE')
            if variant!='PRIOR_ONLY_CONTROL' and r['verification'] and not r['verification_selected']:flags.append('GEOMETRY_VERIFICATION_REJECTED')
            if t['eligible_metrics']['source_video_recall'] and r['source_id']!=t['source_video_id']:flags.append('WRONG_SOURCE_VIDEO')
            error=None
            if t['eligible_metrics']['timestamp_error'] and t['truth_level']=='T4_FRAME_OR_REGION_EXACT' and r['source_id']==t['source_video_id']:
                if raw:
                    error=abs(raw['timestamp_ms']-t['exact_source_timestamp_ms'])
                    if error>15000:flags.append('CORRECT_SOURCE_WRONG_TEMPORAL_INSTANCE')
                bound=r['outer_prior_bounds_ms']
                if bound and not bound[0]<=t['exact_source_timestamp_ms']<=bound[1]:flags.append('PRIOR_WINDOW_WRONG')
            if flags:failures.append({'query_id':r['query_id'],'variant':variant,'split':t['split'],'flags':flags,'error_ms':error,
                'repeated_scene_or_logo_cause':'UNKNOWN without separately inspected real evidence; crop/composition are context, not automatic root causes.'})
    candidates=[v for v in VARIANTS if v!='PRIOR_ONLY_CONTROL']
    best=min(candidates,key=lambda v:(-(metrics[v]['DEVELOPMENT']['raw']['within_rates']['1000'] or 0),metrics[v]['DEVELOPMENT']['raw']['median_error_ms'] if metrics[v]['DEVELOPMENT']['raw']['median_error_ms'] is not None else float('inf'),candidates.index(v)))
    comparison={'best_visual_by_development':best,'selection_rule':'Development within-1s rate descending, then median error ascending, then preregistered variant order. No holdout-based method selection.',
        'prior_control':metrics['PRIOR_ONLY_CONTROL'],'geometry':geometry,
        'source_video_metrics_unchanged':{m:read(SSCD/('metrics_'+m.lower()+'.json')) for m in ['NO_PRIOR','RECORDED_PRIOR']},
        'source_selection_rule':'All methods retain sealed SSCD top-1 video; no evaluator correction or global rank fusion.',
        'selection_bias':'T4 labels confirm nominated machine points; bounded prior performance must be compared with PRIOR_ONLY_CONTROL. Not independent proof of visual instance recovery.',
        'source_window_metrics':None,'promotion':False}
    write_new(OUT/'metrics.json',{'schema_version':'bounded_temporal_metrics_v1','evaluated_at':accessed,'variants':metrics,'breakdowns':breakdowns,
        'T2_excluded':True,'window_recall':None,'truth_manifest_sha256':protocol['truth_manifest_sha256']})
    write_new(OUT/'comparison.json',comparison)
    write_new(OUT/'failure_analysis.json',{'cases':failures,'counts':dict(Counter(f for r in failures for f in r['flags'])),
        'taxonomy_limits':'Repeated instance versus visually repetitive scene, blur, and logo/artwork confusion require recorded or explicitly inspected evidence. They are not fabricated from timestamp error. A query can have multiple context flags.'})
    write_new(OUT/'sealed_evaluation.json',seal_value({'prediction_manifest_sha256':sha(OUT/'prediction_manifest.json'),
        'prediction_sealed_at':manifest['sealed_at'],'truth_accessed_at':accessed,'truth_manifest_sha256':protocol['truth_manifest_sha256'],
        'files':{n:sha(OUT/n) for n in ['metrics.json','comparison.json','failure_analysis.json']},'evaluator_sha256':sha(Path(__file__)),'promotion':False}))
    return {'best_visual_by_development':best,'metrics':{v:metrics[v]['ALL']['raw'] for v in VARIANTS}}
