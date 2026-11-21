"""Dependency-first, fair stage scheduling from durable collection checkpoints."""
from collections import Counter


def next_phase(item):
    if item['state']=='FAILED':return None
    if item['state']=='COMPLETE' and not item.get('acquisition_analysis_pending') and not item.get('source_match_pending'):return None
    if not item.get('media'):return 'download'
    if not item.get('analysis'):return 'fast'
    if item['role']=='reference' and (not item.get('match') or item.get('source_match_pending')):return 'match'
    if not item.get('deep_analysis_status'):return 'deep'
    if item['role']=='reference' and not item.get('reference_dna'):return 'reverse'
    if item['state']!='COMPLETE' or item.get('acquisition_analysis_pending'):return 'complete'
    return None


def choose_stage(items, *, cursor=0, coarse_candidates=None):
    hits=Counter()
    for ids in (coarse_candidates or {}).values():hits.update(set(ids))
    ready=any(r['role']=='source' and r.get('artifact_refs',{}).get('signature') and r['state']!='FAILED' for r in items)
    jobs=[]
    for item in items:
        phase=next_phase(item)
        if phase is None:continue
        # Laptop-queued downloads are independent of the analysis resource slot.
        if phase=='download' and item.get('acquisition_analysis_pending'):continue
        source=item['role']=='source'
        if source and phase in {'download','fast'}:priority=1 if hits[item.get('record_id')]>0 else 2
        elif phase in {'match','reverse','complete'} or not source and phase=='fast' and ready:priority=3
        elif phase in {'download','fast'}:priority=4
        else:priority=5
        jobs.append((priority,-hits[item.get('record_id')],item.get('scheduled_at') or '',item['item_id'],phase,item))
    if not jobs:return None
    # Three dependency-priority slots, then a reference slot; every twelfth slot ages all work.
    if cursor%12==11:
        job=min(jobs,key=lambda j:(j[2],j[3]))
    elif cursor%4==3 and any(j[-1]['role']=='reference' for j in jobs):
        job=min((j for j in jobs if j[-1]['role']=='reference'),key=lambda j:(j[2],j[0],j[3]))
    else:job=min(jobs,key=lambda j:j[:4])
    return {'item_id':job[3],'phase':job[4],'priority':job[0],'source_demand':-job[1]}
