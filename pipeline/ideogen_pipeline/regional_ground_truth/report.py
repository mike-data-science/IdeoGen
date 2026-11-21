"""Export review coverage and re-evaluate saved E2 outputs without running classifiers."""
import argparse
import hashlib
import json
from pathlib import Path
from ..run_evidence_manifest import digest, canonical_bytes
from .dataset import DEFAULT, E2, ROOT, prepare, frozen
from .store import ReviewStore
from .evaluation import coverage, evaluate, consensus, composition_consensus

METHODS=['A_prior_phash','B_prior_orb','C_prior_orb_ransac','B_no_prior_orb','C_no_prior_orb_ransac']
OUTPUT=ROOT/'artifacts/regional_visual_ground_truth_v2'


def saved_predictions(manifest):
    results=json.loads((E2/'results.json').read_text())
    if hashlib.sha256((E2/'benchmark_manifest.json').read_bytes()).hexdigest()!=manifest['e2_manifest_sha256']:
        raise ValueError('E2 frozen input manifest changed')
    if any(i['machine']['e2_results_sha256']!=hashlib.sha256((E2/'results.json').read_bytes()).hexdigest() for i in manifest['items']):
        raise ValueError('E2 results changed after candidate freeze')
    lookup={i['e2_query_id']:i for i in manifest['items'] if i.get('e2_query_id')}
    methods={}
    for method in METHODS:
        predictions=[]
        for event in results['events'][method]:
            item=lookup.get(event['query_id'])
            if not item:continue
            summary=next((s for s in results['frame_summaries'][method] if s['reference_id']==event['edited_media_id'] and s['timestamp_ms']==event['edited_timestamp_ms']),{})
            interval=next((v for v in results['intervals'][method] if event['event_id'] in v['event_ids']),{})
            predictions.append({'item_id':item['item_id'],'classification':event['provenance']['classification'],'frame_classification':summary.get('classification'),
                                'source_timestamp_ms':event['candidate_source']['source_timestamp_ms'],'start_ms':interval.get('start_ms'),'end_ms':interval.get('end_ms')})
        methods[method]=predictions
    return methods


def export(root=DEFAULT, output=OUTPUT, freeze=False):
    root,output=Path(root),Path(output);s=ReviewStore(root);m=s.manifest;rows=s.rows();c=coverage(m,rows);split=json.loads((root/'holdout_split.json').read_text())
    truth,_=consensus(rows);groups={split['items'][key]['source_group'] for key in truth};c['reviewed_source_groups']=len(groups)
    labeled_subsets={split['items'][key]['subset'] for key in truth};c['reviewed_subsets']=sorted(labeled_subsets)
    c['required_exemplars']={label:sum(v['decision']['pixel_provenance']==label for v in truth.values()) for label in ['MIXED_SOURCE_AND_INSERT','TRANSFORMED_SOURCE','EXACT_SOURCE','INSERTED','UNKNOWN']}
    composition_truth=composition_consensus(rows)
    c['required_exemplars']['SOURCE_NATIVE_COMPOSITION']=sum(i['region']['name']=='canvas' and composition_truth.get(i['item_id'],{}).get('source_native')=='YES' for i in m['items'])
    c['ready_to_freeze']=c['coverage_minima_met'] and len(groups)>=4 and labeled_subsets=={'calibration','holdout'} and all(c['required_exemplars'].values())
    predictions=saved_predictions(m)
    evaluations={}
    for channel in ['final','blind_review','assisted_review']:
        evaluations[channel]={'overall':evaluate(m,rows,predictions,channel)}
        for subset in ['calibration','holdout']:
            subset_manifest={**m,'items':[i for i in m['items'] if split['items'][i['item_id']]['subset']==subset]}
            subset_ids={i['item_id'] for i in subset_manifest['items']}
            evaluations[channel][subset]=evaluate(subset_manifest,[r for r in rows if r['item_id'] in subset_ids],{method:[p for p in values if p['item_id'] in subset_ids] for method,values in predictions.items()},channel)
    evaluations['state']='LABELS_AVAILABLE_PARTIAL' if truth else 'PENDING_HUMAN_REVIEWS'
    evaluations['prediction_coverage']={method:len(values) for method,values in predictions.items()}
    evaluations['historical_exposure']=m['historical_exposure'];evaluations['interpretation']='V2 uses final explicit target provenance. Blind impressions are diagnostic UNKNOWN, never source truth. Ambiguous legacy labels remain UNKNOWN. Source-time checking is model-assisted. No new predictions exist for 40 added items.'
    output.mkdir(parents=True,exist_ok=True)
    for filename in ['ground_truth_manifest.json','source_groups.json','holdout_split.json']:
        (output/filename).write_bytes((root/filename).read_bytes())
    (output/'reviews.jsonl').write_bytes((root/'reviews.jsonl').read_bytes())
    for name,value in [('coverage.json',c),('e2_re_evaluation.json',evaluations)]:
        (output/name).write_bytes(canonical_bytes(value))
    if freeze:
        if not c['ready_to_freeze']:raise ValueError('Label freeze blocked: review counts, ground-truth strata or metric coverage are not ready')
        snapshot_id='labels_'+digest({'manifest':m['benchmark_version'],'ledger_sha256':hashlib.sha256((root/'reviews.jsonl').read_bytes()).hexdigest()})[:24]
        target=output/'freezes'/snapshot_id
        for name in ['ground_truth_manifest.json','source_groups.json','holdout_split.json','coverage.json','e2_re_evaluation.json']:
            value=json.loads((output/name).read_bytes())
            if name=='ground_truth_manifest.json':value={**value,'state':'HUMAN_LABELS_FROZEN','label_snapshot_id':snapshot_id}
            frozen(target/name,value)
        data=(root/'reviews.jsonl').read_bytes();path=target/'reviews.jsonl'
        if path.exists() and path.read_bytes()!=data:raise ValueError('Label snapshot is immutable')
        if not path.exists():
            with path.open('xb') as stream:stream.write(data)
        frozen(target/'label_freeze.json',{'state':'LABELS_FROZEN','evaluation_version':'regional_provenance_evaluation_v2','snapshot_id':snapshot_id,'benchmark_version':m['benchmark_version'],'ledger_sha256':hashlib.sha256(data).hexdigest(),'accepted_final_item_ids':sorted(truth)})
    return c,evaluations


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare',action='store_true');p.add_argument('--freeze',action='store_true');a=p.parse_args()
    if a.prepare:prepare()
    c,_=export(freeze=a.freeze);print(json.dumps(c,indent=2))
