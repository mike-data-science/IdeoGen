#!/usr/bin/env python3
"""Prepare -> label-free worker -> sealed post-hoc evaluation. CPU and local files only."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import time

import cv2
import numpy as np

from ideogen_pipeline.reverse_edit.visual_alignment import describe_frame
from ideogen_pipeline.visual_provenance.benchmark import decode, file_version
from ideogen_pipeline.visual_provenance.fingerprint import crop
from ideogen_pipeline.visual_provenance.schema import REGIONS
from ideogen_pipeline.visual_provenance import fixed_candidate_verifier_v1 as v

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / 'artifacts/regional_fixed_candidate_verifier_v1'
FROZEN = ROOT / 'artifacts/regional_visual_provenance_v2'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    raw = (json.dumps(value, indent=2, allow_nan=False) + '\n').encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError('Immutable output differs: ' + str(path))
    else:
        with path.open('xb') as stream:
            stream.write(raw)
        path.chmod(0o444)


def protected(output):
    audit = read(output / 'input_audit.json')
    changed = [p for p,h in audit['protected_sha256'].items() if sha(ROOT / p) != h]
    if changed:
        raise ValueError('Protected inputs changed: ' + repr(changed))
    return {'verified_files':len(audit['protected_sha256']), 'changed':changed}


def prepare(output):
    from ideogen_pipeline.regional_ground_truth.benchmark_v2 import verify_snapshot
    verify_snapshot(FROZEN)
    protected(output)
    policies = read(output / 'preregistered_policies.json')
    source = FROZEN / 'frozen_sources/ground_truth_manifest.json'
    requests, excluded = v.prepare_requests(read(source)['items'], policies['candidate_policy']['max_timestamps'])
    save(output / 'machine_inputs.json', {'schema_version':'fixed_candidate_inputs_v1',
        'source_manifest_sha256':sha(source),'requests':requests,'excluded':excluded,
        'labels_present':False})
    files = [Path(v.__file__),Path(__file__)]
    save(output / 'experiment_manifest.json', {
        'schema_version':'fixed_candidate_experiment_v1','created_at':datetime.now(timezone.utc).isoformat(),
        'head':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        'status':'EXPERIMENTAL','promotion_allowed':False,
        'preregistration_sha256':sha(output / 'preregistered_policies.json'),
        'input_sha256':sha(output / 'machine_inputs.json'),
        'human_snapshot_sha256':sha(FROZEN / 'human_ground_truth_v1.json'),
        'code_sha256':{str(p.relative_to(ROOT)):sha(p) for p in files},
        'selected_items':len(requests),'excluded_items':len(excluded),
        'device':'CPU','network':False,'model_downloads':0,
        'independence':'Previously exposed 80-item pilot; no fresh holdout. Candidates from pre-review evidence only.'})
    print(json.dumps({'selected':len(requests),'excluded':excluded},indent=2))


def run(output):
    """This worker reads machine_inputs + policies only, never a human ledger/snapshot."""
    manifest = read(output / 'experiment_manifest.json')
    for name,key in [('preregistered_policies.json','preregistration_sha256'),('machine_inputs.json','input_sha256')]:
        if sha(output / name) != manifest[key]:
            raise ValueError('Pinned execution input changed')
    for path,h in manifest['code_sha256'].items():
        if sha(ROOT / path) != h:
            raise ValueError('Code changed after execution preparation')
    if (output / 'worker_results.json').exists():
        raise ValueError('Execution already sealed; use a new namespace for a new experiment')
    request_data = read(output / 'machine_inputs.json')
    config = read(output / 'preregistered_policies.json')
    cv2.setNumThreads(2)
    frames, features, frame_records, feature_records, rows = {}, {}, {}, {}, []
    phase_ms = Counter()
    started = time.perf_counter()

    def frame(path, identity, timestamp):
        key = identity + ':' + str(timestamp)
        if key not in frames:
            before = time.perf_counter()
            if not Path(path).is_file():
                raise FileNotFoundError(path)
            image = decode(path, timestamp)
            phase_ms['bounded_frame_decode'] += (time.perf_counter() - before)*1000
            p = output / 'frames' / (hashlib.sha256(key.encode()).hexdigest()[:24] + '.png')
            p.parent.mkdir(exist_ok=True)
            if p.exists():
                raise ValueError('Unexpected existing frame cache')
            if not cv2.imwrite(str(p), image):
                raise ValueError('Cannot save bounded frame')
            p.chmod(0o444)
            frame_records[key] = {'media_sha256_recorded':identity,'requested_timestamp_ms':timestamp,
                'decoded_pts_ms':None,'path':str(p.relative_to(output)),'sha256':sha(p),
                'pixel_sha256':hashlib.sha256(image.tobytes()).hexdigest(),
                'shape':list(image.shape),'source_file_identity':file_version(path)}
            frames[key] = image
        return frames[key], key

    def feature(image, key):
        if key not in features:
            before = time.perf_counter()
            features[key] = describe_frame(image)
            phase_ms['feature_extraction'] += (time.perf_counter()-before)*1000
            p = output / 'features' / (hashlib.sha256(key.encode()).hexdigest()[:24]+'.npz')
            p.parent.mkdir(exist_ok=True)
            if p.exists():
                raise ValueError('Unexpected existing feature cache')
            f = features[key]
            np.savez_compressed(p,points=f.points,descriptors=f.descriptors if f.descriptors is not None else np.empty((0,32),np.uint8))
            p.chmod(0o444)
            feature_records[key] = {'path':str(p.relative_to(output)), 'sha256':sha(p),
                'keypoints':len(f.points),'algorithm':'existing_ORB512_900_v1',
                'opencv':cv2.__version__}
        return features[key]

    for i,request in enumerate(request_data['requests']):
        attempts, errors = [], []
        before_item = time.perf_counter()
        try:
            edited, qkey = frame(request['edited_path'],request['edited_media_hash'],request['edited_timestamp_ms'])
        except (OSError,ValueError,subprocess.SubprocessError) as exc:
            rows.append({'item_id':request['item_id'],'attempts':[], 'error':'edited_frame_unavailable', 'detail':type(exc).__name__})
            continue
        query = crop(edited,request['region']['bbox'])
        qf = feature(query,qkey + ':target:' + json.dumps(request['region']['bbox']))
        for candidate in request['candidates']:
            try:
                source, skey = frame(request['source_path'],request['source_media_hash'],candidate['timestamp_ms'])
            except (OSError,ValueError,subprocess.SubprocessError) as exc:
                errors.append({'timestamp_ms':candidate['timestamp_ms'], 'reason':'source_frame_unavailable','detail':type(exc).__name__})
                continue
            for view in config['feature_policy']['source_views']:
                source_view = crop(source,REGIONS[view])
                sf = feature(source_view,skey + ':' + view)
                before = time.perf_counter()
                evidence = v.measure(query,source_view,qf,sf)
                phase_ms['matching_and_geometry'] += (time.perf_counter()-before)*1000
                before = time.perf_counter()
                decisions = {name:v.decide(evidence,policy) for name,policy in config['policies'].items()
                             if view in policy['source_views']}
                phase_ms['offline_gate_evaluation'] += (time.perf_counter()-before)*1000
                attempts.append({'timestamp_ms':candidate['timestamp_ms'],'candidate_origins':candidate['origins'],
                    'source_view':view,'source_bbox':REGIONS[view], 'query_frame_key':qkey,'source_frame_key':skey,
                    'evidence':evidence,'decisions':decisions})
        selected = {}
        for name in config['policies']:
            choices = [a for a in attempts if name in a['decisions']]
            ranked = sorted(choices, key=lambda a:(not a['decisions'][name]['accepted'],
                -a['evidence']['inliers'],-a['evidence']['query_support_area'],
                a['evidence']['median_reprojection_error_px'] if a['evidence']['median_reprojection_error_px'] is not None else float('inf'),
                a['timestamp_ms'],config['feature_policy']['source_views'].index(a['source_view'])))
            selected[name] = attempts.index(ranked[0]) if ranked else None
        rows.append({'item_id':request['item_id'],'attempts':attempts,'selected_attempt':selected,'errors':errors,
                     'runtime_ms':(time.perf_counter()-before_item)*1000})
        print(f'{i+1}/{len(request_data["requests"])} {request["item_id"]} {len(attempts)} attempts',flush=True)
    wall = (time.perf_counter()-started)*1000
    save(output / 'frame_cache_manifest.json',frame_records)
    save(output / 'feature_cache_manifest.json',feature_records)
    save(output / 'worker_results.json',{'schema_version':'fixed_candidate_raw_results_v1',
        'input_sha256':manifest['input_sha256'],'policy_sha256':manifest['preregistration_sha256'],
        'results':rows,'human_labels_read':False})
    save(output / 'runtime.json',{'device':'CPU','opencv':cv2.__version__,'opencv_threads':2,
        'wall_ms':wall,'phase_ms':dict(phase_ms),'frames_decoded':len(frames),
        'unique_feature_views':len(features),'pairs_verified':sum(len(r['attempts']) for r in rows),
        'peak_process_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'gpu':None,'vram':None,'network_calls':0,'model_downloads':0,
        'frame_bytes':sum(p.stat().st_size for p in (output/'frames').glob('*')),
        'feature_bytes':sum(p.stat().st_size for p in (output/'features').glob('*')),
        'timing_caveat':'wall includes cache serialization and shared decode/extraction; pair timings are aggregate, not independent per-policy runs.'})
    save(output / 'execution_seal.json',{'worker_sha256':sha(output/'worker_results.json'),
        'sealed_at':datetime.now(timezone.utc).isoformat(),'policy_sha256':manifest['preregistration_sha256'],
        'frame_manifest_sha256':sha(output/'frame_cache_manifest.json'),
        'feature_manifest_sha256':sha(output/'feature_cache_manifest.json')})


def evaluated_rows(output):
    from ideogen_pipeline.regional_ground_truth.benchmark_v2 import verify_snapshot
    verify_snapshot(FROZEN)
    if sha(output/'worker_results.json') != read(output/'execution_seal.json')['worker_sha256']:
        raise ValueError('Sealed predictions changed')
    labels = {r['item_id']:r for r in read(FROZEN/'per_item_results.json')}
    inputs = {r['item_id']:r for r in read(output/'machine_inputs.json')['requests']}
    policies = read(output/'preregistered_policies.json')['policies']
    rows = []
    for raw in read(output/'worker_results.json')['results']:
        truth, request = labels[raw['item_id']], inputs[raw['item_id']]
        for name in policies:
            index = raw.get('selected_attempt',{}).get(name)
            attempt = raw['attempts'][index] if index is not None else None
            decision = attempt['decisions'][name] if attempt else {
                'accepted':False,'classification':'UNKNOWN','whole_region_provenance':'UNKNOWN',
                'reason':raw.get('error','source_frame_unavailable'),'rejection_reasons':[raw.get('error','source_frame_unavailable')]}
            human = truth['human']
            chosen_time = attempt['timestamp_ms'] if attempt else None
            confirmed = (human['source_timestamp']['correct'] == 'YES')
            confirmation_applies = confirmed and chosen_time == human['source_timestamp']['candidate_ms']
            rows.append({'item_id':raw['item_id'],'policy':name,'asset':truth['asset'],'title':truth['title'],
                'timestamp_ms':truth['timestamp_ms'],'region':truth['target_region'], 'split':truth['split'],
                'target_area':request['region']['bbox'][2]*request['region']['bbox'][3],
                'human':human,'candidate_timestamp_confirmed':confirmed,
                'chosen_candidate_timestamp_confirmed':confirmation_applies,
                'chosen_timestamp_ms':chosen_time,'chosen_source_view':attempt['source_view'] if attempt else None,
                'chosen_attempt':index,**decision,
                'evidence':attempt['evidence'] if attempt else None,
                'e2_methods':truth['machine_methods']})
    return rows


def evaluate(output):
    rows = evaluated_rows(output)
    names = read(output/'preregistered_policies.json')['policies']
    evaluation = {'policies':{},'limitations':[
        'Previously exposed retrospective pilot, not fresh independent holdout.',
        'One-sided SOURCE_CORRESPONDENCE or UNKNOWN; no inserted detector or exact/material-transformation classifier.',
        'Inlier support does not prove all pixels of a selected region share origin. Mixed targets evaluated separately.',
        'Human timestamp confirmations are machine-assisted; only exact chosen-time equality is counted confirmed.',
        'Requested frame times are pinned but exact decoded PTS is not recorded.',
        'No frame-perfect boundaries, verified source-native split, PiP or overlay truth. Highly correlated regional observations.']}
    for name in names:
        selected = [r for r in rows if r['policy']==name]
        breakdown = {}
        dimensions = {'region':lambda r:r['region']['name'], 'composition':lambda r:r['human']['composition'],
            'source_family':lambda r:r['split']['source_group'], 'human_label':lambda r:r['human']['provenance'],
            'candidate_confirmed':lambda r:str(r['candidate_timestamp_confirmed']),
            'chosen_candidate_confirmed':lambda r:str(r['chosen_candidate_timestamp_confirmed']),
            'target_area':lambda r:str(r['target_area']), 'split':lambda r:r['split']['subset']}
        for dimension,key in dimensions.items():
            groups = defaultdict(list)
            for r in selected: groups[key(r)].append(r)
            breakdown[dimension] = {k:v.binary_metrics(group) for k,group in groups.items()}
        historical = {}
        for method in ['A_prior_phash','B_prior_orb','C_prior_orb_ransac','B_no_prior_orb','C_no_prior_orb_ransac']:
            paired = []
            for r in selected:
                old = r['e2_methods'].get(method,{})
                if old.get('state') == 'RECORDED':
                    paired.append({**r,'accepted':old['provenance_prediction'] in {'EXACT_SOURCE','TRANSFORMED_SOURCE','PROBABLE_SOURCE'}})
            historical[method] = {'saved_baseline':v.binary_metrics(paired),
                'new_policy_on_same_items':v.binary_metrics([r for r in selected if r['item_id'] in {p['item_id'] for p in paired}]),
                'caveat':'Historical E2 had its own prior/index/top-K. New fixed-candidate pool and lossless frames differ; NOT a controlled gate-only ablation.'}
        evaluation['policies'][name] = {'overall':v.binary_metrics(selected),'breakdown':breakdown,
            'dominant_rejections':dict(Counter(r['reason'] for r in selected if not r['accepted'])),
            'historical_e2_paired':historical,
            'strict_provenance_accuracy':None,'strict_label_reason':'Crop/resize/reframe can be EXACT under Contract v2; affine scale does not prove material transformation.'}
    failures = {}
    for name in names:
        selected = [r for r in rows if r['policy']==name]
        failures[name] = {key:[{'item_id':r['item_id'],'human':r['human']['provenance'],
            'prediction':r['classification'],'reason':r['reason'],'evidence':r['evidence'],
            'candidate_time_ms':r['chosen_timestamp_ms'],'source_view':r['chosen_source_view']}
            for r in selected if predicate(r)] for key,predicate in {
                'false_source_claims':lambda r:r['accepted'] and r['human']['provenance']=='INSERTED',
                'missed_source':lambda r:not r['accepted'] and r['human']['provenance'] in {'EXACT_SOURCE','TRANSFORMED_SOURCE'},
                'mixed_correspondence':lambda r:r['accepted'] and r['human']['provenance']=='MIXED_SOURCE_AND_INSERT',
                'unknown_truth_claims':lambda r:r['accepted'] and r['human']['provenance']=='UNKNOWN'}.items()}
    save(output/'per_item_results.json',rows)
    save(output/'evaluation.json',evaluation)
    matrices = {}
    for name in names:
        matrix = defaultdict(Counter)
        for r in rows:
            if r['policy']==name: matrix[r['human']['provenance']][r['classification']] += 1
        matrices[name] = dict(matrix)
    save(output/'confusion_matrices.json',matrices)
    save(output/'failure_analysis.json',failures)
    save(output/'validation_inputs_after.json',protected(output))
    print(json.dumps({name:values['overall'] for name,values in evaluation['policies'].items()},indent=2))


def render(output):
    """Select illustrative real cases only AFTER sealed predictions and evaluation."""
    rows = read(output/'per_item_results.json')
    raw = {r['item_id']:r for r in read(output/'worker_results.json')['results']}
    requests = {r['item_id']:r for r in read(output/'machine_inputs.json')['requests']}
    frames = read(output/'frame_cache_manifest.json')
    selection = {}
    predicates = {
        'exact_source_success':lambda r:r['accepted'] and r['human']['provenance']=='EXACT_SOURCE',
        'transformed_source_success':lambda r:r['accepted'] and r['human']['provenance']=='TRANSFORMED_SOURCE',
        'inserted_negative':lambda r:not r['accepted'] and r['human']['provenance']=='INSERTED',
        'false_positive':lambda r:r['accepted'] and r['human']['provenance']=='INSERTED',
        'false_negative':lambda r:not r['accepted'] and r['human']['provenance'] in {'EXACT_SOURCE','TRANSFORMED_SOURCE'},
        'bobby_high_inlier':lambda r:r['item_id']=='item_3da539b852b5d8f0a2ef09c4'}
    # Fixed reporting order; no threshold or prediction changes follow this selection.
    order = ['crop_coverage_aware_gate','absolute_inlier_plus_geometry_gate','current_strict_gate','spatially_distributed_inliers_gate']
    for label,predicate in predicates.items():
        chosen = next((r for policy in order for r in rows if r['policy']==policy and predicate(r) and r['chosen_attempt'] is not None),None)
        if chosen:
            selection[label] = chosen
    cases = []
    for label,r in selection.items():
        request = requests[r['item_id']]
        attempt = raw[r['item_id']]['attempts'][r['chosen_attempt']]
        query_frame = cv2.imread(str(output/frames[attempt['query_frame_key']]['path']))
        source_frame = cv2.imread(str(output/frames[attempt['source_frame_key']]['path']))
        query = crop(query_frame,request['region']['bbox'])
        source = crop(source_frame,attempt['source_bbox'])
        def letterbox(image):
            h,w=image.shape[:2];extent=(max(1,round(w*512/max(w,h))),max(1,round(h*512/max(w,h))))
            canvas=np.zeros((512,512,3),np.uint8)
            x,y=(512-extent[0])//2,(512-extent[1])//2
            canvas[y:y+extent[1],x:x+extent[0]]=cv2.resize(image,extent,interpolation=cv2.INTER_AREA if max(w,h)>512 else cv2.INTER_LINEAR)
            return canvas
        left,right=letterbox(source),letterbox(query)
        match_image=np.concatenate([left,right],axis=1)
        e=attempt['evidence']
        for a,b,keep in zip(e['source_match_points'],e['query_match_points'],e['inlier_mask']):
            aa=tuple(np.rint(a).astype(int));bb=tuple(np.rint(np.array(b)+[512,0]).astype(int))
            cv2.line(match_image,aa,bb,(100,210,100) if keep else (90,75,130),1,cv2.LINE_AA)
        if e['transform'] is not None:
            offset,extent=v.content_geometry(source.shape)
            corners=np.float32([offset,offset+[extent[0],0],offset+extent,offset+[0,extent[1]]])
            matrix=np.asarray(e['transform'])
            polygon=corners@matrix[:,:2].T+matrix[:,2]+[512,0]
            cv2.polylines(match_image,[np.rint(polygon).astype(np.int32)],True,(255,190,80),2)
        folder=output/'cases'/label;folder.mkdir(parents=True,exist_ok=True)
        paths={}
        for name,image in [('edited_target',query),('source_candidate',source_frame),('source_view',source),('matches',match_image)]:
            p=folder/(name+'.jpg')
            if p.exists(): raise ValueError('Debug case already exists')
            if not cv2.imwrite(str(p),image,[cv2.IMWRITE_JPEG_QUALITY,90]): raise ValueError('Cannot write debug case')
            paths[name]={'path':str(p.relative_to(output)),'sha256':sha(p)}
        case={'category':label,**{k:r[k] for k in ['item_id','policy','human','region','timestamp_ms','chosen_timestamp_ms','chosen_source_view','classification','reason']},'evidence':e,'images':paths,
            'legend':'Source view left / edited target right; green RANSAC inliers, muted violet rejected matches, blue projected source-view polygon. Point support, not pixel mask.'}
        save(folder/'case.json',case);cases.append(case)
    save(output/'cases/index.json',{'cases':cases,'unavailable_categories':sorted(set(predicates)-set(selection))})
    save(output/'system_lab_projection.json',{'schema_version':'fixed_candidate_experiment_projection_v1',
        'read_only':True,'execution_enabled':False,'status':'EXPERIMENTAL',
        'evidence_chain':['edited_target','fixed_pre_review_candidate','ORB_matches','affine_RANSAC_inliers','preregistered_gate','posthoc_human_truth'],
        'metrics':read(output/'evaluation.json'),'cases':cases,'runtime':read(output/'runtime.json'),
        'whole_region_provenance':'UNKNOWN unless independently labeled; matched points alone do not prove it'})


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['prepare','run','evaluate','render'])
    parser.add_argument('--output',type=Path,default=DEFAULT)
    args=parser.parse_args()
    {'prepare':prepare,'run':run,'evaluate':evaluate,'render':render}[args.phase](args.output.resolve())
