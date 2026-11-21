#!/usr/bin/env python3
"""prepare -> source-only discovery -> isolated fixed-pair worker -> immutable seal."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

import cv2
import numpy as np

from run_fixed_candidate_verifier_v1 import ROOT, read, save, sha, decode, file_version
from ideogen_pipeline.reverse_edit.visual_alignment import FrameFeatures, describe_frame
from ideogen_pipeline.visual_provenance.fingerprint import crop
from ideogen_pipeline.visual_provenance import reusable_graphic_identity_v1 as g
from ideogen_pipeline.visual_provenance.masked_refit_v1 import refit

PREVIOUS=ROOT/'artifacts/regional_fixed_candidate_verifier_v1'
DEFAULT=ROOT/'artifacts/reusable_graphic_identity_v1'


def read_guard(allowed, output):
    """Python file-I/O allowlist, not an OS sandbox. Fixed FFmpeg subprocesses only."""
    allowed={Path(p).resolve() for p in allowed}; output=output.resolve()
    def guard(event,args):
        if event!='open' or not isinstance(args[0],(str,bytes)):return
        path=Path(os.fsdecode(args[0])).resolve()
        if path==Path('/dev/null') or path.is_relative_to(output):return
        if args[2] & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
            raise PermissionError('Worker cannot write input: '+str(path))
        # Imports are code, never evidence. All non-code experiment reads are explicit.
        stdlib=Path(sys.base_prefix)/'lib'/('python'+str(sys.version_info.major)+'.'+str(sys.version_info.minor))
        if path.suffix in {'.py','.pyc','.so'} and (path.is_relative_to(ROOT/'pipeline') or path.is_relative_to(ROOT/'scripts') or path.is_relative_to(ROOT/'.venv') or path.is_relative_to(stdlib)):return
        if path not in allowed:raise PermissionError('Worker input not allowlisted: '+str(path))
        mode=args[1]
        if isinstance(mode,str) and any(c in mode for c in 'wax+'):raise PermissionError('Worker cannot write input: '+str(path))
    sys.addaudithook(guard)


def prepare(output):
    if (output/'experiment_manifest.json').exists():raise ValueError('Already prepared')
    config=read(output/'preregistered_policies.json');inputs=read(PREVIOUS/'machine_inputs.json')
    fm=read(PREVIOUS/'frame_cache_manifest.json');plan=[];seen=set()
    for request in inputs['requests']:
        media=request['source_media_hash']
        if media in seen:continue
        seen.add(media)
        duration=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','json',request['source_path']],text=True))['format']['duration']
        duration_ms=round(float(duration)*1000);count=config['discovery']['samples_per_source']
        recorded=next(r['source_file_identity'] for r in fm.values() if r['media_sha256_recorded']==media)
        if file_version(request['source_path'])!=recorded:raise ValueError('Source media version changed')
        plan.append({'media_id':media,'path':request['source_path'],'duration_ms':duration_ms,
                     'file_version':recorded,'timestamps_ms':[round(duration_ms*(i+.5)/count) for i in range(count)]})
    save(output/'discovery_plan.json',{'sources':plan,'origin':'Uniform source-only schedule; not target pairs or labels'})
    paths=[PREVIOUS/'machine_inputs.json',PREVIOUS/'worker_results.json',PREVIOUS/'frame_cache_manifest.json',PREVIOUS/'feature_cache_manifest.json',PREVIOUS/'execution_seal.json',output/'preregistered_policies.json',output/'discovery_plan.json']
    for name in ['frame_cache_manifest.json','feature_cache_manifest.json']:
        paths.extend(PREVIOUS/r['path'] for r in read(PREVIOUS/name).values())
    code=[Path(__file__),Path(g.__file__),ROOT/'pipeline/ideogen_pipeline/visual_provenance/masked_refit_v1.py']
    save(output/'experiment_manifest.json',{'schema_version':'reusable_graphic_experiment_v1',
        'created_at':datetime.now(timezone.utc).isoformat(),'status':'EXPERIMENTAL','production_replacement':False,
        'head':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        'pinned_inputs':{str(p.relative_to(ROOT)):sha(p) for p in paths},
        'execution_code':{str(p.relative_to(ROOT)):sha(p) for p in code},
        'policy_sha256':sha(output/'preregistered_policies.json'),
        'discovery_sources':len(plan),'discovery_frames_planned':sum(len(p['timestamps_ms']) for p in plan),
        'targets':len(inputs['requests']),'pairs':820,'truth':'Frozen80, scorer only; no worker truth file access',
        'device':'CPU','models_downloaded':0,'network':False,'retrieval':False,'fresh_holdout':False})
    print('Prepared',len(plan),'source assets;',len(plan)*count,'bounded discovery frames')


def run(output):
    resumed=(output/'execution_resume.json').exists()
    manifest=read(output/('execution_resume.json' if resumed else 'experiment_manifest.json'))
    if (output/'sealed_predictions.json').exists():raise ValueError('Predictions already sealed')
    plan=read(output/'discovery_plan.json')['sources']
    allowed=[ROOT/p for p in {**manifest['pinned_inputs'],**manifest['execution_code']}]
    allowed += [Path(p['path']) for p in plan]
    read_guard(allowed,output)
    for path,digest in {**manifest['pinned_inputs'],**manifest['execution_code']}.items():
        if sha(ROOT/path)!=digest:raise ValueError('Pinned input/code changed: '+path)
    config=read(output/'preregistered_policies.json');cv2.setNumThreads(2)
    started=time.perf_counter();phases={};frames=[];frame_manifest={};errors=[]
    for source in ([] if resumed else plan):
        if file_version(source['path'])!=source['file_version']:raise ValueError('Source version changed')
        for t in source['timestamps_ms']:
            key=source['media_id']+':'+str(t);path=output/'discovery_frames'/(key[:16]+'_'+str(t)+'.png')
            if path.exists():raise ValueError('Unsealed existing discovery frame; use a new run namespace')
            try:
                frame=decode(source['path'],t)
            except (ValueError,cv2.error,subprocess.CalledProcessError) as exc:
                errors.append({'frame_id':key,'error':str(exc)});continue
            path.parent.mkdir(exist_ok=True)
            if not cv2.imwrite(str(path),frame):raise ValueError('Cannot publish discovery frame')
            path.chmod(0o444)
            frames.append({'frame_id':key,'media_id':source['media_id'],'timestamp_ms':t,
                           'image':frame,'features':describe_frame(frame,t)})
            frame_manifest[key]={'path':str(path.relative_to(output)),'sha256':sha(path),
                'media_id':source['media_id'],'timestamp_ms':t,'decoded_pts_ms':None,'shape':list(frame.shape)}
    if resumed:
        catalog=read(output/'sealed_graphic_identities.json');identities=catalog['identities']
        frame_manifest=read(output/'discovery_frame_manifest.json')
        phases['bounded_discovery_decode_and_features_s']=None;phases['independent_discovery_s']=None
    else:
        phases['bounded_discovery_decode_and_features_s']=time.perf_counter()-started
        begin=time.perf_counter();identities,discovery_stats=g.discover(frames,config)
        phases['independent_discovery_s']=time.perf_counter()-begin
        save(output/'discovery_frame_manifest.json',frame_manifest)
        catalog={'schema_version':'reusable_graphic_identities_v1','identities':identities,
                 'statistics':discovery_stats,'frames':len(frames),'errors':errors,
                 'human_labels_read':False,'source_scene_ids_recorded':False,
                 'semantic_warning':'Reusability is not semantic overlay truth. LIKELY can include scene objects.'}
        save(output/'sealed_graphic_identities.json',catalog)
        save(output/'reusable_graphics.json',{'statistics':discovery_stats,'identities':[
            {k:v for k,v in row.items() if k not in {'template_points','template_descriptors'}} for row in identities]})
    print('Independent discovery:',Counter(i['confidence_state'] for i in identities),flush=True)
    inputs=read(PREVIOUS/'machine_inputs.json');requests={r['item_id']:r for r in inputs['requests']}
    fm=read(PREVIOUS/'frame_cache_manifest.json');features=read(PREVIOUS/'feature_cache_manifest.json')
    previous=read(PREVIOUS/'worker_results.json')['results'];images={};feature_cache={};locations={}
    templates={i['graphic_identity_id']:g.template_features(i) for i in identities}

    def image(key):
        if key not in images:
            images[key]=cv2.imread(str(PREVIOUS/fm[key]['path']))
            if images[key] is None:raise ValueError('Missing pinned frame')
        return images[key]

    def feature(key):
        if key not in feature_cache:
            with np.load(PREVIOUS/features[key]['path'],allow_pickle=False) as data:
                feature_cache[key]=FrameFeatures(0,data['points'],data['descriptors'] if len(data['descriptors']) else None)
        return feature_cache[key]

    def masks(key,shape,request,timestamp):
        values=[]
        for identity in identities:
            state=g.pair_confidence(identity,request['source_media_hash'],timestamp,request['edited_media_hash'],config)
            if state not in {'CONFIRMED_REUSABLE_GRAPHIC','LIKELY_REUSABLE_GRAPHIC'}:continue
            cache_key=(key,identity['graphic_identity_id'])
            if cache_key not in locations:
                locations[cache_key]=g.locate(templates[identity['graphic_identity_id']],feature(key),identity['bbox'],identity['template_shape'],shape,config)
            found=locations[cache_key]
            if found:
                values.append({**found,'state':state,'graphic_identity_id':identity['graphic_identity_id'],
                               'independence':'External discovery support survives current-pair +/-30s exclusion'})
        return values

    begin=time.perf_counter();pairs=[];predictions=[];states={'CONFIRMED_REUSABLE_GRAPHIC'}
    likely_states=states|{'LIKELY_REUSABLE_GRAPHIC'}
    for row in previous:
        request=requests[row['item_id']];item_pairs=[]
        for index,attempt in enumerate(row['attempts']):
            query=crop(image(attempt['query_frame_key']),request['region']['bbox'])
            source=crop(image(attempt['source_frame_key']),attempt['source_bbox'])
            qkey=attempt['query_frame_key']+':target:'+json.dumps(request['region']['bbox'])
            skey=attempt['source_frame_key']+':'+attempt['source_view']
            evidence=attempt['evidence'];qp=np.float32(evidence['query_match_points']).reshape(-1,2);sp=np.float32(evidence['source_match_points']).reshape(-1,2)
            qm=masks(qkey,query.shape,request,attempt['timestamp_ms']);sm=masks(skey,source.shape,request,attempt['timestamp_ms'])
            confirmed=g.mask_points(qp,query.shape,qm,states)|g.mask_points(sp,source.shape,sm,states)
            likely=g.mask_points(qp,query.shape,qm,likely_states)|g.mask_points(sp,source.shape,sm,likely_states)
            baseline=refit(qp,sp,query.shape,source.shape,np.ones(len(qp),bool))
            if baseline['accepted']!=evidence['current_gate']['accepted']:raise ValueError('Baseline reproduction differs: '+row['item_id']+':'+str(index))
            fits={'baseline_crop_strict':baseline}
            for prefix,excluded in [('confirmed_graphic',confirmed),('confirmed_plus_likely',likely)]:
                if excluded.any():
                    fits[prefix+'_masked_refit']=refit(qp,sp,query.shape,source.shape,~excluded)
                    fits[prefix+'_subtract_only']=refit(qp,sp,query.shape,source.shape,~excluded,
                        matrix=baseline['transform'],original_mask=baseline['opencv_mask'])
                else:
                    fits[prefix+'_masked_refit']=baseline;fits[prefix+'_subtract_only']=baseline
            pair_id=row['item_id']+':'+str(index)
            pair={'pair_id':pair_id,'item_id':row['item_id'],'attempt_index':index,
                  'timestamp_ms':attempt['timestamp_ms'],'source_view':attempt['source_view'],
                  'source_bbox':attempt['source_bbox'],'query_frame_key':attempt['query_frame_key'],'source_frame_key':attempt['source_frame_key'],
                  'query_shape':list(query.shape),'source_shape':list(source.shape),
                  'query_masks':qm,'source_masks':sm,'confirmed_match_mask':confirmed.tolist(),'likely_match_mask':likely.tolist(),
                  'match_classification':{'raw_matches_recorded':evidence['ratio_test_matches'],'coordinate_matches':len(qp),
                     'confirmed_graphic_matches':int(confirmed.sum()),'likely_inclusive_graphic_matches':int(likely.sum()),
                     'content_candidate_matches':int((~likely).sum()),'unknown_matches':0,
                     'unknown_semantics':'Outside supported masks is only CONTENT_CANDIDATE. Missing graphic identity never establishes video content.',
                     'confirmed_fraction':float(confirmed.mean()) if len(qp) else None,
                     'likely_fraction':float(likely.mean()) if len(qp) else None},'fits':fits}
            item_pairs.append(pair);pairs.append(pair)
        selected={}
        for policy in config['policies']:
            chosen=next((p for p in item_pairs if p['fits'][policy]['accepted']),item_pairs[0])
            selected[policy]={'pair_id':chosen['pair_id'],'attempt_index':chosen['attempt_index'],
                              'accepted':chosen['fits'][policy]['accepted'],
                              'classification':chosen['fits'][policy]['classification'],'whole_region_provenance':'UNKNOWN'}
        predictions.append({'item_id':row['item_id'],'selected':selected})
    phases['localization_and_fixed_pair_refit_s']=time.perf_counter()-begin
    save(output/'sealed_pair_diagnostics.json',{'schema_version':'graphic_pair_diagnostics_v1','pairs':pairs})
    save(output/'sealed_predictions.json',{'schema_version':'graphic_predictions_v1','predictions':predictions,
        'human_labels_read':False,'policy_sha256':sha(output/'preregistered_policies.json'),
        'catalog_sha256':sha(output/'sealed_graphic_identities.json'),'pair_diagnostics_sha256':sha(output/'sealed_pair_diagnostics.json')})
    save(output/'execution_seal.json',{'sealed_at':datetime.now(timezone.utc).isoformat(),
        'sha256':{name:sha(output/name) for name in ['sealed_predictions.json','sealed_graphic_identities.json','sealed_pair_diagnostics.json','discovery_frame_manifest.json','preregistered_policies.json']},
        'runtime_s':time.perf_counter()-started,'runtime_scope':'Resumed pass only; first failed attempt duration UNKNOWN' if resumed else 'Complete worker',
        'resumed':resumed,'phases':phases,'device':'CPU','gpu':None,
        'peak_rss_mib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
        'frame_count':len(frame_manifest),'frame_bytes':sum((output/r['path']).stat().st_size for r in frame_manifest.values()),
        'human_file_access':'Denied by explicit Python open allowlist, including hash-only reads. Not an OS sandbox.',
        'pairs':len(pairs),'targets':len(predictions),'retrieval_calls':0,'model_calls':0,'network_calls':0})
    print('Sealed',len(predictions),'targets /',len(pairs),'pairs',flush=True)


def prepare_resume(output):
    """Preserve the failed attempt and pin its catalog; no policy/threshold changes."""
    if (output/'sealed_predictions.json').exists():raise ValueError('Cannot resume sealed predictions')
    original=read(output/'experiment_manifest.json')
    if sha(output/'preregistered_policies.json')!=original['policy_sha256']:raise ValueError('Policy changed')
    paths=[output/'sealed_graphic_identities.json',output/'reusable_graphics.json',output/'discovery_frame_manifest.json',output/'worker.log']
    paths += [output/r['path'] for r in read(output/'discovery_frame_manifest.json').values()]
    manifest={**original,'resume_reason':'Allow standard-library Python codec imports through the file-I/O guard; no policy or discovery changes.',
        'first_attempt_manifest_sha256':sha(output/'experiment_manifest.json'),
        'execution_code':{p:sha(ROOT/p) for p in original['execution_code']},
        'pinned_inputs':{**original['pinned_inputs'],**{str(p.relative_to(ROOT)):sha(p) for p in paths}}}
    save(output/'execution_resume.json',manifest)
    print('Prepared resume with immutable catalog and',len(paths),'pinned existing outputs')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['prepare','prepare-resume','run']);parser.add_argument('--output',type=Path,default=DEFAULT)
    args=parser.parse_args();{'prepare':prepare,'prepare-resume':prepare_resume,'run':run}[args.command](args.output.resolve())
