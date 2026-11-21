"""Read-only visual projections; no analysis, identity promotion or collection writes."""
from pathlib import Path
import json
from statistics import mean
from collections import Counter
from types import SimpleNamespace
from urllib.parse import urlparse
from ideogen_pipeline.video_intelligence.automated.adapters import AdapterError
from ideogen_pipeline.video_intelligence.automated.preview import collection_preview
from ideogen_pipeline.video_intelligence.automated.contracts import collection_config


def read(e, ref):
    if not ref:return {}
    try:return e.assets.read(ref)
    except (OSError,ValueError,KeyError):return {}


def thumbnail(e, row):
    value=row.get('thumbnail')
    if not value:
        metadata=read(e,row.get('artifact_refs',{}).get('metadata'))
        images=[r for r in metadata.get('thumbnails',[]) if isinstance(r,dict) and r.get('url')]
        value=images[-1]['url'] if images else None
    if value and urlparse(value).scheme in {'http','https'}:return value
    return None


def item_view(e, row):
    return {**row,'thumbnail':thumbnail(e,row),
            'media_available':bool(row.get('media') or Path(row.get('cache',{}).get('media_path','')).is_file())}


def collection_view(e, cid):
    value=e.store.report(cid);rows=e.store.items(cid)
    sources=[r for r in rows if r['role']=='source'];references=[r for r in rows if r['role']=='reference']
    issues=[]
    for d in value.get('discovery',[]):
        if d['status'] not in {'SUPPORTED','AVAILABLE'}:
            host=urlparse(d.get('input',{}).get('value','')).hostname or ''
            platform=next((p for p in ['youtube','instagram','tiktok'] if p in host),'Collection')
            issues.append({'platform':platform,'status':d['status'],'count':1,'details':d.get('message'),
                           'action':'discover'})
    for platform,state in sorted({(r.get('platform') or 'local',(r.get('error') or {}).get('code') or 'FAILED') for r in rows if r.get('error')}):
        failed=[r for r in rows if (r.get('platform') or 'local')==platform and ((r.get('error') or {}).get('code') or 'FAILED')==state and r.get('error')]
        issues.append({'platform':platform,'status':state,'count':len(failed),'details':failed[0]['error'].get('message'),'action':'retry'})
    covers=[{'item_id':r['item_id'],'title':r.get('title'),'thumbnail':thumbnail(e,r),'role':r['role']} for r in (sources[:1]+references[:3])]
    return {**value,'summary':{'sources':len(sources),'references':len(references),
            'matched_pairs':sum((r.get('match') or {}).get('verdict')=='EXACT_SOURCE' for r in references),
            'probable':sum((r.get('match') or {}).get('verdict')=='PROBABLE_SOURCE' for r in references),
            'issues':issues,'covers':covers,'platforms':sorted({r.get('platform') for r in rows if r.get('platform')} | {p for i in value['inputs'] for p in ['youtube','instagram','tiktok'] if p in (urlparse(i['value']).hostname or '')}),
            'progress':[{'id':key,'label':label,'done':count,'total':total} for key,label,count,total in [
                ('discover','Discover',len(rows),None if any(d['status'] not in {'SUPPORTED','AVAILABLE'} for d in value.get('discovery',[])) else len(rows)),('download','Download',value['statistics']['downloaded'],len(rows)),
                ('analyze','Analyze',value['statistics']['analyzed'],len(rows)),
                ('match','Match',sum(bool(r.get('match')) for r in references),len(references)),
                ('reverse','Reverse engineer',value['statistics']['reverse_engineered'],len(references))]]}}


def preview_inputs(e, value):
    value=collection_config(value);rows={};diagnostics=[]
    for input in value['inputs']:
        try:
            found=e.adapter.discover(input,refresh=True,max_items=value['policy']['max_items'])
            diagnostics.append({'input':input,'status':'SUPPORTED','discovered':len(found)})
            for row in found:
                if row['item_id'] in rows:continue
                cache=e.cached_item(row) or e.adapter.cached_item(row)
                if cache:
                    row['cache']=cache
                    if row.get('duration_s') is None:row['duration_s']=cache.get('duration_s')
                rows[row['item_id']]=row
        except AdapterError as error:diagnostics.append({'input':input,'status':error.code,'message':str(error)})
    report={**value,'discovery':diagnostics,'discovery_truncated':0}
    # Reuse the existing estimator with an in-memory read view; no draft or metadata objects are created.
    view=SimpleNamespace(store=SimpleNamespace(report=lambda _:report,items=lambda _:list(rows.values())),assets=e.assets,registry=e.registry)
    return {'schema_version':'analysis_collection_preview_v1','config':value,'preview':collection_preview(view,None)}


def cached_evidence(e, row):
    refs=row.get('artifact_refs',{})
    fields={'transcript','audio','visual_grammar','observations','source_match','reference_dna','reference_timeline'}
    result={k:read(e,v) for k,v in refs.items() if k in fields}
    directory=row.get('cache',{}).get('job_dir')
    if directory:
        from ideogen_pipeline.asr.stage import AsrStage
        from ideogen_pipeline.source_analysis.stage import SourceAnalysisStage
        payload={}
        for name,version in [('asr',AsrStage.schema_version),('source_analysis',SourceAnalysisStage.schema_version)]:
            try:
                envelope=json.loads((Path(directory)/(name+'.json')).read_text())
                if envelope.get('schema_version')==version:payload[name]=envelope.get('data',{})
            except (OSError,ValueError):pass
        if payload.get('asr'):result.setdefault('transcript',payload['asr'])
        source=payload.get('source_analysis',{})
        if source:
            result.setdefault('audio',source.get('audio_intelligence',{}))
            result.setdefault('observations',{k:source.get(k) for k in ['story_semantics','visual_observations','source_layout','source_editing','caption_system','text_tracks']})
    from ideogen_pipeline.reverse_edit.multimodal_cache import project_cached
    enriched=project_cached(e.registry.root,row)
    result['multimodal_v2_status']='AVAILABLE' if enriched else 'UNKNOWN'
    if enriched:result['multimodal_v2']=enriched
    return result


def alignment_view(e, row):
    reverse=read(e,row.get('artifact_refs',{}).get('reverse_alignment'))
    gaps=read(e,row.get('artifact_refs',{}).get('validated_gaps'))
    kept=[{k:r.get(k) for k in ['source_start_ms','source_end_ms','final_start_ms','final_end_ms','decision','confidence']}
          for r in reverse.get('alignment',[]) if r.get('decision') in {'KEEP','MOVE'}]
    removed=[{k:r.get(k) for k in ['source_start_ms','source_end_ms','status','classification']}
             for r in gaps.get('validated_gaps',gaps.get('gaps',[])) if r.get('status')=='verified_removed_gap' or r.get('classification')=='verified_removed_gap']
    if (row.get('match') or {}).get('verdict')!='EXACT_SOURCE':removed=[]
    kept=[r for r in kept if isinstance(r.get('source_start_ms'),(int,float)) and isinstance(r.get('source_end_ms'),(int,float)) and r['source_end_ms']>r['source_start_ms']>=0]
    return {'retained':kept[:200],'verified_removed':removed[:200],
            'unresolved_count':sum(r.get('decision')=='UNKNOWN' for r in reverse.get('alignment',[])),
            'retained_count':len(kept),'verified_removed_count':len(removed)}


def insights_view(e, cid):
    rows=[r for r in e.store.items(cid) if r['role']=='reference']
    durations=[r['duration_s'] for r in rows if isinstance(r.get('duration_s'),(int,float))]
    measured=[]
    # Insight aggregation is lazy and bounded; never read full evidence on collection overview.
    ready=[r for r in rows if r.get('artifact_refs',{}).get('reference_dna')]
    for r in ready[:50]:
        dna=read(e,r['artifact_refs']['reference_dna'])
        if dna:measured.append(dna)
    def average(section,key):
        values=[d.get(section,{}).get(key) for d in measured]
        values=[v for v in values if isinstance(v,(int,float)) and not isinstance(v,bool)]
        return {'value':round(mean(values),2) if values else None,'sample_count':len(values)}
    def common(section,key):
        values=[d.get(section,{}).get(key) for d in measured]
        counts=Counter(v for v in values if isinstance(v,str) and v not in {'unknown','unavailable',''})
        ranked=sorted(counts.items(),key=lambda pair:(-pair[1],pair[0]))
        return {'value':ranked[0][0] if ranked else None,'sample_count':sum(counts.values())}
    music=[d.get('audio',{}).get('music_presence') for d in measured if isinstance(d.get('audio',{}).get('music_presence'),bool)]
    from ideogen_pipeline.reverse_edit.multimodal_cache import project_summary
    enriched=[value for row in rows if (value:=project_summary(e.registry.root,row))]
    def multimodal_metric(key,modality):
        values=[r['attention'].get(key) for r in enriched if (r.get('coverage',{}).get(modality) or {}).get('status') in {'COMPLETE','PARTIAL'}]
        values=[v for v in values if isinstance(v,(int,float)) and not isinstance(v,bool)]
        return {'value':round(mean(values),4) if values else None,'sample_count':len(values),'basis':'coverage-qualified observations; not creator-wide consensus'}
    return {'multimodal_v2':{key:multimodal_metric(key,modality) for key,modality in [('caption_changes_per_10s','text'),('motion_events_per_10s','motion'),('broll_time_ratio','broll'),('music_presence_ratio','audio'),('sfx_events_per_10s','audio'),('cuts_per_10s','scene')]},
            'average_duration':{'value':round(mean(durations),1) if durations else None,'sample_count':len(durations)},
            'cuts_per_10s':average('attention','cuts_per_10s'),'broll_time_ratio':average('attention','broll_time_ratio'),
            'music_presence':{'value':sum(music)/len(music) if music else None,'sample_count':len(music)},
            'reference_dna_count':len(ready),'sample_count':len(measured),'total_references':len(rows),'sample_limit':50,'caption_family':common('presentation','caption_family'),'opening_type':common('story','opening_type')}
