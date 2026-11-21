"""Append-only experiment preparation/replay. Only registered saved artifacts are read."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import uuid
from . import LOADED_SOURCE_HASHES
from .contracts import OUTPUT, encoded, digest, experiment_spec, compare_outputs
from .registry import ROOT, catalog, read, proof


def stamp():return datetime.now(timezone.utc).isoformat()


def publish(path,value):
    path=Path(path)
    with path.open('xb') as stream:stream.write(encoded(value))


def selected_inputs(spec, root):
    """Pin source bytes before parsing; never consult live reviews during replay."""
    sources=[]
    def get(path,jsonl=False):
        p=(root/path).resolve();p.relative_to(root.resolve())
        if p.stat().st_size>16*1024**2:raise ValueError('Registered input exceeds replay size limit')
        data=p.read_bytes();sources.append({'path':path,'sha256':hashlib.sha256(data).hexdigest(),'size_bytes':len(data),'state':'CACHED'})
        return [json.loads(line) for line in data.decode().splitlines() if line.strip()] if jsonl else json.loads(data)
    benchmark=get('artifacts/regional_visual_provenance_v1/benchmark_manifest.json');results=get('artifacts/regional_visual_provenance_v1/results.json')
    if results['benchmark_manifest_sha256']!=sources[0]['sha256']:raise ValueError('Frozen E2 manifest no longer matches saved results')
    selected=spec['dataset_or_runs'][0];refs=list(benchmark['references']) if selected=='e2_all' else [selected]
    method='C_prior_orb_ransac'
    if spec['target_node']=='provenance_temporal':
        cuts={}
        for rid in refs:
            entry=benchmark['references'][rid].get('canonical_artifact');cuts[rid]=[]
            if entry and entry.get('path'):
                p=Path(entry['path']);relative=str(Path(*p.parts[p.parts.index('artifacts'):])) if p.is_absolute() and 'artifacts' in p.parts else str(p)
                timeline=get(relative)
                if entry.get('sha256') and entry['sha256']!=sources[-1]['sha256']:raise ValueError('Pinned canonical artifact changed')
                cuts[rid]=sorted({e['start_ms'] for b in timeline.get('visual_replacements',[]) for e in b.get('internal_events',[]) if e.get('type')=='CUT'})
        return {'reference_ids':refs,'events':[v for v in results['events'][method] if v['edited_media_id'] in refs],'recorded_intervals':[v for v in results['intervals'][method] if v['edited_media_id'] in refs],'cuts':cuts},sources
    if spec['target_node']=='provenance_evaluator':
        manifest=get('data/experiments/regional_visual_ground_truth_v1/ground_truth_manifest.json');reviews=get('data/experiments/regional_visual_ground_truth_v1/reviews.jsonl',True)
        if manifest['e2_manifest_sha256']!=sources[0]['sha256'] or any(i['machine']['e2_results_sha256']!=sources[1]['sha256'] for i in manifest['items']):raise ValueError('Truth dataset prediction pin mismatch')
        if spec['truth_version']!=manifest['benchmark_version']:raise ValueError('Truth version must match recorded benchmark; snapshot ledger hash pins the revision')
        items=[i for i in manifest['items'] if selected=='e2_all' or i['edited_media_id']==selected]
        ids={i['item_id'] for i in items};lookup={i['e2_query_id']:i for i in items if i.get('e2_query_id')};predictions={}
        for name in ['A_prior_phash','B_prior_orb','C_prior_orb_ransac','B_no_prior_orb','C_no_prior_orb_ransac']:
            rows=[]
            for event in results['events'][name]:
                item=lookup.get(event['query_id'])
                if not item:continue
                interval=next((v for v in results['intervals'][name] if event['event_id'] in v['event_ids']),{})
                rows.append({'item_id':item['item_id'],'classification':event['provenance']['classification'],'source_timestamp_ms':event['candidate_source']['source_timestamp_ms'],'start_ms':interval.get('start_ms'),'end_ms':interval.get('end_ms')})
            predictions[name]=rows
        return {'manifest':{**manifest,'items':items},'reviews':[r for r in reviews if r['item_id'] in ids],'predictions':predictions},sources
    return {'state':'NOT_RUN','reason':'Contract-only plan; no input reconstruction or inference adapter.'},sources


def run_experiment(spec, root=ROOT, execution_root=None):
    start=stamp();clock=time.perf_counter()
    if any(hashlib.sha256(Path(path).read_bytes()).hexdigest()!=sha for path,sha in LOADED_SOURCE_HASHES.items()):raise ValueError('Sandbox source changed; restart the service before preparing/executing a run')
    root=Path(root).resolve();registered=catalog(root);experiment_spec(spec,registered)
    implementations={v['id']:v for v in registered['implementations']};node=next(n for n in registered['nodes'] if n['id']==spec['target_node'])
    executing=spec['execution_mode']!='DRY_RUN'
    if executing and (not all(implementations[spec[k]]['executable'] for k in ['baseline_implementation','candidate_implementation']) or spec['baseline_implementation']!=spec['candidate_implementation']):
        raise ValueError('NOT_REPLAYABLE_YET: only the registered same-implementation deterministic replay is enabled')
    namespace=Path(execution_root) if execution_root else root/OUTPUT
    # Tests may supply another dedicated experiment namespace; never a client-controlled path.
    if namespace.name!='system_lab_experiments':raise ValueError('Invalid experiment namespace')
    namespace.mkdir(parents=True,exist_ok=True)
    if namespace.is_symlink() or namespace.resolve()!=namespace.absolute():raise ValueError('Experiment root may not traverse symlinks')
    run_id='run_'+digest(spec)[:12]+'_'+uuid.uuid4().hex
    folder=namespace/run_id;folder.mkdir(exist_ok=False)
    (folder/'inputs').mkdir();(folder/'work').mkdir()
    sources=[];error=None;telemetry={};outputs=None;comparison=None
    publish(folder/'spec.json',spec);publish(folder/'node_contract.json',node)
    closure=[*sorted((root/'pipeline/ideogen_pipeline/system_lab_sandbox').glob('*.py')),*[root/'pipeline/ideogen_pipeline'/p for p in ['run_evidence_manifest.py','visual_provenance/temporal.py','visual_provenance/schema.py','regional_ground_truth/evaluation.py','regional_ground_truth/schema.py','regional_ground_truth/schema_v2.py']]]
    code_records=[proof(root,str(p.relative_to(root))) for p in closure]
    publish(folder/'implementation_sources.json',code_records)
    publish(folder/'architecture_snapshot.json',registered['architecture_snapshot'])
    publish(folder/'candidate_architecture_snapshot.json',registered['candidate_snapshot'] if spec['candidate_implementation']=='sscd_faiss_v1' else registered['architecture_snapshot'])
    try:
        load=time.perf_counter();data,sources=selected_inputs(spec,root);publish(folder/'inputs'/'replay.json',data)
        input_ms=(time.perf_counter()-load)*1000
        if executing:
            environment={'PATH':os.defpath,'PYTHONPATH':str(root/'pipeline'),'PYTHONDONTWRITEBYTECODE':'1','PYTHONHASHSEED':str(spec['seed']),'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','CUDA_VISIBLE_DEVICES':'','HOME':str(folder/'work'),'TMPDIR':str(folder/'work')}
            proc=subprocess.run([sys.executable,'-B','-m','ideogen_pipeline.system_lab_sandbox.worker',str(folder)],cwd=root,env=environment,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=spec['resource_limits']['wall_seconds'],check=False)
            if proc.returncode:raise RuntimeError('Replay subprocess failed: '+proc.stderr.decode(errors='replace')[-3000:])
            outputs=read(folder/'work'/'outputs.json');telemetry=read(folder/'work'/'telemetry.json')
            compare_clock=time.perf_counter();comparison=compare_outputs(outputs['baseline'],outputs['candidate'])
            telemetry['stages'].append({'stage':'Output comparison','status':'EXECUTED','runtime_ms':(time.perf_counter()-compare_clock)*1000})
            if spec['target_node']=='provenance_evaluator':
                comparison['quality_metrics']={name:{key:result[key] for key in ['precision','recall','abstention','false_source_attribution','panel_accuracy']} for name,result in outputs['candidate']['methods'].items()}
        else:
            telemetry={'stages':[{'stage':'Candidate execution','status':'NOT_RUN','runtime_ms':None}],'device':None,'vram_bytes':None,'peak_rss_bytes':None,'cpu_seconds':None}
            comparison={'decision':'NEEDS_MORE_DATA','reason':'Prepared only; candidate NOT TESTED. No inference or model installation.','output_agreement':{'state':'UNKNOWN','value':None},'precision':{'state':'UNKNOWN','value':None},'recall':{'state':'UNKNOWN','value':None}}
        telemetry['stages'].insert(0,{'stage':'Pin cached inputs','status':'EXECUTED','runtime_ms':input_ms})
    except Exception as exc:
        error=str(exc)
        telemetry.setdefault('stages',[]).append({'stage':'Replay/preparation failed','status':'FAILED','runtime_ms':None})
    end=stamp();runtime=(time.perf_counter()-clock)*1000
    manifest={'schema_version':'ExperimentRunManifestV1','run_id':run_id,'experiment_spec_sha256':digest(spec),'node_contract_sha256':digest(node),'architecture_snapshot_id':registered['architecture_snapshot']['snapshot_id'],'implementation_records':{key:{'id':spec[key],'registry_sha256':digest(implementations[spec[key]]),'version':implementations[spec[key]]['version'],'source_files':implementations[spec[key]]['files']} for key in ['baseline_implementation','candidate_implementation']},'implementation_source_closure':code_records,'input_artifacts':sources,'pinned_input_sha256':proof(folder,'inputs/replay.json')['sha256'],'started_at':start,'finished_at':end,'runtime_ms':runtime,'device':telemetry.get('device'),'gpu':None,'vram_bytes':None,'peak_rss_bytes':telemetry.get('peak_rss_bytes'),'cpu_seconds':telemetry.get('cpu_seconds'),'exit_status':'FAILED' if error else 'PREPARED' if not executing else 'COMPLETED','errors':[error] if error else [],'stage_timeline':telemetry.get('stages',[]),'isolation':telemetry.get('isolation'),'comparison':comparison,'decision':'FAILED' if error else comparison['decision'],'environment_identity':{'python':platform.python_version(),'platform':platform.platform(),'machine':platform.machine(),'interpreter_sha256':hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest(),'worker_source_sha256':proof(root,'pipeline/ideogen_pipeline/system_lab_sandbox/worker.py')['sha256']},'uncertainty':['Contract-only preparation does not freeze decoded/model-ready region inputs.'] if not executing else ['Exact replay agreement is not detector accuracy.'],'unknown_metrics':['GPU utilization','VRAM','model quality without independent truth'],'production_replacement':False,'immutable_snapshot':True,'output_artifacts':[]}
    publish(folder/'execution_telemetry.json',{'run_id':run_id,'stages':manifest['stage_timeline'],'started_at':start,'finished_at':end})
    from ..run_evidence_manifest import SavedArtifacts, build_manifest
    store=SavedArtifacts();telemetry_id=store.add(path=folder/'execution_telemetry.json',kind='experiment_execution_telemetry',immutable=True)
    input_id=store.add(path=folder/'inputs/replay.json',kind='pinned_replay_input',immutable=True)
    records=[]
    for i,stage in enumerate(manifest['stage_timeline']):
        sid='sandbox_step_'+str(i)
        records.append({'stage_id':sid,'stage_name':stage['stage'],'stage_category':'isolated_deterministic_replay','inputs':[input_id],
                        'execution_record':{'run_id':run_id,'stage_id':sid,'status':stage['status'],'runtime_ms':stage['runtime_ms'],'evidence_refs':[telemetry_id]},
                        'notes':['This records only sandbox work; underlying ASR/CV models were not executed.']})
    evidence=build_manifest({'run_id':run_id,'project':'System Lab sandbox','asset_id':spec['dataset_or_runs'][0],'snapshot_kind':'ISOLATED_REPLAY'},records,store)
    publish(folder/'run_evidence_manifest.json',evidence)
    manifest['run_evidence_manifest_id']=evidence['manifest_id']
    if error:publish(folder/'error.json',{'error':error})
    if comparison:publish(folder/'comparison.json',comparison)
    # Hash every saved output except the manifest itself, which receives its own content identity.
    manifest['output_artifacts']=[{'path':str(p.relative_to(folder)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(folder.rglob('*')) if p.is_file()]
    manifest['manifest_sha256']=digest(manifest);publish(folder/'manifest.json',manifest)
    for p in folder.rglob('*'):
        if p.is_file():p.chmod(0o444)
    for p in sorted([p for p in folder.rglob('*') if p.is_dir()],key=lambda p:len(p.parts),reverse=True):p.chmod(0o555)
    folder.chmod(0o555)
    return manifest
