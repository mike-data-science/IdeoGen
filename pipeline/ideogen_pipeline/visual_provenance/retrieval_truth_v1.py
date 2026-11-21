"""Evaluation-only truth rules. No retrieval, media decoding, models or review writes."""
from .retrieval_benchmark_v1 import digest,hash_value,integer

VERSION='visual_retrieval_truth_v1'
LEVELS=('T0_NO_TRUTH','T1_SOURCE_VIDEO_ONLY','T2_SOURCE_WINDOW_APPROXIMATE','T3_SOURCE_WINDOW_VERIFIED','T4_FRAME_OR_REGION_EXACT')
METRICS=('source_video_recall','source_window_recall','timestamp_error','region_source_recall')
RELATIONS={'EXACT_SOURCE':'exact','TRANSFORMED_SOURCE':'transformed','MIXED_SOURCE_AND_INSERT':'mixed','INSERTED':'inserted','UNKNOWN':'unknown'}


def truth_hash(row):return digest({k:v for k,v in row.items() if k!='truth_id'})


def leakage(candidates,truth,independent):
    overlap=[{'candidate_path':a['path'],'truth_path':b['path'],'sha256':a['sha256']} for a in candidates for b in truth
             if a['path']==b['path'] or a['sha256']==b['sha256']]
    status='SHARED_SIGNAL' if overlap and independent else 'SELF_REFERENTIAL' if overlap else 'INDEPENDENT' if independent else 'UNKNOWN'
    return {'status':status,'overlap':overlap,'candidate_artifacts':candidates,'truth_artifacts':truth,
            'rule':'Shared machine evidence requires an additional explicit frozen human confirmation; a copied hash/path alone is not independent truth.'}


def build_truth(query,evidence):
    label=evidence.get('label','UNKNOWN');relation=RELATIONS.get(label,'unknown')
    source=evidence.get('source_hash')
    human=bool(evidence.get('frozen_human') and not evidence.get('legacy_semantics') and source and
               evidence.get('human_source_hash')==source)
    positive=human and relation in {'exact','transformed','mixed'} and not evidence.get('gold_excluded')
    pure=positive and relation in {'exact','transformed'}
    point=(pure and evidence.get('human_time_result')=='CORRECT' and evidence.get('raw_time_correct')=='YES' and
           isinstance(evidence.get('candidate_ms'),int) and not isinstance(evidence.get('candidate_ms'),bool) and
           evidence['candidate_ms']>=0 and evidence.get('raw_candidate_ms')==evidence['candidate_ms'])
    window=evidence.get('verified_source_window')
    verified_window=bool(pure and window and window.get('independent') is True and
                         window.get('coordinate_system')=='SOURCE' and window.get('evidence_refs'))
    approximate=evidence.get('alignment') if pure else None
    level=LEVELS[4] if point else LEVELS[3] if verified_window else LEVELS[2] if approximate else LEVELS[1] if positive else LEVELS[0]
    if evidence.get('gold_excluded'):compatibility='UNRELATED_SOURCE'
    elif verified_window:compatibility='VERIFIED_WINDOW'
    elif point:compatibility='SOURCE_COMPATIBLE'
    elif approximate:compatibility='APPROXIMATE_WINDOW'
    elif positive:compatibility='SOURCE_VIDEO_ONLY'
    elif relation=='inserted' and human:compatibility='NO_SOURCE_RELATION'
    else:compatibility='AMBIGUOUS' if source else 'NO_SOURCE_RELATION'
    start=end=None
    if verified_window:start,end=window['start_ms'],window['end_ms']
    elif approximate and not point:start,end=approximate['source_start_ms'],approximate['source_end_ms']
    eligible={'source_video_recall':bool(positive),'source_window_recall':verified_window,
              'timestamp_error':bool(point),'region_source_recall':bool(pure and (point or verified_window))}
    independent='independent' if positive and not approximate or point or verified_window else 'derived' if approximate else 'candidate_only'
    inspect=leakage(evidence.get('candidate_artifacts',[]),evidence.get('truth_artifacts',[]),bool(positive))
    flags={inspect['status']}
    if evidence.get('candidate_ms') is not None:
        flags.add('SHARED_SIGNAL' if point else 'SELF_REFERENTIAL')
    if approximate:flags.add('SHARED_SIGNAL')
    if not positive and source:flags.add('UNKNOWN')
    reasons=[]
    if evidence.get('gold_excluded'):reasons.append('Excluded by dataset-scoped Lacy compatibility gate; do not turn ASR absence into exhaustive visual-negative truth.')
    if relation=='inserted':reasons.append('Human negative applies to selected pixels against this candidate source; no positive source identity/window is asserted.')
    if relation=='mixed':reasons.append('Source-video membership refers to the known source component only; not all selected pixels.')
    if approximate:reasons.append('KEEP/MOVE interval is derived alignment evidence, shared with candidate generation; not independent visual-window truth.')
    if point:reasons.append('Human confirmed a nominated source point after reveal. This is a nominal requested-time reference, not decoded PTS or pixel equality.')
    if not verified_window:reasons.append('No independently confirmed source-coordinate interval; no +/- window is invented.')
    if not positive:reasons.append('No compatible independent positive source relation; candidates and source priors cannot create it.')
    record={
        'schema_version':VERSION,'query_id':query['query_id'],'edited_media_id':query['edited_media_id'],
        'edited_timestamp_ms':query['edited_timestamp_ms'],'edited_region':query['edited_region'],'split':query['split'],
        'truth_level':level,'source_video_id':'media:sha256:'+source if positive else None,'source_media_hash':source if positive else None,
        'source_window_start_ms':start,'source_window_end_ms':end,'exact_source_timestamp_ms':evidence['candidate_ms'] if point else None,
        'timestamp_tolerance_ms':None,'timestamp_semantics':'HUMAN_CONFIRMED_NOMINAL_REQUESTED_POINT' if point else 'UNKNOWN',
        'region_relation':relation,'evidence_basis':'human_review' if point or verified_window or positive and not approximate else 'frozen_alignment' if approximate else 'source_manifest' if source else 'other',
        'independence':independent,'confidence':evidence.get('confidence','LOW').lower(),
        'confidence_scope':'Frozen human provenance confidence only; source-time precision confidence was not collected.',
        'eligible_metrics':eligible,'compatibility':compatibility,
        'metric_independence':{m:'independent' if v else 'derived' if m=='source_window_recall' and approximate else 'unknown' for m,v in eligible.items()},
        'provenance':{'artifacts':evidence.get('truth_artifacts',[]),'review_freeze_id':evidence.get('review_freeze_id'),
                      'code_version':evidence.get('code_version'),'human_source_relation_verified':positive,'human_point_verified':bool(point),
                      'source_window_independently_verified':verified_window},
        'candidate_generating_artifacts':evidence.get('candidate_artifacts',[]),
        'leakage_flags':sorted(flags),'leakage_inspector':inspect,
        'approximate_alignment':approximate,'uncertainty':reasons,
    }
    record['truth_id']='vrt_'+truth_hash(record)
    return validate_truth(record)


def validate_truth(row):
    if row.get('schema_version')!=VERSION or row.get('truth_level') not in LEVELS:raise ValueError('Unsupported truth contract/level')
    if row.get('truth_id')!='vrt_'+truth_hash(row):raise ValueError('Truth record hash mismatch')
    integer(row['edited_timestamp_ms'],'edited timestamp')
    if row['region_relation'] not in {'exact','transformed','mixed','source_native_layout','inserted','unknown'}:raise ValueError('Invalid region relation')
    if row['confidence'] not in {'high','medium','low'} or row['independence'] not in {'independent','derived','candidate_only'}:raise ValueError('Explicit confidence/independence required')
    if set(row['eligible_metrics'])!=set(METRICS) or any(not isinstance(v,bool) for v in row['eligible_metrics'].values()):raise ValueError('Explicit metric eligibility booleans required')
    p=row['provenance'];eligible=row['eligible_metrics'];level=row['truth_level']
    if row['source_media_hash'] is not None:hash_value(row['source_media_hash'])
    if eligible['source_video_recall'] and (not p['human_source_relation_verified'] or not row['source_media_hash'] or level==LEVELS[0]):raise ValueError('Video recall needs independent positive identity')
    if eligible['source_window_recall']:
        if level not in LEVELS[3:] or not p['source_window_independently_verified']:raise ValueError('Precise window metrics need independent interval truth')
    if eligible['timestamp_error'] and (level!=LEVELS[4] or not p['human_point_verified'] or row['exact_source_timestamp_ms'] is None):raise ValueError('Timestamp metrics need verified point')
    if eligible['region_source_recall'] and (row['region_relation'] not in {'exact','transformed'} or level not in LEVELS[3:]):raise ValueError('Region metric needs a target-scoped source mapping')
    if level==LEVELS[0] and (any(eligible.values()) or row['source_video_id'] is not None):raise ValueError('T0 cannot create positive truth')
    if level==LEVELS[1] and any(eligible[m] for m in METRICS[1:]):raise ValueError('T1 is video-only')
    if level==LEVELS[2] and any(eligible[m] for m in METRICS[1:]):raise ValueError('T2 is approximate, not exact truth')
    if row['exact_source_timestamp_ms'] is not None:integer(row['exact_source_timestamp_ms'],'human-confirmed nominal point')
    if row['timestamp_tolerance_ms'] is not None:integer(row['timestamp_tolerance_ms'],'timestamp tolerance')
    start,end=row['source_window_start_ms'],row['source_window_end_ms']
    if (start is None)!=(end is None):raise ValueError('Incomplete source interval')
    if start is not None:
        integer(start,'source start');integer(end,'source end')
        if end<=start:raise ValueError('Source window must be nonempty')
    return row


def public_row(row,with_development_truth=False):
    common={k:row[k] for k in ['truth_id','query_id','edited_media_id','edited_timestamp_ms','edited_region','split']}
    common['record_sha256']=truth_hash(row)
    if row['split']=='HOLDOUT':return {**common,'state':'HOLDOUT TRUTH SEALED'}
    return {**row,'state':'DEVELOPMENT TRUTH'} if with_development_truth else {**common,'state':'DEVELOPMENT TRUTH AVAILABLE IN READ_ONLY_API'}
