#!/usr/bin/env python3
"""Prepare/validate a frozen experimental definition. Never runs retrieval or reads answers."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'pipeline'))
from ideogen_pipeline.visual_provenance.retrieval_benchmark_v1 import (
    QUERY_TYPES,MASK_POLICIES,CONDITIONS,COMPATIBILITY,seal_protocol,verify_protocol,digest,sha,
)
from ideogen_pipeline.visual_provenance.retrieval_foundation_store_v1 import OUT,validate
ORIGINAL=ROOT/'artifacts/regional_visual_ground_truth_v1'


def publish(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as stream:json.dump(value,stream,indent=2,allow_nan=False);stream.write('\n')
    path.chmod(0o444)


def registry():
    rows=[
      ('orb_local','ORB','BASELINE','IMPLEMENTED','CPU_LOW','Local descriptor counts','Small textured copies; no semantic embedding','Weak texture, strong crop, shared logos','Partial geometric tolerance','Low','Existing code; benchmark adapter pending',['pipeline/ideogen_pipeline/visual_provenance/local_verify.py','pipeline/ideogen_pipeline/visual_provenance/retrieval.py']),
      ('sscd','SSCD','FUTURE','RESEARCH ONLY','CPU_OR_T4_BATCH','Copy-oriented global vector','Instance/copy retrieval hypothesis','Severe crop or reusable branding may dominate','Research claim; not measured','Low semantic bias expected','Unavailable adapter; no model invoked',[]),
      ('dinov2','DINOv2','FUTURE','RESEARCH ONLY','T4_BATCH_PATCH_STORAGE','Frame/patch vector','Regional correspondence hypothesis','Global pooling may lose small source regions','Patch/crop hypothesis; not measured','Object/scene bias possible','Unavailable adapter; no model invoked',[]),
      ('clip','CLIP','FUTURE','PARTIALLY IMPLEMENTED','CPU_OR_T4_BATCH','Semantic image vector','Strong semantic shortlist hypothesis','Same speaker/studio can be wrong instance','Not measured','High semantic bias','Retrieval adapter unavailable; separate sparse CLIP code exists',['pipeline/ideogen_pipeline/reverse_edit/visual_embeddings.py','pipeline/ideogen_pipeline/source_analysis/visual.py']),
      ('hybrid_embedding','Hybrid','FUTURE','RESEARCH ONLY','ENCODER_PLUS_LOCAL_CPU','Embedding shortlist','Combine global candidates and local evidence','Cost/false-correspondence risk; untested','Depends on provider','Depends on provider','Not implemented',[]),
      ('embedding_orb','Embedding + ORB','FUTURE','RESEARCH ONLY','ENCODER_PLUS_LOCAL_CPU','Ranked candidates → local correspondences','Avoid exhaustive local search','Tentative feature matches are not proof','Depends on provider','Depends on provider','Composition only; no implementation',[]),
      ('embedding_ransac','Embedding + RANSAC','FUTURE','RESEARCH ONLY','ENCODER_PLUS_GEOMETRY_CPU','Ranked candidates → verified evidence','Independent retrieval and geometry dimensions','RANSAC needs correspondences and may fit branding','Depends on provider','Depends on provider','RANSAC is not an embedding retriever',[]),
    ]
    return {'schema_version':'visual_retrieval_method_registry_v1','benchmark_executed':False,'methods':[
       {'id':id_,'name':name,'role':role,'implementation_status':status,'benchmark_status':'NOT_BENCHMARKED',
        'availability':available,'executable':False,'input':'Pinned RGB region/frame; frozen mask axis',
        'output':output,'compute':compute,'expected_strength':strength,'expected_weakness':weakness,
        'crop_resize_tolerance':crop,'semantic_bias':semantic,'exact_source_suitability':'Candidate generation only; requires instance-level holdout evaluation',
        'temporal_support':'Separate temporal localization contract; not supplied by the frame descriptor',
        'verification_requirement':'Local correspondences + unchanged conservative geometry; not whole-region proof',
        'implemented_files':files,'measurements':None} for id_,name,role,status,compute,output,strength,weakness,crop,semantic,available,files in rows],
       'optional_research':['regional embeddings','masked-region embeddings','shot-level aggregation','temporal sequence embeddings'],
       'faiss':{'status':'RESEARCH ONLY','available_adapter':False,'role':'Vector search infrastructure; not an encoder or verifier','required':False}}


def research_inventory():
    files=['docs/research/source-notes/claude.txt','docs/research/source-notes/claudev2.md','docs/research/source-notes/gemini.txt','docs/research/source-notes/gemini_deep.txt','docs/research/source-notes/geminiv2.md','docs/research/source-notes/perplexity.md','docs/research/source-notes/perplexity2.md']
    ideas={
      'FAISS':(r'\bFAISS\b','RESEARCH ONLY',[],'Scale vector search only after exact NumPy search is insufficient','Indexing cannot prove correspondence'),
      'CLIP':(r'\b(?:CLIP|OpenCLIP|CLIP4Clip)\b','PARTIALLY IMPLEMENTED',['pipeline/ideogen_pipeline/reverse_edit/visual_embeddings.py'],'Semantic negative-control retrieval arm','Same concepts/people are not same source pixels'),
      'DINO / DINOv2':(r'\bDINO(?:v2)?\b','RESEARCH ONLY',[],'Crop/patch retrieval after copy baseline','Patch storage, scene bias, untested checkpoint'),
      'SSCD':(r'\bSSCD\b','RESEARCH ONLY',[],'First copy-specific representation candidate after ORB baseline','Crop robustness, licensing/checkpoint and preprocessing require future verification'),
      'ORB':(r'\bORB\b','IMPLEMENTED',['pipeline/ideogen_pipeline/visual_provenance/local_verify.py','pipeline/ideogen_pipeline/reverse_edit/visual_alignment.py'],'Separate tentative-count retrieval from geometry','Branding correspondences and low texture'),
      'RANSAC':(r'\bRANSAC\b','IMPLEMENTED',['pipeline/ideogen_pipeline/reverse_edit/visual_alignment.py'],'Retain independent conservative verifier','Geometric agreement can be a reused logo; not all pixels'),
      'regional embeddings':(r'regional|crop-aware|patch tokens|partial.copy','RESEARCH ONLY',[],'Panel/crop-stratified shortlist','Crop conditions must not be inferred from human answers at query generation'),
      'temporal segment matching':(r'temporal segment|temporal.network|DTW|Temporal Hough|sequence alignment|TransVCL','PARTIALLY IMPLEMENTED',['pipeline/ideogen_pipeline/reverse_edit/visual_alignment.py','pipeline/ideogen_pipeline/visual_provenance/temporal.py'],'Frame hits → independent window localization','Current anchor/coherence heuristics are not general sequence matching'),
      'perceptual fingerprint':(r'\bpHash\b|\bPDQ\b|perceptual hash','PARTIALLY IMPLEMENTED',['pipeline/ideogen_pipeline/visual_provenance/fingerprint.py'],'Cheap prefilter, not identity proof','pHash exists; PDQ is research-only; crop sensitivity'),
    }
    entries=[];sources=[]
    for name in files:
        path=ROOT/name;lines=path.read_text(errors='replace').splitlines();sources.append({'path':name,'sha256':sha(path),'lines':len(lines),'relevant_matches':0})
        for idea,(pattern,status,implemented,purpose,risk) in ideas.items():
            hits=[{'line':i+1,'excerpt':line[:220]} for i,line in enumerate(lines) if re.search(pattern,line,re.I)]
            if not hits:continue
            sources[-1]['relevant_matches']+=len(hits)
            entries.append({'name':idea,'source_file':name,'source_sha256':sha(path),'status':status,
                'implemented_files':[{'path':p,'sha256':sha(ROOT/p)} for p in implemented],
                'research_evidence':hits[:2],'match_count':len(hits),'reason_to_test':purpose,'risk':risk,
                'expected_use':purpose,'next_experiment':'Preregister source-grouped retrieval experiment; no method adoption from research prose'})
    entries.append({'name':'Retrieval miss as proof of inserted content','source_file':'docs/research/source-notes/claudev2.md','status':'REJECTED / FAILED',
                    'implemented_files':[],'reason_to_test':'Not a valid inference; reject as policy, not an experimentally measured model failure',
                    'risk':'Even exhaustive weak retrieval may miss transformed source','expected_use':'Never classify INSERTED from a retrieval miss','next_experiment':'Keep abstention independent'})
    return {'schema_version':'visual_retrieval_research_inventory_v1','sources':sources,'ideas':entries,
            'evidence_policy':'Saved research claims are unverified external recommendations; implementation status comes from named repository files. No web/license/performance claims verified here.'}


def prepare(output):
    if (output/'retrieval_protocol_v1.json').exists():raise ValueError('Protocol already exists; validate it or create a new version')
    original=json.loads((ORIGINAL/'ground_truth_manifest.json').read_text())
    catalog=json.loads((ROOT/'app/public/system-lab-v2/catalog.json').read_text())
    catalog_rows={r['id']:r for r in catalog['runs']}
    sources={};samples=[];queries=[];assets={};families={}
    types={'canvas':'FULL_FRAME','top':'TOP_REGION','bottom':'BOTTOM_REGION','left':'LEFT_REGION','right':'RIGHT_REGION'}
    for item in original['items']:
        source_hash=item.get('source_media_hash');source_id='media:sha256:'+source_hash if source_hash else None
        family=source_hash or item['edited_media_hash'];families.setdefault(family,[]).append(item['item_id'])
        if source_hash:
            source_path=Path(item['source_path']);sources[source_id]={'source_id':source_id,'source_family':family,'path':str(source_path),
                'sha256_recorded':source_hash,'file_exists':source_path.is_file(),'size_bytes':source_path.stat().st_size if source_path.is_file() else None,
                'duration_ms':None,'identity_verification':'Inherited recorded media hash; large media not rehashed in foundation',
                'scope':'Recorded candidate source; not independent visual truth'}
        frame=next((f for f in item['preview_frames'] if f['timestamp_ms']==item['edited_timestamp_ms']),None)
        image_id=frame['image_hash'] if frame else None
        if image_id:
            p=ROOT/'data/experiments/regional_visual_ground_truth_v1/images'/(image_id+'.jpg')
            if not p.is_file() or sha(p)!=image_id:raise ValueError('Pinned recorded frame missing/changed')
            assets[image_id]={'path':str(p.relative_to(ROOT)),'sha256':image_id,'kind':'RECORDED_FRAME'}
        sample={'sample_id':item['item_id'],'asset_id':item['edited_media_id'],'title':item['title'],
                'source_family':family,'split':'DEVELOPMENT','truth_compatibility':'SOURCE_VIDEO_ONLY' if source_hash else 'NO_GROUND_TRUTH',
                'truth_frozen':False,'retrieval_truth_joined':False,'recorded_candidate_source_id':source_id,
                'reason':'Recorded candidate asset is not independent per-region source/timestamp truth. Original exposed pilot is not fresh holdout.',
                'media_sha256_recorded':item['edited_media_hash'],'media_path':item['edited_path']}
        samples.append(sample)
        queries.append({'query_id':item['item_id'],'sample_id':item['item_id'],'query_frame_id':image_id,
            'query_timestamp_ms':item['edited_timestamp_ms'],'decoded_pts_ms':None,
            'query_region':{'type':types.get(item['region']['name'],'CUSTOM_REGION'),'bbox':item['region']['bbox']},
            'temporal_window_ms':None,'source_condition':'UNKNOWN','split':'DEVELOPMENT','source_family':family,
            'image_url':'/api/system-lab/visual-retrieval-v1/frames/'+image_id if image_id else None,
            'mask_assets':{},'mask_state':'UNKNOWN: no compatible mask admitted to this benchmark; does not imply no overlays',
            'recorded_prior_ms':item['machine'].get('prior_ms'),'prior_origin':'Frozen pre-review ASR/source alignment, never pixel proof',
            'retrieval_candidates':None,'benchmark_status':'NOT_RUN'})
    # Keep external source groups as pool-only assets. No invented edited-source relation/holdout truth.
    holdout=json.loads((ROOT/'artifacts/graphic_mask_holdout_v1/holdout_manifest.json').read_text())
    for item in holdout['sources']:
        id_='media:sha256:'+item['sha256'];p=Path(item['path'])
        sources.setdefault(id_,{'source_id':id_,'source_family':item['family'],'path':str(p),'sha256_recorded':item['sha256'],
             'file_exists':p.is_file(),'size_bytes':p.stat().st_size if p.is_file() else None,'duration_ms':item['duration_ms'],
             'scope':'HOLDOUT_POOL_ONLY; no retrieval-query truth','show':item['show'],'independence':item['note'],
             'identity_verification':'Inherited recorded media hash; not rehashed'})
    for row in sources.values():
        match=next((r for r in catalog_rows.values() if r.get('media_hash')==row['sha256_recorded']),None)
        if match:row['duration_ms']=match['duration_ms']
    datasets={'schema_version':'visual_retrieval_dataset_manifest_v1','samples':samples,'sources':list(sources.values()),
        'compatibility_classes':COMPATIBILITY,'compatibility_counts':dict(Counter(s['truth_compatibility'] for s in samples)),
        'metric_eligible_queries':0,'frozen_truth_metadata':{'path':'artifacts/regional_visual_provenance_v2/human_ground_truth_manifest.json',
        'sha256':sha(ROOT/'artifacts/regional_visual_provenance_v2/human_ground_truth_manifest.json'),'answers_loaded':False,
        'rule':'Existing provenance truth is not automatically retrieval time/window truth; join only after future prediction seal'},
        'graphic_truth':{'state':'NOT_CONSUMED','rule':'Unfrozen49 ledger is never read; mask validation remains a separate gate'},
        'limitations':['80 old pilot targets are historically exposed, not fresh holdout','All original queries retained, including no-candidate cases',
                      'Pool-only source footage has no compatible retrieval query truth','Same source across references stays in the same family; show/person overlap still needs future audit']}
    query_manifest={'schema_version':'visual_retrieval_query_manifest_v1','query_classes':QUERY_TYPES,'source_conditions':CONDITIONS,'queries':queries,'assets':assets,
                    'rule':'Target frames/regions frozen before new retrieval; UNKNOWN conditions not guessed. No candidates or metrics generated.'}
    hard={'schema_version':'visual_retrieval_hard_negatives_v1','candidate_source_ids':sorted(sources),
          'strata':['same_creator','same_studio','same_background','same_speaker','same_episode','same_camera','similar_captions','similar_crop','similar_palette'],
          'status':'DISTRACTOR_POOL_DEFINED; semantic negative truth UNKNOWN',
          'candidate_pool_rule':'Every registered source remains. No ground-truth-driven removal or known-positive-only pool.',
          'query_distractors':[{'query_id':s['sample_id'],'candidate_source_ids':[id_ for id_ in sorted(sources) if id_!=s['recorded_candidate_source_id']],
                'negative_truth':'UNKNOWN; these are distractor hypotheses, not labeled non-sources'} for s in samples],
          'intra_video_windows':'Keep other timestamps, including same episode/speaker; never pre-exclude using human positive windows'}
    methods=registry();research=research_inventory()
    architecture={'schema_version':'visual_retrieval_architecture_snapshot_v1','git_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'nodes':[{'id':id_,'role':role,'implementation':files,'status':status} for id_,role,files,status in [
          ('retrieval','Candidate ranking only',['pipeline/ideogen_pipeline/visual_provenance/retrieval.py','pipeline/ideogen_pipeline/visual_provenance/local_verify.py'],'EXISTING_PRIMITIVES; NEW_ADAPTER_PENDING'),
          ('embedding','Unavailable research provider contracts',['pipeline/ideogen_pipeline/visual_provenance/retrieval_benchmark_v1.py'],'UNAVAILABLE'),
          ('temporal','Window expansion/voting contract only',[],'NOT_IMPLEMENTED'),
          ('verification','Local matches + affine RANSAC',['pipeline/ideogen_pipeline/visual_provenance/local_verify.py'],'EXISTING; NOT_RUN_HERE'),
          ('provenance','Independent target-scoped evidence and abstention',['pipeline/ideogen_pipeline/visual_provenance/schema.py'],'EXISTING_EXPERIMENTAL')]],
        'edges':[{'from':a,'to':b,'edge_type':'data_flow'} for a,b in [('embedding','retrieval'),('retrieval','temporal'),('temporal','verification'),('verification','provenance')]],
        'coupling':'reverse_edit.visual_alignment.local_visual_candidates calls match_features before ranking by inliers; Graphify confirms this direct call.',
        'no_production_assignment_changes':True}
    metrics={
        'recall_at_1_5_10':'Relevant source-window hit in firstK / frozen compatible positive queries; report same-source-video hits separately',
        'mrr':'Mean reciprocal rank of first relevant frame/window over eligible positives; misses contribute0',
        'source_video_recall':'Any relevant source asset in topK; video-only truth supports this dimension only',
        'source_window_recall':'Any frame/window overlaps independently frozen relevant source window; not just same speaker',
        'timestamp_error_median_p90':'Absolute distance to frozen exact source time, conditional on a correctly retrieved source; report known count and misses separately',
        'candidate_count_before_verification':'Actual retrieved count, including verifier failures; no gate-based candidate censoring',
        'verification_success_rate':'Explicit VERIFIED / candidates attempted, separate from retrieval recall',
        'false_source_candidate_rate':'Wrong relevant-source claim only with frozen exhaustive/negative truth; potential distractors are not labeled negatives',
        'abstention_rate':'Explicit no-candidate/unsupported decision over attempted queries; human UNKNOWN truth separate',
        'runtime_per_query':'Recorded cold/warm wall time separately; encoder/index/verifier stages separate',
        'index_size_memory':'Measured serialized index bytes and peak memory; missing telemetry UNKNOWN',
        'correct_region_source_recall':'Correct target-region source window, only with independent regional timing truth',
    }
    bundles={'method_registry.json':methods,'dataset_manifest.json':datasets,'query_manifest.json':query_manifest,'hard_negatives.json':hard,'research_inventory.json':research,'architecture_snapshot.json':architecture}
    split_sets={'development':sorted(families),'holdout_pool_only':sorted(i['sha256'] for i in holdout['sources']),'controls':[]}
    protocol=seal_protocol({'schema_version':'retrieval_protocol_v1','state':'FOUNDATION_READY_NOT_EXECUTED','benchmark_executed':False,
        'split_hashes':{k:digest(v) for k,v in split_sets.items()},'source_group_assignments':split_sets,
        'split_rules':'No scored holdout registered yet. Exposure-aware source/media connected components must not cross splits; pool assets alone are not holdout truth.',
        'query_generation':'Exact80 pre-existing blind review targets; no filtering by answer or successful retrieval. No new query decodes.',
        'candidate_pool':'All10 recorded source assets; no truth filtering. Old prior-seeded79-frame cache is preview evidence, not an unbiased whole-source index.',
        'sampling_configs':[{'strategy':'UNIFORM','step_ms':1000,'max_samples':10000},
            {'strategy':'SHOT_KEYFRAME','max_samples':10000,'evidence_sha256':None},
            {'strategy':'SCENE_BOUNDARY','max_samples':10000,'evidence_sha256':None},
            {'strategy':'ADAPTIVE_PRIOR','max_samples':10000,'offsets_ms':[-500,0,500],'evidence_sha256':None}],
        'mask_policies':MASK_POLICIES,'oracle_rule':'HUMAN_TRUTH_MASK oracle diagnostics only, excluded from production-eligible comparisons; must be frozen before diagnostic use',
        'metric_definitions':metrics,'metric_results':None,'future_model_slots':[m['id'] for m in methods['methods']],
        'temporal_contract':{'input':'Ranked candidates for several query times','output':'Source windows + member candidate IDs + raw evidence',
            'evidence_fields':['adjacent_timestamps','monotonic_progression','recorded_shot_continuity','multiple_frame_votes'],'consistency_score':None,'score_policy':'NOT_IMPLEMENTED; preregister before execution'},
        'verification_contract':{'candidate_is_verified':False,'outcomes':['VERIFIED','REJECTED','ABSTAIN','INSUFFICIENT_GEOMETRY'],'rule':'No retrieval score in the verifier evidence field'},
        'future_decision_rules':{'outcomes':['ORB_BASELINE_SUFFICIENT','EMBEDDING_RETRIEVAL_JUSTIFIED','HYBRID_RETRIEVAL_JUSTIFIED','MASKING_NOT_USEFUL','MASKING_USEFUL','INSUFFICIENT_EVIDENCE'],
          'required':['sealed predictions before frozen truth access','at least2 independently eligible source families','source-window retrieval improvement across heldout families',
            'noninferior verified precision','zero observed false-source claims with reported negative denominator','preregistered runtime budget met','separate safe paired mask comparison'],
          'runtime_budget_ms':None,'baseline_sufficiency_target':None,
          'blocked_until':'Budgets/targets, independent query truth and eligibility must be pinned in a NEW execution protocol before a real run. This foundation cannot authorize model promotion.'},
        'bundle_sha256':{k:digest(v) for k,v in bundles.items()},
        'input_files':{str(ORIGINAL.relative_to(ROOT)/'ground_truth_manifest.json'):sha(ORIGINAL/'ground_truth_manifest.json'),
                       'artifacts/graphic_mask_holdout_v1/holdout_manifest.json':sha(ROOT/'artifacts/graphic_mask_holdout_v1/holdout_manifest.json')},
        'code_sha256':{p:sha(ROOT/p) for p in ['pipeline/ideogen_pipeline/visual_provenance/retrieval_benchmark_v1.py','pipeline/ideogen_pipeline/visual_provenance/retrieval_index_v1.py']},
        'human_answers_read':False,'models_executed':False,'new_frames_decoded':0})
    for name,value in bundles.items():publish(output/name,value)
    publish(output/'retrieval_protocol_v1.json',protocol)
    return validate(output)




if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare',action='store_true');p.add_argument('--validate',action='store_true');p.add_argument('--output',type=Path,default=OUT);args=p.parse_args()
    try:print(json.dumps(prepare(args.output) if args.prepare else validate(args.output),indent=2))
    except (ValueError,OSError,KeyError) as e:p.exit(2,'ABORT: '+str(e)+'\n')
