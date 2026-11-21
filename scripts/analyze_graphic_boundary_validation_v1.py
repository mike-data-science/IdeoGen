#!/usr/bin/env python3
"""Real semantic/mask galleries; post-prediction-seal evaluation only."""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path

import cv2
import numpy as np

from run_fixed_candidate_verifier_v1 import ROOT,read,save,sha
from run_graphic_boundary_validation_v1 import DEFAULT,CATALOG,PREVIOUS,publish_image
from analyze_reusable_graphic_verifier_v1 import tile,text,pair_panel
from ideogen_pipeline.visual_provenance.fingerprint import crop
from ideogen_pipeline.visual_provenance.fixed_candidate_verifier_v1 import binary_metrics,content_geometry
from ideogen_pipeline.visual_provenance.graphic_boundary_validation_v1 import expanded


def verify(output,predictions=False):
    names=['semantic_seal.json']+(['execution_seal.json'] if predictions else [])
    for name in names:
        for path,digest in read(output/name)['sha256'].items():
            if sha(output/path)!=digest:raise ValueError('Seal changed: '+path)
    changed=[path for path,digest in read(output/'input_audit.json')['protected_sha256'].items() if sha(ROOT/path)!=digest]
    if changed:raise ValueError('Protected evidence changed: '+repr(changed))


def source_image(key,inputs):
    rec=inputs['source_frames'][key]
    image=cv2.imread(str((CATALOG if rec['root']=='catalog' else PREVIOUS)/rec['path']))
    if image is None:raise ValueError('Pinned source frame unavailable')
    return image


def overlay(image,mask,color):
    result=image.copy();result[mask]=(.45*result[mask]+.55*np.array(color)).astype(np.uint8)
    return result


def fmt(value):return 'UNKNOWN' if value is None else f'{value:.4f}'


def gallery(output):
    verify(output);inputs=read(output/'machine_inputs.json');semantics=read(output/'sealed_semantic_decisions.json')
    decisions={r['graphic_identity_id']:r for r in semantics['decisions']+semantics['controls']}
    masks={r['graphic_identity_id']:r for r in read(output/'sealed_masks.json')['masks']}
    evidence=read(output/'identity_evidence.json')['identities'];config=read(output/'preregistered_policy.json');rows=[]
    for item in evidence:
        key=item['graphic_identity_id'];m=item['measurements'];decision=decisions[key];record=masks[key]
        anchor=source_image(record['anchor_frame_id'],inputs);bbox=record['bbox']
        candidate=cv2.imread(str(output/record['candidate_path']),cv2.IMREAD_GRAYSCALE)>0
        active=cv2.imread(str(output/record['active_path']),cv2.IMREAD_GRAYSCALE)>0
        boxed=anchor.copy();h,w=anchor.shape[:2];x,y,bw,bh=bbox
        cv2.rectangle(boxed,(round(x*w),round(y*h)),(round((x+bw)*w),round((y+bh)*h)),(0,200,240),2)
        ring_bbox=expanded(bbox,config['pixel_support']['ring_margin_normalized'])
        panels=[tile(boxed,'Original recurrence/control bbox')[0],
                tile(crop(overlay(anchor,candidate,(0,185,250)),bbox),'Stable candidate core - not automatically active')[0],
                tile(crop(overlay(anchor,active,(90,220,100)),ring_bbox),'Active mask + immediate neighboring scene')[0]]
        for support in m['observed_frames'][:3]:
            frame=source_image(support['frame_id'],inputs);found=support['localization'];x,y,bw,bh=found['bbox'];H,W=frame.shape[:2]
            cv2.rectangle(frame,(round(x*W),round(y*H)),(round((x+bw)*W),round((y+bh)*H)),(0,200,240),2)
            ring=support['ring_geometry'];label=f"{support['timestamp_ms']/1000:.2f}s / context {support['context_group']}"
            if ring['valid']:
                ao,ae=content_geometry(anchor.shape);to,te=content_geometry(frame.shape)
                center=np.array([bbox[0]+bbox[2]/2,bbox[1]+bbox[3]/2])*ae+ao
                matrix=np.array(ring['transform']);pred=(center@matrix[:,:2].T+matrix[:,2]-to)/te*[W,H]
                patch=((x+bw/2)*W,(y+bh/2)*H)
                cv2.arrowedLine(frame,tuple(np.int32(np.clip(pred,-10000,10000))),tuple(np.int32(patch)),(255,150,60),2)
                label+=' ring/patch delta '+fmt(ring['scene_candidate_center_distance'])
            else:label+=' | ring geometry UNKNOWN'
            panels.append(tile(frame,label)[0])
        while len(panels)<6:panels.append(tile(np.zeros_like(anchor),'No independent localization recorded')[0])
        information=np.full((180,1440,3),(25,21,18),np.uint8)
        text(information,[key+' | '+decision['semantic_state']+' | '+decision['lock_state'],
            'position std '+fmt(m['position_std'])+' | scale CV '+fmt(m['scale_cv'])+' | stable core '+str(m['refined_mask_pixels'])+' pixels | core/bbox '+fmt(m['refined_bbox_ratio']),
            'ring models '+str(m['ring_models'])+' | disagree '+str(m['disagreeing_ring_models'])+' | agree '+str(m['agreeing_ring_models'])+' | changing rings '+str(m['changed_rings']),
            'Why / uncertainty: '+('; '.join(decision['uncertainty_reasons']) or 'Preregistered independent layer tests passed'),
            'Far-frame geometry is not optical flow. OCR and alpha evidence UNKNOWN.',
            'Orange = diagnostic candidate support. Green = eligible primary mask; controls never enter mask catalog.'])
        canvas=np.vstack([np.hstack(panels[:3]),np.hstack(panels[3:6]),information])
        path=output/'galleries'/(key+'.jpg');publish_image(path,canvas)
        rows.append({'graphic_identity_id':key,'path':str(path.relative_to(output)),'sha256':sha(path),
                     'semantic_state':decision['semantic_state'],'negative_control':item['negative_control']})
    save(output/'galleries/index.json',{'galleries':rows,'human_truth_read':False,'imagery':'Actual independent source frames and measured support, not illustrations'})
    print('Rendered',len(rows),'semantic/control galleries; no human truth loaded')


def evaluate(output):
    verify(output,True)
    # Only after both semantic and prediction seals have been verified.
    truth=read(ROOT/'artifacts/regional_visual_provenance_v2/per_item_results.json')
    if len(truth)!=80 or len({r['item_id'] for r in truth})!=80:raise ValueError('Frozen80 invalid')
    humans={r['item_id']:r for r in truth};predictions=read(output/'sealed_predictions.json')['predictions']
    pairs=read(output/'sealed_pair_diagnostics.json')['pairs'];by_item=defaultdict(list)
    for pair in pairs:by_item[pair['item_id']].append(pair)
    if len(predictions)!=75 or len({r['item_id'] for r in predictions})!=75 or len(pairs)!=820:raise ValueError('Fixed cohort changed')
    rows=defaultdict(list)
    for prediction in predictions:
        human=humans[prediction['item_id']]
        for policy,selected in prediction['selected'].items():
            rows[policy].append({'item_id':human['item_id'],'human':human['human'],'region':human['target_region']['name'],
                'source_family':human['split']['source_group'],'asset':human['asset'],
                'composition':human['human']['composition'],'candidate_confirmed':human['human']['source_time_correct'],**selected})
    metrics={policy:binary_metrics(values) for policy,values in rows.items()};breakdown={}
    for policy,values in rows.items():
        breakdown[policy]={key:{str(group):binary_metrics([r for r in values if r[key]==group]) for group in sorted({r[key] for r in values},key=str)} for key in ['region','source_family','asset','composition','candidate_confirmed']}
    baseline={r['item_id']:r for r in rows['baseline_crop_strict']};candidate=rows['pre_extraction_confirmed_mask']
    gained=[r['item_id'] for r in candidate if r['accepted'] and not baseline[r['item_id']]['accepted'] and r['human']['provenance'] in {'EXACT_SOURCE','TRANSFORMED_SOURCE'}]
    lost=[r['item_id'] for r in candidate if not r['accepted'] and baseline[r['item_id']]['accepted'] and r['human']['provenance'] in {'EXACT_SOURCE','TRANSFORMED_SOURCE'}]
    false=[r['item_id'] for r in candidate if r['accepted'] and r['human']['provenance']=='INSERTED']
    allocation=read(output/'feature_allocation.json')['views'];views={r['view_id']:r for r in allocation}
    semantics=read(output/'sealed_semantic_decisions.json');counts=Counter(r['semantic_state'] for r in semantics['decisions'])
    control_counts=Counter(r['semantic_state'] for r in semantics['controls']);mask_records=read(output/'sealed_masks.json')['masks']
    touched=[r for r in allocation if r['masked_pixels']>0]
    role_coverage={}
    for role in ['query','source']:
        all_keys={pair[role+'_frame_key'] for pair in pairs};masked_keys={pair[role+'_frame_key'] for pair in pairs if views[pair[role+'_view_id']]['masked_pixels']>0}
        role_coverage[role]={'physical_frames':len(all_keys),'touched':len(masked_keys),'fraction':len(masked_keys)/len(all_keys)}
    safety={'confirmed_graphic_identities':counts['CONFIRMED_GRAPHIC_OVERLAY'],'confirmed_scene_identities':counts['CONFIRMED_SCENE_CONTENT'],
        'unknown_identities':counts['UNKNOWN'],'negative_controls':dict(control_counts),
        'proposed_real_controls_left_unmasked':sum(r['semantic_state']!='CONFIRMED_GRAPHIC_OVERLAY' for r in semantics['controls']),
        'negative_control_semantic_accuracy':'NOT_MEASURED: inspection proposals, not independent per-pixel semantic labels',
        'view_variants':len(allocation),'unique_frame_views':len({r['frame_view_key'] for r in allocation}),
        'masked_variants':len(touched),'physical_frame_coverage':role_coverage,
        'original_feature_centers_excluded':sum(r['before']['inside_mask'] for r in touched),
        'after_feature_centers_in_exclusion':sum(r['after']['inside_mask'] for r in touched),
        'outside_validated_mask_keypoint_delta':sum(r['outside_mask_delta'] for r in touched),
        'outside_original_bbox_keypoint_delta':sum(r['outside_original_bbox_delta'] for r in touched),
        'source_label_targets_gained':gained,'source_label_targets_lost':lost,'false_source_claims_introduced':false,
        'valid_per_point_content_correspondence_gains_or_losses':None,
        'why_unknown':'Region-level human truth does not label graphic boundaries, descriptor footprints or individual matches; variant counts are not independent samples.'}
    diagnostics={}
    for name,item,t,view in [('Bobby','item_0b448188ab7a1cca42279744',1899500,'right'),
                             ('Mark','item_35dc97422f438b2e3cd09b4e',1136500,'right'),
                             ('Anton','item_f0560107b290673bb0b31c68',337644,'canvas')]:
        pair=next(p for p in by_item[item] if p['timestamp_ms']==t and p['source_view']==view)
        old=next(r for r in read(PREVIOUS/'worker_results.json')['results'] if r['item_id']==item)['attempts'][pair['attempt_index']]['evidence']
        diagnostics[name]={'pair_id':pair['pair_id'],'before':{'query_keypoints':old['query_keypoints'],'source_keypoints':old['source_keypoints'],
             'matches':old['ratio_test_matches'],'inliers':old['inliers'],'accepted':pair['baseline_accepted']},
            'after':{'query_keypoints':pair['new_evidence']['query_keypoints'],'source_keypoints':pair['new_evidence']['source_keypoints'],
             'matches':pair['new_evidence']['ratio_test_matches'],'inliers':pair['new_evidence']['inliers'],'accepted':pair['pre_extraction_accepted']},
            'query_feature_allocation':views[pair['query_view_id']],'source_feature_allocation':views[pair['source_view_id']]}
    negatives=[]
    for row in candidate:
        if row['accepted'] or row['human']['provenance'] not in {'EXACT_SOURCE','TRANSFORMED_SOURCE'}:continue
        sample=by_item[row['item_id']];reasons=Counter(p['new_evidence']['early_rejection'] or p['new_evidence']['current_gate']['reason'] for p in sample)
        negatives.append({'item_id':row['item_id'],'truth':row['human']['provenance'],'causal_category':'J_UNKNOWN',
            'operational_gate_rejections':dict(reasons),'masked_pair_hypotheses':sum(views[p['query_view_id']]['masked_pixels']>0 or views[p['source_view_id']]['masked_pixels']>0 for p in sample)})
    save(output/'evaluation.json',{'cohort':{'targets':75,'source':59,'inserted':13,'mixed':3,'excluded_unknown_without_candidates':5},
        'metrics':metrics,'breakdown':breakdown,'mask_safety':safety,'diagnostics':diagnostics,
        'seals_verified_before_truth':True,'fresh_holdout':False,'whole_region_claims':0,
        'limitations':['No independent semantic mask truth','Exposed and correlated80-item pilot','Fixed candidates cannot measure retrieval failure fraction',
            'Exact/Transformed are human labels, not assigned by affine geometry. Unknown/insert abstention is not a true negative.']})
    save(output/'failure_analysis.json',{'source_abstentions':negatives,'diagnostics':diagnostics,
        'taxonomy':{'A_no_reusable_graphic_issue':None,'B_removed_graphic_but_no_content_texture':None,
                    'C_graphic_mask_uncertain':None,'D_scene_object_confused_with_graphic':None,
                    'E_wrong_source_timestamp':None,'F_crop_too_small':None,'G_scale_perspective':None,
                    'H_low_texture':None,'I_insufficient_retrieval':None,'J_unresolved_source_abstentions':len(negatives)},
        'reason':'Geometric gate flags, missing masks and region-level truth do not establish mutually exclusive causal counts. Retrieval was held fixed, not evaluated.'})
    failed=bool(false) or any(r['semantic_state']=='CONFIRMED_GRAPHIC_OVERLAY' for r in semantics['controls']) or next(d for d in semantics['decisions'] if d['graphic_identity_id']=='graphic_957ad1ec872db584d8f2')['semantic_state']=='CONFIRMED_GRAPHIC_OVERLAY'
    save(output/'architecture_decision.json',{'decision':'REJECT' if failed else 'CONTINUE_EXPERIMENT_NO_PROMOTION',
        'reason':'Added false source claim or real-scene control mask' if failed else 'Operational masks need independent semantic/boundary truth and generalization validation; no automatic promotion.',
        'graphic_contamination_sufficiently_controlled':False,'mask_semantic_precision':None,
        'target_recall_gain':len(gained)-len(lost),'false_source_claims_introduced':len(false),
        'orb_role':'Second-stage correspondence evidence, not whole-region source proof',
        'recall_loss_caused_by_local_descriptors_percent':None,'retrieval_vs_verification_percent':None,
        'why_unidentifiable':'Fixed candidate pool, no per-point graphic truth, no incorrect-time controls; descriptor, time and spatial ambiguity remain confounded.',
        'learned_embeddings_justified':False,
        'next_experiment':'Independent semantic mask/boundary audit with descriptor-footprint contamination controls, frozen on external source clips; do not tune the current80 labels.',
        'future_model_roles':[{'method':'SSCD','role':'copy-candidate retrieval/reranking, not pixel proof'},
            {'method':'DINOv2','role':'regional similarity hypotheses/reranking'},
            {'method':'CLIP','role':'semantic candidate retrieval, not exact-origin verification'},
            {'method':'DINOv2 + FAISS','role':'indexed regional candidate retrieval'},
            {'method':'SSCD + FAISS','role':'indexed copy-candidate retrieval'}],
        'current_retrieval_replacement_supported':False,'production_changed':False})
    save(output/'per_item_results.json',{'rows':dict(rows),'labels_read_only':True})
    print(json.dumps({policy:{k:v for k,v in result.items() if k in ['TP','FP','FN','abstentions']} for policy,result in metrics.items()},indent=2))


def cases(output):
    verify(output,True);evaluation=read(output/'evaluation.json');inputs=read(PREVIOUS/'machine_inputs.json')
    requests={r['item_id']:r for r in inputs['requests']};fm=read(PREVIOUS/'frame_cache_manifest.json')
    pairs=read(output/'sealed_pair_diagnostics.json')['pairs'];pairmap={p['pair_id']:p for p in pairs};views={r['view_id']:r for r in read(output/'feature_allocation.json')['views']}
    predictions=read(output/'sealed_predictions.json')['predictions'];human={r['item_id']:r for r in read(ROOT/'artifacts/regional_visual_provenance_v2/per_item_results.json')}
    chosen=[(name,record['pair_id']) for name,record in evaluation['diagnostics'].items()]
    for label,name in [('EXACT_SOURCE','Exact-source control'),('TRANSFORMED_SOURCE','Transformed-source control'),('INSERTED','Inserted control'),('MIXED_SOURCE_AND_INSERT','Mixed control')]:
        found=next(r for r in predictions if human[r['item_id']]['human']['provenance']==label)
        chosen.append((name,found['selected']['pre_extraction_confirmed_mask']['pair_id']))
    for item in evaluation['mask_safety']['false_source_claims_introduced'][:2]:
        found=next(r for r in predictions if r['item_id']==item);chosen.append(('New false-source claim',found['selected']['pre_extraction_confirmed_mask']['pair_id']))
    index=[]
    for name,key in chosen:
        pair=pairmap[key];request=requests[pair['item_id']]
        query=crop(cv2.imread(str(PREVIOUS/fm[pair['query_frame_key']]['path'])),request['region']['bbox']);source=crop(cv2.imread(str(PREVIOUS/fm[pair['source_frame_key']]['path'])),pair['source_bbox'])
        qrec,srec=views[pair['query_view_id']],views[pair['source_view_id']]
        qm=cv2.imread(str(output/qrec['mask_path']),cv2.IMREAD_GRAYSCALE)>0 if qrec['mask_path'] else np.zeros(query.shape[:2],bool)
        sm=cv2.imread(str(output/srec['mask_path']),cv2.IMREAD_GRAYSCALE)>0 if srec['mask_path'] else np.zeros(source.shape[:2],bool)
        evidence=pair['new_evidence'];qp=np.float32(evidence['query_match_points']).reshape(-1,2);sp=np.float32(evidence['source_match_points']).reshape(-1,2)
        panels=[tile(query,name+' | target '+request['region']['name'])[0],tile(source,f"Fixed source {pair['timestamp_ms']/1000:.3f}s")[0],
            np.hstack([tile(overlay(query,qm,(80,220,100)),'Edited active mask',(240,300))[0],tile(overlay(source,sm,(80,220,100)),'Source active mask',(240,300))[0]]),
            pair_panel(query,source,qp,sp,np.ones(len(qp),bool),'Fresh post-extraction matches'),
            pair_panel(query,source,qp,sp,np.array(evidence['inlier_mask'],bool),'Fresh RANSAC inliers')]
        details=np.full((300,480,3),(25,21,18),np.uint8)
        text(details,[name,'Human: '+human[pair['item_id']]['human']['provenance'],
            'Baseline / old filter / pre mask: '+str([pair['baseline_accepted'],pair['old_post_match_accepted'],pair['pre_extraction_accepted']]),
            'Query keypoints: '+str(qrec['before']['keypoints'])+' -> '+str(qrec['after']['keypoints']),
            'Source keypoints: '+str(srec['before']['keypoints'])+' -> '+str(srec['after']['keypoints']),
            'Query outside bbox delta: '+str(qrec['outside_original_bbox_delta']),
            'Source outside bbox delta: '+str(srec['outside_original_bbox_delta']),
            'Result: '+pair['classification'],'Whole-region origin: UNKNOWN'])
        panels.append(details);canvas=np.vstack([np.hstack(panels[:3]),np.hstack(panels[3:])])
        path=output/'cases'/('case_'+str(len(index)+1)+'.jpg');publish_image(path,canvas)
        index.append({'title':name,'pair_id':key,'path':str(path.relative_to(output)),'sha256':sha(path)})
    save(output/'cases/index.json',{'cases':index,'real_recorded_images':True})
    save(output/'system_lab_projection.json',{'schema_version':'read_only_experiment_projection_v1','experiment':'Graphic semantic boundary validation v1',
        'status':'EXPERIMENTAL','read_only':True,'execution_controls':False,'galleries_ref':'galleries/index.json','case_panels':index,
        'metrics_ref':'evaluation.json','flow':['Frozen recurring patch','Screen vs scene evidence','Sealed conservative mask','ORB before/after','Fresh geometry','Partial correspondence or abstention'],
        'illustrations':False,'production_writes':False})
    print('Saved',len(index),'real ablation case panels and read-only inspection projection')


def supplement(output):
    """Post-seal diagnostics, without reclassification or another benchmark run."""
    verify(output,True)
    from ideogen_pipeline.visual_provenance import reusable_graphic_identity_v1 as g
    from ideogen_pipeline.visual_provenance import graphic_boundary_validation_v1 as b
    from ideogen_pipeline.visual_provenance import pre_extraction_mask_v1 as p
    from ideogen_pipeline.reverse_edit.visual_alignment import FrameFeatures
    evaluation=read(output/'evaluation.json');inputs=read(output/'machine_inputs.json')
    catalog={i['graphic_identity_id']:i for i in read(CATALOG/'sealed_graphic_identities.json')['identities']}
    masks={r['graphic_identity_id']:r for r in read(output/'sealed_masks.json')['masks']}
    decisions={r['graphic_identity_id']:r for r in read(output/'sealed_semantic_decisions.json')['decisions']}
    fm=read(PREVIOUS/'frame_cache_manifest.json');features=read(PREVIOUS/'feature_cache_manifest.json')
    requests={r['item_id']:r for r in read(PREVIOUS/'machine_inputs.json')['requests']}
    old={r['item_id']:r for r in read(PREVIOUS/'worker_results.json')['results']}
    pairs={r['pair_id']:r for r in read(output/'sealed_pair_diagnostics.json')['pairs']}
    views={r['view_id']:r for r in read(output/'feature_allocation.json')['views']}
    recurrence=read(CATALOG/'preregistered_policies.json');records=[];diagnostics={}

    def packed_feature(path):
        with np.load(path,allow_pickle=False) as d:return FrameFeatures(0,d['points'],d['descriptors'] if len(d['descriptors']) else None)

    # These unconfirmed regions are diagnostic only, never added to the primary mask.
    for name,identity_id in [('Bobby','graphic_4dcc7e49ccb5f5fee98e'),('Mark','graphic_09f952c2f81cf7256d27')]:
        pair=pairs[evaluation['diagnostics'][name]['pair_id']];request=requests[pair['item_id']];identity=catalog[identity_id];diagnostics[name]={}
        for role in ['query','source']:
            shape_bbox=request['region']['bbox'] if role=='query' else pair['source_bbox']
            frame=crop(cv2.imread(str(PREVIOUS/fm[pair[role+'_frame_key']]['path'])),shape_bbox)
            view=views[pair[role+'_view_id']];key=view['frame_view_key'];before=packed_feature(PREVIOUS/features[key]['path'])
            after=packed_feature(output/view['feature_path']) if view.get('feature_path') else before
            located=g.locate(g.template_features(identity),before,identity['bbox'],identity['template_shape'],frame.shape,recurrence)
            if located is None:diagnostics[name][role]={'appearance_region_keypoints':None,'reason':'Independent template not localized'};continue
            support=cv2.imread(str(output/masks[identity_id]['candidate_path']),0)>0
            projected=b.project(support,identity['template_shape'],frame.shape,np.array(located['transform']),located['polygon'])
            diagnostics[name][role]={'identity_id':identity_id,'semantic_state':decisions[identity_id]['semantic_state'],
                'before_total':len(before.points),'after_total':len(after.points),
                'before_in_candidate_support':p.count_inside(before.points,projected,frame.shape),
                'after_in_candidate_support':p.count_inside(after.points,projected,frame.shape),
                'semantics':'Unconfirmed recurring-appearance support, NOT validated graphic/content truth; diagnostic only'}

    gains=evaluation['mask_safety']['source_label_targets_gained'];prediction_map={r['item_id']:r for r in read(output/'sealed_predictions.json')['predictions']}
    gain_records=[]
    for item in gains:
        key=prediction_map[item]['selected']['pre_extraction_confirmed_mask']['pair_id'];pair=pairs[key];request=requests[item]
        query=crop(cv2.imread(str(PREVIOUS/fm[pair['query_frame_key']]['path'])),request['region']['bbox'])
        source=crop(cv2.imread(str(PREVIOUS/fm[pair['source_frame_key']]['path'])),pair['source_bbox'])
        before=old[item]['attempts'][pair['attempt_index']]['evidence'];after=pair['new_evidence'];sv=views[pair['source_view_id']]
        mask=cv2.imread(str(output/sv['mask_path']),0)>0 if sv['mask_path'] else np.zeros(source.shape[:2],bool)
        qp=np.float32(after['query_match_points']).reshape(-1,2);sp=np.float32(after['source_match_points']).reshape(-1,2);keep=np.array(after['inlier_mask'],bool)
        canvas_mask=p.canvas_mask(mask,source.shape);distance=cv2.distanceTransform((~canvas_mask).astype(np.uint8),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
        xy=np.clip(np.rint(sp[keep]).astype(int),0,511);distances=distance[xy[:,1],xy[:,0]] if len(xy) else np.array([])
        panels=[tile(query,'New source-LABEL recovery | '+item)[0],tile(source,f"Candidate {pair['timestamp_ms']/1000:.3f}s / {pair['source_view']}")[0],
            tile(overlay(source,mask,(80,220,100)),'Applied stable pixel core')[0],
            pair_panel(query,source,np.float32(before['query_match_points']).reshape(-1,2),np.float32(before['source_match_points']).reshape(-1,2),np.array(before['inlier_mask'],bool),'Before: original RANSAC inliers'),
            pair_panel(query,source,qp,sp,keep,'After: fresh RANSAC inliers')]
        note=np.full((300,480,3),(25,21,18),np.uint8)
        text(note,['Source label does not validate these matched pixels.',
            'Before inliers: '+str(before['inliers'])+' / '+str(before['ratio_test_matches']),
            'After inliers: '+str(after['inliers'])+' / '+str(after['ratio_test_matches']),
            'After inlier centers within15px of mask: '+str(int((distances<=15).sum())),
            'Descriptor scale/orientation footprint unrecorded.',
            'Near-mask descriptors MAY still include branding.',
            'Candidate time not independently verified by this label.'])
        panels.append(note);path=output/'cases'/('gain_'+item+'.jpg');publish_image(path,np.vstack([np.hstack(panels[:3]),np.hstack(panels[3:])]))
        record={'item_id':item,'pair_id':key,'path':str(path.relative_to(output)),'sha256':sha(path),
            'after_inliers':int(keep.sum()),'inlier_centers_within_15_letterbox_px_of_mask':int((distances<=15).sum()),
            'minimum_distance_to_mask':float(distances.min()) if len(distances) else None,
            'possible_descriptor_contamination':'Proximity diagnostic, not a measured descriptor-footprint overlap or semantic pixel label'}
        gain_records.append(record);records.append(record)

    witness_records=[]
    for item in read(output/'identity_evidence.json')['identities']:
        if item['negative_control']:continue
        key=item['graphic_identity_id'];mask_record=masks[key];anchor=source_image(mask_record['anchor_frame_id'],inputs)
        bbox=mask_record['bbox'];ao,ae=content_geometry(anchor.shape);center=np.array([bbox[0]+bbox[2]/2,bbox[1]+bbox[3]/2])*ae+ao
        for row in item['measurements']['observed_frames']:
            ring=row['ring_geometry']
            if not ring['valid']:continue
            other=source_image(row['frame_id'],inputs);to,te=content_geometry(other.shape)
            matrix=np.array(ring['transform']);scene=(center@matrix[:,:2].T+matrix[:,2]-to)/te
            box=row['localization']['bbox'];patch=np.array([box[0]+box[2]/2,box[1]+box[3]/2]);annotated=other.copy()
            cv2.arrowedLine(annotated,tuple(np.int32(scene*[other.shape[1],other.shape[0]])),tuple(np.int32(patch*[other.shape[1],other.shape[0]])),(255,150,60),2)
            canvas=np.hstack([tile(anchor,'Independent anchor')[0],tile(annotated,'Scene-model prediction -> observed patch')[0],tile(crop(other,expanded(box,.08)),'Actual neighboring scene')[0]])
            header=np.full((100,1440,3),(25,21,18),np.uint8)
            text(header,[key+' | '+decisions[key]['semantic_state'],f"ring inliers {ring['inliers']}/{ring['matches']} | patch/scene delta {ring['scene_candidate_center_distance']:.5f}",
                'A geometric disagreement is a layer witness, not semantic ground truth. No optical flow shown.'])
            path=output/'galleries'/('witness_'+key+'_'+str(len(witness_records))+'.jpg');publish_image(path,np.vstack([header,canvas]))
            witness_records.append({'graphic_identity_id':key,'frame_id':row['frame_id'],'path':str(path.relative_to(output)),'sha256':sha(path)})

    components={}
    for key,record in masks.items():
        if not record['eligible_for_masking']:continue
        image=cv2.imread(str(output/record['active_path']),0);_,_,stats,_=cv2.connectedComponentsWithStats(image)
        components[key]={'connected_components_xywh_area':sorted(stats[1:].tolist(),key=lambda r:-r[4]),
            'inspection_caveat':'A tiny stable background component can pass pixel tests; stability is not a semantic boundary annotation.'}
    save(output/'posthoc_diagnostics.json',{'unconfirmed_region_feature_counts':diagnostics,'gained_label_cases':gain_records,
        'layer_witness_panels':witness_records,'active_mask_components':components,
        'predictions_or_thresholds_changed':False,'new_human_review_labels':False})
    save(output/'system_lab_projection_supplement.json',{'read_only':True,'execution_controls':False,
        'base_projection_ref':'system_lab_projection.json','gain_panels':records,'layer_witness_panels':witness_records,
        'diagnostics_ref':'posthoc_diagnostics.json','uncertainty':'No independent semantic mask truth or per-point source verification'})
    print('Saved gained-label, unconfirmed-region and layer-witness diagnostics; no re-scoring')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['gallery','evaluate','cases','supplement']);parser.add_argument('--output',type=Path,default=DEFAULT)
    args=parser.parse_args();{'gallery':gallery,'evaluate':evaluate,'cases':cases,'supplement':supplement}[args.command](args.output.resolve())
