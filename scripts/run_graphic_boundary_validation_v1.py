#!/usr/bin/env python3
"""Frozen-catalog semantics -> semantic/mask seal -> feature ablation -> prediction seal."""
import argparse
from collections import Counter
from datetime import datetime,timezone
import hashlib
from pathlib import Path
import resource
import subprocess
import time

import cv2
import numpy as np

from run_fixed_candidate_verifier_v1 import ROOT, read, save, sha
from run_reusable_graphic_verifier_v1 import read_guard, PREVIOUS
from ideogen_pipeline.reverse_edit.visual_alignment import describe_frame,FrameFeatures
from ideogen_pipeline.visual_provenance.fingerprint import crop
from ideogen_pipeline.visual_provenance import reusable_graphic_identity_v1 as g
from ideogen_pipeline.visual_provenance import graphic_boundary_validation_v1 as b
from ideogen_pipeline.visual_provenance import pre_extraction_mask_v1 as p
from ideogen_pipeline.visual_provenance.fixed_candidate_verifier_v1 import measure

CATALOG=ROOT/'artifacts/reusable_graphic_identity_v1'
DEFAULT=ROOT/'artifacts/graphic_boundary_validation_v1'


def publish_image(path,image):
    if path.exists():raise ValueError('Immutable image exists: '+str(path))
    path.parent.mkdir(parents=True,exist_ok=True)
    if not cv2.imwrite(str(path),image):raise ValueError('Could not save image')
    path.chmod(0o444)
    return {'path':str(path),'sha256':sha(path),'shape':list(image.shape)}


def prepare(output):
    catalog=read(CATALOG/'sealed_graphic_identities.json');assert len(catalog['identities'])==7
    if (output/'experiment_manifest.json').exists():raise ValueError('Already prepared')
    frames=read(CATALOG/'discovery_frame_manifest.json');fixed_frames=read(PREVIOUS/'frame_cache_manifest.json')
    frames={key:{**r,'root':'catalog'} for key,r in frames.items()}
    requests=read(PREVIOUS/'machine_inputs.json')['requests']
    anton=next(r for r in requests if r['edited_media_id']=='manual_short_02')
    anton_key=min((key for key,r in fixed_frames.items() if r['media_sha256_recorded']==anton['source_media_hash']),key=lambda key:abs(fixed_frames[key]['requested_timestamp_ms']-337644))
    rec=fixed_frames[anton_key];frames[anton_key]={'root':'fixed','path':rec['path'],'sha256':rec['sha256'],
        'media_id':rec['media_sha256_recorded'],'timestamp_ms':rec['requested_timestamp_ms'],'shape':rec['shape']}
    mark=next(i for i in catalog['identities'] if i['graphic_identity_id']=='graphic_0215fbb121f5e3b860b0')['anchor_frame_id']
    controls=[{'control_id':'control_'+name,'proposed_role':name,'anchor_frame_id':mark,'bbox':bbox}
        for name,bbox in [('face',[.33,.15,.30,.40]),('microphone',[.38,.40,.22,.40]),
                          ('garment',[.20,.50,.50,.45]),('chair',[.62,.65,.30,.30]),
                          ('background',[.01,.15,.25,.60])]]
    controls.append({'control_id':'control_anton_face_microphone','proposed_role':'Anton face/microphone',
                     'anchor_frame_id':anton_key,'bbox':[.38,.16,.35,.60]})
    save(output/'machine_inputs.json',{'source_frames':frames,'negative_control_proposals':controls,
        'control_semantics':'Inspection rectangles only, not human labels. Proposed role is not passed to classifier; controls never become eligible masks.',
        'human_labels_present':False,'catalog_ids':[i['graphic_identity_id'] for i in catalog['identities']]})
    paths=[CATALOG/name for name in ['sealed_graphic_identities.json','preregistered_policies.json','sealed_predictions.json','sealed_pair_diagnostics.json','execution_seal.json']]
    paths += [PREVIOUS/name for name in ['machine_inputs.json','worker_results.json','frame_cache_manifest.json','feature_cache_manifest.json','execution_seal.json']]
    paths += [(CATALOG if r['root']=='catalog' else PREVIOUS)/r['path'] for r in frames.values()]
    for name in ['frame_cache_manifest.json','feature_cache_manifest.json']:
        paths += [PREVIOUS/r['path'] for r in read(PREVIOUS/name).values()]
    paths += [output/'machine_inputs.json',output/'preregistered_policy.json']
    code=[Path(__file__),Path(b.__file__),Path(p.__file__)]
    save(output/'experiment_manifest.json',{'schema_version':'graphic_boundary_experiment_v1',
        'created_at':datetime.now(timezone.utc).isoformat(),'status':'EXPERIMENTAL','production_replacement':False,
        'head':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        'pinned_inputs':{str(path.relative_to(ROOT)):sha(path) for path in paths},
        'execution_code':{str(path.relative_to(ROOT)):sha(path) for path in code},
        'catalog_ids':[i['graphic_identity_id'] for i in catalog['identities']],
        'retrieval':False,'new_decode':False,'gpu':False,'network':False,'model_downloads':0,
        'truth':'Evaluation only after semantic, mask and prediction seals; exposed retrospective pilot'})
    print('Prepared exact7 catalog;6 proposed negative controls; source frames reused only')


def start_worker(output):
    manifest=read(output/'experiment_manifest.json');paths={**manifest['pinned_inputs'],**manifest['execution_code']}
    read_guard([ROOT/path for path in paths],output)
    for path,digest in paths.items():
        if sha(ROOT/path)!=digest:raise ValueError('Pinned execution input/code changed: '+path)
    cv2.setNumThreads(2)
    return read(output/'preregistered_policy.json')


def control_identity(control,frames,catalog,recurrence):
    anchor=frames[control['anchor_frame_id']];feature=anchor['features']
    select=np.where(g.within(g.normalized(feature.points,anchor['image'].shape),control['bbox']))[0]
    template=g.subset(feature,select) if feature.descriptors is not None else FrameFeatures(0,np.empty((0,2),np.float32),np.empty((0,32),np.uint8))
    # Context groups are reused recorded proxies, not reviewer judgments about objects.
    contexts={r['frame_id']:r['context_group'] for i in catalog for r in i['supporting_frames'] if r['media_id']==anchor['media_id']}
    supports=[{'frame_id':key,'media_id':frame['media_id'],'timestamp_ms':frame['timestamp_ms'],
               'context_group':contexts.get(key,0)} for key,frame in frames.items() if frame['media_id']==anchor['media_id']]
    return {'graphic_identity_id':control['control_id'],'anchor_frame_id':control['anchor_frame_id'],
        'bbox':control['bbox'],'template_shape':list(anchor['image'].shape),'template_points':template.points.tolist(),
        'template_descriptors':template.descriptors.tolist(),'supporting_frames':supports}


def semantics(output):
    if (output/'semantic_seal.json').exists():raise ValueError('Semantics already sealed')
    config=start_worker(output);started=time.perf_counter();inputs=read(output/'machine_inputs.json')
    recurrence=read(CATALOG/'preregistered_policies.json');catalog=read(CATALOG/'sealed_graphic_identities.json')['identities']
    frames={}
    for key,record in inputs['source_frames'].items():
        path=(CATALOG if record['root']=='catalog' else PREVIOUS)/record['path']
        image=cv2.imread(str(path))
        if image is None:raise ValueError('Missing pinned source frame')
        frames[key]={**record,'image':image,'features':describe_frame(image,record['timestamp_ms'])}
    controls=[control_identity(control,frames,catalog,recurrence) for control in inputs['negative_control_proposals']]
    evidence=[];decisions=[];control_decisions=[];mask_records=[];mask_paths=[]
    for identity in catalog+controls:
        metrics,decision,support=b.measure_identity(identity,frames,config,recurrence)
        key=identity['graphic_identity_id'];is_control=key.startswith('control_')
        candidate_path=output/'masks'/(key+'_candidate.png')
        active=b.active_mask(support,decision['semantic_state']) if not is_control else np.zeros_like(support)
        active_path=output/'masks'/(key+'_active.png')
        publish_image(candidate_path,support.astype(np.uint8)*255);publish_image(active_path,active.astype(np.uint8)*255)
        mask_paths.extend([candidate_path,active_path])
        record={'graphic_identity_id':key,'anchor_frame_id':identity['anchor_frame_id'],'bbox':identity['bbox'],
            'original_bbox_pixels':metrics['original_bbox_pixels'],'candidate_mask_pixels':int(support.sum()),
            'active_mask_pixels':int(active.sum()),'mask_tightness_ratio':metrics['refined_bbox_ratio'],
            'candidate_path':str(candidate_path.relative_to(output)),'candidate_sha256':sha(candidate_path),
            'active_path':str(active_path.relative_to(output)),'active_sha256':sha(active_path),
            'shape':list(active.shape),'eligible_for_masking':not is_control and decision['semantic_state']=='CONFIRMED_GRAPHIC_OVERLAY',
            'semantic_state':decision['semantic_state'],'negative_control':is_control}
        mask_records.append(record);evidence.append({'graphic_identity_id':key,'measurements':metrics,'negative_control':is_control})
        item={'graphic_identity_id':key,**decision,'required_witness_frame_ids':[r['frame_id'] for r in metrics['observed_frames']],
              'measurements_ref':'identity_evidence.json','mask_ref':record['active_path']}
        (control_decisions if is_control else decisions).append(item)
    save(output/'identity_evidence.json',{'identities':evidence,'method':'Frozen-template localization, screen pixel agreement, edge persistence and far-frame surrounding geometry; no semantic model'})
    save(output/'sealed_semantic_decisions.json',{'decisions':decisions,'controls':control_decisions,
        'human_labels_read':False,'semantics':'Operational deterministic layer evidence; not human semantic ground truth'})
    save(output/'sealed_masks.json',{'masks':mask_records,'only_confirmed_graphic_overlays_are_eligible':True,
        'semantic_seal_required_before_ablation':True})
    paths=[output/name for name in ['identity_evidence.json','sealed_semantic_decisions.json','sealed_masks.json','preregistered_policy.json']]+mask_paths
    save(output/'semantic_seal.json',{'sealed_at':datetime.now(timezone.utc).isoformat(),
        'sha256':{str(path.relative_to(output)):sha(path) for path in paths},
        'runtime_s':time.perf_counter()-started,'source_frames_read':len(frames),'new_frames_decoded':0,
        'peak_rss_mib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
        'human_file_access':'Denied by Python open allowlist; not an OS sandbox'})
    print('Semantic seal:',Counter(d['semantic_state'] for d in decisions),'controls',Counter(d['semantic_state'] for d in control_decisions),flush=True)


def ablate(output):
    if (output/'sealed_predictions.json').exists():raise ValueError('Predictions already sealed')
    config=start_worker(output);started=time.perf_counter();semantic_seal=read(output/'semantic_seal.json')
    for path,digest in semantic_seal['sha256'].items():
        if sha(output/path)!=digest:raise ValueError('Semantic seal mismatch')
    decisions={d['graphic_identity_id']:d for d in read(output/'sealed_semantic_decisions.json')['decisions']}
    masks={m['graphic_identity_id']:m for m in read(output/'sealed_masks.json')['masks'] if m['eligible_for_masking']}
    catalog=read(CATALOG/'sealed_graphic_identities.json')['identities'];identities={i['graphic_identity_id']:i for i in catalog}
    recurrence=read(CATALOG/'preregistered_policies.json');source_frames=read(output/'machine_inputs.json')['source_frames']
    active={key:cv2.imread(str(output/record['active_path']),cv2.IMREAD_GRAYSCALE)>0 for key,record in masks.items()}
    fixed=read(PREVIOUS/'worker_results.json')['results'];fm=read(PREVIOUS/'frame_cache_manifest.json');features_manifest=read(PREVIOUS/'feature_cache_manifest.json')
    requests={r['item_id']:r for r in read(PREVIOUS/'machine_inputs.json')['requests']}
    old_predictions={r['item_id']:r for r in read(CATALOG/'sealed_predictions.json')['predictions']}
    old_pairs={r['pair_id']:r for r in read(CATALOG/'sealed_pair_diagnostics.json')['pairs']}
    images={};features={};localized={};view_cache={};view_records=[];pairs=[];predictions=[];feature_seconds=0.

    def image(key):
        if key not in images:
            images[key]=cv2.imread(str(PREVIOUS/fm[key]['path']))
            if images[key] is None:raise ValueError('Pinned frame unavailable')
        return images[key]

    def feature(key):
        if key not in features:
            with np.load(PREVIOUS/features_manifest[key]['path'],allow_pickle=False) as data:
                features[key]=FrameFeatures(0,data['points'],data['descriptors'] if len(data['descriptors']) else None)
        return features[key]

    def view(frame,key,request,timestamp):
        nonlocal feature_seconds
        eligible=[]
        for identity_id in masks:
            witnesses=[source_frames[k] for k in decisions[identity_id]['required_witness_frame_ids']]
            # A stricter independence veto: no semantic witness may come from this pair's vicinity.
            if any(w['media_id']==request['edited_media_hash'] or (w['media_id']==request['source_media_hash'] and abs(w['timestamp_ms']-timestamp)<config['pair_independence']['source_window_exclusion_ms']) for w in witnesses):continue
            if len(witnesses)<config['pair_independence']['minimum_surviving_supports']:continue
            eligible.append(identity_id)
        cache_key=(key,tuple(eligible))
        if cache_key in view_cache:return view_cache[cache_key]
        base=feature(key);exclusion=np.zeros(frame.shape[:2],bool);original_bbox_mask=np.zeros_like(exclusion);locations=[]
        for identity_id in eligible:
            identity=identities[identity_id];location_key=(key,identity_id)
            if location_key not in localized:
                localized[location_key]=g.locate(g.template_features(identity),base,identity['bbox'],identity['template_shape'],frame.shape,recurrence)
            found=localized[location_key]
            if found is None:continue
            projected=b.project(active[identity_id],identity['template_shape'],frame.shape,np.array(found['transform']),found['polygon'])
            exclusion |= projected
            polygon=np.int32(np.array(found['polygon'])*[frame.shape[1],frame.shape[0]])
            box=np.zeros(frame.shape[:2],np.uint8);cv2.fillConvexPoly(box,polygon,1);original_bbox_mask |= box>0
            locations.append({'graphic_identity_id':identity_id,'localization':found,'masked_pixels':int(projected.sum())})
        begin=time.perf_counter()
        after,extraction=p.describe(frame,exclusion) if exclusion.any() else (base,{'feature_budget':900,'keypoints':len(base.points),'exclusion_pixels':0,'inside_exclusion':0,'image_pixels_modified':0})
        feature_seconds+=time.perf_counter()-begin
        identifier='view_'+hashlib.sha256((key+str(eligible)).encode()).hexdigest()[:20]
        record={'view_id':identifier,'frame_view_key':key,'shape':list(frame.shape),'locations':locations,
            'masked_pixels':int(exclusion.sum()),'frame_pixels':exclusion.size,'feature_budget':900,
            'before':{'keypoints':len(base.points),'inside_mask':p.count_inside(base.points,exclusion,frame.shape),
                      'inside_original_bbox':p.count_inside(base.points,original_bbox_mask,frame.shape)},
            'after':{'keypoints':len(after.points),'inside_mask':p.count_inside(after.points,exclusion,frame.shape),
                     'inside_original_bbox':p.count_inside(after.points,original_bbox_mask,frame.shape)},
            'descriptor_overlap_with_graphics':'UNKNOWN: detector exclusion has no unvalidated descriptor-footprint halo',
            'mask_path':None,'extraction':extraction}
        record['outside_mask_delta']=(record['after']['keypoints']-record['after']['inside_mask'])-(record['before']['keypoints']-record['before']['inside_mask'])
        record['outside_original_bbox_delta']=(record['after']['keypoints']-record['after']['inside_original_bbox'])-(record['before']['keypoints']-record['before']['inside_original_bbox'])
        if exclusion.any():
            path=output/'projected_masks'/(identifier+'.png');publish_image(path,exclusion.astype(np.uint8)*255)
            record.update(mask_path=str(path.relative_to(output)),mask_sha256=sha(path))
            path=output/'feature_cache'/(identifier+'.npz');path.parent.mkdir(exist_ok=True)
            with path.open('xb') as stream:np.savez_compressed(stream,points=after.points,descriptors=after.descriptors if after.descriptors is not None else np.empty((0,32),np.uint8))
            path.chmod(0o444);record.update(feature_path=str(path.relative_to(output)),feature_sha256=sha(path))
        view_records.append(record);view_cache[cache_key]=(after,record,exclusion)
        return view_cache[cache_key]

    for row in fixed:
        request=requests[row['item_id']];item_pairs=[]
        for index,attempt in enumerate(row['attempts']):
            pair_id=row['item_id']+':'+str(index);old=old_pairs[pair_id]
            q=crop(image(attempt['query_frame_key']),request['region']['bbox']);s=crop(image(attempt['source_frame_key']),attempt['source_bbox'])
            qkey=attempt['query_frame_key']+':target:'+__import__('json').dumps(request['region']['bbox']);skey=attempt['source_frame_key']+':'+attempt['source_view']
            qf,qr,qmask=view(q,qkey,request,attempt['timestamp_ms']);sf,sr,smask=view(s,skey,request,attempt['timestamp_ms'])
            evidence=measure(q,s,qf,sf)
            if not qmask.any() and not smask.any() and evidence['current_gate']['accepted']!=attempt['evidence']['current_gate']['accepted']:
                raise ValueError('Unmasked baseline reproduction differs')
            accepted=evidence['current_gate']['accepted']
            pair={'pair_id':pair_id,'item_id':row['item_id'],'attempt_index':index,'timestamp_ms':attempt['timestamp_ms'],
                'source_view':attempt['source_view'],'source_bbox':attempt['source_bbox'],
                'query_frame_key':attempt['query_frame_key'],'source_frame_key':attempt['source_frame_key'],
                'query_view_id':qr['view_id'],'source_view_id':sr['view_id'],
                'baseline_accepted':attempt['evidence']['current_gate']['accepted'],
                'old_post_match_accepted':old['fits']['confirmed_plus_likely_masked_refit']['accepted'],
                'pre_extraction_accepted':accepted,'new_evidence':evidence,
                'classification':'PARTIAL_SOURCE_CORRESPONDENCE' if accepted else 'NO_VERIFIED_SOURCE',
                'whole_region_provenance':'UNKNOWN','geometry_recomputed_from_scratch':True}
            item_pairs.append(pair);pairs.append(pair)
        selected={}
        for policy,field in [('baseline_crop_strict','baseline_accepted'),('old_post_match_exclusion','old_post_match_accepted'),('pre_extraction_confirmed_mask','pre_extraction_accepted')]:
            chosen=next((p for p in item_pairs if p[field]),item_pairs[0])
            selected[policy]={'pair_id':chosen['pair_id'],'accepted':chosen[field],
                'classification':'PARTIAL_SOURCE_CORRESPONDENCE' if chosen[field] else 'NO_VERIFIED_SOURCE','whole_region_provenance':'UNKNOWN'}
        assert selected['old_post_match_exclusion']['accepted']==old_predictions[row['item_id']]['selected']['confirmed_plus_likely_masked_refit']['accepted']
        predictions.append({'item_id':row['item_id'],'selected':selected})
    save(output/'feature_allocation.json',{'views':view_records,'semantics':'Counts outside masks/bboxes are candidate scene features, not semantic content truth'})
    save(output/'sealed_pair_diagnostics.json',{'pairs':pairs,'same_fixed_pairs':820,'geometry_recomputed':True})
    save(output/'sealed_predictions.json',{'predictions':predictions,'human_labels_read':False,
        'policy_sha256':sha(output/'preregistered_policy.json'),'semantic_seal_sha256':sha(output/'semantic_seal.json')})
    paths=[output/name for name in ['sealed_predictions.json','sealed_pair_diagnostics.json','feature_allocation.json','semantic_seal.json','preregistered_policy.json']]
    paths += [output/r[k] for r in view_records for k in ['mask_path','feature_path'] if r.get(k)]
    save(output/'execution_seal.json',{'sealed_at':datetime.now(timezone.utc).isoformat(),
        'sha256':{str(path.relative_to(output)):sha(path) for path in paths},
        'ablation_runtime_s':time.perf_counter()-started,'feature_extraction_s':feature_seconds,
        'semantic_runtime_s':semantic_seal['runtime_s'],'peak_rss_mib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
        'device':'CPU','gpu':None,'targets':len(predictions),'pairs':len(pairs),'human_file_access':'Denied by Python open allowlist',
        'model_calls':0,'retrieval_calls':0,'new_frames_decoded':0})
    print('Prediction seal:',len(predictions),'targets /',len(pairs),'pairs;',sum(r['masked_pixels']>0 for r in view_records),'masked view variants',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['prepare','semantics','ablate']);parser.add_argument('--output',type=Path,default=DEFAULT)
    args=parser.parse_args();{'prepare':prepare,'semantics':semantics,'ablate':ablate}[args.command](args.output.resolve())
