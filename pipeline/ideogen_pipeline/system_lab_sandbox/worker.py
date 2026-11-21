"""Closed CPU adapter worker. No decoder, model or production pipeline invocation."""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
from .contracts import encoded
from .isolation import confine


def main():
    folder=Path(sys.argv[1]).resolve();work=folder/'work';spec=json.loads((folder/'spec.json').read_text());limits=spec['resource_limits']
    resource.setrlimit(resource.RLIMIT_AS,(limits['memory_mb']*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_CPU,(limits['cpu_seconds'],)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    protection=confine(work)
    root=Path(__file__).resolve().parents[3]
    sources=json.loads((folder/'implementation_sources.json').read_text())
    def verify_sources():
        for row in sources:
            if hashlib.sha256((root/row['path']).read_bytes()).hexdigest()!=row['sha256']:raise ValueError('Implementation bytes changed during replay')
    verify_sources()
    start=time.perf_counter();data=json.loads((folder/'inputs'/'replay.json').read_text());load_ms=(time.perf_counter()-start)*1000
    stages=[{'stage':'Load pinned input','status':'EXECUTED','runtime_ms':load_ms}]
    node=spec['target_node'];start=time.perf_counter()
    if node=='provenance_temporal':
        from ..visual_provenance.temporal import fuse_intervals
        baseline=data['recorded_intervals'];candidate=[]
        for rid in data['reference_ids']:
            candidate+=fuse_intervals([r for r in data['events'] if r['edited_media_id']==rid],cuts=data['cuts'].get(rid,[]))
        baseline_state='CACHED';interpretation='Replay of saved regional events, not new provenance analysis.'
    elif node=='provenance_evaluator':
        from ..regional_ground_truth.evaluation import evaluate
        baseline=evaluate(data['manifest'],data['reviews'],data['predictions'])
        stages.append({'stage':'Baseline evaluator','status':'EXECUTED','runtime_ms':(time.perf_counter()-start)*1000})
        start=time.perf_counter();candidate=evaluate(data['manifest'],data['reviews'],data['predictions'])
        baseline_state='EXECUTED';interpretation='Same evaluator evaluated twice on pinned labels/predictions; no alternate model or accuracy gain.'
    else:raise ValueError('Adapter is not on the executable allowlist')
    stages.append({'stage':'Candidate deterministic replay','status':'EXECUTED','runtime_ms':(time.perf_counter()-start)*1000})
    verify_sources()
    with (work/'outputs.json').open('xb') as f:f.write(encoded({'baseline':baseline,'candidate':candidate,'baseline_state':baseline_state,'candidate_state':'DERIVED','interpretation':interpretation}))
    with (work/'telemetry.json').open('xb') as f:f.write(encoded({'stages':stages,'isolation':protection,'device':'CPU','gpu':None,'vram_bytes':None,'peak_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,'cpu_seconds':resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime}))

if __name__=='__main__':main()
