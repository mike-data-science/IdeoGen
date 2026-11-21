#!/usr/bin/env python3
"""Prepare pinned machine inputs, then run verification without opening human labels."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import time

import cv2
import numpy as np

from run_fixed_candidate_verifier_v1 import ROOT, FROZEN, read, save, sha, decode, file_version
from ideogen_pipeline.reverse_edit.visual_alignment import FrameFeatures, describe_frame
from ideogen_pipeline.visual_provenance.fingerprint import crop
from ideogen_pipeline.visual_provenance.local_verify import tentative
from ideogen_pipeline.visual_provenance import content_support_verifier_v1 as c

PREVIOUS=ROOT/'artifacts/regional_fixed_candidate_verifier_v1'
DEFAULT=ROOT/'artifacts/regional_content_support_v1'


def verify_protected(output):
    audit=read(output/'input_audit.json')
    changed=[p for p,h in audit['protected_sha256'].items() if sha(ROOT/p)!=h]
    if changed:raise ValueError('Protected evidence changed: '+repr(changed))
    return {'verified':len(audit['protected_sha256']),'changed':changed}


def overlay_projection(request,sources,config):
    """Use temporally supported RAW boxes, not untimed canonical bbox samples."""
    boxes=[];t=request['edited_timestamp_ms'];rx,ry,rw,rh=request['region']['bbox']
    for source in sources:
        if source['asset']!=request['edited_media_id']:continue
        for obs in read(ROOT/source['path']).get('observations',[]):
            if obs.get('role') not in config['overlay']['use_roles'] or not obs.get('bbox'):continue
            if not obs.get('start_ms',0)<=t<obs.get('end_ms',0):continue
            times=[int(ref[6:]) for ref in obs.get('evidence_refs',[]) if ref.startswith('frame:') and ref[6:].isdigit()]
            if not times or min(abs(x-t) for x in times)>config['overlay']['recorded_frame_tolerance_ms']:continue
            b=obs['bbox'];x,y,w,h=[b[k] for k in ['x','y','width','height']]
            low=np.maximum([x,y],[rx,ry]);high=np.minimum([x+w,y+h],[rx+rw,ry+rh])
            if min(high-low)<=0:continue
            low=(low-[rx,ry])/[rw,rh];high=(high-[rx,ry])/[rw,rh]
            pad=config['overlay']['bbox_padding'];low=np.maximum(0,low-pad);high=np.minimum(1,high+pad)
            state='KNOWN' if obs.get('verification_state') in config['overlay']['known_requires'] else 'SUSPECTED'
            boxes.append({'bbox':[*low.tolist(),*(high-low).tolist()],'state':state,
                'basis':'pre_review_recorded_'+obs['role'],'verification_state':obs.get('verification_state'),
                'evidence_ref':source['path']+'#'+str(obs.get('event_id')),'artifact_sha256':source['sha256'],
                'nearest_recorded_frame_delta_ms':min(abs(x-t) for x in times)})
    return boxes


def prepare(output):
    from ideogen_pipeline.regional_ground_truth.benchmark_v2 import verify_snapshot
    verify_snapshot(FROZEN);verify_protected(output)
    config=read(output/'preregistered_policies.json');audit=read(output/'input_audit.json')
    previous=read(PREVIOUS/'machine_inputs.json')
    requests=[]
    for request in previous['requests']:
        requests.append({**request,'recorded_overlay_boxes':overlay_projection(request,audit['recorded_overlay_sources'],config)})
    save(output/'machine_inputs.json',{'schema_version':'content_support_inputs_v1','requests':requests,
        'excluded':previous['excluded'],'source_evidence':'Exact previous candidate pairs; temporal samples never replace center candidate.',
        'previous_root':str(PREVIOUS),'labels_present':False})
    paths=[output/'machine_inputs.json',output/'preregistered_policies.json',
        *[PREVIOUS/name for name in ['worker_results.json','execution_seal.json','frame_cache_manifest.json','feature_cache_manifest.json']]]
    code=[Path(c.__file__),Path(__file__),ROOT/'scripts/run_fixed_candidate_verifier_v1.py']
    save(output/'experiment_manifest.json',{'schema_version':'regional_content_support_experiment_v1',
        'created_at':datetime.now(timezone.utc).isoformat(),'head':audit['head'],
        'pinned_inputs':{str(p.relative_to(ROOT)):sha(p) for p in paths},
        'execution_code':{str(p.relative_to(ROOT)):sha(p) for p in code},
        'targets':75,'fixed_pairs':820,'truth_version':'Frozen80 Contract v2; scoring only',
        'status':'EXPERIMENTAL','production_replacement':False,'gpu':False,'network':False,
        'fresh_holdout':False,'overlay_projection_count':sum(bool(r['recorded_overlay_boxes']) for r in requests)})
    print('Prepared',len(requests),'targets;',sum(bool(r['recorded_overlay_boxes']) for r in requests),'with temporally supported raw boxes')


def run(output):
    """Only pinned machine files and local media. Human files are not worker inputs."""
    manifest=read(output/'experiment_manifest.json')
    for p,h in {**manifest['pinned_inputs'],**manifest['execution_code']}.items():
        if sha(ROOT/p)!=h:raise ValueError('Pinned worker input/code changed: '+p)
    if (output/'sealed_predictions.json').exists():raise ValueError('Experiment already sealed')
    config=read(output/'preregistered_policies.json');inputs=read(output/'machine_inputs.json')
    previous=Path(inputs['previous_root']);raw=read(previous/'worker_results.json')['results']
    fm=read(previous/'frame_cache_manifest.json');features_manifest=read(previous/'feature_cache_manifest.json')
    if sha(previous/'worker_results.json')!=read(previous/'execution_seal.json')['worker_sha256']:
        raise ValueError('Previous prediction seal mismatch')
    requests={r['item_id']:r for r in inputs['requests']}
    if len(requests)!=len(inputs['requests']):raise ValueError('Duplicate input targets')
    cv2.setNumThreads(2)
    start=time.perf_counter();phases=Counter();images={};features={};new_frames={};failures=[];pairs=[];predictions=[]
    source_identities={};resumed_frames=0;decoded_frames=0

    def image(path,key):
        if key not in images:
            image_value=cv2.imread(str(path))
            if image_value is None:raise ValueError('Cached frame unavailable: '+str(path))
            images[key]=image_value
        return images[key]

    def neighbor_frame(request,t):
        nonlocal resumed_frames,decoded_frames
        identity=request['source_media_hash'];key=identity+':'+str(t)
        if key in fm:
            return image(previous/fm[key]['path'],key)
        if key not in images:
            if t<0:raise ValueError('Negative source neighborhood timestamp')
            if identity not in source_identities:
                recorded=next(record['source_file_identity'] for record in fm.values() if record['media_sha256_recorded']==identity)
                if file_version(request['source_path'])!=recorded:raise ValueError('Source media bounded identity changed')
                source_identities[identity]=recorded
            path=output/'neighbor_frames'/(hashlib.sha256(key.encode()).hexdigest()[:24]+'.png');path.parent.mkdir(exist_ok=True)
            if path.exists():
                if manifest.get('resume_cache',{}).get(str(path.relative_to(output)))!=sha(path):
                    raise ValueError('Unpinned existing neighbor frame')
                frame=cv2.imread(str(path))
                if frame is None:raise ValueError('Pinned resume frame unavailable')
                resumed_frames+=1
            else:
                before=time.perf_counter()
                try:frame=decode(request['source_path'],t)
                finally:phases['new_bounded_source_decode_ms']+=(time.perf_counter()-before)*1000
                if not cv2.imwrite(str(path),frame):raise ValueError('Cannot save neighbor frame')
                path.chmod(0o444);decoded_frames+=1
            new_frames[key]={'path':str(path.relative_to(output)),'sha256':sha(path),'shape':list(frame.shape),
                'source_media_hash':identity,'requested_timestamp_ms':t,'decoded_pts_ms':None}
            images[key]=frame
        return images[key]

    def query_features(request,frame_key,query):
        key=frame_key+':target:'+json.dumps(request['region']['bbox'])
        if key not in features:
            rec=features_manifest[key]
            if sha(previous/rec['path'])!=rec['sha256']:raise ValueError('Query feature hash mismatch')
            with np.load(previous/rec['path'],allow_pickle=False) as data:
                features[key]=FrameFeatures(0,data['points'],data['descriptors'] if len(data['descriptors']) else None)
        return features[key]

    def source_features(frame,identity,t,view):
        key=identity+':'+str(t)+':'+view
        if key not in features:
            if key in features_manifest:
                rec=features_manifest[key]
                if sha(previous/rec['path'])!=rec['sha256']:raise ValueError('Source feature hash mismatch')
                with np.load(previous/rec['path'],allow_pickle=False) as data:
                    features[key]=FrameFeatures(t,data['points'],data['descriptors'] if len(data['descriptors']) else None)
            else:
                before=time.perf_counter();features[key]=describe_frame(frame,t)
                phases['neighbor_feature_extraction_ms']+=(time.perf_counter()-before)*1000
        return features[key]

    for index,old_row in enumerate(raw):
        request=requests[old_row['item_id']];item_pairs=[]
        for old_index,attempt in enumerate(old_row['attempts']):
            qrec,srec=fm[attempt['query_frame_key']],fm[attempt['source_frame_key']]
            query=crop(image(previous/qrec['path'],attempt['query_frame_key']),request['region']['bbox'])
            source=crop(image(previous/srec['path'],attempt['source_frame_key']),attempt['source_bbox'])
            before=time.perf_counter()
            center=c.analyze_pair(attempt['evidence'],query.shape,source.shape,request['recorded_overlay_boxes'],config)
            phases['center_residual_support_ms']+=(time.perf_counter()-before)*1000
            neighbors={0:center};qf=query_features(request,attempt['query_frame_key'],query)
            for offset in config['temporal']['offsets_ms']:
                if offset==0:continue
                t=attempt['timestamp_ms']+offset
                try:
                    whole=neighbor_frame(request,t);view=crop(whole,attempt['source_bbox'])
                except (OSError,ValueError,cv2.error,subprocess.SubprocessError) as exc:
                    failures.append({'item_id':old_row['item_id'],'source_ms':t,'source_view':attempt['source_view'],
                        'reason':'neighbor_unavailable','error_type':type(exc).__name__});continue
                sf=source_features(view,request['source_media_hash'],t,attempt['source_view'])
                before=time.perf_counter();matches=tentative(qf,sf)
                evidence={'ratio_test_matches':len(matches),
                    'query_match_points':[qf.points[m.queryIdx].tolist() for m in matches],
                    'source_match_points':[sf.points[m.trainIdx].tolist() for m in matches]}
                neighbors[offset]=c.analyze_pair(evidence,query.shape,view.shape,request['recorded_overlay_boxes'],config)
                phases['neighbor_matching_and_support_ms']+=(time.perf_counter()-before)*1000
            temporal=c.temporal_consistency(center,neighbors,config)
            decisions=c.decisions(center,attempt['evidence']['current_gate']['accepted'],temporal,config)
            pair_id='content_pair_'+hashlib.sha256((old_row['item_id']+':'+str(old_index)).encode()).hexdigest()[:20]
            pair={'pair_id':pair_id,'item_id':old_row['item_id'],'previous_attempt_index':old_index,
                'timestamp_ms':attempt['timestamp_ms'],'source_view':attempt['source_view'],
                'source_bbox':attempt['source_bbox'],'query_frame_key':attempt['query_frame_key'],
                'source_frame_key':attempt['source_frame_key'],'center':center,'temporal':temporal,'decisions':decisions}
            pairs.append(pair);item_pairs.append(pair)
        selected={}
        for name in config['policies']:
            if name=='baseline_crop_strict':
                chosen=item_pairs[old_row['selected_attempt']['crop_coverage_aware_gate']]
            else:
                chosen=sorted(item_pairs,key=lambda p:(not p['decisions'][name]['accepted'],
                    -p['center']['residual_inliers'],-p['center']['grid']['support_bbox_area_ratio'],
                    p['center']['residual_distribution']['residual']['median'] if p['center']['residual_inliers'] else float('inf'),
                    p['timestamp_ms'],['canvas','top','bottom','left','right'].index(p['source_view'])))[0]
            selected[name]={'pair_id':chosen['pair_id'],**chosen['decisions'][name]}
        predictions.append({'item_id':old_row['item_id'],'selected':selected})
        print(f'{index+1}/{len(raw)}: {len(item_pairs)} fixed pairs',flush=True)
    if len(pairs)!=manifest['fixed_pairs']:raise ValueError('Fixed pair count changed')
    save(output/'pair_diagnostics.json',pairs)
    save(output/'neighbor_frame_manifest.json',new_frames)
    save(output/'neighbor_failures.json',failures)
    save(output/'sealed_predictions.json',{'schema_version':'content_support_predictions_v1','predictions':predictions,
        'worker_human_label_reads':0,'whole_region_claims_enabled':False,
        'pair_diagnostics_sha256':sha(output/'pair_diagnostics.json'),
        'policy_sha256':sha(output/'preregistered_policies.json')})
    save(output/'runtime.json',{'wall_ms':(time.perf_counter()-start)*1000,'phase_ms':dict(phases),
        'center_pairs':len(pairs),'neighbor_comparisons':(len(config['temporal']['offsets_ms'])-1)*len(pairs)-len(failures),
        'neighbors_with_measurable_geometry':sum(sum(s['available'] and s['offset_ms']!=0 for s in p['temporal']['samples']) for p in pairs),
        'neighbor_frame_count':len(new_frames),'frames_decoded_this_attempt':decoded_frames,
        'resumed_neighbor_cache_hits':resumed_frames,
        'new_frame_bytes':sum((output/r['path']).stat().st_size for r in new_frames.values()),
        'cached_frames_loaded':len(images)-len(new_frames),'feature_views_in_memory':len(features),
        'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'device':'CPU','opencv':cv2.__version__,'threads':2,'gpu':None,'vram':None,
        'model_downloads':0,'network_inference_calls':0,
        'timing_caveat':'Shared cached input and pair work; not independent per-policy timings. This attempt may reuse a pinned failed-attempt cache; failed-attempt wall time is unrecorded.'})
    save(output/'execution_seal.json',{'sealed_at':datetime.now(timezone.utc).isoformat(),
        'predictions_sha256':sha(output/'sealed_predictions.json'),'pairs_sha256':sha(output/'pair_diagnostics.json'),
        'policy_sha256':sha(output/'preregistered_policies.json'),'neighbor_manifest_sha256':sha(output/'neighbor_frame_manifest.json')})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['prepare','run']);parser.add_argument('--output',type=Path,default=DEFAULT)
    args=parser.parse_args();{'prepare':prepare,'run':run}[args.phase](args.output.resolve())
