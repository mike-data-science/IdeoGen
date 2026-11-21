"""Freeze existing predictions and export reports; never generates human labels."""
import argparse,json
from pathlib import Path
from ideogen_pipeline.dataset_factory.registry import DatasetRegistry,sha256_file
from ideogen_pipeline.dataset_factory.calibration_contracts import CalibrationBaseline,EditingProfileRecord
from ideogen_pipeline.video_intelligence.automated.assets import Assets
from ideogen_pipeline.video_intelligence.automated.integrity import atomic_json
from ideogen_pipeline.video_intelligence.calibration import digest,report,baseline_result,persist_profiles

ROOT=Path(__file__).resolve().parents[1]
def freeze(registry,input_dir):
    assets=Assets(registry);benchmark=json.loads((input_dir/'benchmark.json').read_text());snapshot=json.loads((input_dir/'selected_items_snapshot.json').read_text())
    by_id={r['item_id']:r for r in snapshot};existing={r['baseline_id'] for r in registry.read('calibration_baselines')};entries=[]
    for case in benchmark['cases']:
        name=case['case'];paths={key:input_dir/f'{name}.{suffix}.json' for key,suffix in [('dna','reference_dna_v2'),('timeline','multimodal_editing_timeline_v2'),('operations','observed_edit_operations_v1'),('result','result')]}
        frozen={k:sha256_file(path) for k,path in paths.items()};result=json.loads(paths['result'].read_text());refs={k:assets.put(path,'frozen_'+k) for k,path in paths.items()}
        if any(frozen[k]!=refs[k]['sha256'] for k in paths):raise ValueError('Input changed while freezing')
        for key in ('source_match','reverse_alignment','validated_gaps'):
            sha=result['provenance']['input_refs'].get(key)
            if sha:
                path=registry.root/'objects'/sha[:2]/sha
                if sha256_file(path)!=sha:raise ValueError('Corrupt source evidence; cannot freeze')
                refs[key]=assets.put(path,'frozen_'+key)
        row=by_id.get(case['item_id'],{});population='DoubleCoverage' if name.startswith('dc_') else name.capitalize()
        b=CalibrationBaseline(baseline_id='calibration_'+digest({'outputs':frozen,'reference':result['reference_id'],'source':{k:r['sha256'] for k,r in refs.items()}})[:24],
            reference_id=result['reference_id'],population=population,title=case['title'],duration_ms=result['duration_ms'],artifacts=refs,
            media={'sha256':result['provenance']['media_sha256'],'uri':'artifact:sha256:'+result['provenance']['media_sha256'],'kind':'reference_media','object_uri':None},
            collection_id=row.get('collection_id'),item_id=row.get('item_id'))
        baseline_result(registry,b.to_dict())
        if b.baseline_id not in existing:registry.append('calibration_baselines',b)
        entries.append({**b.to_dict(),'input_file_sha256':frozen,'source_match_status':'FROZEN' if refs.get('source_match') else 'NOT_AVAILABLE'})
    return {'schema_version':'analyzer_human_review_baseline_v1','references':entries,'analyzer_reruns':0,'synthetic_human_reviews':0}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--registry',type=Path,default=ROOT/'data/dataset_registry/ideogen_dataset');parser.add_argument('--input',type=Path,default=ROOT/'artifacts/analyzer_multimodal_v2');parser.add_argument('--output',type=Path,default=ROOT/'artifacts/analyzer_human_calibration_v1');args=parser.parse_args()
    registry=DatasetRegistry(args.registry);args.output.mkdir(parents=True,exist_ok=True);baseline=freeze(registry,args.input);r=report(registry)
    for name,document in [('review_baseline',baseline),('precision_report',r['precision']),('false_positive_analysis',r['false_positive_analysis']),
                          ('doublecoverage_editing_profile_v1',next(p for p in r['profiles'] if p['population']=='DoubleCoverage')),
                          ('cross_reference_patterns_v1',r['cross_reference_patterns']),('professional_reconstruction_scorecard',r['professional_reconstruction_scorecard']),
                          ('editing_profile_instructions_v1',r['instructions']),('review_queue',r['queue'])]:atomic_json(args.output/(name+'.json'),document)
    persist_profiles(registry,r['profiles'],review_ids=r['review_snapshot_ids'])
    print(json.dumps({'references':len(baseline['references']),'reviews':r['precision']['history_record_count'],'profiles':[(p['population'],p['status']) for p in r['profiles']]}))
if __name__=='__main__':main()
