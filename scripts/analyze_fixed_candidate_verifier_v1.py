#!/usr/bin/env python3
"""Read-only post-hoc diagnostics of sealed fits; never refits or changes decisions."""
from collections import Counter
import argparse
from pathlib import Path

import cv2
import numpy as np

from run_fixed_candidate_verifier_v1 import read, save, sha, DEFAULT, FROZEN
from ideogen_pipeline.visual_provenance.fixed_candidate_verifier_v1 import binary_metrics
from ideogen_pipeline.visual_provenance.fingerprint import crop


def analyze(output=DEFAULT):
    seal = read(output/'execution_seal.json')
    if sha(output/'worker_results.json') != seal['worker_sha256']:
        raise ValueError('Sealed predictions changed')
    raw = {r['item_id']:r for r in read(output/'worker_results.json')['results']}
    rows = read(output/'per_item_results.json')
    policies = read(output/'preregistered_policies.json')['policies']
    confirmed = {}
    for name in policies:
        subset = []
        for row in rows:
            if row['policy'] != name or not row['candidate_timestamp_confirmed']:
                continue
            timestamp = row['human']['source_timestamp']['candidate_ms']
            attempts = [a for a in raw[row['item_id']]['attempts'] if a['timestamp_ms']==timestamp and name in a['decisions']]
            accepted = any(a['decisions'][name]['accepted'] for a in attempts)
            subset.append({'item_id':row['item_id'],'human':row['human'],'accepted':accepted,
                'confirmed_ms':timestamp,'precomputed_attempts':len(attempts),
                'accepted_source_views':[a['source_view'] for a in attempts if a['decisions'][name]['accepted']]})
        confirmed[name] = {'metrics':binary_metrics(subset),'items':subset}
    save(output/'confirmed_candidate_only_evaluation.json',{
        'scope':'Post-hoc subset of already sealed per-pair decisions at the exact pre-review timestamp that the reviewer confirmed; no new inference, candidate generation or threshold changes.',
        'limitation':'22 machine-assisted confirmations, all source-positive. This subset alone cannot measure false-source rate.',
        'policies':confirmed})

    diagnostics = []
    for row in rows:
        if row['chosen_attempt'] is None:
            continue
        e = row['evidence']
        reasons = row['rejection_reasons'][:]
        strict = e['current_gate']
        if reasons == ['current_gate_rejected']:
            reasons = []
            if strict.get('inliers',0) < 16: reasons.append('insufficient_inliers')
            if strict.get('inlier_ratio',0) < .6: reasons.append('low_inlier_ratio')
            if (min(strict.get('query_axis_coverage',[0,0])) < .18 or strict.get('crop_overlap',0) < .06):
                reasons.append('poor_spatial_coverage_after_refit_residual_check')
        postfit = None
        stale = None
        if e['transform'] is not None:
            src, dst = np.asarray(e['source_match_points']), np.asarray(e['query_match_points'])
            matrix = np.asarray(e['transform'])
            errors = np.linalg.norm(src @ matrix[:,:2].T + matrix[:,2] - dst,axis=1)
            mask = np.asarray(e['inlier_mask'],dtype=bool)
            postfit = int((errors <= 4).sum())
            stale = int((mask & (errors > 4)).sum())
        diagnostics.append({'item_id':row['item_id'],'policy':row['policy'],
            'accepted':row['accepted'],'human':row['human']['provenance'],
            'primary_rejection':reasons[0] if reasons else None,'all_rejections':reasons,
            'ransac_mask_inliers':e['inliers'],'postfit_residual_inliers':postfit,
            'ransac_mask_points_over_4px_after_refit':stale,
            'source_timestamp_ms':row['chosen_timestamp_ms'],'source_view':row['chosen_source_view']})
    save(output/'rejection_diagnostics.json',{'decisions_unchanged':True,
        'reason':'RANSAC returned mask can retain points outside the 4px threshold after final affine refinement. Existing strict gate computes support from final <=4px residuals; new offline gates use the returned mask. This is a measurement limitation, not a post-hoc policy revision.',
        'selected_attempts':diagnostics,
        'rejection_counts':{name:dict(Counter(d['primary_rejection'] for d in diagnostics if d['policy']==name and not d['accepted'])) for name in policies},
        'accepted_with_mask_residual_disagreement':{name:sum(bool(d['ransac_mask_points_over_4px_after_refit']) for d in diagnostics if d['policy']==name and d['accepted']) for name in policies}})

    by_policy = {name:{r['item_id']:r for r in rows if r['policy']==name} for name in policies}
    a, b = by_policy['current_strict_gate'], by_policy['crop_coverage_aware_gate']
    gains = [i for i,r in b.items() if r['accepted'] and not a[i]['accepted']]
    changes = {'strict_to_crop':{'new_accepts':gains,
        'lost_accepts':[i for i,r in a.items() if r['accepted'] and not b[i]['accepted']],
        'source_gain':sum(b[i]['human']['provenance'] in {'EXACT_SOURCE','TRANSFORMED_SOURCE'} for i in gains),
        'families_with_source_gain':sorted({b[i]['split']['source_group'] for i in gains if b[i]['human']['provenance'] in {'EXACT_SOURCE','TRANSFORMED_SOURCE'}})},
        'frozen_policy_sha256':seal['policy_sha256'],'no_policy_updates':True}
    save(output/'paired_policy_changes.json',changes)
    render_diagnostics(output, raw, rows)
    return confirmed, diagnostics, changes


def render_diagnostics(output, raw, rows):
    """Real post-hoc illustrations of already saved decisions, with no feature work."""
    frames = read(output/'frame_cache_manifest.json')
    inputs = {r['item_id']:r for r in read(output/'machine_inputs.json')['requests']}
    specifications = [
        ('bobby_original_42_of_75','item_3da539b852b5d8f0a2ef09c4',1899500,'canvas'),
        ('bobby_confirmed_111_inliers_rejected','item_0b448188ab7a1cca42279744',1899500,'right'),
        ('mark_confirmed_150_inliers_rejected','item_35dc97422f438b2e3cd09b4e',1136500,'right'),
        ('mixed_partial_support','item_c82885054afaeae3aa602fff',None,None)]
    examples = []
    for category,item_id,timestamp,view in specifications:
        row = next(r for r in rows if r['item_id']==item_id and r['policy']=='absolute_inlier_plus_geometry_gate')
        attempt = (next(a for a in raw[item_id]['attempts'] if a['timestamp_ms']==timestamp and a['source_view']==view)
                   if timestamp is not None else raw[item_id]['attempts'][row['chosen_attempt']])
        query_frame = cv2.imread(str(output/frames[attempt['query_frame_key']]['path']))
        source_frame = cv2.imread(str(output/frames[attempt['source_frame_key']]['path']))
        query, source = crop(query_frame,inputs[item_id]['region']['bbox']), crop(source_frame,attempt['source_bbox'])
        def box(image):
            h,w = image.shape[:2]
            extent = (max(1,round(w*512/max(w,h))),max(1,round(h*512/max(w,h))))
            result = np.zeros((512,512,3),np.uint8)
            x,y = (512-extent[0])//2,(512-extent[1])//2
            result[y:y+extent[1],x:x+extent[0]] = cv2.resize(image,extent)
            return result
        image = np.concatenate([box(source),box(query)],axis=1)
        evidence = attempt['evidence']
        for a,b,keep in zip(evidence['source_match_points'],evidence['query_match_points'],evidence['inlier_mask']):
            cv2.line(image,tuple(np.rint(a).astype(int)),tuple(np.rint(np.asarray(b)+[512,0]).astype(int)),
                     (100,210,100) if keep else (90,75,130),1,cv2.LINE_AA)
        folder=output/'cases'/category;folder.mkdir(exist_ok=True)
        path=folder/'matches.jpg'
        if not path.exists():
            if not cv2.imwrite(str(path),image,[cv2.IMWRITE_JPEG_QUALITY,90]):
                raise ValueError('Cannot save diagnostic image')
            path.chmod(0o444)
        examples.append({'category':category,'item_id':item_id,'human':row['human'],
            'region':row['region'],'timestamp_ms':row['timestamp_ms'],
            'source_timestamp_ms':attempt['timestamp_ms'],'source_view':attempt['source_view'],
            'decisions':attempt['decisions'],'evidence':evidence,
            'image':{'path':str(path.relative_to(output)),'sha256':sha(path)},
            'legend':'Source view left, edited target right; green returned-mask inliers, muted violet other matches. Point support, not pixel provenance.'})
    save(output/'cases/diagnostic_index.json',{'selection':'Post-hoc explanation only; predictions remain sealed.','examples':examples})
    save(output/'system_lab_diagnostics.json',{'read_only':True,'execution_enabled':False,'examples':examples})


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=DEFAULT)
    args=parser.parse_args()
    confirmed,diagnostics,changes=analyze(args.output)
    print({name:result['metrics']['TP'] for name,result in confirmed.items()})
    print(changes)
