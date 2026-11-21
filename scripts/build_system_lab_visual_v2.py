"""Read cached evidence into bounded System Lab previews. No pipeline/model imports or writes."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3

ROOT=Path(__file__).resolve().parents[1]
REG=ROOT/'data/dataset_registry/ideogen_dataset'
HOME=Path('/data/ideogen')


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.is_file() else []


def read(path,limit=24_000_000):
    if not path.is_file() or path.stat().st_size>limit:return {}
    try:
        value=json.loads(path.read_text())
        return value.get('data',value) if isinstance(value,dict) else value
    except (ValueError,OSError):return {}


def cas(sha,registry=REG):
    if not isinstance(sha,str) or not re.fullmatch('[0-9a-f]{64}',sha):return {}
    path=registry/'objects'/sha[:2]/sha
    if not path.is_file() or path.stat().st_size>24_000_000:return {}
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha:return {}
    try:return json.loads(raw)
    except ValueError:return {}


def compact(row):
    keys=('event_id','region_id','start_ms','end_ms','timestamp_ms','type','role','layout','layout_state','confidence','verification_state','motion_origin','origin','source_origin','provenance','source_start_ms','source_end_ms','final_start_ms','final_end_ms','decision','scale_delta','translation_x','translation_y','rotation_delta','inlier_ratio','evidence_refs','source_span','bbox','text','speech_overlap_ratio','uncertainty','zone','capitalization','line_count','word_count','size_class','active_word_highlighting','background_box','stroke','shadow','behavior','persistence','speech_lexical_overlap','font_family_candidate','primary_color','highlight_color','source_detector_labels','model_or_detector','peak_probability','evidence','id')
    return {k:row[k] for k in keys if k in row}


def series(values,grid,max_points=900):
    stride=max(1,math.ceil(len(values)/max_points))
    return [[round(i*grid*1000),round(float(values[i]),6)] for i in range(0,len(values),stride) if isinstance(values[i],(int,float)) and math.isfinite(values[i])]


def local_curve(path):
    if not path:return {}
    candidate=Path(path)
    if str(candidate).startswith('/home/azureuser/.ideogen/'):
        candidate=HOME/candidate.relative_to('/home/azureuser/.ideogen')
    if not any(candidate.resolve().is_relative_to(base.resolve()) for base in [HOME,ROOT]):return {}
    if candidate.name!='curves.json':return {}
    return read(candidate)


def intervals(raw):
    return [compact(r) for r in raw if isinstance(r,dict)]


def source_info(source,items):
    sid=source.get('source_id');item=next((r for r in items if r.get('record_id')==sid),{})
    return {'id':sid,'media_hash':(source.get('media') or {}).get('sha256'),'title':item.get('title') or source.get('title') or 'Matched full source','duration_ms':round(source.get('duration_s',0)*1000)}


def project_name(pop):
    return 'Double Coverage' if pop=='DoubleCoverage' else pop+' Gold'


def normalize_reference(baseline,items,sources,analysis,stage_runs):
    b=baseline;result=cas((b['artifacts'].get('result') or {}).get('sha256'))
    if not result:return None
    refs=result.get('provenance',{}).get('input_refs',{})
    inputs={k:cas(refs.get(k)) for k in ['asr','events','visual_grammar']}
    timeline=read(ROOT/f"artifacts/human_validation_calibration_v1/{b['reference_id']}.timeline_v1_1.json")
    match=cas((b['artifacts'].get('source_match') or {}).get('sha256'))
    reverse=cas((b['artifacts'].get('reverse_alignment') or {}).get('sha256'))
    source=source_info(sources.get(match.get('source_id'),{}),items)
    tracks=result.get('timeline',{}).get('tracks',{})
    grammar=inputs['visual_grammar'];asr=inputs['asr'];events=inputs['events']
    curves=local_curve(events.get('curves_path'))
    item=next((r for r in items if r.get('record_id')==b['reference_id']),{})
    run=analysis.get(item.get('analysis_run_id')) or next((r for r in analysis.values() if r.get('job_id')==item.get('analysis_job_id')),{})
    job_id=run.get('job_id') or item.get('analysis_job_id')
    times=stage_runs.get(job_id,[])
    recorded_starts=[r['started_at'] for r in times if r.get('started_at') is not None]
    recorded_ends=[r['finished_at'] for r in times if r.get('finished_at') is not None]
    stage_span_ms=round((max(recorded_ends)-min(recorded_starts))*1000) if recorded_starts and recorded_ends else None
    transforms=[{'start_ms':t.get('start_ms'),'end_ms':t.get('end_ms'),'type':t.get('type'),'confidence':t.get('confidence'),'metrics':{k:v for k,v in (t.get('metrics') or {}).items() if k in ['affine','scale','center_delta','inlier_fraction','inliers','matches','rotation_rad','spatial_span_px']}} for t in grammar.get('transform_pairs',[])][:180]
    speech=[{'start_ms':int(s['start']*1000),'end_ms':int(s['end']*1000),'text':str(s.get('text',''))[:700],'speaker':s.get('speaker')} for s in asr.get('segments',[])] or intervals(tracks.get('speech',[]))
    words=[{'start_ms':int(w['start']*1000),'end_ms':int(w['end']*1000),'text':str(w.get('word',''))[:80]} for s in asr.get('segments',[]) for w in s.get('words',[]) if w.get('start') is not None and w.get('end') is not None][:2500]
    ocr=[compact(r) for r in result.get('text',{}).get('observations',[]) if r.get('bbox')][:240]
    align=intervals(reverse.get('alignment',[]))
    for r in align:
        r['start_ms']=r.get('final_start_ms',r.get('start_ms',0));r['end_ms']=r.get('final_end_ms',r.get('end_ms',0))
    wave=series(curves.get('rms',[]),curves.get('grid_sec',.1))
    caption_evidence=[]
    for track in timeline.get('caption_tracks',[]):
        for key,state in [('observed_intervals','OBSERVED'),('supported_intervals','SUPPORTED_BRIDGE'),('gaps','UNKNOWN')]:
            for span in track.get(key,[]):
                if isinstance(span,dict) and span.get('end_ms',0)>span.get('start_ms',0) and (key!='gaps' or span.get('state')!='SUPPORTED_BRIDGE'):caption_evidence.append({**compact(track),'start_ms':span['start_ms'],'end_ms':span['end_ms'],'coverage_state':state})
    bands={
        'speech':speech,'source':align,
        'visual':intervals(timeline.get('visual_replacements',tracks.get('broll',[]))),
        'motion':intervals(timeline.get('motion_events',[])),
        'audio':intervals(timeline.get('music_tracks',[]))+intervals(timeline.get('sound_events',[])),
        'text':caption_evidence or intervals(tracks.get('caption',[])),
        'cuts':intervals(tracks.get('scene',[])),
        'layout':intervals(timeline.get('layout_track',[])) or intervals(tracks.get('layout',[])),
    }
    statuses={s['stage']:{'status':s['status'],'duration_ms':round((s['finished_at']-s['started_at'])*1000) if s.get('finished_at') and s.get('started_at') else None} for s in times}
    stage_artifacts={'media':bool(b.get('media')),'asr':bool(speech),'speakers':any(s.get('speaker') is not None for s in speech),'audio':bool(wave or result.get('audio')),'scenes':bool(grammar),'text':bool(ocr),'layout':bool(bands['layout']),'motion':bool(transforms or bands['motion']),'sound':bool(bands['audio']),'matching':bool(match),'fusion':bool(timeline),'canonical':bool(timeline),'multimodal':True,'reverse':bool(reverse)}
    return {'id':b['reference_id'],'project_id':b['population'],'project':project_name(b['population']),'kind':'REFERENCE','title':b['title'],'media_hash':b['media']['sha256'],'duration_ms':b['duration_ms'],'run_id':run.get('analysis_run_id') or job_id or b['baseline_id'],'origin_job_id':job_id,'run_label':'Frozen Analyzer v2 / canonical v1.1','status':run.get('status') or 'RECORDED','recorded_at':run.get('completed_at'),
        'runtime_ms':round((run['completed_at']-run['started_at'])*1000) if run.get('completed_at') and run.get('started_at') else stage_span_ms,
        'artifact_count':len(b['artifacts'])+len(refs),'artifact_version':timeline.get('version') or 'frozen_analyzer_multimodal_v2','stage_artifacts':stage_artifacts,'stage_runs':statuses,
        'speech':speech,'words':words,'waveform':wave,'faces':[{'start_ms':r['start_ms'],'end_ms':r['end_ms'],'bbox':face} for r in grammar.get('sampled_states',[]) for face in (r.get('faces') or [])], 'flux':series(curves.get('flux',[]),curves.get('grid_sec',.1)), 'ocr':ocr,'transforms':transforms,'tracks':bands,
        'audio_observations':[dict(compact(r),start_ms=round(r['start']*1000),end_ms=round(r['end']*1000)) for r in events.get('raw_audio_observations',[]) if isinstance(r,dict) and isinstance(r.get('start'),(int,float)) and isinstance(r.get('end'),(int,float))][:300],
        'match_support':intervals((match.get('similarity_evidence') or {}).get('retained_spans',[])),
        'source_operations':intervals(timeline.get('source_operations',[])),'source':source,'match':{k:match.get(k) for k in ['source_id','verdict','identity_state','alignment_coverage','confidence','confidence_basis','method','candidates','schema_version']},
        'artifact_refs':{**{'input_'+k:v for k,v in refs.items() if isinstance(v,str) and re.fullmatch('[0-9a-f]{64}',v)},**{k:v['sha256'] for k,v in b['artifacts'].items()},**({'canonical_v1_1':hashlib.sha256((ROOT/f"artifacts/human_validation_calibration_v1/{b['reference_id']}.timeline_v1_1.json").read_bytes()).hexdigest()} if timeline else {})},'snapshot_note':'Frozen prediction artifacts; not the latest rerun of the collection. Human review records are not rewritten.',
        'versions':{'asr':asr.get('model'),'audio':'PANNs / cached RMS','text':'RapidOCR / cached text geometry','motion':'OpenCV / cached affine transforms','canonical':timeline.get('version')},'collection_id':b.get('collection_id')}


def normalize_source(source,items):
    item=next((r for r in items if r.get('record_id')==source['source_id']),{})
    refs=source.get('artifact_refs') or item.get('artifact_refs',{});asr=cas((refs.get('asr') or {}).get('sha256'));obs=cas((refs.get('observations') or {}).get('sha256'))
    if not asr:return None
    speech=[{'start_ms':int(s['start']*1000),'end_ms':int(s['end']*1000),'text':str(s.get('text',''))[:700]} for s in asr.get('segments',[])][:1800]
    info=source_info(source,items)
    return {'id':source['source_id'],'project_id':'DoubleCoverage','project':'Double Coverage','kind':'SOURCE','title':info['title'],'media_hash':info['media_hash'],'duration_ms':info['duration_ms'],'run_id':source['source_id'],'run_label':'Cached full-source analysis','status':'RECORDED','recorded_at':source.get('created_at'),'runtime_ms':None,'artifact_count':len(refs),'artifact_version':'registered source artifacts','stage_artifacts':{'media':True,'asr':True,'text':bool(obs.get('raw_ocr_detections')),'layout':bool(obs.get('layout_observations') or obs.get('visual_observations'))},'stage_runs':{},'speech':speech,'words':[],'waveform':[],'flux':[],'ocr':[],'transforms':[],'tracks':{'speech':speech,'source':[],'visual':[],'motion':[],'audio':[],'text':[],'cuts':[],'layout':[]},'source':{},'match':{},'artifact_refs':{k:v['sha256'] for k,v in refs.items() if isinstance(v,dict) and v.get('sha256')},'snapshot_note':'Cached source evidence only. No new analysis.','versions':{'asr':asr.get('model')}}


def normalize_create(job,times):
    directory=HOME/'jobs'/job['id']
    if job.get('campaign_dir'):directory=HOME/'jobs'/job['campaign_dir']/job['id']
    if not directory.is_dir():return None
    artifacts={p.stem:read(p) for p in directory.glob('*.json') if p.name in ['asr.json','diarize.json','events.json','render.json','camera.json','ingest.json']}
    transcript=artifacts.get('asr',{});speech=[{'start_ms':int(s['start']*1000),'end_ms':int(s['end']*1000),'text':s.get('text','')[:700]} for s in transcript.get('segments',[])][:1600]
    states={t['stage']:{'status':t['status'],'duration_ms':round((t['finished_at']-t['started_at'])*1000) if t.get('finished_at') and t.get('started_at') else None} for t in times}
    duration=round((artifacts.get('ingest',{}).get('probe',{}).get('duration_sec') or 0)*1000)
    if not duration:return None
    timeline_path=next(directory.glob('clips/*edit_timeline*.json'),None)
    raw_timeline=read(timeline_path) if timeline_path else {}
    edit_timeline={'schema_version':raw_timeline.get('schema_version'),'duration_ms':raw_timeline.get('duration_ms'),'canvas':{k:v for k,v in raw_timeline.get('canvas',{}).items() if k in ['width','height']},'tracks':{k:[{f:row[f] for f in ['start_ms','end_ms','id','text'] if f in row} for row in v[:250] if isinstance(row,dict)] for k,v in raw_timeline.get('tracks',{}).items() if isinstance(v,list)}} if raw_timeline else None
    thumb=next(directory.glob('clips/*_thumb.jpg'),None)
    relative=str(thumb.relative_to(HOME)) if thumb else None
    return {'id':job['id'],'project_id':'CREATE','project':'CREATE projects','kind':'CREATE','title':job.get('title') or job['id'],'media_hash':None,'thumbnail_url':'/media/'+relative if relative else None,'duration_ms':duration,'run_id':job['id'],'run_label':'Recorded CREATE job','status':job['status'],'recorded_at':job['created_at'],'runtime_ms':None,'artifact_count':len(artifacts),'artifact_version':'recorded stage checkpoints','edit_timeline':edit_timeline,'stage_artifacts':{**{k:bool(artifacts.get(v)) for k,v in {'media':'ingest','asr':'asr','audio':'events','camera':'camera','render':'render'}.items()},'planning':any((directory/name).is_file() for name in ['retention_edit_planner.json','safe_edit_execution.json','score.json']),'timeline':bool(list(directory.glob('clips/*edit_timeline*.json')))},'stage_runs':states,'speech':speech,'words':[],'waveform':[],'flux':[],'ocr':[],'transforms':[],'tracks':{'speech':speech,'source':[],'visual':[],'motion':[],'audio':[],'text':[],'cuts':[],'layout':[]},'source':{},'match':{},'artifact_refs':{},'snapshot_note':'Recorded CREATE checkpoint view; presentation preferences are not regenerated.','versions':{}}


def build(database=HOME/'db.sqlite3'):
    analysis={};stage_runs={};items=[];jobs=[]
    if database.is_file():
        with sqlite3.connect(f'file:{database}?mode=ro',uri=True) as db:
            db.row_factory=sqlite3.Row;db.execute('PRAGMA query_only=ON');db.execute('BEGIN')
            analysis={r['analysis_run_id']:dict(r) for r in db.execute('select * from analysis_runs')}
            for r in db.execute('select * from stage_runs'):stage_runs.setdefault(r['job_id'],[]).append(dict(r))
            items=[json.loads(r[0]) for r in db.execute('select document from analysis_collection_items_v1')]
            jobs=[dict(r) for r in db.execute("select id,title,status,job_mode,campaign_dir,created_at from jobs where status='done' and (job_mode='clipping' or job_mode is null) order by created_at desc limit 2")]
    sources={r['source_id']:r for r in rows(REG/'sources_v1.jsonl')}
    details=[]
    for b in rows(REG/'calibration_baselines_v1.jsonl'):
        r=normalize_reference(b,items,sources,analysis,stage_runs)
        if r:details.append(r)
    source_ids=list(dict.fromkeys(r['source'].get('id') for r in details if r.get('source',{}).get('id')))
    for sid in source_ids[:4]:
        r=normalize_source(sources[sid],items)
        if r:details.append(r)
    for job in jobs:
        r=normalize_create(job,stage_runs.get(job['id'],[]))
        if r:details.append(r)
    for detail in details:
        detail['poster_url']=('/system-lab-v2/posters/'+detail['id']+'.jpg') if detail['kind']=='REFERENCE' else detail.get('thumbnail_url')
    projects=[{'id':id,'name':next(r['project'] for r in details if r['project_id']==id)} for id in dict.fromkeys(r['project_id'] for r in details)]
    proof='docs/system_lab_v1.md'
    proof_sha=hashlib.sha256((ROOT/proof).read_bytes()).hexdigest()
    proposals=[{'id':id,'name':name,'category':category,'status':'RESEARCH','purpose':purpose,'use':'Research alternative documented for a future isolated sandbox. Not integrated or tested here.','cost':'Not benchmarked','notes':'Proposal only; no model weights, dependency installation or execution.','competitor':'Could change candidate retrieval; cannot replace temporal verification or human validation.','could_help':'Source candidate retrieval behind a future validated adapter contract.','evidence':[{'path':proof,'sha256':proof_sha}]} for id,name,category,purpose in [('dinov2','DINOv2','Vision','Visual feature embeddings proposed for source candidate retrieval.'),('faiss','FAISS','Retrieval','Vector search proposed for an isolated retrieval benchmark.')]]
    catalog={'schema_version':'system_lab_artifact_catalog_v2','projects':projects,'runs':[{k:r.get(k) for k in ['id','project_id','project','kind','title','duration_ms','run_id','run_label','status','recorded_at','runtime_ms','artifact_count','artifact_version','media_hash','thumbnail_url','poster_url','stage_artifacts']} for r in details], 'default_run_id':next((r['id'] for r in details if 'Bobby Green' in r['title']),details[0]['id'] if details else None),'proposals':proposals,'read_only':True,'snapshot_scope':'Existing cached artifacts and SQLite read-only run metadata; no inference or review writes.'}
    return catalog,details


def poster(reference_id):
    from PIL import Image
    for result_file in sorted((ROOT/'artifacts/analyzer_multimodal_v2').glob('*.result.json')):
        value=read(result_file)
        if value.get('reference_id')!=reference_id:continue
        sheet=result_file.with_name(result_file.name.replace('.result.json','.contact_sheet.jpg'))
        if not sheet.is_file():return None
        out=ROOT/'app/public/system-lab-v2/posters';out.mkdir(parents=True,exist_ok=True)
        with Image.open(sheet) as image:
            if image.size!=(960,650):return None
            image.crop((42,24,197,299)).save(out/(reference_id+'.jpg'),quality=86)
        return '/system-lab-v2/posters/'+reference_id+'.jpg'
    return None


def write():
    catalog,details=build();out=ROOT/'app/public/system-lab-v2';out.mkdir(parents=True,exist_ok=True)
    (out/'catalog.json').write_text(json.dumps(catalog,ensure_ascii=False,separators=(',',':'))+'\n')
    for r in details:
        if r['kind']=='REFERENCE':poster(r['id'])
    for r in details:(out/(r['id']+'.json')).write_text(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n')
    print(json.dumps({'projects':len(catalog['projects']),'runs':len(details),'kinds':dict(Counter(r['kind'] for r in details)),'bytes':sum(p.stat().st_size for p in out.glob('*.json'))}))


if __name__=='__main__':
    argparse.ArgumentParser(description=__doc__).parse_args();write()
