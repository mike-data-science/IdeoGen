"""Evaluator-only frozen truth join. Never called by candidate generation."""
from collections import Counter
from datetime import datetime,timezone
import gzip,json
from pathlib import Path
import numpy as np
from .retrieval_benchmark_v1 import sha
from .retrieval_truth_bridge_v1 import load as load_truth
from .orb_source_retrieval_v1 import OUT,ROOT,read,verify_seal,seal_value,write_new,check_inputs


def rate(n,d):return n/d if d else None

def score_rows(rows,truth):
    tm={r['query_id']:r for r in truth};eligible=[];point_errors=[];point_rows=[]
    for r in rows:
        t=tm[r['query_id']]
        if t['eligible_metrics']['source_video_recall']:
            ids=[c['candidate_source_id'] for c in r['ranked_sources']]
            rank=ids.index(t['source_video_id'])+1 if t['source_video_id'] in ids else None
            eligible.append({'rank':rank,'supported':r['state']=='CANDIDATES','top_correct':rank==1})
        if t['eligible_metrics']['timestamp_error'] and t['truth_level']=='T4_FRAME_OR_REGION_EXACT':
            # Highest retrieval score in the correct video, never nearest timestamp to truth.
            c=next((c for c in r['ranked_sources'] if c['candidate_source_id']==t['source_video_id']),None)
            err=abs(c['candidate_timestamp_ms']-t['exact_source_timestamp_ms']) if c else None
            if err is not None:point_errors.append(err)
            point_rows.append({'query_id':r['query_id'],'error_ms':err,'retrieved_source_timestamp_ms':c['candidate_timestamp_ms'] if c else None})
    den=len(eligible);video={'denominator':den,**{'recall_at_'+str(k):rate(sum(x['rank'] is not None and x['rank']<=k for x in eligible),den) for k in [1,3,5,10]},
        'MRR':rate(sum(1/x['rank'] if x['rank'] else 0 for x in eligible),den),
        'support_gated_top1_recall':rate(sum(x['top_correct'] and x['supported'] for x in eligible),den),
        'wrong_video_supported_top1_rate':rate(sum(not x['top_correct'] and x['supported'] for x in eligible),den)}
    return {'query_count':len(rows),'video_recall':video,'no_candidate_rate':rate(sum(r['state']=='NO_RELIABLE_CANDIDATE' for r in rows),len(rows)),
        'point_diagnostic':{'name':'POINT LOCALIZATION DIAGNOSTIC','eligible':len(point_rows),'retrieved_correct_video':len(point_errors),
            'median_error_ms':float(np.median(point_errors)) if point_errors else None,'p75_error_ms':float(np.percentile(point_errors,75)) if point_errors else None,
            'p90_error_ms':float(np.percentile(point_errors,90)) if point_errors else None,'source_window_recall':None},'point_rows':point_rows}


def evaluate(output=OUT):
    output=Path(output);protocol=check_inputs(output);manifest=verify_seal(read(output/'prediction_manifest.json'))
    for name,h in manifest['files'].items():
        if sha(output/name)!=h:raise ValueError('Prediction bytes changed before truth join')
    # Both mode seals must exist and verify before any private truth access.
    predictions={mode:verify_seal(read(output/('predictions_'+mode.lower()+'.json'))) for mode in ['NO_PRIOR','RECORDED_PRIOR']}
    if manifest['protocol_sha256']!=protocol['seal_sha256']:raise ValueError('Prediction protocol mismatch')
    for pred in predictions.values():
        if pred['protocol_sha256']!=protocol['seal_sha256'] or sha(output/pred['score_log']['path'])!=pred['score_log']['sha256']:raise ValueError('Prediction/log integrity mismatch')
    truth_manifest=ROOT/'artifacts/visual_retrieval_truth_v1/truth_manifest.json'
    if sha(truth_manifest)!=protocol['truth_manifest_sha256']:raise ValueError('Pinned truth manifest changed')
    truth_accessed_at=datetime.now(timezone.utc).isoformat()
    if manifest['sealed_at']>=truth_accessed_at:raise ValueError('Prediction seal must predate truth access')
    truth=load_truth();tm={r['query_id']:r for r in truth['records']};queries=read(output/'query_manifest.json')['queries'];qm={q['query_id']:q for q in queries}
    reports={};failures=[];ablation={};points={}
    for mode,pred in predictions.items():
        rows=pred['rows']
        if len(rows)!=80 or len({r['query_id'] for r in rows})!=80 or set(tm)!={r['query_id'] for r in rows}:raise ValueError('Predictions must match all 80 frozen targets')
        subsets={'ALL':rows,**{s:[r for r in rows if tm[r['query_id']]['split']==s] for s in ['DEVELOPMENT','HOLDOUT']}}
        reports[mode]={s:score_rows(rs,truth['records']) for s,rs in subsets.items()}
        correct=wrong=survived_correct=survived_wrong=total=survived=0;inserted={'queries':0,'supported_candidate':0,'supported_original_source':0,'verified_original_source':0};unknown={'queries':0,'supported_candidate':0}
        source_outcomes=[]
        for r in rows:
            t=tm[r['query_id']];flags=[];top=r['ranked_sources'][0] if r['ranked_sources'] else None
            if r['query_descriptor_count']<2:flags.append('NO_DESCRIPTORS')
            if t['eligible_metrics']['source_video_recall'] and top and top['candidate_source_id']!=t['source_video_id']:flags.append('WRONG_SOURCE')
            if r['state']=='NO_RELIABLE_CANDIDATE':flags.append('LOW_TENTATIVE_SUPPORT')
            if t['region_relation']=='inserted':
                flags.append('INSERTED_REGION');inserted['queries']+=1;inserted['supported_candidate']+=r['state']=='CANDIDATES'
                original=qm[r['query_id']]['recorded_candidate_source_id']
                inserted['supported_original_source']+=bool(top and top['candidate_source_id']==original and r['state']=='CANDIDATES')
                inserted['verified_original_source']+=any(v['accepted'] and v['candidate_source_id']==original for v in r['verification'])
            if t['region_relation']=='unknown':unknown['queries']+=1;unknown['supported_candidate']+=r['state']=='CANDIDATES'
            if t['region_relation']=='transformed':flags.append('SOURCE_TRANSFORMED')
            if t['eligible_metrics']['timestamp_error']:
                c=next((v for v in r['ranked_sources'] if v['candidate_source_id']==t['source_video_id']),None)
                if c and c['candidate_timestamp_ms']!=t['exact_source_timestamp_ms']:
                    flags.append('NOMINAL_POINT_DIFFERENCE')
                    if abs(c['candidate_timestamp_ms']-t['exact_source_timestamp_ms'])>protocol['config']['global_step_ms']:flags.append('CORRECT_SOURCE_WRONG_TIME')
            for v in r['verification']:
                total+=1;survived+=v['accepted']
                if t['eligible_metrics']['source_video_recall']:
                    same=v['candidate_source_id']==t['source_video_id'];correct+=same;wrong+=not same
                    survived_correct+=same and v['accepted'];survived_wrong+=(not same) and v['accepted']
            source_outcomes.append({'query_id':r['query_id'],'source_video_recovered_after_verifier':any(v['accepted'] and v['candidate_source_id']==t['source_video_id'] for v in r['verification']) if t['eligible_metrics']['source_video_recall'] else None})
            if flags:failures.append({'query_id':r['query_id'],'split':t['split'],'mode':mode,'flags':flags,
                'rule':'Texture/branding/crop/ambiguity causes remain UNKNOWN without independent evidence; source transform is context, not proved cause.'})
        ablation[mode]={'frame_candidates_verified':total,'accepted':survived,'candidate_survival_rate':rate(survived,total),
            'correct_video_candidates':correct,'correct_video_candidates_survived':survived_correct,'correct_video_survival_rate':rate(survived_correct,correct),
            'incorrect_video_candidates':wrong,'incorrect_video_candidates_rejected':wrong-survived_wrong,'incorrect_video_rejection_rate':rate(wrong-survived_wrong,wrong),
            'post_verifier_video_recovery':{s:rate(sum(x['source_video_recovered_after_verifier'] is True for x in source_outcomes if s=='ALL' or tm[x['query_id']]['split']==s),sum(x['source_video_recovered_after_verifier'] is not None for x in source_outcomes if s=='ALL' or tm[x['query_id']]['split']==s)) for s in subsets},
            'limit':'Correct means source VIDEO identity only, not correct frame/window or whole-region provenance. Existing gate not changed; only top 10 frame hits verified.'}
        reports[mode]['negative_behavior']={'inserted':inserted,'unknown':unknown,'rule':'A supported retrieval candidate is not a source claim. Inserted labels negate the recorded original source, not every distractor video. Other-source insertion correctness is UNKNOWN.'}
        points[mode]={s:reports[mode][s].pop('point_rows') for s in subsets}
        write_new(output/('metrics_'+mode.lower()+'.json'),{**reports[mode],'evaluated_at':truth_accessed_at,'truth_manifest_sha256':protocol['truth_manifest_sha256']})
    sampling_diagnostic={}
    for mode,pred in predictions.items():
        nearest={}
        with gzip.open(output/pred['score_log']['path'],'rt') as log:
            for line in log:
                c=json.loads(line);t=tm[c['query_id']]
                if not t['eligible_metrics']['timestamp_error'] or c['candidate_source_id']!=t['source_video_id']:continue
                gap=abs(c['candidate_timestamp_ms']-t['exact_source_timestamp_ms'])
                if c['query_id'] not in nearest or gap<nearest[c['query_id']]['nearest_sample_gap_ms']:
                    nearest[c['query_id']]={'query_id':c['query_id'],'nearest_sample_gap_ms':gap,'nearest_sample_tentative_score':c['score'],'nearest_sample_good_matches':c['good_match_count']}
        gaps=[v['nearest_sample_gap_ms'] for v in nearest.values()]
        sampling_diagnostic[mode]={'oracle_diagnostic_only':True,'never_used_for_prediction':True,'median_nearest_searched_gap_ms':float(np.median(gaps)) if gaps else None,'rows':list(nearest.values())}
    write_new(output/'ransac_ablation.json',ablation);write_new(output/'point_diagnostics.json',{'name':'POINT LOCALIZATION DIAGNOSTIC','modes':points,'sampling_availability_after_seal':sampling_diagnostic,'T2_excluded':True,'source_window_recall':None})
    write_new(output/'failure_analysis.json',{'cases':failures,'counts':dict(Counter(f for c in failures for f in c['flags'])),'wrong_time_diagnostic_threshold_ms':protocol['config']['global_step_ms'],'threshold_semantics':'More than one global sampling step from confirmed nominal point; diagnostic only, not a verified source window/tolerance.','unsupported_root_causes':'GRAPHIC_OVERLAY_DOMINATES, LOW_TEXTURE, REPETITIVE_TEXTURE, CROP_TOO_SMALL remain UNKNOWN unless independently inspected; no automatic semantic diagnosis.'})
    write_new(output/'sealed_evaluation.json',seal_value({'schema_version':'orb_source_retrieval_evaluation_v1','prediction_manifest_sha256':sha(output/'prediction_manifest.json'),
        'prediction_sealed_at':manifest['sealed_at'],'truth_accessed_at':truth_accessed_at,'truth_manifest_sha256':protocol['truth_manifest_sha256'],
        'files':{n:sha(output/n) for n in ['metrics_no_prior.json','metrics_recorded_prior.json','ransac_ablation.json','point_diagnostics.json','failure_analysis.json']},
        'evaluator_code_sha256':sha(Path(__file__)),'holdout_truth_may_be_displayed_after_this_evaluation':True,'promotion':False}))
    return reports
