"""Small JSON contracts. Unknown measurements are null, never synthetic zeroes."""
import hashlib
import json
import re

VERSION = 'system_lab_sandbox_v1'
MODES = {'DRY_RUN', 'CACHED_ONLY', 'LOCAL_EXECUTION'}
STATUSES = {'PRODUCTION','IMPLEMENTED','EXPERIMENTAL','RESEARCH_CANDIDATE','FAILED','SUPERSEDED'}
DECISIONS = {'KEEP_BASELINE','PROMISING','NEEDS_MORE_DATA','FAILED','SUPERSEDED','READY_FOR_PROMOTION_REVIEW'}
OUTPUT = 'artifacts/system_lab_experiments'


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def require(value, message):
    if not value: raise ValueError(message)


def node_contract(value):
    fields = {'id','name','category','input_contract','output_contract','implementation_id','implementation_version','determinism','required_artifacts','optional_artifacts','compute_requirements','supports_cached_input','side_effect_policy','evaluation_contract','visualization_contract','readiness','reason','implementation_files'}
    require(fields <= value.keys(), 'Incomplete NodeContract')
    require(value['readiness'] in {'SANDBOX_READY','NEEDS_ADAPTER','NOT_SAFE_YET'}, 'Invalid readiness')
    require(value['side_effect_policy']=='EXPERIMENT_ROOT_ONLY', 'Unsafe side-effect policy')
    require({'cpu','gpu','vram','network'} <= value['compute_requirements'].keys(), 'Missing compute contract')
    require(bool(value['input_contract']) and bool(value['output_contract']), 'Missing stage boundary')
    encoded(value)
    return value


def implementation_registry(value):
    ids = [v['id'] for v in value]
    require(len(ids)==len(set(ids)), 'Duplicate implementation')
    for v in value:
        require(v['status'] in STATUSES, 'Invalid implementation maturity')
        require(v['availability'] in {'AVAILABLE','NOT_INSTALLED','INCOMPATIBLE','UNKNOWN'}, 'Invalid availability')
        require(v['benchmark_status'] in {'NOT_TESTED','RECORDED','REPLAY_TESTED'}, 'Invalid benchmark status')
        require(not v['executable'] or v['availability']=='AVAILABLE', 'Unavailable implementation cannot execute')
    return value


def experiment_spec(value, catalog):
    fields = {'schema_version','experiment_id','name','target_node','baseline_implementation','candidate_implementation','dataset_or_runs','input_artifact_selection','truth_version','metrics','resource_limits','seed','execution_mode','output_directory','created_from_system_lab'}
    require(set(value)==fields, 'ExperimentSpec fields differ from v1 contract')
    require(value['schema_version']=='ExperimentSpecV1', 'Unknown spec version')
    require(isinstance(value['experiment_id'],str) and bool(re.fullmatch(r'[a-zA-Z0-9_-]{1,80}',value['experiment_id'])), 'Invalid experiment id')
    require(isinstance(value['name'],str) and 0<len(value['name'])<=160, 'Invalid experiment name')
    require(isinstance(value['execution_mode'],str) and value['execution_mode'] in MODES, 'Invalid execution mode')
    require(value['output_directory']==OUTPUT, 'Output must be the dedicated experiment root')
    require(value['input_artifact_selection']=='REGISTERED_PINNED_INPUTS', 'Arbitrary input paths are forbidden')
    require(type(value['seed']) is int and 0<=value['seed']<2**32, 'Invalid seed')
    require(type(value['created_from_system_lab']) is bool, 'Invalid origin marker')
    node = next((v for v in catalog['nodes'] if v['id']==value['target_node']),None)
    require(node is not None, 'Unknown target node')
    implementations = {v['id']:v for v in catalog['implementations']}
    for key in ['baseline_implementation','candidate_implementation']:
        require(isinstance(value[key],str) and value[key] in implementations and implementations[value[key]]['node']==value['target_node'], 'Implementation contract incompatible with node')
    datasets = {v['id'] for v in catalog['datasets']}
    require(isinstance(value['dataset_or_runs'],list) and len(value['dataset_or_runs'])==1 and isinstance(value['dataset_or_runs'][0],str) and value['dataset_or_runs'][0] in datasets, 'Choose one registered dataset/run')
    require(isinstance(value['metrics'],list) and all(isinstance(v,str) and v in node['evaluation_contract'] for v in value['metrics']), 'Unknown metric')
    limits=value['resource_limits']
    require(isinstance(limits,dict), 'Resource limits must be an object')
    require(set(limits)=={'wall_seconds','memory_mb','cpu_seconds','gpu'}, 'Invalid resource limits')
    for key,lo,hi in [('wall_seconds',1,60),('memory_mb',128,2048),('cpu_seconds',1,45)]:
        require(type(limits[key]) is int and lo<=limits[key]<=hi, 'Resource limit outside v1 bounds')
    require(limits['gpu'] is False, 'V1 execution is CPU-only')
    require(value['truth_version'] is None or isinstance(value['truth_version'],str), 'Invalid truth identity')
    encoded(value)
    return value


def architecture_snapshot(nodes, implementations, edges, assignments=None):
    assignments=assignments or {n['id']:n['implementation_id'] for n in nodes}
    known={v['id']:v for v in implementations}
    require(set(assignments)=={n['id'] for n in nodes}, 'Snapshot assignment boundary mismatch')
    for n in nodes:
        require(assignments[n['id']] in known and known[assignments[n['id']]]['node']==n['id'], 'Snapshot incompatible implementation')
    ids={n['id'] for n in nodes}
    require(all(e['source'] in ids and e['target'] in ids for e in edges), 'Invalid snapshot edge')
    body={'schema_version':'ArchitectureSnapshotV1','nodes':[{'id':n['id'],'contract_sha256':digest(n),'implementation':assignments[n['id']],'implementation_sha256':digest(known[assignments[n['id']]]),'status':known[assignments[n['id']]]['status'],'dependencies':known[assignments[n['id']]].get('dependencies',[])} for n in nodes], 'edges':edges,'assignments':assignments, 'execution_claim':False}
    return {**body,'snapshot_id':'architecture_'+digest(body)}


def architecture_diff(a,b):
    left={n['id']:n for n in a['nodes']};right={n['id']:n for n in b['nodes']}
    changed=[{'node':key,'before':left.get(key),'after':right.get(key),'change':'ADDED' if key not in left else 'REMOVED' if key not in right else 'CHANGED'} for key in sorted(left.keys()|right.keys()) if left.get(key)!=right.get(key)]
    ae={digest(e):e for e in a['edges']};be={digest(e):e for e in b['edges']}
    return {'baseline_snapshot':a['snapshot_id'],'candidate_snapshot':b['snapshot_id'],'changed_nodes':changed,'unchanged_nodes':sorted(k for k in left.keys()&right.keys() if left[k]==right[k]),'added_edges':[be[k] for k in sorted(be.keys()-ae.keys())],'removed_edges':[ae[k] for k in sorted(ae.keys()-be.keys())],'added_dependencies':[{'node':k,'dependency':dep} for k in right for dep in right[k].get('dependencies',[]) if dep not in left.get(k,{}).get('dependencies',[])],'execution_claim':False}


def compare_outputs(baseline,candidate):
    same=digest(baseline)==digest(candidate)
    return {'output_agreement':{'state':'MEASURED','value':int(same),'meaning':'Exact reproducibility of normalized JSON; not model accuracy'},'precision':{'state':'UNKNOWN','value':None},'recall':{'state':'UNKNOWN','value':None},'false_positive_rate':{'state':'UNKNOWN','value':None},'decision':'KEEP_BASELINE' if same else 'NEEDS_MORE_DATA','reason':'Same implementation replay; no alternative-model quality claim.' if same else 'Replay differs; inspect artifacts before drawing a quality conclusion.'}
