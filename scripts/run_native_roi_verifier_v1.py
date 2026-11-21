#!/usr/bin/env python3
"""Separate native-ROI preprocessing experiment. No masks, models or gate changes."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time

import cv2
import numpy as np

from run_fixed_candidate_verifier_v1 import ROOT, FROZEN, read, save, sha
from ideogen_pipeline.reverse_edit.visual_alignment import describe_frame
from ideogen_pipeline.visual_provenance.fingerprint import crop
from ideogen_pipeline.visual_provenance.local_verify import tentative, verify
from ideogen_pipeline.visual_provenance.fixed_candidate_verifier_v1 import binary_metrics

BASE=ROOT/'artifacts/regional_fixed_candidate_verifier_v1'
CONTENT=ROOT/'artifacts/regional_content_support_v1'
DEFAULT=ROOT/'artifacts/regional_native_roi_verifier_v1'


def crop_filter(bbox,width,height):
    from ideogen_pipeline.visual_provenance.fixed_candidate_verifier_v1 import validate_bbox
    validate_bbox(bbox);x,y,w,h=bbox
    left,top=round(x*width),round(y*height)
    right,bottom=round((x+w)*width),round((y+h)*height)
    if right<=left or bottom<=top:raise ValueError('Empty native ROI')
    return f"crop={right-left}:{bottom-top}:{left}:{top}:exact=1,scale='if(gte(iw,ih),512,-2)':'if(gte(iw,ih),-2,512)'"


def native_decode(path,t,bbox,width,height):
    command=['ffmpeg','-nostdin','-v','error','-threads','2','-ss',str(t/1000),'-i',path,
        '-frames:v','1','-an','-vf',crop_filter(bbox,width,height),'-f','image2pipe','-vcodec','png','pipe:1']
    process=subprocess.run(command,capture_output=True,check=True,timeout=30)
    if not process.stdout:raise ValueError('No native-ROI frame')
    image=cv2.imdecode(np.frombuffer(process.stdout,np.uint8),cv2.IMREAD_COLOR)
    if image is None:raise ValueError('Cannot decode native-ROI frame')
    return image


def protect(output):
    for p,h in read(output/'input_audit.json')['protected_sha256'].items():
        if sha(ROOT/p)!=h:raise ValueError('Protected input changed: '+p)
    if sha(output/'preregistered_policies.json')!=read(output/'input_audit.json')['policy_sha256']:
        raise ValueError('Registered policy changed')


def run(output):
    protect(output)
    if (output/'sealed_predictions.json').exists():raise ValueError('Already sealed')
    code_hash=sha(Path(__file__));config=read(output/'preregistered_policies.json')
    requests={r['item_id']:r for r in read(BASE/'machine_inputs.json')['requests']}
    old=read(BASE/'worker_results.json')['results'];fm=read(BASE/'frame_cache_manifest.json')
    metadata=read(CONTENT/'solution_resolution_audit.json')['media']
    cache={};descriptors={};native_records={};errors=[];predictions=[];all_pairs=[]
    cv2.setNumThreads(2);started=time.perf_counter();decode_ms=0.;verify_ms=0.
    def representation(request,attempt,which,native):
        nonlocal decode_ms
        bbox=request['region']['bbox'] if which=='query' else attempt['source_bbox']
        key=attempt['query_frame_key'] if which=='query' else attempt['source_frame_key']
        path=request['edited_path'] if which=='query' else request['source_path']
        identity=request['edited_media_hash'] if which=='query' else request['source_media_hash']
        timestamp=request['edited_timestamp_ms'] if which=='query' else attempt['timestamp_ms']
        thumbkey=key+':'+json.dumps(bbox)
        if thumbkey not in cache:
            whole=cv2.imread(str(BASE/fm[key]['path']))
            if whole is None:raise ValueError('Pinned thumbnail unavailable')
            cache[thumbkey]=crop(whole,bbox)
        thumbnail=cache[thumbkey];info=metadata[path];w,h=info['width'],info['height']
        if info['recorded_rotation'] and any(abs(r)%180 for r in info['recorded_rotation']):w,h=h,w
        roi_long=max(round(bbox[2]*w),round(bbox[3]*h))
        headroom=min(512,roi_long)/min(max(thumbnail.shape[:2]),roi_long)
        if not native or headroom<=1:return thumbnail,thumbkey
        nativekey='native:'+identity+':'+str(timestamp)+':'+json.dumps(bbox)
        if nativekey not in cache:
            before=time.perf_counter();frame=native_decode(path,timestamp,bbox,w,h);decode_ms+=(time.perf_counter()-before)*1000
            dest=output/'native_roi_frames'/(hashlib.sha256(nativekey.encode()).hexdigest()[:24]+'.png');dest.parent.mkdir(exist_ok=True)
            if dest.exists():raise ValueError('Unexpected existing native ROI')
            if not cv2.imwrite(str(dest),frame):raise ValueError('Cannot save native ROI')
            dest.chmod(0o444);native_records[nativekey]={'path':str(dest.relative_to(output)),'sha256':sha(dest),
                'media_hash':identity,'requested_timestamp_ms':timestamp,'decoded_pts_ms':None,'bbox':bbox,'shape':list(frame.shape)}
            cache[nativekey]=frame
        return cache[nativekey],nativekey
    def feature(frame,key):
        if key not in descriptors:descriptors[key]=describe_frame(frame)
        return descriptors[key]
    for index,old_row in enumerate(old):
        request=requests[old_row['item_id']];pairs=[]
        for attempt_index,attempt in enumerate(old_row['attempts']):
            results={}
            for name,q_native,s_native in [('query_roi_before_resize',True,False),('source_roi_before_resize',False,True),('both_rois_before_resize',True,True)]:
                try:
                    q,qkey=representation(request,attempt,'query',q_native);s,skey=representation(request,attempt,'source',s_native)
                    qf,sf=feature(q,qkey),feature(s,skey);before=time.perf_counter();matches=tentative(qf,sf)
                    evidence=verify(qf,sf,matches,q.shape);verify_ms+=(time.perf_counter()-before)*1000
                    results[name]={'accepted':evidence['accepted'],'evidence':evidence,'query_key':qkey,'source_key':skey}
                except (OSError,ValueError,cv2.error,subprocess.SubprocessError) as exc:
                    errors.append({'item_id':old_row['item_id'],'attempt_index':attempt_index,'policy':name,'error_type':type(exc).__name__})
                    results[name]={'accepted':False,'evidence':{},'reason':'native_input_unavailable'}
            pairs.append({'item_id':old_row['item_id'],'attempt_index':attempt_index,
                **{k:attempt[k] for k in ['timestamp_ms','source_view','source_bbox','query_frame_key','source_frame_key']},'results':results})
        selected={}
        old_choice=old_row['selected_attempt']['crop_coverage_aware_gate']
        selected['baseline_thumbnail']={'accepted':old_row['attempts'][old_choice]['evidence']['current_gate']['accepted'],'attempt_index':old_choice}
        for name in config['policies'][1:]:
            choice=sorted(pairs,key=lambda p:(not p['results'][name]['accepted'],
                -(p['results'][name]['evidence'].get('inliers') or 0),-(p['results'][name]['evidence'].get('crop_overlap') or 0),
                p['results'][name]['evidence'].get('reprojection_error') if p['results'][name]['evidence'].get('reprojection_error') is not None else float('inf'),
                p['timestamp_ms'],['canvas','top','bottom','left','right'].index(p['source_view'])))[0]
            selected[name]={'accepted':choice['results'][name]['accepted'],'attempt_index':choice['attempt_index']}
        predictions.append({'item_id':old_row['item_id'],'selected':selected});all_pairs.extend(pairs)
        print(index+1,'/',len(old),flush=True)
    if len(all_pairs)!=820:raise ValueError('Fixed pairs changed')
    save(output/'pair_results.json',all_pairs);save(output/'native_frame_manifest.json',native_records);save(output/'errors.json',errors)
    save(output/'sealed_predictions.json',{'predictions':predictions,'worker_label_reads':0,
        'code_sha256':code_hash,'policy_sha256':sha(output/'preregistered_policies.json'),'pair_results_sha256':sha(output/'pair_results.json')})
    save(output/'runtime.json',{'wall_ms':(time.perf_counter()-started)*1000,'native_decode_ms':decode_ms,'verification_ms':verify_ms,
        'native_frame_count':len(native_records),'native_frame_bytes':sum((output/r['path']).stat().st_size for r in native_records.values()),
        'device':'CPU','opencv':cv2.__version__,'gpu':None,'new_models':0,'network_inference':0})
    protect(output)


def evaluate(output):
    from ideogen_pipeline.regional_ground_truth.benchmark_v2 import verify_snapshot
    protect(output);verify_snapshot(FROZEN)
    predictions=read(output/'sealed_predictions.json')
    if sha(output/'pair_results.json')!=predictions['pair_results_sha256']:raise ValueError('Sealed pairs changed')
    if sha(Path(__file__))!=predictions['code_sha256']:raise ValueError('Execution code changed')
    labels={r['item_id']:r for r in read(FROZEN/'per_item_results.json')};groups={}
    rows=[]
    for item in predictions['predictions']:
        for name,decision in item['selected'].items():
            truth=labels[item['item_id']];row={'item_id':item['item_id'],'policy':name,'human':truth['human'],
                'asset':truth['asset'],'split':truth['split'],'region':truth['target_region'],**decision}
            rows.append(row);groups.setdefault(name,[]).append(row)
    metrics={name:binary_metrics(group) for name,group in groups.items()}
    if metrics['baseline_thumbnail']['TP']!=26:raise ValueError('Baseline changed')
    save(output/'per_item_results.json',rows)
    save(output/'evaluation.json',{'metrics':metrics,'scope':'Exposed retrospective pilot; all accepted outputs are partial point correspondence, never whole-region proof.',
        'new_ground_truth':False,'promotion':False})
    print(json.dumps(metrics,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('phase',choices=['run','evaluate'])
    parser.add_argument('--output',type=Path,default=DEFAULT);args=parser.parse_args()
    {'run':run,'evaluate':evaluate}[args.phase](args.output.resolve())
