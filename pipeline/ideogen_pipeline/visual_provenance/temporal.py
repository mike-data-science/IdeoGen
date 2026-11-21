"""Group supported sample windows; cuts are children, UNKNOWN never becomes positive."""
from collections import defaultdict
from ..run_evidence_manifest import digest
from .schema import SOURCE_CLASSES,POLICY


def fuse_intervals(rows,*,cuts=()):
    groups=defaultdict(list);result=[]
    for r in rows:groups[(r['edited_media_id'],r['region']['name'],tuple(r['region']['bbox']))].append(r)
    for (media,name,bbox),values in sorted(groups.items()):
        current=None
        for row in sorted(values,key=lambda r:r['edited_timestamp_ms']):
            t=row['edited_timestamp_ms'];label=row['provenance']['classification'];family='SOURCE' if label in SOURCE_CLASSES else label;source=row['candidate_source']['source_id'] if family=='SOURCE' else None
            a=max(0,t-125);b=t+125
            candidate_t=row['candidate_source']['source_timestamp_ms'];last_t=current['source_samples'][-1]['source_timestamp_ms'] if current and current['source_samples'] else None
            coherent=not current or family!='SOURCE' or candidate_t is not None and last_t is not None and abs((candidate_t-last_t)-(t-current['last_sample_ms']))<=1000
            if current and family!='UNKNOWN' and current['provenance']==family and current['source_id']==source and 0<=a-current['end_ms']<=POLICY['merge_gap_ms'] and coherent:
                if a>current['end_ms']:current['inferred_gaps'].append({'start_ms':current['end_ms'],'end_ms':a,'state':'SUPPORTED_BRIDGE'})
                current['end_ms']=b
            else:
                current={'edited_media_id':media,'region':{'name':name,'bbox':list(bbox)},'start_ms':a,'end_ms':b,'provenance':family,'source_id':source,'observed_intervals':[],'inferred_gaps':[],'event_ids':[],'source_samples':[],'internal_events':[]};result.append(current)
            current['observed_intervals'].append({'start_ms':a,'end_ms':b});current['event_ids'].append(row['event_id']);current['last_sample_ms']=t
            current['source_samples'].append({'edited_timestamp_ms':t,'source_timestamp_ms':candidate_t})
        for interval in result:
            if interval['edited_media_id']==media and interval['region']['name']==name:
                interval['internal_events']=[{'type':'CUT','timestamp_ms':t} for t in cuts if interval['start_ms']<=t<interval['end_ms']]
                interval['interval_id']='visual_interval_'+digest(interval)[:24]
    return result
