"""Export audited contracts; optionally replay closed saved-evidence adapters (no inference)."""
import argparse
import json
from pathlib import Path
from ideogen_pipeline.system_lab_sandbox.registry import ROOT,catalog,read
from ideogen_pipeline.system_lab_sandbox.contracts import encoded
from ideogen_pipeline.system_lab_sandbox.runner import run_experiment


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--replay',action='store_true');args=parser.parse_args()
    output=ROOT/'artifacts/system_lab_sandbox_v1';output.mkdir(parents=True,exist_ok=True);c=catalog()
    for name,value in [('node_readiness',c['nodes']),('implementation_registry',c['implementations']),('research_candidate_matrix',c['research_candidates']),('architecture_snapshot',c['architecture_snapshot']),('architecture_diff_example',c['architecture_diff']),('research_blueprints',c['blueprints'])]:
        (output/(name+'.json')).write_bytes(encoded(value))
    if args.replay:
        runs=[]
        for node in ['provenance_temporal','provenance_evaluator']:
            spec={'schema_version':'ExperimentSpecV1','experiment_id':node+'_replay_v1','name':node+' · frozen evidence replay','target_node':node,'baseline_implementation':node+'_v1','candidate_implementation':node+'_v1','dataset_or_runs':['e2_all'],'input_artifact_selection':'REGISTERED_PINNED_INPUTS','truth_version':c['datasets'][0]['truth_version'] if node=='provenance_evaluator' else None,'metrics':next(n for n in c['nodes'] if n['id']==node)['evaluation_contract'],'resource_limits':{'wall_seconds':30,'memory_mb':512,'cpu_seconds':15,'gpu':False},'seed':0,'execution_mode':'CACHED_ONLY','output_directory':'artifacts/system_lab_experiments','created_from_system_lab':False}
            m=run_experiment(spec);runs.append({'run_id':m['run_id'],'node':node,'exit_status':m['exit_status'],'runtime_ms':m['runtime_ms'],'comparison':m['comparison'],'errors':m['errors']})
        (output/'replay_results.json').write_bytes(encoded(runs))
    print(json.dumps({'nodes':len(c['nodes']),'implementations':len(c['implementations']),'research_candidates':len(c['research_candidates']),'output':str(output)}))

if __name__=='__main__':main()
