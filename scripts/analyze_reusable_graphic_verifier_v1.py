#!/usr/bin/env python3
"""Read-only galleries and post-seal human evaluation; never imported by the worker."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import cv2
import numpy as np

from run_fixed_candidate_verifier_v1 import ROOT, read, save, sha
from run_reusable_graphic_verifier_v1 import DEFAULT, PREVIOUS
from ideogen_pipeline.visual_provenance.fingerprint import crop
from ideogen_pipeline.visual_provenance.fixed_candidate_verifier_v1 import binary_metrics, content_geometry


def verify_seal(output):
    seal=read(output/'execution_seal.json')
    for path,digest in seal['sha256'].items():
        if sha(output/path)!=digest:raise ValueError('Experiment seal changed: '+path)
    changed=[path for path,digest in read(output/'input_audit.json')['protected_sha256'].items() if sha(ROOT/path)!=digest]
    if changed:raise ValueError('Protected evidence changed: '+repr(changed))
    return seal


def text(frame, lines, y=20, color=(220,225,235)):
    for line in lines:
        cv2.putText(frame,str(line)[:100],(10,y),cv2.FONT_HERSHEY_SIMPLEX,.40,color,1,cv2.LINE_AA);y+=20


def tile(frame, title, size=(480,300)):
    width,height=size;out=np.full((height,width,3),(25,21,18),np.uint8)
    scale=min(width/frame.shape[1],(height-35)/frame.shape[0]);w,h=round(frame.shape[1]*scale),round(frame.shape[0]*scale)
    x,y=(width-w)//2,35+(height-35-h)//2
    out[y:y+h,x:x+w]=cv2.resize(frame,(w,h),interpolation=cv2.INTER_AREA)
    text(out,[title],20)
    return out,(x,y,w,h)


def gallery(output):
    catalog=read(output/'sealed_graphic_identities.json');fm=read(output/'discovery_frame_manifest.json')
    rows=[]
    for identity in catalog['identities']:
        panels=[]
        for support in identity['supporting_frames'][:8]:
            frame=cv2.imread(str(output/fm[support['frame_id']]['path']))
            x,y,w,h=support['bbox'];H,W=frame.shape[:2]
            cv2.rectangle(frame,(round(x*W),round(y*H)),(round((x+w)*W),round((y+h)*H)),(0,215,230),2)
            panel,_=tile(frame,f"{support['media_id'][:8]}  {support['timestamp_ms']/1000:.2f}s  context {support['context_group']}",(384,250));panels.append(panel)
        while len(panels)%4:panels.append(np.zeros((250,384,3),np.uint8))
        canvas=np.vstack([np.hstack(panels[i:i+4]) for i in range(0,len(panels),4)])
        header=np.full((65,canvas.shape[1],3),(25,21,18),np.uint8)
        text(header,[identity['graphic_identity_id']+'  '+identity['confidence_state'],
            f"{identity['sample_count']} frames / {identity['temporal_span_ms']/1000:.1f}s / {identity['cross_clip_count']} source assets; semantic object identity UNKNOWN"])
        path=output/'cases'/'graphic_galleries'/(identity['graphic_identity_id']+'.jpg');path.parent.mkdir(parents=True,exist_ok=True)
        if path.exists():raise ValueError('Gallery exists')
        if not cv2.imwrite(str(path),np.vstack([header,canvas])):raise ValueError('Cannot save gallery')
        path.chmod(0o444);rows.append({'graphic_identity_id':identity['graphic_identity_id'],'path':str(path.relative_to(output)),'sha256':sha(path)})
    save(output/'graphic_gallery_manifest.json',{'galleries':rows,'truth_read':False})
    print('Saved',len(rows),'independent identity galleries; human truth not read')


def evaluate(output):
    seal=verify_seal(output)
    # This is the first human-data access in this execution path, after three seals.
    humans={r['item_id']:r for r in read(ROOT/'artifacts/regional_visual_provenance_v2/per_item_results.json')}
    predictions=read(output/'sealed_predictions.json')['predictions'];pairs=read(output/'sealed_pair_diagnostics.json')['pairs']
    by_item=defaultdict(list)
    for pair in pairs:by_item[pair['item_id']].append(pair)
    config=read(output/'preregistered_policies.json');policies=list(config['policies'])
    if len(predictions)!=75 or len({r['item_id'] for r in predictions})!=75 or len(pairs)!=820:raise ValueError('Cohort changed')
    rows={policy:[] for policy in policies}
    for prediction in predictions:
        human=humans[prediction['item_id']]
        for policy in policies:
            rows[policy].append({'item_id':human['item_id'],'human':human['human'],
                'asset':human['asset'],'region':human['target_region']['name'],
                'source_family':human['split']['source_group'],'composition':human['human']['composition'],
                'candidate_confirmation':human['human']['source_time_correct'],
                **prediction['selected'][policy]})
    metrics={policy:binary_metrics(values) for policy,values in rows.items()}
    breakdown={}
    for policy,values in rows.items():
        breakdown[policy]={}
        for key in ['asset','region','source_family','composition','candidate_confirmation']:
            breakdown[policy][key]={str(group):binary_metrics([r for r in values if r[key]==group]) for group in sorted({r[key] for r in values},key=str)}
        breakdown[policy]['exact_vs_transformed']={label:binary_metrics([r for r in values if r['human']['provenance']==label]) for label in ['EXACT_SOURCE','TRANSFORMED_SOURCE']}
    baseline={r['item_id']:r for r in rows['baseline_crop_strict']};changes={}
    for policy,values in rows.items():
        gains=[r['item_id'] for r in values if r['accepted'] and not baseline[r['item_id']]['accepted'] and r['human']['provenance'] in {'EXACT_SOURCE','TRANSFORMED_SOURCE'}]
        losses=[r['item_id'] for r in values if not r['accepted'] and baseline[r['item_id']]['accepted'] and r['human']['provenance'] in {'EXACT_SOURCE','TRANSFORMED_SOURCE'}]
        changes[policy]={'source_recoveries':gains,'source_label_claims_lost':losses,
            'false_source_claims_prevented':0,'reason':'Baseline has zero false-source target claims; high-inlier rejected pairs are not prevented final false positives.'}
    dominance={}
    for tier,field in [('confirmed','confirmed_match_mask'),('confirmed_plus_likely','likely_match_mask')]:
        dominant=[p for p in pairs if len(p[field])>=16 and sum(p[field])/len(p[field])>=.5]
        remaining=[p for p in pairs if len(p[field])>=16 and len(p[field])-sum(p[field])>=16]
        dominance[tier]={'pairs':len(dominant),'targets':len({p['item_id'] for p in dominant}),
            'pair_ids':[p['pair_id'] for p in dominant],'pairs_with_at_least_16_remaining':len(remaining),
            'pairs_with_zero_remaining':sum(bool(p[field]) and all(p[field]) for p in pairs),
            'semantics':'Machine recurrence-mask overlap, NOT measured semantic branding frequency'}
    rejected=[]
    primary='confirmed_graphic_masked_refit'
    for row in rows[primary]:
        if row['accepted'] or row['human']['provenance'] not in {'EXACT_SOURCE','TRANSFORMED_SOURCE'}:continue
        itempairs=by_item[row['item_id']]
        reasons=Counter(reason for p in itempairs for reason in p['fits'][primary]['rejection_reasons'])
        rejected.append({'item_id':row['item_id'],'human':row['human']['provenance'],'observed_rejection_flags':dict(reasons),
                         'causal_category':'I_UNKNOWN','uncertainty':'Candidate correctness, true graphic identity and per-point content truth cannot be derived from a region-level source label.'})
    diagnostics={}
    specific=[('Bobby high-inlier','item_0b448188ab7a1cca42279744',1899500,'right'),
              ('Mark high-inlier','item_35dc97422f438b2e3cd09b4e',1136500,'right'),
              ('Mark baseline logo','item_daae936108145d7d744825a1',None,None),
              ('Anton genuine face/microphone','item_f0560107b290673bb0b31c68',None,None)]
    for name,item,t,view in specific:
        candidates=by_item[item]
        if t is not None:candidates=[p for p in candidates if p['timestamp_ms']==t and p['source_view']==view]
        else:candidates=sorted(candidates,key=lambda p:(not p['fits']['baseline_crop_strict']['accepted'],-p['fits']['baseline_crop_strict']['inliers']))
        pair=candidates[0]
        diagnostics[name]={'pair_id':pair['pair_id'],'match_classification':pair['match_classification'],
            'localized_identity_ids':list({r['graphic_identity_id'] for r in pair['query_masks']+pair['source_masks']}),
            'fits':{policy:{k:v for k,v in pair['fits'][policy].items() if k in ['accepted','inliers','remaining_matches','residual_inliers','reason','rejection_reasons']} for policy in policies}}
    catalog=read(output/'sealed_graphic_identities.json')
    save(output/'evaluation.json',{'schema_version':'reusable_graphic_evaluation_v1','seal_verified_before_truth_join':True,
        'cohort':{'targets':75,'source':59,'inserted':13,'mixed':3,'excluded_unknown_without_candidates':5},
        'policies':metrics,'breakdown':breakdown,'changes':changes,'graphic_dominance':dominance,
        'diagnostic_cases':diagnostics,'limitations':['Retrospective exposed pilot; correlated targets, not fresh holdout.',
            'No per-correspondence human graphic masks. A SOURCE target label does not prove this selected fit.',
            'No whole-region source claim, no explicit negative decision. Abstention is not TN.',
            'Discovery may miss edited-only channel graphics absent from original source.',
            'Cross-source recurrence can be real repeated footage or scene objects; semantic identity remains UNKNOWN.']})
    save(output/'ablation.json',{'metrics':metrics,'changes':changes,'gate_unchanged':True,
        'strict_thresholds':'16/.60/axes .18/area .06/source span45x35/scale .25..6',
        'mask_denominator':'Remaining original ratio-test correspondences, same .60 threshold; no new features'})
    save(output/'failure_analysis.json',{'primary_source_abstentions':rejected,'diagnostic_cases':diagnostics,
        'causal_counts':{'A_reusable_graphic_domination':None,'B_insufficient_non_graphic_features':None,
            'C_wrong_candidate_timestamp':None,'D_crop_too_small':None,'E_weak_texture':None,
            'F_scale_perspective_mismatch':None,'G_visually_unrelated_source':None,
            'H_mixed_target':3,'I_unknown_primary_source_abstentions':len(rejected)},
        'why_unknown':'Overlapping geometric flags and region-level truth cannot identify mutually exclusive causal failures. Do not fabricate counts.'})
    confirmed=sum(i['confidence_state']=='CONFIRMED_REUSABLE_GRAPHIC' for i in catalog['identities'])
    best=max(metrics,key=lambda p:(metrics[p]['FP']==0,metrics[p]['TP'],-metrics[p]['FP']))
    primary_gain=metrics[primary]['TP']>metrics['baseline_crop_strict']['TP'] and metrics[primary]['FP']==0
    save(output/'architecture_decision.json',{'decision':'CONTINUE_EXPERIMENT' if primary_gain else 'DO_NOT_REPLACE_BASELINE',
        'best_descriptive_policy':best,'primary_has_recall_gain_without_fp':primary_gain,
        'confirmed_identities':confirmed,'likely_identities':len(catalog['identities'])-confirmed,
        'orb_role':'SECOND_STAGE_CORRESPONDENCE_VERIFIER, not independent whole-region provenance proof',
        'learned_embeddings_justified_by_this_experiment':False,
        'reason':'Independent recurrence does not by itself establish semantic graphics or prove remaining matches represent footage. Retrospective masks require inspection and independent spatial truth.',
        'next_experiment':'Independent reusable-graphic identity validation on external source clips, including edited-only branding and genuine recurring face/mic/garment controls; freeze mask truth separately before any verifier/model comparison.',
        'candidate_ranking_if_gate_later_passes':[
            {'method':'hybrid embeddings + ORB/RANSAC','position':'candidate reranking/support, not pixel proof'},
            {'method':'SSCD / SSCD + FAISS','position':'copy-candidate retrieval, not this fixed-pair bottleneck'},
            {'method':'DINOv2 / DINOv2 + FAISS','position':'regional appearance hypotheses; benchmark false support first'},
            {'method':'CLIP','position':'semantic retrieval, weakest evidence for exact visual origin'}],
        'production_promotion':False,'runtime_s':seal['runtime_s']})
    save(output/'per_item_results.json',{'rows':rows,'human_truth_mutated':False})
    print(json.dumps({p:{k:v for k,v in met.items() if k in ['TP','FP','FN','abstentions']} for p,met in metrics.items()},indent=2))


def pair_panel(query,source,qp,sp,selected,title):
    a,ar=tile(query,'Edited',(240,300));b,br=tile(source,'Source',(240,300));out=np.hstack([a,b])
    qoff,qext=content_geometry(query.shape);soff,sext=content_geometry(source.shape)
    ids=np.where(selected)[0];ids=ids[np.linspace(0,len(ids)-1,min(100,len(ids)),dtype=int)] if len(ids) else ids
    for i in ids:
        q=(qp[i]-qoff)/qext;s=(sp[i]-soff)/sext
        p1=(int(ar[0]+q[0]*ar[2]),int(ar[1]+q[1]*ar[3]));p2=(int(240+br[0]+s[0]*br[2]),int(br[1]+s[1]*br[3]))
        cv2.line(out,p1,p2,(90,210,120),1,cv2.LINE_AA)
    out[:30]=25;text(out,[title+'  n='+str(int(np.sum(selected)))])
    return out


def render(output):
    verify_seal(output);evaluation=read(output/'evaluation.json')
    truth={r['item_id']:r for r in read(ROOT/'artifacts/regional_visual_provenance_v2/per_item_results.json')}
    pairs=read(output/'sealed_pair_diagnostics.json')['pairs'];by_pair={r['pair_id']:r for r in pairs}
    old={r['item_id']:r for r in read(PREVIOUS/'worker_results.json')['results']}
    requests={r['item_id']:r for r in read(PREVIOUS/'machine_inputs.json')['requests']};fm=read(PREVIOUS/'frame_cache_manifest.json')
    predictions=read(output/'sealed_predictions.json')['predictions'];chosen=[]
    for name,record in evaluation['diagnostic_cases'].items():chosen.append((name,record['pair_id']))
    for label,description,accepted in [('EXACT_SOURCE','Clean source',True),('TRANSFORMED_SOURCE','Crop/reframe source',True),('INSERTED','Inserted negative',False),('MIXED_SOURCE_AND_INSERT','Mixed target',False),('EXACT_SOURCE','Remaining failure',False)]:
        found=next((r for r in predictions if truth[r['item_id']]['human']['provenance']==label and r['selected']['baseline_crop_strict']['accepted']==accepted),None)
        if found:chosen.append((description,found['selected']['baseline_crop_strict']['pair_id']))
    rows=[]
    for description,key in chosen:
        pair=by_pair[key];request=requests[pair['item_id']];attempt=old[pair['item_id']]['attempts'][pair['attempt_index']]
        query=crop(cv2.imread(str(PREVIOUS/fm[pair['query_frame_key']]['path'])),request['region']['bbox'])
        source=crop(cv2.imread(str(PREVIOUS/fm[pair['source_frame_key']]['path'])),pair['source_bbox'])
        e=attempt['evidence'];qp=np.float32(e['query_match_points']).reshape(-1,2);sp=np.float32(e['source_match_points']).reshape(-1,2)
        panels=[tile(query,description+' | edited '+request['region']['name'])[0],tile(source,f"Fixed source {pair['timestamp_ms']/1000:.3f}s / {pair['source_view']}")[0]]
        mq,ms=query.copy(),source.copy()
        for frame,masks in [(mq,pair['query_masks']),(ms,pair['source_masks'])]:
            for mask in masks:
                polygon=np.int32(np.array(mask['polygon'])*[frame.shape[1],frame.shape[0]])
                cv2.polylines(frame,[polygon],True,(0,190,255),2)
        maskpanel=np.hstack([tile(mq,'Independent mask: edited',(240,300))[0],tile(ms,'Independent mask: source',(240,300))[0]])
        panels.append(maskpanel)
        mask=np.array(pair['likely_match_mask'],bool)
        panels += [pair_panel(query,source,qp,sp,np.ones(len(qp),bool),'Original ratio-test matches'),
                   pair_panel(query,source,qp,sp,mask,'Likely + confirmed graphic matches'),
                   pair_panel(query,source,qp,sp,~mask,'Remaining content CANDIDATES')]
        for policy,title in [('baseline_crop_strict','Baseline transform'),('confirmed_plus_likely_masked_refit','Likely-inclusive refit (exploratory)')]:
            fit=pair['fits'][policy];frame=query.copy()
            if fit['transform'] is not None:
                off,ext=content_geometry(source.shape);corners=np.float32([[0,0],[1,0],[1,1],[0,1]])*ext+off
                matrix=np.array(fit['transform']);qoff,qext=content_geometry(query.shape)
                polygon=(corners@matrix[:,:2].T+matrix[:,2]-qoff)/qext*[query.shape[1],query.shape[0]]
                cv2.polylines(frame,[np.int32(np.clip(polygon,-10000,10000))],True,(180,130,255),2)
            panels.append(tile(frame,title+' | '+fit['reason'])[0])
        decision=np.full((300,480,3),25,np.uint8)
        text(decision,[description, pair['item_id'],
            'Human: '+truth[pair['item_id']]['human']['provenance'],
            'Primary: '+pair['fits']['confirmed_graphic_masked_refit']['classification'],
            'Exploratory: '+pair['fits']['confirmed_plus_likely_masked_refit']['classification'],
            'Raw / confirmed / likely graphic: '+str([len(qp),sum(pair['confirmed_match_mask']),sum(mask)]),
            'Masks indicate recurrence, NOT semantic logo truth.',
            'Whole-region provenance remains UNKNOWN.'])
        panels.append(decision);canvas=np.vstack([np.hstack(panels[i:i+3]) for i in range(0,9,3)])
        path=output/'cases'/('case_'+str(len(rows)+1)+'.jpg');path.parent.mkdir(exist_ok=True)
        if path.exists():raise ValueError('Case already rendered')
        if not cv2.imwrite(str(path),canvas):raise ValueError('Cannot publish real evidence panel')
        path.chmod(0o444);rows.append({'title':description,'pair_id':key,'path':str(path.relative_to(output)),'sha256':sha(path)})
    save(output/'cases/index.json',{'cases':rows,'imagery':'Actual pinned frames and recorded correspondences, not illustrations'})
    save(output/'system_lab_projection.json',{'schema_version':'read_only_experiment_projection_v1',
        'experiment':'Reusable graphic identity + masked refit v1','status':'EXPERIMENTAL',
        'execution_controls':False,'read_only':True,'metrics_ref':'evaluation.json',
        'stages':['Independent source recurrence','Raw matches','Graphic match exclusion','Remaining content candidates','Masked refit','Partial correspondence or abstention'],
        'case_panels':rows,'identity_gallery_ref':'graphic_gallery_manifest.json',
        'uncertainty':'No whole-region provenance proof; no semantic mask truth; no production integration'})
    print('Rendered',len(rows),'real case panels')


def diagnose(output):
    """Post-hoc inspection findings never modify the sealed catalog or predictions."""
    verify_seal(output)
    pairs=read(output/'sealed_pair_diagnostics.json')['pairs']
    old={r['item_id']:r for r in read(PREVIOUS/'worker_results.json')['results']}
    from ideogen_pipeline.visual_provenance.reusable_graphic_identity_v1 import mask_points
    notes={
        'graphic_ee43a7281260aa1d1e1a':'Small recurring lower-left illustrated badge across two original source assets. Only three samples/two contexts: not confirmed by preregistered rule.',
        'graphic_0215fbb121f5e3b860b0':'Tight top-left MYBOOKIE sponsor graphic; persists into an outdoor advertisement.',
        'graphic_12d7e15d1c61891d1ff5':'Top-right channel graphic plus a broad window/background rectangle. Reusable appearance does not validate the whole mask boundary.',
        'graphic_4dcc7e49ccb5f5fee98e':'Small top-right illustrated channel graphic in the Bobby source.',
        'graphic_ec6826790600498789f9':'MYBOOKIE graphic plus broad adjacent set background/plant; boundary overreach.',
        'graphic_09f952c2f81cf7256d27':'Tight top-right illustrated channel graphic in the Mark/Baltimore source.',
        'graphic_957ad1ec872db584d8f2':'A real set plant behind the speakers, NOT an editor graphic. Recurring scene-content negative control.'}
    stats={}
    for identity in read(output/'sealed_graphic_identities.json')['identities']:
        key=identity['graphic_identity_id'];touched=[];removed_inliers=0
        for pair in pairs:
            qm=[m for m in pair['query_masks'] if m['graphic_identity_id']==key]
            sm=[m for m in pair['source_masks'] if m['graphic_identity_id']==key]
            if not qm and not sm:continue
            e=old[pair['item_id']]['attempts'][pair['attempt_index']]['evidence']
            q=np.float32(e['query_match_points']).reshape(-1,2);s=np.float32(e['source_match_points']).reshape(-1,2)
            mask=mask_points(q,pair['query_shape'],qm,{'LIKELY_REUSABLE_GRAPHIC','CONFIRMED_REUSABLE_GRAPHIC'})|mask_points(s,pair['source_shape'],sm,{'LIKELY_REUSABLE_GRAPHIC','CONFIRMED_REUSABLE_GRAPHIC'})
            if not mask.any():continue
            count=int(np.sum(mask & np.array(e['inlier_mask'],bool)))
            removed_inliers+=count;touched.append({'pair_id':pair['pair_id'],'matches':int(mask.sum()),'original_inliers':count,
                                                  'baseline_accepted':pair['fits']['baseline_crop_strict']['accepted']})
        stats[key]={'inspection_note':notes.get(key,'No semantic inspection recorded'),
            'annotation_type':'Agent visual inspection of actual saved galleries, NOT a human benchmark label or automatic detector output',
            'pairs_with_excluded_matches':len(touched),'unique_targets':len({r['pair_id'].split(':')[0] for r in touched}),
            'original_inlier_exclusions':removed_inliers,'pair_details':touched}
    changes={}
    for policy in read(output/'preregistered_policies.json')['policies']:
        gained=[p['pair_id'] for p in pairs if p['fits'][policy]['accepted'] and not p['fits']['baseline_crop_strict']['accepted']]
        lost=[p['pair_id'] for p in pairs if not p['fits'][policy]['accepted'] and p['fits']['baseline_crop_strict']['accepted']]
        changes[policy]={'accepted_pairs':sum(p['fits'][policy]['accepted'] for p in pairs),'new_pairs':gained,'lost_pairs':lost,
                         'semantic_warning':'An additional accepted pair is not a recovered target or verified underlying-content correspondence.'}
    save(output/'posthoc_identity_inspection.json',{'identities':stats,'pair_acceptance_changes':changes,
        'mask_truth_measured':False,'valid_content_accidentally_masked':{
            'scene_plant_identity':'graphic_957ad1ec872db584d8f2',
            'exact_semantic_correspondence_count':None,
            'reason':'Plant/background masks exclude real scene pixels; no per-point human truth to count genuine versus accidental matches.',
            'Anton_face_microphone_control':'No masks localized and no matches excluded on the pinned control pair.'}})
    print('Saved independent post-hoc semantic/boundary caveats and pair-level ablation')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['gallery','evaluate','render','diagnose']);parser.add_argument('--output',type=Path,default=DEFAULT)
    args=parser.parse_args();{'gallery':gallery,'evaluate':evaluate,'render':render,'diagnose':diagnose}[args.command](args.output.resolve())
