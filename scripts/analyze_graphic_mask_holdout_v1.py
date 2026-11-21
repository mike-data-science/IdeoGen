#!/usr/bin/env python3
"""Verify prediction seal before truth access; keep external truth gaps explicit."""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path

import cv2
import numpy as np

from run_fixed_candidate_verifier_v1 import ROOT,read,save,sha
from run_graphic_mask_holdout_v1 import OUT,PRIOR,FIXED
from run_graphic_boundary_validation_v1 import publish_image
from analyze_reusable_graphic_verifier_v1 import tile,text
from ideogen_pipeline.visual_provenance import descriptor_footprint_v1 as d
from ideogen_pipeline.visual_provenance import graphic_mask_holdout_v1 as h
from ideogen_pipeline.visual_provenance.fingerprint import crop
from ideogen_pipeline.visual_provenance.pre_extraction_mask_v1 import canvas_mask
from ideogen_pipeline.visual_provenance.schema import REGIONS
from ideogen_pipeline.visual_provenance.fixed_candidate_verifier_v1 import binary_metrics


def verify(output):
    seal=read(output/'execution_seal.json')
    for path,digest in seal['hashes'].items():
        if sha(output/path)!=digest:raise ValueError('Prediction seal mismatch: '+path)
    for path,digest in read(output/'input_audit.json')['protected_hashes'].items():
        if sha(ROOT/path)!=digest:raise ValueError('Protected artifact changed: '+path)
    return seal


def totals(rows):
    fields=['mask_pixels','before_keypoints','after_keypoints','before_centers_inside_reference_mask','after_centers_inside_reference_mask',
        'before_nominal_footprints_touching_reference_mask','after_nominal_footprints_touching_reference_mask',
        'outside_new_descriptor_identities','outside_lost_descriptor_identities','outside_net_descriptor_change']
    result={k:sum(r[k] for r in rows) for k in fields};result['views']=len(rows);result['masked_views']=sum(r['mask_pixels']>0 for r in rows)
    a=result['before_centers_inside_reference_mask'];b=result['after_centers_inside_reference_mask']
    result['predicted_mask_center_suppression']=1-b/a if a else None
    a=result['before_nominal_footprints_touching_reference_mask'];b=result['after_nominal_footprints_touching_reference_mask']
    result['predicted_mask_nominal_footprint_suppression']=1-b/a if a else None
    result.update(graphic_descriptor_suppression=None,real_scene_descriptor_loss=None,descriptor_safety_score=None,
        uncertainty='Predicted-mask membership is not semantic truth. Overlapping crop views are correlated; do not treat counts as independent samples.')
    return result


def evaluate(output):
    seal=verify(output)
    manifest=read(output/'holdout_manifest.json');external=read(output/'external_descriptor_predictions.json')
    development=read(output/'development_descriptor_predictions.json');temporal=read(output/'external_temporal_predictions.json')
    decisions=read(output/'identity_evidence.json')
    ledger=output.parent/'graphic_mask_holdout_truth_v1/reviews.jsonl'
    if ledger.read_text().strip():raise ValueError('New independent review schema needs explicit evaluator; never guess pixel truth from region labels')
    save(output/'mask_metrics.json',{'state':'NOT_READY_FOR_MASK_PRECISION','independent_pixel_truth_frames':0,'independent_semantic_truth_regions':0,
        'policies':{p:{'precision':None,'recall':None,'iou':None,'graphic_pixels_inside_mask':None,'physical_scene_pixels_inside_mask':None,
                       'unknown_pixels_inside_mask':sum(r['mask_pixels'] for r in external if r['policy']==p)} for p in ['current','eroded','expanded']},
        'external_semantic_decisions':dict(Counter(r['decision']['semantic_state'] for r in decisions)),
        'truth_ledger':str(ledger),'rule':'Region classification is not pixel-level truth; no denominator from model predictions or agent visual impressions.',
        'prior_known_boundary_leak':'Six-pixel component previously inspected as background; qualitative diagnostic, not a complete independent pixel annotation.',
        'stratum_coverage':manifest['strata']})
    descriptor={'external':{},'development_regression':{},'by_family':{}}
    for policy in ['current','eroded','expanded']:
        descriptor['external'][policy]=totals([r for r in external if r['policy']==policy])
        descriptor['development_regression'][policy]=totals([r for r in development if r['policy']==policy])
    for family in [s['family'] for s in manifest['sources']]:
        descriptor['by_family'][family]={p:totals([r for r in external if r['family']==family and r['policy']==p]) for p in ['current','eroded','expanded']}
    save(output/'descriptor_metrics.json',descriptor)
    temporal_summary={}
    for policy in ['current','eroded','expanded']:
        rows=[r for r in temporal if r['policy']==policy];measurable=[r for r in rows if r['iou'] is not None]
        temporal_summary[policy]={'adjacent_comparisons':len(rows),'nonempty_mask_comparisons':len(measurable),
            'mean_iou':float(np.mean([r['iou'] for r in measurable])) if measurable else None,
            'mean_centroid_drift_px':float(np.mean([r['centroid_drift_px'] for r in measurable if r['centroid_drift_px'] is not None])) if any(r['centroid_drift_px'] is not None for r in measurable) else None,
            'mean_descriptor_repeatability':float(np.mean([r['descriptor_repeatability']['fraction'] for r in rows if r['descriptor_repeatability']['fraction'] is not None])),
            'limitation':'No accepted masks is not evidence of perfect stability. Includes appearing/disappearing support via IoU zero; centroid undefined when empty.'}
    save(output/'temporal_metrics.json',{'summary':temporal_summary,'rows':temporal})
    # Human truth is first opened here, after all predictions and masks are sealed.
    frozen=ROOT/'artifacts/regional_visual_provenance_v2/per_item_results.json';truth={r['item_id']:r for r in read(frozen)}
    pairs=read(output/'source_geometry_predictions.json')['pairs'];by_item=defaultdict(list)
    for pair in pairs:by_item[pair['item_id']].append(pair)
    if len(by_item)!=75 or len(pairs)!=820:raise ValueError('Development cohort changed')
    metrics={};breakdowns={};per_item=[]
    for policy in ['baseline','current','eroded','expanded']:
        rows=[]
        for item,attempts in by_item.items():
            accepted=any(p['baseline_accepted'] if policy=='baseline' else p['policies'][policy]['gate']['accepted'] for p in attempts)
            human=truth[item];row={'item_id':item,'human':human['human'],'accepted':accepted,
                 'family':human['split']['source_group'],'region':human['target_region']['name'],'composition':human['human']['composition'],
                 'candidate_confirmed':human['human']['source_time_correct']}
            rows.append(row);per_item.append({'policy':policy,**row})
        metrics[policy]=binary_metrics(rows);breakdowns[policy]={}
        for dimension in ['family','region','composition','candidate_confirmed']:
            breakdowns[policy][dimension]={str(value):binary_metrics([r for r in rows if r[dimension]==value]) for value in sorted({r[dimension] for r in rows})}
    save(output/'source_geometry_metrics.json',{'scope':'Exposed development regression only; no source-time/pixel truth on external groups.',
        'metrics':metrics,'breakdowns':breakdowns,'pairs':len(pairs),'items':75,'external_false_source_claims':None,'external_recall':None,
        'claim_scope':'Local correspondence; whole-region source UNKNOWN. Nonclaims are abstentions, not verified negatives.',
        'geometry_raw_reference':'source_geometry_predictions.json','truth_sha256':sha(frozen)})
    save(output/'development_per_item_evaluation.json',per_item)
    save(output/'failure_analysis.json',{'boundary_error_taxonomy':{
        'A_overreach_into_background':'Prior six-pixel leak; external pixel count UNKNOWN','B_under_mask_graphic':'UNKNOWN',
        'C_physical_object':'UNKNOWN','D_face':'UNKNOWN','E_garment':'UNKNOWN','F_microphone':'UNKNOWN',
        'G_scene_text':'UNKNOWN','H_fragmented':'Prior mask is edge-fragment support; fragmentation measured by morphology, semantic error UNKNOWN',
        'I_unstable':'See temporal_metrics; empty masks are NOT_EVALUABLE','J_unknown':'All independent mask truth missing'},
        'largest_failure':'Independent semantic/pixel truth coverage, followed by unvalidated descriptor halos; operational confirmation is not truth.',
        'negative_controls':'Existing proposed physical rectangles remain unlabeled; no false scene-masking rate can be estimated.',
        'source_bottleneck':'Fixed-candidate controls cannot identify retrieval error rate; no new source retrieval executed.'})
    save(output/'architecture_decision.json',{'decision':'CONTINUE_EXPERIMENT_NO_PROMOTION','mask_safe':False,'meaning':'Safety not established, not a demonstrated universal failure.',
        'current':'Keep sealed as experimental diagnostic only; do not promote.',
        'eroded':'Set inclusion is safer in area; equivalent semantic benefit/descriptor safety not established.',
        'expanded':'Stress test only; includes unvalidated pixels by construction. No operational adoption.',
        'boundaries_bottleneck':'Independent boundary truth and footprint protection unresolved.',
        'orb_role':'Conservative second-stage local correspondence verifier; not standalone whole-region provenance.',
        'retrieval_larger_bottleneck':'UNKNOWN. This experiment cannot establish retrieval failure share.',
        'learned_embeddings_gate_passed':False,
        'next_task':'Blind pixel-mask annotation of the sealed external proposals plus real-scene controls, including patch-footprint exclusion audit; score once without tuning.',
        'embedding_plan':{'status':'DESIGN_ONLY_BLOCKED_BY_MASK_TRUTH','first_candidate':'SSCD, instance/copy retrieval; not semantic provenance proof.',
            'comparators':{'SSCD':'Instance/copy similarity: preferred first bounded retrieval experiment; crop robustness must be measured.',
                'DINOv2':'Regional visual features, potential crop resilience; larger feature/index storage; benchmark exact instance discrimination.',
                'CLIP':'Semantic similarity baseline; may retrieve same topics/faces rather than same footage; no geometric proof.'},
            'index':'Optional FAISS flat exact top-K first; avoid approximate index complexity for small cached source samples.',
            'compute':'T4 batch/offline candidate encoding only; exact runtime/VRAM UNKNOWN until measured; no downloads/inference in this task.',
            'flow':['regional retrieval','top-K candidates','conservative graphic preprocessing if validated','unchanged local geometry','temporal/source fusion','abstain'],
            'truth_isolation':'New source-grouped locked evaluation set; no tuning against exposed80. Retrieval metrics independent of mask metrics.'},
        'regression_metrics':metrics,'runtime':seal})
    print(json.dumps({'external_decisions':Counter(r['decision']['semantic_state'] for r in decisions),'regression':metrics},indent=2))


def view_image(key,cache):
    if ':target:' in key:
        frame,bbox=key.split(':target:');return crop(cv2.imread(str(FIXED/cache[frame]['path'])),json.loads(bbox))
    frame,region=key.rsplit(':',1);return crop(cv2.imread(str(FIXED/cache[frame]['path'])),REGIONS[region])


def gallery(output):
    verify(output);frames=read(output/'frame_manifest.json');rows=[]
    selected=[]
    for family in sorted({r['family'] for r in frames}):selected.append(next(r for r in frames if r['family']==family))
    sources=read(output/'holdout_manifest.json')['sources'];rows_to_render=[]
    for r in selected:
        frame=cv2.imread(r['path']);mask=cv2.imread(str(output/'projected_masks'/( __import__('hashlib').sha256(r['frame_id'].encode()).hexdigest()[:20]+'.png')),cv2.IMREAD_GRAYSCALE)>0
        rows_to_render.append((r['family'],frame,mask,'EXTERNAL CANDIDATE / truth UNKNOWN'))
    allocation=read(PRIOR/'feature_allocation.json')['views'];cache=read(FIXED/'frame_cache_manifest.json')
    # Representative known-logo frames are regression controls, never holdout truth.
    for r in [r for r in allocation if r['mask_path']][:4]:
        rows_to_render.append((r['view_id'],view_image(r['frame_view_key'],cache),cv2.imread(str(PRIOR/r['mask_path']),cv2.IMREAD_GRAYSCALE)>0,'DEVELOPMENT REGRESSION / pixel truth UNKNOWN'))
    for identifier,frame,mask,scope in rows_to_render:
        panels=[];base=d.extract(frame,np.zeros(frame.shape[:2],bool))
        for name,variant in [('unmasked',np.zeros_like(mask)),*h.mask_policies(mask).items()]:
            extraction=d.extract(frame,variant);points=extraction['features'].points
            annotated=frame.copy();annotated[variant]=(.45*annotated[variant]+.55*np.array([160,60,230])).astype(np.uint8)
            H,W=frame.shape[:2];ratio=512/max(H,W);offset=np.array([(512-round(W*ratio))//2,(512-round(H*ratio))//2])
            centers,touch=d.footprints(points,extraction['size'],canvas_mask(mask,frame.shape))
            for i,p in enumerate(points):
                point=tuple(np.int32((p-offset)/ratio));cv2.circle(annotated,point,1,(0,120,255) if touch[i] else (110,220,170),-1)
            panels.append(tile(annotated,name+' | nominal-patch touch orange | '+str(len(points))+' ORB points')[0])
        info=np.full((120,960,3),20,np.uint8)
        text(info,[identifier+' | '+scope,'Current '+str(int(mask.sum()))+' px; erosion/expansion are fixed 3x3 morphology.',
            'Orange is NOMINAL descriptor-patch overlap proxy, not exact BRIEF footprint.',
            'Unmasked/outside points are NOT proven physical content. No independent mask truth.'])
        canvas=np.vstack([np.hstack(panels[:2]),np.hstack(panels[2:]),info]);path=output/'galleries'/(identifier+'.jpg');publish_image(path,canvas)
        rows.append({'id':identifier,'path':str(path.relative_to(output)),'sha256':sha(path),'scope':scope})
    save(output/'galleries/index.json',{'galleries':rows,'real_frames':True,'truth':'UNKNOWN'})
    save(output/'system_lab_projection.json',{'schema_version':'graphic_mask_holdout_inspection_v1','read_only':True,'execution_enabled':False,
        'metrics':['mask_metrics.json','descriptor_metrics.json','temporal_metrics.json','source_geometry_metrics.json'],
        'galleries':rows,'evidence_chain':['unmasked_frame','predicted_mask','ORB_centers','nominal_descriptor_footprints','redistribution','temporal_stability','local_geometry'],
        'uncertainty':'No independent mask precision. Projection prepared; frontend route unchanged.'})
    print('Rendered',len(rows),'real-frame footprint galleries')


def diagnostics(output):
    """Post-seal raw measurement supplement. Never opens human truth."""
    verify(output);frame_records=read(output/'frame_manifest.json');cases=[];index=[]
    for record in frame_records:
        frame=cv2.imread(record['path']);key=record['frame_id']
        mask=cv2.imread(str(output/'projected_masks'/(__import__('hashlib').sha256(key.encode()).hexdigest()[:20]+'.png')),cv2.IMREAD_GRAYSCALE)>0
        cases.append((key,frame,mask,'HOLDOUT'))
    cache=read(FIXED/'frame_cache_manifest.json')
    for record in read(PRIOR/'feature_allocation.json')['views']:
        if record['mask_path']:
            cases.append((record['view_id'],view_image(record['frame_view_key'],cache),
                          cv2.imread(str(PRIOR/record['mask_path']),cv2.IMREAD_GRAYSCALE)>0,'DEVELOPMENT_REGRESSION'))
    for key,frame,mask,split in cases:
        arrays={}
        for policy,variant in [('unmasked',np.zeros_like(mask)),*h.mask_policies(mask).items()]:
            extraction=d.extract(frame,variant);f=extraction['features']
            for name,value in [('points',f.points),('descriptors',f.descriptors if f.descriptors is not None else np.empty((0,32),np.uint8)),
                               ('size',extraction['size']),('angle',extraction['angle']),('octave',extraction['octave'])]:arrays[policy+'_'+name]=value
        identifier=__import__('hashlib').sha256(key.encode()).hexdigest()[:20];path=output/'cases'/(identifier+'.npz');path.parent.mkdir(exist_ok=True)
        with path.open('xb') as stream:np.savez_compressed(stream,**arrays)
        path.chmod(0o444);index.append({'frame_or_view_id':key,'split':split,'path':str(path.relative_to(output)),'sha256':sha(path)})
    # Review proposals are geometric windows, not semantic/pixel truth. No role is guessed.
    proposals=[]
    for family in sorted({r['family'] for r in frame_records}):
        record=next(r for r in frame_records if r['family']==family)
        for row in range(3):
            for column in range(3):
                proposals.append({'item_id':family+f'_r{row}c{column}','source_family':family,'frame_id':record['frame_id'],
                    'frame_path':record['path'],'frame_sha256':record['sha256'],'media_sha256':record['media_sha256'],
                    'bbox':[column/3,row/3,1/3,1/3],'semantic_label':'UNKNOWN','review_state':'UNREVIEWED',
                    'pixel_truth_path':None,'selection':'Fixed grid proposal, never a true graphic/scene label'})
    review=output.parent/'graphic_mask_holdout_truth_v1/review_items.json';save(review,{'items':proposals,'labels_present':False,
        'protocol':'First assign graphic/physical/unknown without model evidence. Pixel mask only if boundary is independently traceable; annotate unknown pixels explicitly. Do not infer pixels from the coarse region label.'})
    save(output/'cases/index.json',{'cases':index,'pixel_values_changed':False,'budget':900,
        'footprint':'Nominal patch enclosing disk only, not exact BRIEF/pyramid support','review_proposals':str(review)})
    save(output/'diagnostic_seal.json',{'hashes':{r['path']:r['sha256'] for r in index},'review_items_sha256':sha(review),
        'thresholds_changed':False,'predictions_changed':False,'truth_read':False,'stage':'Post-seal raw ORB metadata supplement'})
    print('Saved raw ORB metadata for',len(cases),'frames/views and',len(proposals),'UNREVIEWED windows')


def temporal_controls(output):
    """Post-seal positive regression diagnostic; not independent holdout evidence."""
    verify(output)
    from run_reusable_graphic_verifier_v1 import read_guard
    from ideogen_pipeline.visual_provenance import reusable_graphic_identity_v1 as g
    from ideogen_pipeline.visual_provenance import graphic_boundary_validation_v1 as b
    catalog=ROOT/'artifacts/reusable_graphic_identity_v1';neighbors=ROOT/'artifacts/regional_content_support_v1'
    masks=read(PRIOR/'sealed_masks.json')['masks'];identities=read(catalog/'sealed_graphic_identities.json')['identities']
    active=[r for r in masks if r['eligible_for_masking']];assert len(active)==1
    identity=next(i for i in identities if i['graphic_identity_id']==active[0]['graphic_identity_id'])
    records=read(FIXED/'frame_cache_manifest.json');adjacent=read(neighbors/'neighbor_frame_manifest.json')
    recurrence=read(catalog/'preregistered_policies.json')
    allowed=[catalog/'sealed_graphic_identities.json',catalog/'preregistered_policies.json',PRIOR/'sealed_masks.json',PRIOR/active[0]['active_path']]
    allowed += [FIXED/r['path'] for r in records.values()]+[neighbors/r['path'] for r in adjacent.values()]
    read_guard(allowed,output);cv2.setNumThreads(2)
    template=g.template_features(identity);mask=cv2.imread(str(PRIOR/active[0]['active_path']),cv2.IMREAD_GRAYSCALE)>0
    located={}
    def localize(key,root,record):
        if key in located:return located[key]
        image=cv2.imread(str(root/record['path']));feature=d.extract(image,np.zeros(image.shape[:2],bool))
        found=g.locate(template,feature['features'],identity['bbox'],identity['template_shape'],image.shape,recurrence)
        projected=b.project(mask,identity['template_shape'],image.shape,np.array(found['transform']),found['polygon']) if found else np.zeros(image.shape[:2],bool)
        variants={p:d.extract(image,m) if m.any() else feature for p,m in h.mask_policies(projected).items()}
        located[key]=(projected,variants);return located[key]
    rows=[]
    for key,record in records.items():
        media,t=key.rsplit(':',1)
        if media!=identity['asset_family']:continue
        for delta in [-250,250]:
            other=media+':'+str(int(t)+delta)
            if other not in adjacent:continue
            a,af=localize(key,FIXED,record);z,zf=localize(other,neighbors,adjacent[other])
            for policy in ['current','eroded','expanded']:
                rows.append({'center_ms':int(t),'delta_ms':delta,'policy':policy,
                    **h.mask_stability(h.mask_policies(a)[policy],h.mask_policies(z)[policy]),
                    'descriptor_repeatability':d.repeatability(af[policy],zf[policy])})
    summary={}
    for policy in ['current','eroded','expanded']:
        values=[r for r in rows if r['policy']==policy];valid=[r for r in values if r['iou'] is not None]
        summary[policy]={'comparisons':len(values),'nonempty':len(valid),'mean_iou':float(np.mean([r['iou'] for r in valid])) if valid else None,
            'max_centroid_drift_px':max((r['centroid_drift_px'] for r in valid if r['centroid_drift_px'] is not None),default=None),
            'max_absolute_area_drift_pixels':max((abs(r['area_drift_pixels']) for r in values),default=None)}
    save(output/'development_temporal_metrics.json',{'scope':'Post-seal positive regression diagnostic, NOT independent mask truth.',
         'identity':identity['graphic_identity_id'],'cached_frames':len(located),'summary':summary,'rows':rows,
         'semantic_truth':None,'thresholds_changed':False,'new_decodes':0,'human_labels_read':False})
    print('Positive regression temporal mask controls:',summary)


def transfer_controls(output):
    """Separately registered catalog transfer, not a semantic re-confirmation."""
    verify(output)
    from run_reusable_graphic_verifier_v1 import read_guard
    from ideogen_pipeline.visual_provenance import reusable_graphic_identity_v1 as g
    from ideogen_pipeline.visual_provenance import graphic_boundary_validation_v1 as b
    catalog=ROOT/'artifacts/reusable_graphic_identity_v1';records=read(output/'frame_manifest.json')
    active=[r for r in read(PRIOR/'sealed_masks.json')['masks'] if r['eligible_for_masking']];assert len(active)==1
    identity=next(i for i in read(catalog/'sealed_graphic_identities.json')['identities'] if i['graphic_identity_id']==active[0]['graphic_identity_id'])
    policy={'registration':'Post-primary-seal diagnostic, before transfer execution; external human truth absent/unread.',
        'identity':identity['graphic_identity_id'],'catalog_sha256':sha(catalog/'sealed_graphic_identities.json'),
        'mask_sha256':sha(PRIOR/active[0]['active_path']),'localization_policy_sha256':sha(catalog/'preregistered_policies.json'),
        'frames_sha256':sha(output/'frame_manifest.json'),'mask_variants':'Same registered current/eroded/expanded kernels',
        'change':'Transfer existing frozen operational mask beyond its original source family; not a new semantic rule or confirmation.',
        'promotion':False,'truth':'UNKNOWN until independent annotation; no human labels as inputs'}
    save(output/'catalog_transfer_policy.json',policy)
    allowed=[catalog/'sealed_graphic_identities.json',catalog/'preregistered_policies.json',PRIOR/active[0]['active_path']]+[Path(r['path']) for r in records]
    read_guard(allowed,output);cv2.setNumThreads(2)
    recurrence=read(catalog/'preregistered_policies.json');template=g.template_features(identity)
    original=cv2.imread(str(PRIOR/active[0]['active_path']),cv2.IMREAD_GRAYSCALE)>0
    rows=[];temporal=[];all_masks={};frame_sources={r['frame_id']:r for r in records}
    for record in records:
        frame=cv2.imread(record['path']);before=d.extract(frame,np.zeros(frame.shape[:2],bool))
        found=g.locate(template,before['features'],identity['bbox'],identity['template_shape'],frame.shape,recurrence)
        mask=b.project(original,identity['template_shape'],frame.shape,np.array(found['transform']),found['polygon']) if found else np.zeros(frame.shape[:2],bool)
        all_masks[record['frame_id']]=mask
        name=__import__('hashlib').sha256(record['frame_id'].encode()).hexdigest()[:20]
        publish_image(output/'transfer_masks'/(name+'.png'),mask.astype(np.uint8)*255)
        for policy_name,variant in h.mask_policies(mask).items():
            after=d.extract(frame,variant) if variant.any() else before
            row={'frame_id':record['frame_id'],'family':record['family'],'policy':policy_name,'mask_pixels':int(variant.sum()),
                 'localization':found,'semantic_truth':'UNKNOWN','mask_metrics':h.pixel_metrics(variant,None),**d.compare(before,after,mask,frame.shape)}
            rows.append(row)
    for key,mask in all_masks.items():
        media,t=key.rsplit(':',1)
        for delta in [250]:
            other=media+':'+str(int(t)+delta)
            if other not in all_masks:continue
            for policy_name in ['current','eroded','expanded']:
                temporal.append({'frame_id':key,'other':other,'family':frame_sources[key]['family'],'policy':policy_name,
                    **h.mask_stability(h.mask_policies(mask)[policy_name],h.mask_policies(all_masks[other])[policy_name])})
    save(output/'catalog_transfer_predictions.json',{'rows':rows,'temporal':temporal,'human_labels_read':False,
         'policy_sha256':sha(output/'catalog_transfer_policy.json'),'source_semantics':'Template identity transferred; not confirmed independently on these families.'})
    save(output/'catalog_transfer_seal.json',{'hashes':{str(path.relative_to(output)):sha(path) for path in [output/'catalog_transfer_predictions.json',output/'catalog_transfer_policy.json',*sorted((output/'transfer_masks').glob('*.png'))]},
        'human_labels_read':False,'status':'SEALED_EXTERNAL_TRANSFER_DIAGNOSTIC'})
    summary={}
    for family in sorted({r['family'] for r in rows}):
        summary[family]={p:totals([r for r in rows if r['family']==family and r['policy']==p]) for p in ['current','eroded','expanded']}
    save(output/'catalog_transfer_metrics.json',{'by_family':summary,'mask_precision':None,'scene_loss':None,'graphic_suppression':None,
        'classification':'Post-primary-seal diagnostic, not a replacement confirmatory result.',
        'truth_coverage':'Zero independent pixel/region annotations; no safety claim permitted.'})
    print('Frozen catalog transfer:',{family:summary[family]['current']['masked_views'] for family in summary})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['evaluate','gallery','diagnostics','temporal-controls','transfer-controls']);parser.add_argument('--output',type=Path,default=OUT)
    args=parser.parse_args();{'evaluate':evaluate,'gallery':gallery,'diagnostics':diagnostics,'temporal-controls':temporal_controls,'transfer-controls':transfer_controls}[args.command](args.output.resolve())
