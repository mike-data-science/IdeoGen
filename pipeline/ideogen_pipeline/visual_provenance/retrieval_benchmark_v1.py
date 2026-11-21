"""Experimental retrieval boundaries. No model imports, inference or production callers."""
import hashlib
import json
import math
from pathlib import Path

VERSION = 'visual_source_retrieval_candidate_v1'
QUERY_TYPES = ('FULL_FRAME','TOP_REGION','BOTTOM_REGION','LEFT_REGION','RIGHT_REGION','CUSTOM_REGION','SHOT_KEYFRAME','TEMPORAL_WINDOW')
MASK_POLICIES = ('NONE','CURRENT','ERODED','EXPANDED','HUMAN_TRUTH_MASK')
CONDITIONS = ('EXACT_SOURCE_VISUAL','CROPPED_SOURCE','RESIZED_SOURCE','REFRAMED_SOURCE','CAPTION_OVERLAID_SOURCE','LOGO_OVERLAID_SOURCE','SPLIT_SCREEN_SOURCE','SOURCE_AND_INSERT','INSERTED_ONLY','UNKNOWN')
COMPATIBILITY = ('EXACT_SOURCE_AVAILABLE','SOURCE_WINDOW_AVAILABLE','SOURCE_VIDEO_ONLY','UNRELATED_SOURCE','NO_GROUND_TRUTH')
FIELDS = ('schema_version','query_id','query_frame_id','query_timestamp_ms','query_region','query_mask_policy','query_representation','candidate_source_id','candidate_frame_id','candidate_timestamp_ms','candidate_window_ms','retrieval_method','representation_name','representation_version','distance_or_similarity','rank','source_family','source_duration_ms','preverification_status','provenance')


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def integer(value,name,minimum=0):
    if isinstance(value,bool) or not isinstance(value,int) or value<minimum:raise ValueError('Invalid '+name)
    return value


def text(value,name):
    if not isinstance(value,str) or not value.strip():raise ValueError('Missing '+name)


def hash_value(value):
    if not isinstance(value,str) or len(value)!=64 or any(c not in '0123456789abcdef' for c in value):raise ValueError('Invalid SHA-256')


def validate_mask_policy(value,oracle_diagnostic=False):
    if value not in MASK_POLICIES:raise ValueError('Unknown mask policy')
    if value=='HUMAN_TRUTH_MASK' and not oracle_diagnostic:raise ValueError('Human truth mask is oracle diagnostic only; never a production candidate')
    return value


def validate_candidate(row):
    if set(row)!=set(FIELDS) or row.get('schema_version')!=VERSION:raise ValueError('Retrieval contract fields/version differ; verification belongs in a separate record')
    for field in ('query_id','query_frame_id','query_representation','candidate_source_id','candidate_frame_id','retrieval_method','representation_name'):
        text(row[field],field)
    region=row['query_region'];bbox=region.get('bbox')
    if region.get('type') not in QUERY_TYPES or not isinstance(bbox,list) or len(bbox)!=4:raise ValueError('Explicit target type and normalized bbox required')
    if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in bbox):raise ValueError('Invalid region')
    x,y,w,h=bbox
    if min(x,y)<0 or min(w,h)<=0 or x+w>1.000001 or y+h>1.000001:raise ValueError('Region outside frame')
    for field in ('query_timestamp_ms','candidate_timestamp_ms'):
        integer(row[field],field)
    integer(row['rank'],'rank',1)
    duration=row['source_duration_ms'];window=row['candidate_window_ms']
    if duration is not None:
        integer(duration,'duration',1)
        if row['candidate_timestamp_ms']>=duration:raise ValueError('Candidate timestamp outside source')
    if window is not None:
        if not isinstance(window,list) or len(window)!=2:raise ValueError('Invalid candidate window')
        start,end=[integer(v,'window') for v in window]
        if end<=start or not start<=row['candidate_timestamp_ms']<end or duration is not None and end>duration:raise ValueError('Candidate window inconsistent')
    if row['preverification_status']!='NOT_VERIFIED':raise ValueError('Retrieval is not a verified match')
    score=row['distance_or_similarity']
    if set(score)!={'metric','value','higher_is_better'} or not isinstance(score['higher_is_better'],bool):raise ValueError('Explicit score meaning/direction required')
    text(score['metric'],'score metric')
    if score['metric'] not in {'ratio_test_match_count','hamming_distance','phash_hamming','cosine_similarity','inner_product','squared_l2_distance','hybrid_rank_score'}:
        raise ValueError('Unsupported retrieval metric; geometric inlier/verification scores are separate')
    if score['value'] is not None and (isinstance(score['value'],bool) or not isinstance(score['value'],(int,float)) or not math.isfinite(score['value'])):raise ValueError('Invalid retrieval score')
    provenance=row['provenance']
    if set(provenance)!={'artifact_hashes','source_artifact_ids','model_version','code_version','config_hash','oracle_diagnostic'}:raise ValueError('Explicit retrieval provenance required')
    if not isinstance(provenance['oracle_diagnostic'],bool):raise ValueError('Explicit oracle flag required')
    if not isinstance(provenance['artifact_hashes'],dict) or not isinstance(provenance['source_artifact_ids'],list):raise ValueError('Invalid artifact references')
    for value in provenance['artifact_hashes'].values():hash_value(value)
    for value in provenance['source_artifact_ids']:text(value,'source artifact')
    hash_value(provenance['config_hash']);validate_mask_policy(row['query_mask_policy'],provenance['oracle_diagnostic'])
    # Null explicitly means UNKNOWN; never infer a revision or family from the normal pipeline.
    for value in [row['representation_version'],row['source_family'],provenance['model_version'],provenance['code_version']]:
        if value is not None:text(value,'recorded identity')
    return row


def validate_verification(row):
    if set(row)!={'candidate_id','outcome','evidence_refs'} or row['outcome'] not in {'VERIFIED','REJECTED','ABSTAIN','INSUFFICIENT_GEOMETRY'}:raise ValueError('Invalid separate verification contract')
    text(row['candidate_id'],'retrieval candidate identity')
    if not isinstance(row['evidence_refs'],list):raise ValueError('Evidence references required')
    for ref in row['evidence_refs']:text(ref,'verification evidence')
    if row['outcome']=='VERIFIED' and not row['evidence_refs']:raise ValueError('VERIFIED requires recorded evidence; score alone is not proof')
    return row


def eligible_for(sample,metric):
    state=sample['truth_compatibility']
    if state not in COMPATIBILITY:raise ValueError('Unknown dataset compatibility')
    if not sample.get('truth_frozen'):return False
    if metric=='source_video_recall':return state in {'EXACT_SOURCE_AVAILABLE','SOURCE_WINDOW_AVAILABLE','SOURCE_VIDEO_ONLY'}
    if metric in {'source_window_recall','region_source_recall'}:return state in {'EXACT_SOURCE_AVAILABLE','SOURCE_WINDOW_AVAILABLE'}
    if metric=='timestamp_error':return state=='EXACT_SOURCE_AVAILABLE'
    if metric=='false_source_candidate_rate':return state=='UNRELATED_SOURCE'
    raise ValueError('Unsupported metric compatibility rule')


def candidate_pool(sources,hard_negative_ids):
    ids=[s['source_id'] for s in sources]
    if len(ids)!=len(set(ids)):raise ValueError('Duplicate source IDs')
    if not set(hard_negative_ids)<=set(ids):raise ValueError('Hard negatives must remain in the candidate pool')
    return sorted(ids)


def sampling_times(duration_ms,config,recorded=None):
    integer(duration_ms,'duration',1);integer(config['max_samples'],'max samples',1)
    strategy=config['strategy']
    if strategy=='UNIFORM':
        integer(config['step_ms'],'step',1)
        if (duration_ms-1)//config['step_ms']+1>config['max_samples']:raise ValueError('Sampling exceeds frozen budget')
        values=range(0,duration_ms,config['step_ms'])
    elif strategy in {'SHOT_KEYFRAME','SCENE_BOUNDARY'}:
        if recorded is None:raise ValueError('Recorded boundary artifact required; no detector execution')
        hash_value(config.get('evidence_sha256'));values=recorded
    elif strategy=='ADAPTIVE_PRIOR':
        if recorded is None:raise ValueError('Pre-review source priors required, never human timestamps')
        hash_value(config.get('evidence_sha256'))
        values=[max(0,min(duration_ms-1,integer(t,'prior timestamp')+integer_offset)) for t in recorded for integer_offset in config['offsets_ms']]
    else:raise ValueError('Unknown sampling strategy')
    values=sorted(set(integer(v,'sample time') for v in values))
    if any(t>=duration_ms for t in values) or len(values)>config['max_samples']:raise ValueError('Sampling outside frozen budget/duration')
    return values


def seal_protocol(value):
    if 'protocol_sha256' in value:raise ValueError('Already sealed; create a new version instead of resealing')
    return {**value,'protocol_sha256':digest(value)}


def verify_protocol(value):
    if value.get('protocol_sha256')!=digest({k:v for k,v in value.items() if k!='protocol_sha256'}):raise ValueError('Frozen protocol hash mismatch')
    return value['protocol_sha256']


class UnavailableEmbeddingError(RuntimeError):pass


class VisualEmbeddingProvider:
    name='UNSPECIFIED'
    def embed_frame(self,frame):raise UnavailableEmbeddingError(self.name+' retrieval adapter unavailable; no weights are loaded or downloaded')
    def embed_batch(self,frames):raise UnavailableEmbeddingError(self.name+' retrieval adapter unavailable; no weights are loaded or downloaded')
    def model_info(self):return {'name':self.name,'version':None,'available':False,'benchmark_status':'NOT_BENCHMARKED','downloads_allowed':False}
    def preprocess_info(self):return {'input':'RGB edited region','normalization':None,'resize':None,'state':'Pin checkpoint/preprocessing before execution'}


class SSCDProvider(VisualEmbeddingProvider):name='SSCD'
class DINOv2Provider(VisualEmbeddingProvider):name='DINOv2'
class CLIPProvider(VisualEmbeddingProvider):name='CLIP'


def decision(evidence):
    base={'decision':'INSUFFICIENT_EVIDENCE','production_replacement':False,'masking_decision':'INSUFFICIENT_EVIDENCE'}
    if not evidence or not evidence.get('executed'):
        return {**base,'reason':'No sealed retrieval benchmark executed; performance UNKNOWN'}
    required=('truth_frozen','protocol_verified','independent_holdout','verification_quality_supported','false_source_safety_supported','runtime_feasible')
    if not all(evidence.get(k) is True for k in required) or evidence.get('source_families',0)<2:
        return {**base,'reason':'Frozen truth, independent holdout, verification safety and resource feasibility all required'}
    if evidence.get('false_source_claims')!=0 or evidence.get('verification_noninferior') is not True:
        return {**base,'reason':'False-source safety or verified precision is not supported'}
    improved=evidence.get('retrieval_improved_by_family')
    if not isinstance(improved,dict) or len(improved)<2 or not all(v is True for v in improved.values()):
        outcome='ORB_BASELINE_SUFFICIENT' if evidence.get('orb_meets_preregistered_target') is True else 'INSUFFICIENT_EVIDENCE'
    else:outcome='HYBRID_RETRIEVAL_JUSTIFIED' if evidence.get('hybrid_gain') is True else 'EMBEDDING_RETRIEVAL_JUSTIFIED'
    mask='MASKING_USEFUL' if evidence.get('masking_safe_noninferior') is True and evidence.get('masking_retrieval_gain') is True else 'MASKING_NOT_USEFUL' if evidence.get('masking_paired_test_supported') is True and evidence.get('masking_retrieval_gain') is False else 'INSUFFICIENT_EVIDENCE'
    return {**base,'decision':outcome,'masking_decision':mask,'reason':'Research recommendation only; never production promotion or proof of all pixels'}
