"""Explicit preservation groups, not bulk staging. Reads the frozen pre-checkpoint inventory."""
import json
from pathlib import Path
from migration_inventory_v1 import ROOT,OUT,scan,sensitive


def group(p):
    name=Path(p).name
    if p in {'.gitignore','cookies.txt','app/.env.backup','app/tsconfig.tsbuildinfo'}:return '00_private_boundary'
    if p.startswith('pipeline/ideogen_pipeline/system_lab_sandbox/') or 'system_lab_sandbox' in name or p=='backend/system_lab_sandbox_api.py':return '03_system_lab'
    if any(s in p for s in ['regional_ground_truth','regional_provenance_contract','regional_visual_provenance','visual_provenance/']):return '02_provenance_and_registry'
    if p.startswith('scripts/build_system_lab') or p.startswith('scripts/export_run_evidence') or p.startswith('app/src/generated/') or p.startswith('app/public/') or p=='docs/system_lab_experiment_workspace_v1.json':return '02_provenance_and_registry'
    if p.startswith('artifacts/'):return '02_provenance_and_registry'
    if name.startswith(('SystemLab','systemLab','RegionalGroundTruth','regionalGroundTruth','test_system_lab','serveSystemLab')):return '03_system_lab'
    if p in {'claude.txt','claudev2.md','gemini.txt','gemini_deep.txt','geminiv2.md','perplexity.md','perplexity2.md'} or p.startswith('docs/'):
        return '02_provenance_and_registry'
    if p.startswith('pipeline/'):return '01_pipeline_evidence_edit_foundation'
    if p.startswith('backend/') and p!='backend/server.py':return '01_pipeline_evidence_edit_foundation'
    if p.startswith('app/') or p=='backend/server.py':return '04_application_integration'
    return '05_preservation_docs_tooling'


def build():
    rows=json.loads((OUT/'source_only_on_vm.json').read_text())['files'];paths=[];excluded=[]
    for r in rows:
        p=r['path']
        if p.startswith(('.agents/','tmpt')):
            excluded.append({'path':p,'reason':'Installed agent skill or TorchScript scratch; preserved by source safety archive / private SCP, not runtime code.'});continue
        if Path(p).is_file() and not sensitive(p):paths.append(p)
    for p in ROOT.joinpath('app/public').rglob('*'):
        if p.is_file() and p.suffix in {'.json','.svg','.jpg','.png','.webp'} and p.stat().st_size<4_000_000:paths.append(str(p.relative_to(ROOT)))
    for p in ROOT.joinpath('app/src/assets').rglob('*'):
        if p.is_file() and p.suffix in {'.jpg','.png','.svg','.ttf','.woff','.woff2'} and p.stat().st_size<4_000_000:paths.append(str(p.relative_to(ROOT)))
    dependencies=json.loads((OUT/'registry_artifact_dependencies.json').read_text())['files'];paths+=dependencies
    for folder in ['artifacts/run_evidence_manifest_v1','artifacts/regional_visual_provenance_v1']:
        for p in (ROOT/folder).glob('*.json'):
            if p.name not in {'files_changed.json','validation.json'} and p.stat().st_size<2_000_000:paths.append(str(p.relative_to(ROOT)))
    for p in (ROOT/'artifacts/run_evidence_manifest_v1/manifests').glob('*.json'):paths.append(str(p.relative_to(ROOT)))
    # Metadata expected by the deterministic teaching registry is a compact scientific fixture.
    groups={key:[] for key in ['01_pipeline_evidence_edit_foundation','02_provenance_and_registry','03_system_lab','04_application_integration','05_preservation_docs_tooling']}
    for p in sorted(set(paths)):
        if p.startswith('artifacts/migration_readiness_v1/'):continue
        if group(p) in groups:groups[group(p)].append(p)
    validations={
      '01_pipeline_evidence_edit_foundation':'PYTHONPATH=.:pipeline .venv/bin/python -m pytest pipeline/tests/test_generation_config.py pipeline/tests/test_edit_timeline_v1.py pipeline/tests/test_dataset_factory_v1.py -q',
      '02_provenance_and_registry':'PYTHONPATH=.:pipeline .venv/bin/python -m pytest pipeline/tests/test_regional_provenance_contract_v2.py pipeline/tests/test_regional_visual_ground_truth_v1.py pipeline/tests/test_regional_visual_provenance_v1.py backend/tests/test_regional_ground_truth_api_v1.py -q',
      '03_system_lab':'node --test app/tests/systemLabSandbox.test.mjs app/tests/systemLabTrace.test.mjs app/tests/systemLabVisualV2.test.mjs app/tests/regionalGroundTruthFlow.test.mjs',
      '04_application_integration':'npm --prefix app run build',
      '05_preservation_docs_tooling':'python3 scripts/check_migration_restore_v1.py --help'}
    titles={'01_pipeline_evidence_edit_foundation':'feat: preserve evidence, reverse-edit and edit construction foundations','02_provenance_and_registry':'feat: preserve provenance contracts and pinned experiment metadata','03_system_lab':'feat(system-lab): checkpoint trace, review workspace and isolated sandbox','04_application_integration':'feat: checkpoint application and API integration for VM migration','05_preservation_docs_tooling':'docs: preserve research and VM recovery tooling'}
    plan=[{'id':'00_private_boundary','title':'chore(migration): stop tracking private credentials and generated cache','files':['.gitignore','cookies.txt (index removal only)','app/.env.backup (index removal only)','app/tsconfig.tsbuildinfo (index removal only)'],'dependencies':[],'status':'COMMITTED','commit':'351cd89','why':'Private files remain on disk; old history is still sensitive.','validation_command':'Verify private byte hashes unchanged and git check-ignore paths'}]
    previous='00_private_boundary'
    for id,files in groups.items():
        plan.append({'id':id,'title':titles[id],'files':files,'dependencies':[previous],'why':'Dependency cluster derived from imports/API wiring; full working-file changes checkpointed together, not claimed as one new feature.','validation_command':validations[id],'independently_committable':False,'requires_dirty_group':previous,'status':'PLANNED'});previous=id
    (OUT/'commit_plan.json').write_text(json.dumps({'commits':plan,'excluded_source':excluded,'no_large_assets':True},indent=2)+'\n')
    graph={'groups':[{k:v for k,v in c.items() if k not in {'files'}} for c in plan],'edges':[{'from':d,'to':c['id'],'type':'checkpoint_dependency'} for c in plan for d in c['dependencies']],'import_evidence_file':'import_edges.json','collapsed_cycle':['core pipeline','reverse_edit/video_intelligence','backend Analyzer views'],'note':'Raw import evidence contains cross-group cycles (including tests/lazy callbacks); preserve the foundation as a cluster and defer the central server/frontend wiring until providers exist. This is checkpoint ordering, not runtime execution.'}
    (OUT/'uncommitted_dependency_graph.json').write_text(json.dumps(graph,indent=2)+'\n')
    for c in plan:print(c['id'],len(c['files']))

if __name__=='__main__':build()
