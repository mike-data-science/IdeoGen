"""Frozen definition reader shared by CLI and read-only API; never opens human ledgers."""
import json
from pathlib import Path
from .retrieval_benchmark_v1 import verify_protocol,digest,sha,candidate_pool
ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/visual_retrieval_benchmark_v1'


def validate(output):
    protocol=json.loads((output/'retrieval_protocol_v1.json').read_text());verify_protocol(protocol)
    for name,expected in protocol['bundle_sha256'].items():
        if digest(json.loads((output/name).read_text()))!=expected:raise ValueError('Frozen bundle changed: '+name)
    for name,expected in {**protocol['input_files'],**protocol['code_sha256']}.items():
        if sha(ROOT/name)!=expected:raise ValueError('Pinned input/code changed: '+name)
    q=json.loads((output/'query_manifest.json').read_text())
    if len({r['query_id'] for r in q['queries']})!=len(q['queries']):raise ValueError('Duplicate query ID')
    for record in q['assets'].values():
        if sha(ROOT/record['path'])!=record['sha256']:raise ValueError('Recorded preview frame changed')
    dataset=json.loads((output/'dataset_manifest.json').read_text());hard=json.loads((output/'hard_negatives.json').read_text())
    candidate_pool(dataset['sources'],hard['candidate_source_ids'])
    if protocol['benchmark_executed'] or protocol['metric_results'] is not None or any(r['retrieval_candidates'] is not None for r in q['queries']):raise ValueError('Foundation must not contain fake executions/results')
    return {'status':'Benchmark foundation ready','benchmark_status':'No retrieval benchmark executed','queries':len(q['queries']),'sources':len(dataset['sources']),'recorded_images':len(q['assets']),'eligible_metric_queries':dataset['metric_eligible_queries'],'protocol_sha256':protocol['protocol_sha256']}

