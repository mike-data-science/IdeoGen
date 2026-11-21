"""RegionalVisualProvenanceV1 contract; evidence strength is not probability."""
from ..run_evidence_manifest import digest

VERSION='regional_visual_provenance_v1'
SOURCE_CLASSES={'EXACT_SOURCE','TRANSFORMED_SOURCE','PROBABLE_SOURCE'}
CLASSES=SOURCE_CLASSES|{'INSERTED_VISUAL','MIXED_SOURCE_AND_INSERT','UNKNOWN'}
REGIONS={'canvas':[0,0,1,1],'top':[0,0,1,.5],'bottom':[0,.5,1,.5],'left':[0,0,.5,1],'right':[.5,0,.5,1]}
# Frozen comparative policy, not production source-match thresholds or a calibrated model.
POLICY={'phash_distance':3,'min_texture':12,'orb_min_matches':16,'ransac_min_inliers':16,'ransac_min_fraction':.6,
        'reference_axis_coverage':.18,'reference_area_coverage':.06,'source_radius_ms':750,'top_k':3,
        'observation_width_ms':250,'merge_gap_ms':500,'decode_width':512}


def event(**values):
    result={'schema_version':VERSION,'edited_media_id':None,'edited_timestamp_ms':0,'region':{},
            'candidate_source':{'source_id':None,'source_timestamp_ms':None,'retrieval_method':None,'retrieval_score':None},
            'verification':{'method':None,'keypoint_matches':None,'inliers':None,'inlier_ratio':None,'transform_type':None,'reprojection_error':None,'crop_overlap':None,'confidence':None},
            'provenance':{'classification':'UNKNOWN','confidence':None,'evidence_strength':'INSUFFICIENT'},
            'temporal_context':{'previous_consistent':None,'next_consistent':None,'interval_id':None},'uncertainty':[],'evidence_refs':[],**values}
    result['event_id']='regional_visual_'+digest(result)[:24];validate_event(result);return result


def validate_event(row):
    for key in ['event_id','edited_media_id','edited_timestamp_ms','region','candidate_source','verification','provenance','temporal_context','uncertainty','evidence_refs']:
        if key not in row:raise ValueError('Missing event field: '+key)
    if row['provenance']['classification'] not in CLASSES:raise ValueError('Unknown provenance class')
    box=row['region'].get('bbox')
    if not box or len(box)!=4 or min(box)<0 or min(box[2:])<=0 or box[0]+box[2]>1.00001 or box[1]+box[3]>1.00001:raise ValueError('Invalid normalized xywh region')
    if row['provenance']['classification']=='INSERTED_VISUAL' and not row.get('independent_insertion_proof'):raise ValueError('Failed retrieval is not insertion evidence')
