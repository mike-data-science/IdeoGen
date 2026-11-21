"""Conservative independent query classification; human labels are never inputs."""
import time
from ..reverse_edit.visual_alignment import describe_frame
from .fingerprint import signature,distance
from .retrieval import candidates,phash_rank
from .local_verify import tentative,verify
from .schema import event,SOURCE_CLASSES,POLICY

METHODS=['A_prior_phash','B_prior_orb','C_prior_orb_ransac','A_no_prior_phash','B_no_prior_orb','C_no_prior_orb_ransac','prior_only']


def classify(frame,index,*,edited_media_id,timestamp_ms,region_name,bbox,expected_source_ms,method,insertion_proof=None):
    start=time.perf_counter();rows=candidates(index,expected_source_ms,use_prior='no_prior' not in method)
    query=signature(frame);retrieval_at=time.perf_counter();ranked=[];feature=None
    if method.startswith('A_'):
        ranked=[(1-d/64,row,None) for d,row in phash_rank(query,rows)]
    elif method!='prior_only':
        feature=describe_frame(frame,timestamp_ms)
        for row in rows:
            matches=tentative(feature,row['features']);ranked.append((len(matches),row,matches))
        ranked.sort(key=lambda r:(-r[0],r[1]['timestamp_ms']))
    retrieval_ms=(time.perf_counter()-retrieval_at)*1000;verification_at=time.perf_counter();classification='UNKNOWN';best=ranked[0] if ranked else None;verification={};attempts=[]
    for score,row,matches in ranked[:POLICY['top_k']]:
        exact=any(query['shape']==v['shape'] and query['pixel_sha256']==v['pixel_sha256'] for v in row['views'].values())
        if exact and query['texture']>=POLICY['min_texture']:
            classification='EXACT_SOURCE';best=(score,row,matches);verification={'method':'exact_decoded_pixel_hash','confidence':None};break
        if method.startswith('A_'):
            if query['texture']>=POLICY['min_texture'] and min(distance(query,v) for v in row['views'].values())<=POLICY['phash_distance']:
                classification='PROBABLE_SOURCE';best=(score,row,matches);verification={'method':'perceptual_hash_only','confidence':None};break
        elif method.startswith('B_'):
            if len(matches)>=POLICY['orb_min_matches'] and query['texture']>=POLICY['min_texture']:
                classification='PROBABLE_SOURCE';best=(score,row,matches);verification={'method':'ORB_tentative_only','keypoint_matches':len(matches),'confidence':None};break
        elif method.startswith('C_'):
            result=verify(feature,row['features'],matches,frame.shape);attempts.append({'source_timestamp_ms':row['timestamp_ms'],**result})
            if result['accepted']:
                classification='TRANSFORMED_SOURCE';best=(score,row,matches);verification=result;break
    if not verification and attempts:verification=attempts[0]
    if classification=='UNKNOWN' and insertion_proof and insertion_proof.get('verified') and insertion_proof.get('evidence_refs'):
        classification='INSERTED_VISUAL'
    verification_ms=(time.perf_counter()-verification_at)*1000
    row=event(edited_media_id=edited_media_id,edited_timestamp_ms=timestamp_ms,region={'name':region_name,'bbox':bbox},
              candidate_source={'source_id':index.identity['source_id'] if index else None,'source_timestamp_ms':best[1]['timestamp_ms'] if best else None,'retrieval_method':method,'retrieval_score':best[0] if best else None},
              verification={'method':None,'keypoint_matches':None,'inliers':None,'inlier_ratio':None,'transform_type':None,'reprojection_error':None,'crop_overlap':None,'confidence':None,**verification},
              provenance={'classification':classification,'confidence':None,'evidence_strength':'PIXEL_IDENTITY' if classification=='EXACT_SOURCE' else 'GEOMETRIC_CORRESPONDENCE' if classification=='TRANSFORMED_SOURCE' else 'TENTATIVE' if classification=='PROBABLE_SOURCE' else 'INDEPENDENT_INSERTION_PROOF' if classification=='INSERTED_VISUAL' else 'INSUFFICIENT'},
              independent_insertion_proof=insertion_proof if classification=='INSERTED_VISUAL' else None,
              uncertainty=['Search covers a bounded sampled index, not the complete source.','Similarity/geometry scores are not calibrated probabilities.','Geometric support applies to recorded inlier region, not unexplained pixels.'],
              evidence_refs=[index.index_id] if index else [],expected_source_timestamp_ms=expected_source_ms,
              diagnostics={'candidate_count':len(rows),'verification_attempts':attempts,'prior_used':'no_prior' not in method,'visual_result_does_not_change_global_match':True})
    row['diagnostics']['retrieval_top_k']=[{'source_timestamp_ms':r['timestamp_ms'],'score':score} for score,r,_ in ranked[:POLICY['top_k']]]
    return {**row,'runtime':{'retrieval_ms':retrieval_ms,'verification_ms':verification_ms,'query_ms':(time.perf_counter()-start)*1000}}


def summarize_frame(rows,*,split_orientation=None):
    by_name={r['region']['name']:r['provenance']['classification'] for r in rows}
    panels=['top','bottom'] if split_orientation=='TOP_BOTTOM_SPLIT' else ['left','right'] if split_orientation=='LEFT_RIGHT_SPLIT' else []
    if panels and all(by_name.get(n) in SOURCE_CLASSES for n in panels):return {'classification':'SOURCE_NATIVE_LAYOUT','insertion_verified':False}
    if panels and any(by_name.get(n) in SOURCE_CLASSES for n in panels) and any(by_name.get(n) not in SOURCE_CLASSES for n in panels):
        return {'classification':'MIXED_SOURCE_AND_INSERT','insertion_verified':any(by_name.get(n)=='INSERTED_VISUAL' for n in panels),'uncertainty':['Unattributed panel can remain UNKNOWN; mixed summary is not proof of external insertion.']}
    if panels:return {'classification':'UNKNOWN','insertion_verified':False}
    return {'classification':by_name.get('canvas','UNKNOWN'),'insertion_verified':by_name.get('canvas')=='INSERTED_VISUAL'}
