#!/usr/bin/env python3
"""Join frozen truth only AFTER the verification worker has sealed its predictions."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import subprocess

import cv2
import numpy as np

from run_content_support_verifier_v1 import DEFAULT, PREVIOUS, ROOT, FROZEN, read, save, sha, verify_protected
from ideogen_pipeline.regional_ground_truth.benchmark_v2 import verify_snapshot
from ideogen_pipeline.visual_provenance.fixed_candidate_verifier_v1 import binary_metrics, content_geometry
from ideogen_pipeline.visual_provenance.fingerprint import crop


def load_sealed(output):
    seal=read(output/'execution_seal.json')
    for name,key in [('sealed_predictions.json','predictions_sha256'),('pair_diagnostics.json','pairs_sha256'),('preregistered_policies.json','policy_sha256')]:
        if sha(output/name)!=seal[key]:raise ValueError('Sealed output mismatch: '+name)
    return read(output/'sealed_predictions.json'),read(output/'pair_diagnostics.json')


def analyze(output):
    verify_protected(output);truth=verify_snapshot(FROZEN)
    labels={r['item_id']:r for r in read(FROZEN/'per_item_results.json')}
    for record in truth['records']:
        human=labels[record['item_id']]['human'];normal=record['normalized']
        if any(human[k]!=normal[v] for k,v in [('provenance','provenance'),('composition','composition'),('confidence','provenance_confidence')]):
            raise ValueError('Evaluation projection disagrees with frozen raw truth')
    predictions,pair_list=load_sealed(output);pairs={p['pair_id']:p for p in pair_list}
    rows=[];policies=read(output/'preregistered_policies.json')['policies']
    for prediction in predictions['predictions']:
        truth_row=labels[prediction['item_id']]
        for policy,decision in prediction['selected'].items():
            pair=pairs[decision['pair_id']];center=pair['center']
            rows.append({'item_id':prediction['item_id'],'policy':policy,
                **{k:truth_row[k] for k in ['asset','title','timestamp_ms','target_region','human','split']},
                **decision,'source_timestamp_ms':pair['timestamp_ms'],'source_view':pair['source_view'],
                'overlay_support':center['overlay_support'],'residual_inliers':center['residual_inliers'],
                'non_overlay_inliers':center['non_overlay_inliers'],
                'grid':{k:v for k,v in center['grid'].items() if k!='cells'},
                'unmasked_grid':{k:v for k,v in center['unmasked_grid'].items() if k!='cells'},
                'candidate_confirmed':truth_row['human']['source_timestamp']['correct']=='YES',
                'chosen_time_confirmed':truth_row['human']['source_timestamp']['correct']=='YES' and pair['timestamp_ms']==truth_row['human']['source_timestamp']['candidate_ms']})
    by={name:{r['item_id']:r for r in rows if r['policy']==name} for name in policies}
    evaluation={'task':'Sparse source correspondence, not whole-region provenance accuracy',
        'selected':75,'source_truth':59,'inserted_truth':13,'mixed_truth':3,'unknown_truth':0,
        'excluded':read(output/'machine_inputs.json')['excluded'],
        'policy_sha256':sha(output/'preregistered_policies.json'),'policies':{},
        'limitations':['Previously exposed retrospective pilot, no fresh holdout.',
            '75 regions represent23 moments/5 families; negative examples are correlated.',
            'No semantic overlay masks ground truth. SUSPECTED may be genuine localized footage content.',
            'No source-side OCR/watermark masks, whole-pixel attribution, native-split truth or boundary truth.',
            'No explicit INSERTED prediction: TN and specificity unavailable.',
            'Source-time confirmations are machine-assisted; local source neighborhood is not retrieval or video optical flow.']}
    baseline=by['baseline_crop_strict'];residual=by['residual_consistent_gate'];overlay=by['non_overlay_support_gate']
    ablation=[]
    for name in policies:
        group=list(by[name].values());breakdowns={}
        dimensions={'source_family':lambda r:r['split']['source_group'],
            'region':lambda r:r['target_region']['name'],'composition':lambda r:r['human']['composition'],
            'source_label':lambda r:r['human']['provenance'],'overlay_support':lambda r:r['overlay_support'],
            'candidate_confirmed':lambda r:str(r['candidate_confirmed']),
            'chosen_time_confirmed':lambda r:str(r['chosen_time_confirmed']),
            'target_area':lambda r:str(r['target_region']['bbox'][2]*r['target_region']['bbox'][3]),
            'split':lambda r:r['split']['subset']}
        for dimension,key in dimensions.items():
            groups=defaultdict(list)
            for row in group:groups[key(row)].append(row)
            breakdowns[dimension]={key:binary_metrics(values) for key,values in groups.items()}
        transitions={kind:[r['item_id'] for r in group if r['human']['provenance'] in {'EXACT_SOURCE','TRANSFORMED_SOURCE'} and predicate(r)]
            for kind,predicate in {
                'source_recovered_vs_baseline':lambda r:r['accepted'] and not baseline[r['item_id']]['accepted'],
                'source_lost_vs_baseline':lambda r:not r['accepted'] and baseline[r['item_id']]['accepted'],
                'source_lost_vs_residual':lambda r:not r['accepted'] and residual[r['item_id']]['accepted']}.items()}
        metrics=binary_metrics(group)
        evaluation['policies'][name]={'metrics':metrics,'breakdown':breakdowns,'transitions':transitions,
            'whole_region_source_claims':sum(r['classification']=='WHOLE_REGION_SOURCE' for r in group),
            'decision_counts':dict(Counter(r['classification'] for r in group)),
            'rejection_reasons':dict(Counter(reason for r in group if not r['accepted'] for reason in r['reasons']))}
        ablation.append({'policy':name,**metrics,'source_recovered_vs_baseline':len(transitions['source_recovered_vs_baseline']),
            'source_lost_vs_baseline':len(transitions['source_lost_vs_baseline']),
            'source_lost_vs_residual':len(transitions['source_lost_vs_residual'])})
    if evaluation['policies']['baseline_crop_strict']['metrics']['TP']!=26:
        raise ValueError('Unchanged baseline did not reproduce26 source recoveries')
    confirmed={}
    for name in policies:
        selected=[]
        for item_id,row in by[name].items():
            if not row['candidate_confirmed']:continue
            t=row['human']['source_timestamp']['candidate_ms']
            attempts=[p for p in pair_list if p['item_id']==item_id and p['timestamp_ms']==t]
            selected.append({**row,'accepted':any(p['decisions'][name]['accepted'] for p in attempts)})
        confirmed[name]=binary_metrics(selected)
    mask_stats={'fitted_pairs':sum(p['center']['transform'] is not None for p in pair_list),
        'pairs_with_removed_postfit_outliers':sum(p['center']['removed_after_refinement']>0 for p in pair_list),
        'total_removed_points':sum(p['center']['removed_after_refinement'] for p in pair_list),
        'pairs_with_added_postfit_inliers':sum(p['center']['added_after_refinement']>0 for p in pair_list),
        'total_added_points':sum(p['center']['added_after_refinement'] for p in pair_list),
        'refit_mask_differs_from_previous':sum(p['center']['previous_opencv_mask']!=p['center']['opencv_inlier_mask'] for p in pair_list if p['center']['previous_opencv_mask']),
        'source_recovered':len(evaluation['policies']['residual_consistent_gate']['transitions']['source_recovered_vs_baseline']),
        'source_lost':len(evaluation['policies']['residual_consistent_gate']['transitions']['source_lost_vs_baseline'])}
    special=[]
    for label,item_id,t,view in [
        ('bobby_logo_111','item_0b448188ab7a1cca42279744',1899500,'right'),
        ('mark_logo_150','item_35dc97422f438b2e3cd09b4e',1136500,'right'),
        ('bobby_original_42','item_3da539b852b5d8f0a2ef09c4',1899500,'canvas')]:
        p=next(p for p in pair_list if p['item_id']==item_id and p['timestamp_ms']==t and p['source_view']==view)
        special.append({'name':label,'pair_id':p['pair_id'],'human_provenance':labels[item_id]['human']['provenance'],
            'opencv_inliers':p['center']['opencv_inliers'],'residual_inliers':p['center']['residual_inliers'],
            'overlay_support':p['center']['overlay_support'],'overlay_inlier_ratio':p['center']['overlay_inlier_ratio'],
            'non_overlay_inliers':p['center']['non_overlay_inliers'],'decisions':p['decisions'],
            'interpretation':'Logo-dominated fit is a prior visually inspected diagnostic, not an inserted-negative ground truth label.'})
    source_misses=[r for r in by['residual_consistent_gate'].values() if not r['accepted'] and r['human']['provenance'] in {'EXACT_SOURCE','TRANSFORMED_SOURCE'}]
    weak=[r['item_id'] for r in source_misses if max(p['center']['raw_matches'] for p in pair_list if p['item_id']==r['item_id'])<10]
    failures={'source_misses_residual':[{'item_id':r['item_id'],'human':r['human'],'reasons':r['reasons'],'pair_id':r['pair_id']} for r in source_misses],
        'insufficient_matches_all_fixed_candidates':weak,
        'source_lost_by_overlay_filtering':evaluation['policies']['non_overlay_support_gate']['transitions']['source_lost_vs_residual'],
        'logo_diagnostics':special,'mask_recomputation':mask_stats,
        'ambiguous_overlay_targets':{name:sum(r['overlay_support']=='UNKNOWN' for r in by[name].values()) for name in policies},
        'false_positives':{name:[r['item_id'] for r in by[name].values() if r['accepted'] and r['human']['provenance']=='INSERTED'] for name in policies},
        'causal_limits':'Match counts and gates give overlapping diagnostics, not causal percentages. Wrong candidate time has no labeled negative-time controls; missing content/blur and candidate errors are not identifiable separately.'}
    temporal={'center_pairs':len(pair_list),'coherent_pairs':sum(p['temporal']['accepted'] for p in pair_list),
        'source_recovered_vs_residual':sum(r['accepted'] and not residual[i]['accepted'] and r['human']['provenance'] in {'EXACT_SOURCE','TRANSFORMED_SOURCE'} for i,r in by['temporal_content_consistency_gate'].items()),
        'source_lost_vs_residual':len(evaluation['policies']['temporal_content_consistency_gate']['transitions']['source_lost_vs_residual']),
        'flatness_distribution':{'median':float(np.median([p['temporal']['support_flatness'] for p in pair_list if p['temporal']['support_flatness'] is not None]))},
        'interpretation':'E is confirmation-only, so it cannot recover a center that fails B. Neighboring stationary graphics and video both persist; flatness is not a semantic verdict.'}
    save(output/'per_item_results.json',rows);save(output/'evaluation.json',evaluation)
    save(output/'ablation.json',{'rows':ablation,'policies_independent':'E=B+temporal; F=D AND E. No thresholds altered after scoring.','partial_only':True})
    save(output/'confirmed_candidate_evaluation.json',confirmed)
    save(output/'failure_analysis.json',failures);save(output/'residual_findings.json',mask_stats);save(output/'temporal_findings.json',temporal)
    save(output/'protected_after_evaluation.json',verify_protected(output))
    print(json.dumps({'ablation':ablation,'mask':mask_stats,'temporal':temporal},indent=2))


def render(output):
    _,pair_list=load_sealed(output);pairs={p['pair_id']:p for p in pair_list}
    rows=read(output/'per_item_results.json');labels={r['item_id']:r for r in rows if r['policy']=='residual_consistent_gate'}
    inputs={r['item_id']:r for r in read(output/'machine_inputs.json')['requests']}
    frames=read(PREVIOUS/'frame_cache_manifest.json');specs={};unavailable=[]
    for category,predicate in {
        'exact_source_success':lambda r:r['accepted'] and r['human']['provenance']=='EXACT_SOURCE',
        'crop_reframe_success':lambda r:r['accepted'] and (r['target_region']['name']!='canvas' or r['human']['provenance']=='TRANSFORMED_SOURCE'),
        'inserted_negative':lambda r:not r['accepted'] and r['human']['provenance']=='INSERTED',
        'mixed_example':lambda r:r['human']['provenance']=='MIXED_SOURCE_AND_INSERT',
        'false_negative':lambda r:not r['accepted'] and r['human']['provenance'] in {'EXACT_SOURCE','TRANSFORMED_SOURCE'}}.items():
        row=next((r for r in labels.values() if predicate(r)),None)
        if row:specs[category]=pairs[row['pair_id']]
        else:unavailable.append(category)
    for category,identifier in [('bobby_logo_failure','bobby_logo_111'),('mark_logo_failure','mark_logo_150')]:
        case=next(r for r in read(output/'failure_analysis.json')['logo_diagnostics'] if r['name']==identifier)
        specs[category]=pairs[case['pair_id']]
    recovered=next((r for r in labels.values() if r['accepted'] and not next(x for x in rows if x['policy']=='baseline_crop_strict' and x['item_id']==r['item_id'])['accepted']),None)
    if recovered:specs['residual_recovery']=pairs[recovered['pair_id']]
    else:
        unavailable.append('residual_recall_recovery_none_observed')
        corrected=next((p for p in pair_list if p['center']['removed_after_refinement']>0),None)
        if corrected:specs['residual_measurement_corrected_not_recovery']=corrected
    examples=[]
    def letterbox(image):
        h,w=image.shape[:2];extent=(round(w*512/max(w,h)),round(h*512/max(w,h)))
        result=np.zeros((512,512,3),np.uint8);x,y=(512-extent[0])//2,(512-extent[1])//2
        result[y:y+extent[1],x:x+extent[0]]=cv2.resize(image,extent)
        return result
    for category,pair in specs.items():
        request=inputs[pair['item_id']];center=pair['center']
        edited=cv2.imread(str(PREVIOUS/frames[pair['query_frame_key']]['path']))
        source=cv2.imread(str(PREVIOUS/frames[pair['source_frame_key']]['path']))
        target=crop(edited,request['region']['bbox']);source_view=crop(source,pair['source_bbox'])
        left,right=letterbox(source_view),letterbox(target)
        def correspondence(mask):
            panel=np.concatenate([left.copy(),right.copy()],axis=1)
            for a,b,keep in zip(center['source_points'],center['query_points'],mask):
                if keep:cv2.line(panel,tuple(np.rint(a).astype(int)),tuple(np.rint(np.asarray(b)+[512,0]).astype(int)),(130,210,160),1,cv2.LINE_AA)
            return panel
        raw=correspondence([True]*len(center['query_points']))
        opencv=correspondence(center['opencv_inlier_mask']);residual=correspondence(center['residual_mask'])
        non_overlay=correspondence(center['non_overlay_mask'])
        grid=right.copy();offset,extent=content_geometry(target.shape)
        max_count=max((cell['inliers'] for cell in center['grid']['cells']),default=0)
        for cell in center['grid']['cells']:
            x,y,w,h=cell['bbox'];a=tuple(np.rint(offset+extent*[x,y]).astype(int));b=tuple(np.rint(offset+extent*[x+w,y+h]).astype(int))
            intensity=cell['inliers']/max_count if max_count else 0
            layer=grid.copy();cv2.rectangle(layer,a,b,(100,65+int(120*intensity),175),-1)
            grid=cv2.addWeighted(layer,.3 if intensity else .05,grid,.7 if intensity else .95,0)
            cv2.rectangle(grid,a,b,(140,145,155),1);cv2.putText(grid,str(cell['inliers']),(a[0]+3,a[1]+16),0,.4,(255,255,255),1)
        overlays=right.copy()
        for box in center['overlay_boxes']:
            x,y,w,h=box['bbox'];a=tuple(np.rint(offset+extent*[x,y]).astype(int));b=tuple(np.rint(offset+extent*[x+w,y+h]).astype(int))
            cv2.rectangle(overlays,a,b,(90,190,230),2)
        projected=right.copy()
        if center['transform'] is not None:
            source_offset,source_extent=content_geometry(source_view.shape)
            corners=np.array([source_offset,source_offset+[source_extent[0],0],source_offset+source_extent,source_offset+[0,source_extent[1]]])
            matrix=np.asarray(center['transform']);polygon=corners@matrix[:,:2].T+matrix[:,2]
            cv2.polylines(projected,[np.rint(polygon).astype(np.int32)],True,(225,190,100),2)
        panels={'edited_target':target,'source_candidate':source,'raw_matches':raw,'opencv_inliers':opencv,
            'residual_inliers':residual,'support_grid':grid,'suspected_overlays':overlays,
            'non_overlay_matches':non_overlay,'projected_transform':projected}
        folder=output/'cases'/category;folder.mkdir(parents=True,exist_ok=True);files={}
        for name,panel in panels.items():
            path=folder/(name+'.jpg')
            if path.exists():raise ValueError('Case output already exists')
            if not cv2.imwrite(str(path),panel,[cv2.IMWRITE_JPEG_QUALITY,90]):raise ValueError('Cannot save evidence panel')
            path.chmod(0o444);files[name]={'path':str(path.relative_to(output)),'sha256':sha(path)}
        example={'category':category,'pair_id':pair['pair_id'],'item_id':pair['item_id'],
            'human':labels[pair['item_id']]['human'],'target_region':request['region'],
            'source_timestamp_ms':pair['timestamp_ms'],'source_view':pair['source_view'],
            'decisions':pair['decisions'],'metrics':{k:center[k] for k in ['raw_matches','opencv_inliers','residual_inliers','overlay_support','overlay_inlier_ratio','non_overlay_inliers','grid','unmasked_grid']},
            'temporal':pair['temporal'],'images':files,
            'legend':'Source view left, edited target right. Green=actual saved correspondences; grid counts actual residual inliers; yellow boxes=SUSPECTED/recorded regions, not semantic logo ground truth.'}
        save(folder/'case.json',example);examples.append(example)
    save(output/'cases/index.json',{'examples':examples,'unavailable':unavailable})
    save(output/'system_lab_projection.json',{'schema_version':'content_support_experiment_projection_v1',
        'read_only':True,'execution_enabled':False,'whole_region_claims_enabled':False,
        'chain':['edited_target','fixed_candidate','raw_matches','residual_inliers','overlay_suspicion','spatial_support','local_temporal_consistency','decision'],
        'examples':examples,'ablation':read(output/'ablation.json'),'runtime':read(output/'runtime.json')})


def diagnose_solutions(output):
    """Read-only accounting for follow-up research; no new gate, fit or prediction."""
    _,pair_list=load_sealed(output);pairs={p['pair_id']:p for p in pair_list}
    rows=read(output/'per_item_results.json')
    b={r['item_id']:r for r in rows if r['policy']=='residual_consistent_gate'}
    overlay={r['item_id']:r for r in rows if r['policy']=='non_overlay_support_gate'}
    records=[]
    for row in b.values():
        p=pairs[row['pair_id']];center=p['center']
        outside=(sum(state=='OUTSIDE_RECORDED_OR_SUSPECTED_MASK' for state in center['overlay_membership'])
                 if center['overlay_support']!='UNKNOWN' else None)
        records.append({'item_id':row['item_id'],'pair_id':p['pair_id'],
            'human':row['human']['provenance'],'B_accepted':row['accepted'],
            'C_accepted':overlay[row['item_id']]['accepted'],
            'mask_state_for_B_hypothesis':center['overlay_support'],
            'raw_correspondences':center['raw_matches'],'raw_unmasked_correspondences':outside,
            'unmasked_residual_inliers':center['non_overlay_inliers'],
            'unmasked_outlier_pool':outside-center['non_overlay_inliers'] if outside is not None else None,
            'refit_upper_bound_below_16':outside<16 if outside is not None else None})
    lost=[r for r in records if r['B_accepted'] and not r['C_accepted'] and r['human'] in {'EXACT_SOURCE','TRANSFORMED_SOURCE'}]
    special=[]
    for example in read(output/'failure_analysis.json')['logo_diagnostics']:
        p=pairs[example['pair_id']];center=p['center']
        outside=sum(s=='OUTSIDE_RECORDED_OR_SUSPECTED_MASK' for s in center['overlay_membership'])
        special.append({'name':example['name'],'pair_id':p['pair_id'],
            'raw_matches':center['raw_matches'],'raw_unmasked_correspondences':outside,
            'unmasked_residual_inliers':center['non_overlay_inliers'],
            'refit_upper_bound_below_16':outside<16})
    new_pairs=[p for p in pair_list if p['decisions']['residual_consistent_gate']['accepted'] and not p['decisions']['baseline_crop_strict']['accepted']]
    selections=[]
    if new_pairs:selections.append(('residual_pair_improved_no_new_target',new_pairs[0]))
    for record in lost:
        if record['mask_state_for_B_hypothesis']!='UNKNOWN':selections.append(('mask_filtered_'+record['item_id'],pairs[record['pair_id']]))
    frames=read(PREVIOUS/'frame_cache_manifest.json');inputs={r['item_id']:r for r in read(output/'machine_inputs.json')['requests']}
    images=[]
    for category,pair in selections:
        request=inputs[pair['item_id']];center=pair['center']
        edited=cv2.imread(str(PREVIOUS/frames[pair['query_frame_key']]['path']))
        source=cv2.imread(str(PREVIOUS/frames[pair['source_frame_key']]['path']))
        target=crop(edited,request['region']['bbox']);source=crop(source,pair['source_bbox'])
        def box(frame):
            h,w=frame.shape[:2];size=(round(w*512/max(w,h)),round(h*512/max(w,h)))
            canvas=np.zeros((512,512,3),np.uint8);x,y=(512-size[0])//2,(512-size[1])//2
            canvas[y:y+size[1],x:x+size[0]]=cv2.resize(frame,size)
            return canvas
        panel=np.concatenate([box(source),box(target)],axis=1)
        for src,dst,keep,unmasked in zip(center['source_points'],center['query_points'],center['residual_mask'],center['non_overlay_mask']):
            if keep:cv2.line(panel,tuple(np.rint(src).astype(int)),tuple(np.rint(np.asarray(dst)+[512,0]).astype(int)),
                (130,210,160) if unmasked else (90,160,240),1,cv2.LINE_AA)
        folder=output/'cases_supplement';folder.mkdir(exist_ok=True);path=folder/(category+'.jpg')
        if path.exists():raise ValueError('Supplement already exists')
        if not cv2.imwrite(str(path),panel,[cv2.IMWRITE_JPEG_QUALITY,90]):raise ValueError('Cannot save supplement')
        path.chmod(0o444)
        images.append({'category':category,'pair_id':pair['pair_id'],'item_id':pair['item_id'],
            'image':{'path':str(path.relative_to(output)),'sha256':sha(path)},
            'legend':'Residual matches: green outside masks, amber inside suspected/recorded masks. Not semantic pixel truth.',
            'decisions':pair['decisions']})
    save(output/'solution_diagnostics.json',{'read_only':True,'new_predictions':False,
        'mask_loss_accounting':dict(Counter('mask_evidence_missing' if r['mask_state_for_B_hypothesis']=='UNKNOWN' else 'known_or_suspected_mask_filtering' for r in lost)),
        'baseline_pair_accepted':sum(p['decisions']['baseline_crop_strict']['accepted'] for p in pair_list),
        'residual_pair_accepted':sum(p['decisions']['residual_consistent_gate']['accepted'] for p in pair_list),
        'new_residual_accepted_pairs':len(new_pairs),'new_residual_accepted_targets':0,
        'logo_raw_match_accounting':special,'selected_target_accounting':records,
        'additional_real_cases':images,
        'solution_hypothesis':'Current C filters only final-transform inliers. Genuine footage correspondences may remain among rejected raw matches. Test masking before geometric estimation first; if fewer than16 raw unmasked matches remain, a refit alone cannot meet the unchanged gate and masked feature reallocation may be needed.',
        'limitations':'This is accounting, not a masked-refit benchmark or a learned-model performance claim.'})


def audit_resolution(output):
    """Metadata-only solution research: quantify crop-after-thumbnail resampling."""
    _,pairs=load_sealed(output)
    requests={r['item_id']:r for r in read(output/'machine_inputs.json')['requests']}
    media={}
    for request in requests.values():
        for key in ['edited_path','source_path']:
            path=request[key]
            if path in media:continue
            process=subprocess.run(['ffprobe','-v','error','-select_streams','v:0',
                '-show_entries','stream=width,height:stream_side_data=rotation','-of','json',path],
                capture_output=True,text=True,check=True,timeout=15)
            stream=json.loads(process.stdout)['streams'][0]
            rotations=[s['rotation'] for s in stream.get('side_data_list',[]) if 'rotation' in s]
            media[path]={'width':stream['width'],'height':stream['height'],'recorded_rotation':rotations or None}
    rows=[]
    for pair in pairs:
        request=requests[pair['item_id']];center=pair['center'];entry={'pair_id':pair['pair_id'],'item_id':pair['item_id']}
        for name,path,bbox,current_shape in [
            ('query',request['edited_path'],request['region']['bbox'],center['query_shape']),
            ('source',request['source_path'],pair['source_bbox'],center['source_shape'])]:
            info=media[path];w,h=info['width'],info['height'];x,y,bw,bh=bbox
            if info['recorded_rotation'] and any(abs(r)%180 for r in info['recorded_rotation']):w,h=h,w
            roi=[max(1,round((y+bh)*h)-round(y*h)),max(1,round((x+bw)*w)-round(x*w))]
            native_long=max(roi);current_long=max(current_shape[:2])
            entry[name]={'native_roi_shape':roi,'current_thumbnail_roi_shape':current_shape[:2],
                'native_crop_before_512_headroom':min(512,native_long)/min(current_long,native_long),
                'interpretation':'Potential linear sampling headroom, not a measured feature/accuracy gain.'}
        rows.append(entry)
    save(output/'solution_resolution_audit.json',{'read_only':True,'new_predictions':False,'new_frame_decodes':0,
        'metadata_probes':len(media),'media':media,'pairs':rows,
        'source_pairs_with_headroom':sum(r['source']['native_crop_before_512_headroom']>1 for r in rows),
        'query_pairs_with_headroom':sum(r['query']['native_crop_before_512_headroom']>1 for r in rows),
        'source_headroom_values':dict(Counter(str(round(r['source']['native_crop_before_512_headroom'],4)) for r in rows)),
        'query_headroom_values':dict(Counter(str(round(r['query']['native_crop_before_512_headroom'],4)) for r in rows)),
        'implementation_evidence':['visual_provenance/benchmark.py:decode scales entire frame to512',
            'run_fixed_candidate_verifier_v1.py:source/query crop applied after decode',
            'reverse_edit/visual_alignment.py:describe_frame resizes that crop to512 again'],
        'next_hypothesis':'Crop at native resolution before resizing to512; preserve the same target, candidate time, ORB budget and geometry gates. This may supply real detail rather than enlarging thumbnail pixels.',
        'limits':'Metadata and sampling geometry do not prove the new representation will match. Full-canvas and long-edge-preserving crops may have no benefit.'})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('phase',choices=['evaluate','render','diagnose-solutions','audit-resolution'])
    parser.add_argument('--output',type=Path,default=DEFAULT);args=parser.parse_args()
    {'evaluate':analyze,'render':render,'diagnose-solutions':diagnose_solutions,'audit-resolution':audit_resolution}[args.phase](args.output.resolve())
