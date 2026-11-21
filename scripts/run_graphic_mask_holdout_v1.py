#!/usr/bin/env python3
"""Preregister -> read-guarded external masks/ORB900 -> seal. No human truth reads."""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import time

import cv2
import numpy as np

from run_fixed_candidate_verifier_v1 import ROOT,read,save,sha
from run_reusable_graphic_verifier_v1 import read_guard
from run_graphic_boundary_validation_v1 import publish_image
from ideogen_pipeline.visual_provenance import graphic_boundary_validation_v1 as b
from ideogen_pipeline.visual_provenance import reusable_graphic_identity_v1 as g
from ideogen_pipeline.visual_provenance import descriptor_footprint_v1 as d
from ideogen_pipeline.visual_provenance import graphic_mask_holdout_v1 as h
from ideogen_pipeline.visual_provenance.pre_extraction_mask_v1 import canvas_mask
from ideogen_pipeline.visual_provenance.fixed_candidate_verifier_v1 import measure
from ideogen_pipeline.visual_provenance.benchmark import decode,duration
from ideogen_pipeline.visual_provenance.fingerprint import crop

OUT=ROOT/'artifacts/graphic_mask_holdout_v1'
PRIOR=ROOT/'artifacts/graphic_boundary_validation_v1'
FIXED=ROOT/'artifacts/regional_fixed_candidate_verifier_v1'
CAT=ROOT/'artifacts/reusable_graphic_identity_v1'


def prepare(output):
    if (output/'experiment_manifest.json').exists():raise ValueError('Already prepared')
    output.mkdir(parents=True,exist_ok=True)
    status=subprocess.check_output(['git','status','--short'],cwd=ROOT,text=True)
    staged=subprocess.check_output(['git','diff','--cached','--name-only'],cwd=ROOT,text=True)
    if staged.strip():raise ValueError('Unexpected staged files')
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    protected={}
    roots=[FIXED,CAT,PRIOR,ROOT/'artifacts/regional_content_support_v1',ROOT/'artifacts/regional_native_roi_verifier_v1']
    for root in roots:
        for path in root.rglob('*'):
            if path.is_file():protected[str(path.relative_to(ROOT))]=sha(path)
    for path in [ROOT/'artifacts/regional_visual_provenance_v2/human_ground_truth_v1.json',ROOT/'data/experiments/regional_visual_ground_truth_v1/reviews.jsonl']:
        protected[str(path.relative_to(ROOT))]=sha(path)
    for directory in ['pipeline/ideogen_pipeline/visual_provenance','pipeline/ideogen_pipeline/reverse_edit']:
        for path in (ROOT/directory).glob('*.py'):
            if path.name not in ['graphic_mask_holdout_v1.py','descriptor_footprint_v1.py']:protected[str(path.relative_to(ROOT))]=sha(path)
    save(output/'input_audit.json',{'head':head,'staged':[],'status_before':status,'protected_hashes':protected,
          'truth_hash_access':'Audit parent only; worker cannot read ledgers, even to hash them.'})
    # Source identities and show exclusions come from machine metadata, never provenance answers.
    metadata=read(ROOT/'artifacts/regional_visual_provenance_v2/frozen_sources/ground_truth_manifest.json')['items']
    excluded={r['source_media_hash'] for r in metadata if r.get('source_media_hash')}
    excluded.update(i['asset_family'] for i in read(CAT/'sealed_graphic_identities.json')['identities'])
    sources=[]
    cas=ROOT/'data/dataset_registry/ideogen_dataset/objects'
    candidates=[('brett_lovable','Brett Malinowski',Path('/data/ideogen/jobs/20261012-203351-ed5f34/media.mkv'),'Brett Malinowski / Lovable: new interview, same Anton speaker as development'),
        ('scout_pet','scout2015',Path('/data/ideogen/video_intelligence/library_media/5fa05e7138b9e28ae66b4647e6828287692b91e23d4b3c2afc2ab334d31e5261.mkv'),'Pet clip: short duration, insufficient far-frame layer evidence')]
    for digest,title in [('c940ec024cd34415cd648b1aac912e986528c2a279e324ab057c266ea14f001e','Teofimo Lopez'),('2d2fde297e5135f9372b6c1753fcc601ec2982dd786c19426dcd2e4be99cc8f3','Justin Gaethje')]:
        candidates.append((title.lower().replace(' ','_'),'DOUBLE COVERAGE PODCAST',cas/digest[:2]/digest,title+': new source episode, same show/branding; not cross-show evidence'))
    for family,show,path,note in candidates:
        if not path.is_file():raise FileNotFoundError(path)
        digest=sha(path);length=duration(path)
        record={'family':family,'show':show,'path':str(path),'sha256':digest,'duration_ms':length,'note':note}
        record['split']=h.separation(record,excluded,{'DOUBLE COVERAGE PODCAST'})
        if record['split']=='DEVELOPMENT':raise ValueError('Holdout duplicates development')
        centers=[round(length*f) for f in [.15,.38,.62,.85]] if length>=180000 else [length//2]
        record['centers_ms']=centers;record['timestamps_ms']=sorted({max(0,min(length-1,t+delta)) for t in centers for delta in [-250,0,250]})
        sources.append(record)
    strata=['screen_fixed_logo','watermark','lower_third_badge','text_overlay','garment_text','face','microphone','plant','chair','studio_background','screen_poster','repeated_physical_object']
    save(output/'holdout_manifest.json',{'schema_version':'graphic_mask_holdout_v1','sources':sources,
        'development_source_hashes':sorted(excluded),'development_shows':['DOUBLE COVERAGE PODCAST'],
        'sampling':'Uniform preselected centers, +/-250ms; far centers only for semantic discovery; adjacent samples only for stability.',
        'strata':{s:{'truth_state':'UNKNOWN','independently_labeled_count':0} for s in strata},
        'limitations':['No independent pixel masks in existing regional provenance reviews.','External source identity is new; speaker overlap is disclosed.','Double Coverage episodes reported separately; not cross-show holdout.'],
        'review_ledger':'../graphic_mask_holdout_truth_v1/reviews.jsonl','human_labels_present':False})
    truth=output.parent/'graphic_mask_holdout_truth_v1';truth.mkdir(exist_ok=True)
    ledger=truth/'reviews.jsonl'
    if not ledger.exists():ledger.write_text('')
    save(truth/'manifest.json',{'schema_version':'graphic_mask_pixel_truth_v1','state':'UNREVIEWED',
        'benchmark':'graphic_mask_holdout_v1','pixel_values':{'0':'physical_scene','1':'graphic','2':'unknown'},
        'rule':'Semantic region labels never imply pixel masks. Append reviews only, with reviewer, timestamp, source/frame hashes and optional pixel-mask hash.',
        'worker_access':'Outside worker output namespace; denied until predictions sealed'})
    policy={'schema_version':'graphic_mask_holdout_policy_v1','registered_at':datetime.now(timezone.utc).isoformat(),
        'semantic_policy_path':str((PRIOR/'preregistered_policy.json').relative_to(ROOT)),
        'semantic_policy_sha256':sha(PRIOR/'preregistered_policy.json'),
        'recurrence_policy_sha256':sha(CAT/'preregistered_policies.json'),
        'semantic_thresholds_changed':False,'morphology':{'kernel':[3,3],'iterations':1,'border':'constant_zero'},
        'policies':['current','eroded','expanded'],'expanded':'Stress test only; never promotion candidate',
        'descriptor_budget':900,'footprint':'Enclosing disk of nominal rotated KeyPoint.size square; not exact BRIEF/pyramid dependency support.',
        'descriptor_identity':'Exact point, size, angle, octave and 32 descriptor bytes; churn is not semantic loss.',
        'stability':'Re-localize frozen identity independently in each neighbor; no carry-forward mask on failed localization.',
        'truth':'Read only after seal. Empty truth yields UNKNOWN metrics, never 100% precision.',
        'source_geometry':'Old fixed75 development cohort only. No external source-time truth available.',
        'success_gate':{'false_source_claims':'0, with independent negative truth required','scene_descriptor_loss':'Requires independent pixel truth; no substitute center proxy','graphic_suppression':'Requires independent graphic truth','stability':'Report numeric drift; no threshold optimized here','source_verification':'No regression on exposed development cohort; does not establish holdout safety'}}
    save(output/'preregistered_policy.json',policy)
    pinned=[PRIOR/'preregistered_policy.json',CAT/'preregistered_policies.json',PRIOR/'feature_allocation.json',PRIOR/'sealed_pair_diagnostics.json',FIXED/'machine_inputs.json',FIXED/'worker_results.json',FIXED/'frame_cache_manifest.json']
    pinned.extend(FIXED/r['path'] for r in read(FIXED/'frame_cache_manifest.json').values())
    pinned.extend(PRIOR/r['mask_path'] for r in read(PRIOR/'feature_allocation.json')['views'] if r['mask_path'])
    code=[Path(__file__),Path(d.__file__),Path(h.__file__)]
    save(output/'experiment_manifest.json',{'head':head,'policy_sha256':sha(output/'preregistered_policy.json'),
        'pinned_inputs':{str(p):sha(p) for p in pinned+code},'media':{r['path']:r['sha256'] for r in sources},
        'production_replacement':False,'new_models':False,'retrieval':False,'execution':'CPU bounded frame sampling, existing local geometry only'})
    print('Prepared',len(sources),'source families;',sum(len(r['timestamps_ms']) for r in sources),'frames; policy',sha(output/'preregistered_policy.json'),flush=True)


def worker(output):
    manifest=read(output/'experiment_manifest.json');inputs=read(output/'holdout_manifest.json')
    read_guard([Path(p) for p in manifest['pinned_inputs']|manifest['media']],output)
    for path,digest in manifest['pinned_inputs'].items():
        if sha(path)!=digest:raise ValueError('Pinned code/input changed: '+path)
    if sha(output/'preregistered_policy.json')!=manifest['policy_sha256']:raise ValueError('Policy changed')
    cv2.setNumThreads(2);start=time.perf_counter();phase={};frames={};records=[];candidates=[];semantic=[];masks={};temporal=[]
    config=read(PRIOR/'preregistered_policy.json');recurrence=read(CAT/'preregistered_policies.json')
    for source in inputs['sources']:
        before=time.perf_counter();family=source['family'];family_frames=[]
        for t in source['timestamps_ms']:
            frame=decode(source['path'],t);key=source['sha256']+':'+str(t)
            image=publish_image(output/'frames'/f'{family}_{t}.png',frame)
            feature=d.extract(frame,np.zeros(frame.shape[:2],bool))
            frames[key]={'frame_id':key,'media_id':source['sha256'],'timestamp_ms':t,'image':frame,'features':feature['features'],'extraction':feature,'family':family,'split':source['split']}
            records.append({'frame_id':key,'family':family,'timestamp_ms':t,'media_sha256':source['sha256'],'decoded_pts_ms':None,**image})
            if t in source['centers_ms']:family_frames.append(frames[key])
        found,work=g.discover(family_frames,recurrence)
        for identity in found:
            evidence,decision,refined=b.measure_identity(identity,frames,config,recurrence)
            candidates.append(identity);semantic.append({'graphic_identity_id':identity['graphic_identity_id'],'family':family,'split':source['split'],'evidence':evidence,'decision':decision})
            masks[identity['graphic_identity_id']]=b.active_mask(refined,decision['semantic_state'])
            publish_image(output/'masks'/(identity['graphic_identity_id']+'.png'),masks[identity['graphic_identity_id']].astype(np.uint8)*255)
        phase[family]=time.perf_counter()-before
        print(family,'frames',len(source['timestamps_ms']),'identities',len(found),flush=True)
    save(output/'frame_manifest.json',records)
    save(output/'identity_evidence.json',semantic)
    save(output/'sealed_semantic_decisions.json',{'decisions':semantic,'thresholds_unchanged':True})
    footprints=[];views={};all_masks={}
    for key,frame in frames.items():
        exclusion=np.zeros(frame['image'].shape[:2],bool);locations=[]
        for identity in candidates:
            if identity['asset_family']!=frame['media_id'] or not masks[identity['graphic_identity_id']].any():continue
            found=g.locate(g.template_features(identity),frame['features'],identity['bbox'],identity['template_shape'],frame['image'].shape,recurrence)
            if found is not None:
                exclusion|=b.project(masks[identity['graphic_identity_id']],identity['template_shape'],frame['image'].shape,np.array(found['transform']),found['polygon'])
                locations.append(identity['graphic_identity_id'])
        all_masks[key]=exclusion;variants=h.mask_policies(exclusion);views[key]={}
        for policy,mask in variants.items():
            after=d.extract(frame['image'],mask) if mask.any() else frame['extraction'];views[key][policy]=after
            footprints.append({'frame_id':key,'family':frame['family'],'split':frame['split'],'policy':policy,'mask_pixels':int(mask.sum()),'eligible_identities':locations,
                'mask_metrics':h.pixel_metrics(mask,None),**d.compare(frame['extraction'],after,exclusion,frame['image'].shape)})
        publish_image(output/'projected_masks'/(hashlib.sha256(key.encode()).hexdigest()[:20]+'.png'),exclusion.astype(np.uint8)*255)
    for source in inputs['sources']:
        for t in source['centers_ms']:
            for adjacent in [t-250,t+250]:
                a=source['sha256']+':'+str(t);z=source['sha256']+':'+str(adjacent)
                if z not in frames:continue
                for policy in ['current','eroded','expanded']:
                    temporal.append({'family':source['family'],'split':source['split'],'center_ms':t,'adjacent_ms':adjacent,'policy':policy,
                        **h.mask_stability(h.mask_policies(all_masks[a])[policy],h.mask_policies(all_masks[z])[policy]),
                        'descriptor_repeatability':d.repeatability(views[a][policy],views[z][policy])})
    save(output/'external_descriptor_predictions.json',footprints);save(output/'external_temporal_predictions.json',temporal)
    phase['external_total']=time.perf_counter()-start
    # Exact prior pair/view associations preserve pair-independence vetoes and crop strategy.
    before=time.perf_counter();old=read(PRIOR/'sealed_pair_diagnostics.json')['pairs'];allocation={r['view_id']:r for r in read(PRIOR/'feature_allocation.json')['views']}
    requests={r['item_id']:r for r in read(FIXED/'machine_inputs.json')['requests']};cache=read(FIXED/'frame_cache_manifest.json')
    fixed_frames={key:cv2.imread(str(FIXED/r['path'])) for key,r in cache.items()};extract_cache={};view_records=[];pairs=[]
    def view(view_id,image):
        if view_id in extract_cache:return extract_cache[view_id]
        row=allocation[view_id];mask=cv2.imread(str(PRIOR/row['mask_path']),cv2.IMREAD_GRAYSCALE)>0 if row['mask_path'] else np.zeros(image.shape[:2],bool)
        baseline=d.extract(image,np.zeros(image.shape[:2],bool));result={}
        for policy,variant in h.mask_policies(mask).items():
            result[policy]=d.extract(image,variant) if variant.any() else baseline
            view_records.append({'view_id':view_id,'frame_view_key':row['frame_view_key'],'split':'DEVELOPMENT_REGRESSION','policy':policy,'mask_pixels':int(variant.sum()),
                'mask_metrics':h.pixel_metrics(variant,None),**d.compare(baseline,result[policy],mask,image.shape)})
        extract_cache[view_id]=result;return result
    for pair in old:
        request=requests[pair['item_id']];q=crop(fixed_frames[pair['query_frame_key']],request['region']['bbox']);s=crop(fixed_frames[pair['source_frame_key']],pair['source_bbox'])
        qv=view(pair['query_view_id'],q);sv=view(pair['source_view_id'],s);fits={}
        for policy in ['current','eroded','expanded']:
            e=measure(q,s,qv[policy]['features'],sv[policy]['features'])
            fits[policy]={k:e.get(k) for k in ['inliers','inlier_ratio','query_support_area','source_support_area','median_reprojection_error_px','query_keypoints','source_keypoints','ratio_test_matches']}
            fits[policy]['gate']=e['current_gate']
        if fits['current']['gate']['accepted']!=pair['pre_extraction_accepted']:raise ValueError('Current baseline reproduction differs: '+pair['pair_id'])
        pairs.append({'pair_id':pair['pair_id'],'item_id':pair['item_id'],'source_timestamp_ms':pair['timestamp_ms'],
            'baseline_accepted':pair['baseline_accepted'],'policies':fits,'whole_region_provenance':'UNKNOWN','claim_scope':'PARTIAL_SOURCE_CORRESPONDENCE'})
    save(output/'development_descriptor_predictions.json',view_records)
    save(output/'source_geometry_predictions.json',{'pairs':pairs,'cohort':'Exposed development regression, not external holdout'})
    save(output/'sealed_predictions.json',{'external_frame_count':len(frames),'external_candidate_count':len(candidates),
        'human_labels_read':False,'production_changes':False,'policy_sha256':sha(output/'preregistered_policy.json')})
    phase['development_regression']=time.perf_counter()-before
    paths=[p for p in output.rglob('*') if p.is_file() and p.name not in ['input_audit.json'] and p.suffix in ['.json','.png']]
    save(output/'execution_seal.json',{'sealed_at':datetime.now(timezone.utc).isoformat(),'hashes':{str(p.relative_to(output)):sha(p) for p in paths},
        'runtime_s':time.perf_counter()-start,'phase_s':phase,'peak_rss_mib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
        'device':'CPU','opencv':cv2.__version__,'model_calls':0,'retrieval_calls':0,'new_bounded_decodes':len(frames),
        'guard':'Python input allowlist; not an OS security sandbox'})
    print('Sealed',len(frames),'external frames and',len(pairs),'development pairs',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['prepare','worker']);parser.add_argument('--output',type=Path,default=OUT)
    args=parser.parse_args();{'prepare':prepare,'worker':worker}[args.command](args.output.resolve())
