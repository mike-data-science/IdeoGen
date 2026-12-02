"""Bounded experimental E2 runner. Labels are available only to preparation/evaluation."""
import argparse,hashlib,json,subprocess,time
from collections import Counter,defaultdict
from pathlib import Path
import cv2
import numpy as np
from ..run_evidence_manifest import (SavedArtifacts,read_rows,read_json,digest,canonical_bytes,export_reference,write_manifest,validate_manifest,build_manifest)
from .schema import POLICY,REGIONS,VERSION,SOURCE_CLASSES,validate_event
from .fingerprint import crop
from .retrieval import build_index,load_index,identity_for,source_time_prior
from .regional import METHODS,classify,summarize_frame
from .temporal import fuse_intervals

ROOT=Path(__file__).resolve().parents[3]
REG=ROOT/'data/dataset_registry/ideogen_dataset'
CASES=[('reference_3eceb9db08d504',[5000],list(REGIONS)),
       ('reference_534fd99cbeda52',[10000,77250],list(REGIONS)),
       ('reference_534fd99cbeda52',[72750,73000,73250],['canvas','top','bottom']),
       ('reference_d1c88b57ac372d',[41375],list(REGIONS)),
       ('reference_5a7d81c5d64174',[9250,10000,10750],['canvas','top','bottom']),
       ('reference_1e8df1f2ae5b6e',[9000],['canvas']),('manual_short_03',[10000],['canvas'])]


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def publish(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);raw=canonical_bytes(value)
    if path.exists():
        if path.read_bytes()!=raw:raise ValueError('Frozen output already exists: '+str(path))
    else:
        with path.open('xb') as f:f.write(raw)
    return path


def rules():
    files=sorted(Path(__file__).parent.glob('*.py'))
    return {'version':VERSION,'policy':POLICY,'code':{p.name:sha(p) for p in files},'opencv':cv2.__version__}


def file_version(path):
    p=Path(path);st=p.stat();h=hashlib.sha256()
    with p.open('rb') as f:
        h.update(f.read(65536));f.seek(max(0,st.st_size-65536));h.update(f.read(65536))
    return {'size':st.st_size,'mtime_ns':st.st_mtime_ns,'head_tail_sha256':h.hexdigest(),'verification':'Recorded full SHA + bounded file identity, not a full media rehash'}


def local_media(store,reference):
    if not reference:return None
    aid=store.add(reference,kind='media');record=store.records[aid]
    return {'artifact_ref':reference,'path':record['path'],'sha256':record['sha256'],'file_version':file_version(record['path'])} if record['availability']=='AVAILABLE' else None


def prepare(output):
    output=Path(output);store=SavedArtifacts(REG);baseline={b['reference_id']:b for b in read_rows(REG/'calibration_baselines_v1.jsonl')}
    previous={r['baseline']['reference_id']:r for r in read_json(ROOT/'artifacts/regional_source_provenance_v1/benchmark_split.json')['entries']}
    reviews=read_rows(REG/'multimodal_observation_reviews_v1.jsonl');refs={};queries=[]
    index=read_json(ROOT/'artifacts/run_evidence_manifest_v1/case_index.json')
    existing={r['asset_id']:r for r in index['active_cases']}
    for rid in sorted({c[0] for c in CASES}):
        b=baseline[rid]
        if rid in existing:
            mp=Path(existing[rid]['path']);m=read_json(mp);validate_manifest(m)
            if sha(mp)!=existing[rid]['file_sha256']:raise ValueError('E1 input manifest hash mismatch')
        else:
            m=export_reference(b,REG,canonical_path=ROOT/f'artifacts/human_validation_calibration_v1/{rid}.timeline_v1_1.json');mp=write_manifest(m,output/'input_manifests')
        reverse=next((a for a in m['artifact_records'] if a['artifact_type']=='frozen_reverse_alignment'),None)
        match=next((a for a in m['artifact_records'] if a['artifact_type']=='frozen_source_match'),None)
        alignment=read_json(Path(reverse['path'])) if reverse and reverse['path'] else {}
        source_match=read_json(Path(match['path'])) if match and match['path'] else {}
        old=previous[rid];sid=source_match.get('source_id') or m['run_identity'].get('source_identity')
        binding=bool(sid and sid==old.get('source_id'))
        source=local_media(store,old.get('source_media')) if binding else None
        refs[rid]={'title':b['title'],'baseline_id':b['baseline_id'],'subset':'diagnostic_holdout' if rid in ['reference_534fd99cbeda52','reference_1e8df1f2ae5b6e'] else 'calibration',
                   'input_manifest':{'path':str(mp),'sha256':sha(mp),'manifest_id':m['manifest_id']},'media':local_media(store,b['media']),
                   'source':source,'source_id':sid if source else None,'source_binding_verified':bool(old.get('source_verified')) if source else False,
                   'source_binding_evidence':{'path':str(ROOT/'artifacts/regional_source_provenance_v1/benchmark_split.json'),'sha256':sha(ROOT/'artifacts/regional_source_provenance_v1/benchmark_split.json')},
                   'alignment':alignment.get('alignment',[]),'alignment_artifact':reverse,'source_match_artifact':match,
                   'canonical_artifact':next((a for a in m['artifact_records'] if a['artifact_type']=='canonical_editing_timeline_v1'),None)}
    for rid,times,names in CASES:
        context=refs[rid]
        for t in times:
            for name in names:
                relevant=[r for r in reviews if r['reference_id']==rid and r['modality']=='B-roll' and (r.get('corrected_start_ms') if r.get('corrected_start_ms') is not None else r['prediction']['start_ms'])<=t<(r.get('corrected_end_ms') if r.get('corrected_end_ms') is not None else r['prediction']['end_ms'])]
                truth={'state':'UNLABELED','label':None,'reason':'No independent per-region visual provenance judgment','review_ids':[r['review_id'] for r in relevant]}
                native=[r for r in relevant if r['human_verdict']=='INCORRECT' and (r.get('corrected_label') or '').strip().lower() in {'original source','source video'} and r['prediction'].get('mode')=='FULL']
                if name=='canvas' and native:
                    truth={'state':'LABELED','label':'SOURCE','review_ids':[r['review_id'] for r in native],
                           'scope':'Human full-frame source-native correction; exact visual source time/panel masks not labeled',
                           'candidate_source_binding_verified':context['source_binding_verified']}
                query={'reference_id':rid,'timestamp_ms':t,'region':{'name':name,'bbox':REGIONS[name]},'subset':context['subset'],
                       'expected_source_ms':source_time_prior(t,context['alignment']),'ground_truth':truth}
                query['query_id']='query_'+digest({k:v for k,v in query.items() if k!='ground_truth'})[:20];queries.append(query)
    assert len(queries)==40 and len({q['query_id'] for q in queries})==40
    audit={'selected_embedding':'SSCD','status':'NOT_RUN','reason':'No local SSCD weights/package; no model download authorized by default. Cached CLIP is semantic and is not substituted.',
           'weights_search_roots':['/data/ideogen/models','/home/azureuser/.cache/torch','/home/azureuser/.cache/huggingface'],
           'research':['docs/research/source-notes/claudev2.md:36-74','docs/research/source-notes/perplexity2.md:5317-5585','artifacts/regional_source_provenance_v1/research_needed.md'],
           'other_embeddings_implemented':False,'downloads':0}
    value={'schema_version':'regional_visual_provenance_benchmark_manifest_v1','rules':rules(),'references':refs,'queries':queries,'method_candidates':METHODS+['D_sscd_embedding_only','D_sscd_local_verification'],
           'model_audit':audit,'review_ledger_sha256':sha(REG/'multimodal_observation_reviews_v1.jsonl'),
           'independence':'Source groups separated within E2, but all references historically exposed. Not fresh independent confirmation.',
           'label_policy':'Only scoped source-native human corrections label SOURCE. Generic B-roll/candidate approval and unlabeled panels excluded; no analyzer label becomes ground truth.',
           'sampling':'12 explicit moments/40 region queries; every moment requested directly, not a whole-video cap. Source index = local anchors plus 8 coarse same-source frames.'}
    publish(output/'benchmark_manifest.json',value);publish(output/'model_audit.json',audit)
    publish(output/'query_inputs.json',{'references':refs,'queries':[{k:v for k,v in q.items() if k!='ground_truth'} for q in queries],'rules':value['rules']})
    print('Frozen 40 queries; labels',dict(Counter(q['ground_truth']['state'] for q in queries)),flush=True)
    return value


def decode(path,timestamp):
    command=['ffmpeg','-nostdin','-v','error','-threads','2','-ss',str(timestamp/1000),'-i',str(path),'-frames:v','1','-an','-vf',"scale='if(gte(iw,ih),512,-2)':'if(gte(iw,ih),-2,512)'",'-f','image2pipe','-vcodec','png','pipe:1']
    p=subprocess.run(command,capture_output=True,timeout=30,check=True);frame=cv2.imdecode(np.frombuffer(p.stdout,np.uint8),cv2.IMREAD_COLOR)
    if frame is None:raise ValueError('No decoded frame at requested timestamp')
    return frame


def duration(path):
    p=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','json',str(path)],capture_output=True,text=True,check=True,timeout=15)
    return round(float(json.loads(p.stdout)['format']['duration'])*1000)


def rate(n,d):return {'numerator':n,'denominator':d,'value':n/d if d else None}


def evaluate(events,queries):
    lookup={q['query_id']:q for q in queries};labeled=[]
    for e in events:
        q=lookup[e['query_id']]
        if q['ground_truth']['state']=='LABELED':labeled.append((e,q))
    source_accept=[(e,q) for e,q in labeled if e['provenance']['classification'] in SOURCE_CLASSES]
    inserted_accept=[(e,q) for e,q in labeled if e['provenance']['classification']=='INSERTED_VISUAL']
    negatives=[(e,q) for e,q in labeled if q['ground_truth']['label']=='INSERTED_VISUAL']
    positive=[(e,q) for e,q in labeled if q['ground_truth']['label']=='SOURCE']
    correct=sum((e['provenance']['classification'] in SOURCE_CLASSES)==(q['ground_truth']['label']=='SOURCE') and e['provenance']['classification']!='UNKNOWN' for e,q in labeled)
    return {'sample_count':len(events),'labeled_count':len(labeled),'unlabeled_count':len(events)-len(labeled),
            'source_attribution_precision':rate(sum(q['ground_truth']['label']=='SOURCE' for e,q in source_accept),len(source_accept)),
            'source_precision_scope':'Conditional on labeled source-native controls and pinned candidate binding; zero labeled negative controls cannot establish safety.',
            'source_attribution_recall':None,'recall_reason':'Partial nonexhaustive regional ground truth; use labeled-source recovery only.',
            'labeled_source_recovery':rate(sum(e['provenance']['classification'] in SOURCE_CLASSES for e,q in positive),len(positive)),
            'inserted_visual_precision':rate(sum(q['ground_truth']['label']=='INSERTED_VISUAL' for e,q in inserted_accept),len(inserted_accept)),
            'false_source_attribution_rate':rate(sum(e['provenance']['classification'] in SOURCE_CLASSES for e,q in negatives),len(negatives)),
            'abstention_rate':rate(sum(e['provenance']['classification']=='UNKNOWN' for e in events),len(events)),
            'region_attribution_accuracy':rate(correct,len(labeled)),'independently_labeled_panel_accuracy':None,
            'timestamp_error_ms':None,'interval_boundary_error_ms':None,'missing_temporal_truth_reason':'ASR source timing is a prior, not visual source-time or boundary ground truth.',
            'unlabeled_source_acceptances':sum(e['provenance']['classification'] in SOURCE_CLASSES and lookup[e['query_id']]['ground_truth']['state']=='UNLABELED' for e in events),
            'unique_review_groups':len({r for _,q in labeled for r in q['ground_truth']['review_ids']}),'labeled_source_groups':len({q['reference_id'] for _,q in labeled})}


def e1_manifest(output,manifest,index_stats,method_outputs,runtimes,decode_ms):
    store=SavedArtifacts();inputs=[store.add(path=output/'query_inputs.json',kind='frozen_label_free_query_inputs',immutable=True)]
    for entry in manifest['references'].values():inputs.append(store.add(path=Path(entry['input_manifest']['path']),kind='input_run_evidence_manifest',immutable=True))
    run_id='e2_'+digest(manifest)[:24];specs=[];bindings={};log={};index_ids=[]
    for item in index_stats:
        aid=store.add(path=Path(item['index_path']),kind='source_visual_index_v1',immutable=True);sid='index_'+item['source_sha256'][:12]
        state='CACHED' if item['cache_hit'] else 'EXECUTED';log[sid]={'status':state,'runtime_ms':item['build_ms'] if state=='EXECUTED' else None,'output_sha256':store.records[aid]['sha256']}
        specs.append({'stage_id':sid,'stage_category':'index_build','inputs':inputs+([aid] if state=='CACHED' else []),'outputs':[aid] if state=='EXECUTED' else [],'execution_record':{'run_id':run_id,'stage_id':sid,'evidence_refs':[],'status':state,'runtime_ms':log[sid]['runtime_ms']},'tool':'OpenCV '+cv2.__version__,'implementation_version':VERSION})
        if state=='EXECUTED':bindings[aid]=sid
        index_ids.append(aid)
    sampling_id=store.add(path=output/'frame_sampling.json',kind='query_frame_sampling_record',immutable=True);sid='query_frame_sampling'
    log[sid]={'status':'EXECUTED','runtime_ms':decode_ms,'output_sha256':store.records[sampling_id]['sha256']}
    specs.append({'stage_id':sid,'stage_category':'query_frame_sampling','inputs':inputs,'outputs':[sampling_id],'tool':'FFmpeg + OpenCV','execution_record':{'run_id':run_id,'stage_id':sid,'evidence_refs':[],'status':'EXECUTED','runtime_ms':decode_ms}});bindings[sampling_id]=sid
    for method,files in method_outputs.items():
        for phase in ['retrieval','verification','fusion']:
            path=files[phase];aid=store.add(path=path,kind='experimental_'+phase,immutable=True);sid=method+'_'+phase
            if phase=='fusion':
                specs.append({'stage_id':sid,'stage_category':'fusion','inputs':[store.add(path=files['verification'])],'outputs':[aid],'derivation_evidence':'Deterministic temporal grouping of saved verification events','metadata':{'recorded_processing_runtime_ms':runtimes[method]['fusion_ms']}});bindings[aid]=sid;continue
            status='NOT_RUN' if method=='prior_only' and phase=='verification' else 'EXECUTED'
            elapsed=runtimes[method][phase+'_ms'];log[sid]={'status':status,'runtime_ms':elapsed if status=='EXECUTED' else None,'output_sha256':store.records[aid]['sha256']}
            stage_inputs=inputs+index_ids+[sampling_id] if phase=='retrieval' else [store.add(path=files['retrieval'])]+index_ids
            specs.append({'stage_id':sid,'stage_category':phase,'inputs':stage_inputs,'outputs':[aid] if status=='EXECUTED' else [],'execution_record':{'run_id':run_id,'stage_id':sid,'evidence_refs':[],'status':status,'runtime_ms':elapsed if status=='EXECUTED' else None},'tool':'OpenCV '+cv2.__version__,'implementation_version':VERSION,'notes':['In-memory stage handoff serialized for evidence after computation.']})
            if status=='EXECUTED':bindings[aid]=sid
    audit=store.add(path=output/'model_audit.json',kind='model_availability',immutable=True)
    sid='D_sscd';specs.append({'stage_id':sid,'stage_category':'optional_embedding','inputs':[audit],'execution_record':{'run_id':run_id,'stage_id':sid,'status':'NOT_RUN','evidence_refs':[audit]},'model':'SSCD (not loaded)','notes':[manifest['model_audit']['reason']]})
    log_path=publish(output/'execution_log.json',{'run_id':run_id,'stages':log,'output_bindings':bindings,'scope':'Actual E2 execution; not historical pipeline telemetry'})
    log_id=store.add(path=log_path,kind='benchmark_execution_record',immutable=True)
    for s in specs:
        if s.get('execution_record') and not s['execution_record']['evidence_refs']:s['execution_record']['evidence_refs']=[log_id]
    value=build_manifest({'run_id':run_id,'project':'E2 experimental benchmark','asset_id':'regional_visual_provenance_v1','snapshot_kind':'RECORDED_TIMING_WITH_CHECKPOINT_SNAPSHOT','time_domains':['edited_milliseconds','requested_source_seek_milliseconds']},specs,store)
    # E2 records new output hashes in its execution log, so producing stages are known here.
    for record in value['artifact_records']:
        if record['artifact_id'] in bindings:record['producer_stage']=bindings[record['artifact_id']];record['missing_fields']=[]
    for edge in value['lineage_edges']:
        if bindings.get(edge['to'])==edge['from']:
            edge.update(relation_type='PRODUCED' if edge['relation_type']=='UNKNOWN' else edge['relation_type'],basis='E2 execution log explicitly binds stage and output byte hash')
    value['manifest_id']='manifest_'+digest({k:v for k,v in value.items() if k!='manifest_id'});validate_manifest(value)
    return write_manifest(value,output/'run_manifests')


def run(output):
    output=Path(output);manifest=read_json(output/'benchmark_manifest.json')
    if manifest.get('rules')!=rules():raise ValueError('Rules changed after freeze; use a new experiment, not the exposed holdout')
    if (output/'results.json').exists():print('Saved benchmark results already exist; not rerunning.');return
    cv2.setNumThreads(2);wall=time.perf_counter();cpu=time.process_time();contexts=manifest['references'];queries=manifest['queries'];source_groups={};indexes={};source_frames={};index_stats=[];decode_errors=[]
    for rid,c in contexts.items():
        for key in ['media','source']:
            if c.get(key) and file_version(c[key]['path'])!=c[key]['file_version']:raise ValueError('Pinned media changed: '+rid+'/'+key)
        if not c.get('source'):continue
        h=c['source']['sha256'];source_groups.setdefault(h,{'source':c['source'],'source_id':c['source_id'],'queries':[]})['queries'] += [q for q in queries if q['reference_id']==rid]
    for h,group in sorted(source_groups.items()):
        source=group['source'];total=duration(source['path']);times={round((q['expected_source_ms']+d)/250)*250 for q in group['queries'] if q['expected_source_ms'] is not None for d in [-500,0,500]}
        times=sorted({max(0,min(total-100,t)) for t in times}|{round(i*(total-100)/7) for i in range(8)})
        assert len(times)<=48,'Source frame budget exceeded'
        identity=identity_for(group['source_id'],h,times,{**source['file_version'],'rules_sha256':digest(manifest['rules'])});started=time.perf_counter();index=load_index(identity,output/'indexes');hit=index is not None
        frames={}
        if index is None:
            for t in times:
                try:frames[t]=decode(source['path'],t)
                except (ValueError,subprocess.SubprocessError) as error:decode_errors.append({'source_sha256':h,'timestamp_ms':t,'error':str(error)})
            if len(frames)!=len(times):raise ValueError('Source query coverage incomplete; do not silently change the frozen index')
            index=build_index(group['source_id'],h,frames,output/'indexes',source_version=identity['source_version'])
        elapsed=(time.perf_counter()-started)*1000;warm=time.perf_counter();assert load_index(identity,output/'indexes') is not None;warm_ms=(time.perf_counter()-warm)*1000
        indexes[h]=index;source_frames[h]=frames
        item={'source_sha256':h,'source_id':group['source_id'],'sampled_frames':len(times),'source_duration_ms':total,'index_path':str(index.path),'index_sha256':sha(index.path),'index_bytes':index.storage_bytes,'build_ms':elapsed,'warm_load_ms':warm_ms,'cache_hit':hit,'bytes_per_full_source_minute':index.storage_bytes/max(total/60000,1e-9),'coverage':'Sparse local windows plus 8 coarse points; not exhaustive source coverage'};index_stats.append(item)
        print('Index',group['source_id'],len(times),'frames',round(elapsed),'ms',flush=True)
    reference_frames={};decode_ms=0
    for rid,t in sorted({(q['reference_id'],q['timestamp_ms']) for q in queries}):
        started=time.perf_counter()
        try:reference_frames[(rid,t)]=decode(contexts[rid]['media']['path'],t)
        except (ValueError,subprocess.SubprocessError,TypeError) as error:decode_errors.append({'reference_id':rid,'timestamp_ms':t,'error':str(error)})
        decode_ms+=(time.perf_counter()-started)*1000
    publish(output/'frame_sampling.json',{'frames':[{'reference_id':rid,'requested_timestamp_ms':t,'shape':list(frame.shape)} for (rid,t),frame in sorted(reference_frames.items())],'errors':decode_errors,'timestamp_semantics':'Requested seek positions; exact decoded frame PTS is unavailable.'})
    events={};intervals={};frame_summaries={};metrics={};runtimes={};outputs={};failure_rows=[]
    for method in METHODS:
        rows=[]
        for q in queries:
            c=contexts[q['reference_id']];frame=reference_frames.get((q['reference_id'],q['timestamp_ms']))
            if frame is None:raise ValueError('Missing reference query frame; results cannot silently omit a frozen query')
            index=indexes.get(c['source']['sha256']) if c.get('source') else None
            row=classify(crop(frame,q['region']['bbox']),index,edited_media_id=q['reference_id'],timestamp_ms=q['timestamp_ms'],region_name=q['region']['name'],bbox=q['region']['bbox'],expected_source_ms=q['expected_source_ms'],method=method)
            row['query_id']=q['query_id'];row['evidence_refs'] += [c['input_manifest']['manifest_id'],'media:sha256:'+c['media']['sha256']];rows.append(row)
        events[method]=rows;start=time.perf_counter();cuts=[]
        # Cuts remain children; no production temporal output is recomputed.
        merged=[]
        for rid,c in contexts.items():
            timeline=read_json(Path(c['canonical_artifact']['path'])) if c.get('canonical_artifact') and c['canonical_artifact']['path'] else {}
            cut_times=sorted({e['start_ms'] for b in timeline.get('visual_replacements',[]) for e in b.get('internal_events',[]) if e.get('type')=='CUT'})
            merged+=fuse_intervals([r for r in rows if r['edited_media_id']==rid],cuts=cut_times)
        intervals[method]=merged;fusion_ms=(time.perf_counter()-start)*1000
        for interval in merged:
            for event_id in interval['event_ids']:
                row=next(r for r in rows if r['event_id']==event_id);i=interval['event_ids'].index(event_id);row['temporal_context']={'previous_consistent':i>0,'next_consistent':i<len(interval['event_ids'])-1,'interval_id':interval['interval_id']}
        summaries=[]
        for rid,t in sorted({(q['reference_id'],q['timestamp_ms']) for q in queries}):
            c=contexts[rid];timeline=read_json(Path(c['canonical_artifact']['path'])) if c.get('canonical_artifact') and c['canonical_artifact']['path'] else {}
            layout=next((r for r in timeline.get('layout_track',[]) if r['start_ms']<=t<r['end_ms']),{})
            orientation=layout.get('layout_state') if len(layout.get('panels',[]))==2 else None
            summaries.append({'reference_id':rid,'timestamp_ms':t,'layout_context':orientation,'layout_authority':'Existing canonical v1.1 context; may be human-constrained, not a new layout prediction',**summarize_frame([r for r in rows if r['edited_media_id']==rid and r['edited_timestamp_ms']==t],split_orientation=orientation)})
        frame_summaries[method]=summaries
        metrics[method]={'overall':evaluate(rows,queries),'calibration':evaluate([r for r in rows if next(q for q in queries if q['query_id']==r['query_id'])['subset']=='calibration'],queries),'diagnostic_holdout':evaluate([r for r in rows if next(q for q in queries if q['query_id']==r['query_id'])['subset']=='diagnostic_holdout'],queries)}
        runtimes[method]={'retrieval_ms':sum(r['runtime']['retrieval_ms'] for r in rows),'verification_ms':sum(r['runtime']['verification_ms'] for r in rows),'query_ms':sum(r['runtime']['query_ms'] for r in rows),'fusion_ms':fusion_ms,'mean_query_ms':sum(r['runtime']['query_ms'] for r in rows)/len(rows),'mean_candidate_count':sum(r['diagnostics']['candidate_count'] for r in rows)/len(rows)}
        folder=output/'methods';outputs[method]={'retrieval':publish(folder/(method+'.retrieval.json'),[{'query_id':r['query_id'],'source_id':r['candidate_source']['source_id'],'candidates':r['diagnostics']['retrieval_top_k'],'candidate_count':r['diagnostics']['candidate_count']} for r in rows]),'verification':publish(folder/(method+'.verification.json'),{'events':rows}),'fusion':publish(folder/(method+'.fusion.json'),{'intervals':merged})}
        print(method,dict(Counter(r['provenance']['classification'] for r in rows)),flush=True)
    results={'schema_version':VERSION,'benchmark_manifest_sha256':sha(output/'benchmark_manifest.json'),'events':events,'intervals':intervals,'frame_summaries':frame_summaries,'optional_embeddings':manifest['model_audit'],'decode_errors':decode_errors}
    publish(output/'results.json',results)
    publish(output/'metrics.json',{'methods':metrics,'decision':'CONTINUE_EXPERIMENT','promotion_blockers':['No labeled inserted/source-negative panels; false source safety cannot be estimated.','Panel/source-time/boundary ground truth missing; most queries UNLABELED.','Historically exposed references are not fresh independent confirmation.','SSCD candidate NOT_RUN.'],'metric_scope':'Partial reviewed source-native controls only; no general recall/accuracy claim'})
    try:
        import resource
    except ImportError:
        peak_rss_mib = None
    else:
        peak_rss_mib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    runtime={'source_indexes':index_stats,'methods':runtimes,'reference_frames_sampled':len(reference_frames),'source_frames_sampled':sum(s['sampled_frames'] for s in index_stats),'query_count':len(queries),'query_coverage':len(reference_frames)/len({(q['reference_id'],q['timestamp_ms']) for q in queries}),'reference_decode_ms':decode_ms,'wall_ms':(time.perf_counter()-wall)*1000,'cpu_self_ms':(time.process_time()-cpu)*1000,'peak_rss_mib':peak_rss_mib,'model_calls':0,'gpu_calls':0,'media_frame_files_saved':0,'budget_note':'Source seek timestamps are requested decoder positions; exact frame PTS not recorded.'}
    publish(output/'runtime.json',runtime)
    provenance_manifest=e1_manifest(output,manifest,index_stats,outputs,runtimes,decode_ms)
    publish(output/'run_manifest_ref.json',{'path':str(provenance_manifest),'sha256':sha(provenance_manifest)})
    # Save every incorrectly classified labeled case and a bounded set of abstention diagnostics.
    saved=set();diagnostics=0;diagnostic_methods=set()
    for method,rows in events.items():
        for row in rows:
            q=next(q for q in queries if q['query_id']==row['query_id']);label=q['ground_truth']['label'];pred=row['provenance']['classification']
            incorrect=label=='SOURCE' and pred=='INSERTED_VISUAL' or label=='INSERTED_VISUAL' and pred in SOURCE_CLASSES
            abstention=label=='SOURCE' and pred=='UNKNOWN' and diagnostics<4 and method not in diagnostic_methods
            if not incorrect and not abstention:continue
            key=(q['query_id'],method)
            if key in saved:continue
            saved.add(key);diagnostics+=bool(abstention)
            if abstention:diagnostic_methods.add(method)
            c=contexts[q['reference_id']];query_frame=crop(reference_frames[(q['reference_id'],q['timestamp_ms'])],q['region']['bbox']);name=q['query_id']+'_'+method;folder=output/'failures';folder.mkdir(exist_ok=True)
            cv2.imwrite(str(folder/(name+'.edited.jpg')),query_frame);source_t=row['candidate_source']['source_timestamp_ms'];source_image=source_frames.get(c['source']['sha256'],{}).get(source_t) if c.get('source') else None
            if source_image is not None:cv2.imwrite(str(folder/(name+'.source.jpg')),source_image)
            cause='insufficient_features' if row['verification'].get('keypoint_matches',0) in [None,0] else 'unknown'
            failure_rows.append({'query_id':q['query_id'],'method':method,'incorrect_classification':incorrect,'abstention_diagnostic':abstention,'cause':cause,'scores':row,'review_ids':q['ground_truth']['review_ids'],'edited_image':name+'.edited.jpg','source_image':name+'.source.jpg' if source_image is not None else None})
    publish(output/'failures/failure_cases.json',{'cases':failure_rows,'scope':'All known incorrect accepted labels plus up to four labeled abstention diagnostics; unlabelled predictions cannot be called incorrect.'})
    print('E2 complete; no production promotion.',flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=['prepare','run'],required=True);p.add_argument('--output',type=Path,default=ROOT/'artifacts/regional_visual_provenance_v1');args=p.parse_args()
    output=args.output.resolve()
    if not output.is_relative_to((ROOT/'artifacts').resolve()):p.error('E2 outputs must remain inside repository artifacts; never registry/Gold/jobs')
    if args.phase=='prepare':prepare(output)
    else:run(output)
