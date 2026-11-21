"""Offline localization inside a sealed SSCD-selected video; no truth dependencies."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import gzip
import json
import math
import resource
import subprocess
import time

import cv2
import numpy as np

from .orb_source_retrieval_v1 import (
    ROOT, OUT as ORB, CONFIG as ORB_CONFIG, read, now, seal_value, verify_seal, write_new,
    decode_frame, open_media, describe_frame, FrameFeatures, crop, tentative, verify,
)
from .retrieval_benchmark_v1 import sha, digest
from ..reverse_edit.visual_alignment import SAMPLE_MS, MATCH_RADIUS_MS

SSCD=ROOT/'artifacts/sscd_source_retrieval_baseline_v1'
OUT=ROOT/'artifacts/bounded_temporal_localization_v1'
CACHE=ROOT/'data/experiments/bounded_temporal_localization_v1'
VARIANTS=('SSCD_ONLY','ORB_COARSE_FINE','SSCD_COARSE_ORB_FINE','RECORDED_PRIOR_ORB','PRIOR_ONLY_CONTROL')
CONFIG={'coarse_step_ms':ORB_CONFIG['global_step_ms'],'global_radius_ms':ORB_CONFIG['refine_radius_ms'],
        'global_fine_step_ms':ORB_CONFIG['refine_step_ms'],'seeds':ORB_CONFIG['refine_seeds'],
        'prior_radius_ms':MATCH_RADIUS_MS,'prior_coarse_step_ms':SAMPLE_MS,
        'prior_fine_radius_ms':ORB_CONFIG['prior_radius_ms'],'prior_fine_step_ms':ORB_CONFIG['prior_step_ms'],
        'verify_top':ORB_CONFIG['verify_top_frames'],'support_matches':ORB_CONFIG['min_tentative_matches'],'workers':4}


def window(center,radius,duration):
    if not isinstance(center,int) or isinstance(center,bool) or not 0<=center<duration or duration<=0 or radius<0:
        raise ValueError('Invalid recorded temporal bound')
    return [max(0,center-radius),min(duration-1,center+radius)]


def grid(bounds,step,include=()):
    a,b=bounds
    if a<0 or b<a or step<=0:raise ValueError('Invalid bounded grid')
    return sorted(set(range(math.ceil(a/step)*step,b+1,step))|{t for t in include if a<=t<=b})


def ordered(rows):
    return sorted(rows,key=lambda r:(-r['score'],r['timestamp_ms']))


def fine_times(peaks,radius,step,duration,outer=None):
    windows=[];times=set()
    for peak in peaks:
        a,b=window(peak['timestamp_ms'],radius,duration)
        if outer:a,b=max(a,outer[0]),min(b,outer[1])
        windows.append([a,b]);times.update(grid([a,b],step,[peak['timestamp_ms']]))
    return sorted(times),windows


def selected_identity(query,sscd_row):
    sid=sscd_row['ranked_sources'][0]['candidate_source_id']
    prior=query.get('recorded_prior_ms')
    compatible=prior is not None and query.get('recorded_candidate_source_id')==sid
    return sid,prior if compatible else None,('RECORDED_MACHINE' if compatible else 'PRIOR_SOURCE_MISMATCH' if prior is not None else 'NO_RECORDED_PRIOR')


def worker_input_hashes(audit):
    allowed={str((SSCD/n).relative_to(ROOT)) for n in ['source_pool.json','query_manifest.json','predictions_no_prior.json','embedding_manifest.json']}
    allowed.update('pipeline/ideogen_pipeline/'+n for n in ['reverse_edit/visual_alignment.py','visual_provenance/local_verify.py','visual_provenance/fingerprint.py','visual_provenance/schema.py','visual_provenance/orb_source_retrieval_v1.py','visual_provenance/retrieval_benchmark_v1.py'])
    return {n:h for n,h in audit['protected_hashes'].items() if n in allowed or n.startswith('artifacts/orb_source_retrieval_baseline_v1/index/') or n in ['artifacts/orb_source_retrieval_baseline_v1/scores_no_prior.jsonl.gz','artifacts/orb_source_retrieval_baseline_v1/scores_recorded_prior.jsonl.gz']}


def prepare():
    if (OUT/'protocol.json').exists():raise ValueError('Protocol already frozen')
    audit=read(OUT/'input_audit.json')
    for name,h in worker_input_hashes(audit).items():
        if sha(ROOT/name)!=h:raise ValueError('Protected input changed: '+name)
    source=read(SSCD/'source_pool.json');queries=read(SSCD/'query_manifest.json')
    write_new(OUT/'source_pool.json',source);write_new(OUT/'query_manifest.json',queries)
    code=[Path(__file__),Path(__file__).with_name('bounded_temporal_evaluation_v1.py'),ROOT/'scripts/run_bounded_temporal_localization_v1.py']
    protocol=seal_value({'schema_version':'bounded_temporal_localization_v1','created_at':now(),'HEAD':audit['HEAD'],
        'config':CONFIG,'variants':list(VARIANTS),'query_count':80,
        'source_pool_sha256':sha(SSCD/'source_pool.json'),'query_manifest_sha256':sha(SSCD/'query_manifest.json'),
        'local_source_pool_sha256':sha(OUT/'source_pool.json'),'local_query_manifest_sha256':sha(OUT/'query_manifest.json'),
        'truth_manifest_sha256':sha(ROOT/'artifacts/visual_retrieval_truth_v1/truth_manifest.json'),
        'sscd_prediction_sha256':sha(SSCD/'predictions_no_prior.json'),'embedding_manifest_sha256':sha(SSCD/'embedding_manifest.json'),
        'code_hashes':{str(p.relative_to(ROOT)):sha(p) for p in code},'input_audit_sha256':sha(OUT/'input_audit.json'),
        'candidate_input_hashes':worker_input_hashes(audit),
        'worker_integrity_scope':'Candidate artifacts/code only. Human ledgers, snapshots and evaluation artifacts are not opened, including for hashing. Full preservation audit is evaluator-only after sealing.',
        'supersedes_integrity_only_attempt':sha(OUT/'attempt_01_integrity_hash_scope/protocol.json') if (OUT/'attempt_01_integrity_hash_scope/protocol.json').exists() else None,
        'source_identity':'Sealed SSCD NO_PRIOR top-1 video for every variant. Never evaluator-selected correct video. No global ORB/SSCD fusion.',
        'A':'SSCD_ONLY preserves the sealed no-prior best timestamp; cached similarity curve only. No model execution.',
        'B':'ORB uniform 15s coarse inside selected video, top two peaks, +/-15s fine at 1s.',
        'C':'SSCD cached uniform 15s coarse inside selected video, top two peaks, ORB +/-15s fine at 1s.',
        'D':'RECORDED_PRIOR_ORB uses compatible recorded machine prior +/-5s, ORB coarse 500ms, top two +/-1s fine at absolute 250ms grid, clipped to original bound. Missing/mismatched prior abstains; no fallback.',
        'control':'PRIOR_ONLY_CONTROL returns compatible recorded prior, no visual proof. Required to expose candidate-confirmation/selection bias.',
        'preregistration_basis':'Existing visual_alignment 500ms/+/-5s; existing ORB baseline top2,+/-15s,1s,top10; existing prior 250ms/+/-1s. No parameter search.',
        'ranking':'Tentative ORB good matches/query descriptors only; timestamp asc tie. Coarse/fine scores separate. Min16 support is diagnostic, not a provenance claim.',
        'geometry':'Unchanged local_verify after ranking top10. Raw selection immutable; first accepted candidate reported as a separate verified selection.',
        'metrics':'T4 nominal-point diagnostics only, denominator22/17/5; T2 excluded. Abstentions count as failures in within-threshold rates; median on emitted correct-video points with coverage explicit. No source-window metric.',
        'known_correct_geometry':'Exact confirmed nominal-point equality only. +/-500ms rejection is separately named proximity diagnostic, not exact pair truth.',
        'truth_access':'Worker reads no evaluator truth; all variants sealed before evaluator load. Historical exposed pilot, not fresh holdout.',
        'resource_policy':'Reuse all embeddings and original ORB features. Decode only missing bounded coarse/fine frames using original decoder, ORB900 and frozen gates. No new embeddings or models.'})
    write_new(OUT/'protocol.json',protocol)
    return protocol


def check():
    p=verify_seal(read(OUT/'protocol.json'))
    if p['config']!=CONFIG:raise ValueError('Frozen localization settings changed')
    for n,h in p['code_hashes'].items():
        if sha(ROOT/n)!=h:raise ValueError('Preregistered code changed: '+n)
    if sha(OUT/'input_audit.json')!=p['input_audit_sha256']:raise ValueError('Audit changed')
    for n,h in p['candidate_input_hashes'].items():
        if sha(ROOT/n)!=h:raise ValueError('Protected artifact/implementation changed: '+n)
    for n,k in [('source_pool.json','local_source_pool_sha256'),('query_manifest.json','local_query_manifest_sha256')]:
        if sha(OUT/n)!=p[k]:raise ValueError('Experiment inputs changed')
    for s in read(OUT/'source_pool.json')['sources']:
        st=Path(s['path']).stat()
        if st.st_size!=s['size_bytes'] or st.st_mtime_ns!=s['mtime_ns']:raise ValueError('Source asset changed')
    return p


def features_from_npz(path):
    # Materialize each array once; indexing compressed NPZ repeatedly re-decompresses it.
    with np.load(path,allow_pickle=False) as z:values={k:z[k] for k in ['times','counts','points','descriptors']}
    return {int(t):FrameFeatures(int(t),values['points'][i,:int(n)].copy(),values['descriptors'][i,:int(n)].copy() if n else None)
            for i,(t,n) in enumerate(zip(values['times'],values['counts']))}


class FeatureStore:
    def __init__(self,sources,embedding_manifest):
        self.sources={s['source_id']:s for s in sources};self.features={};self.previews={};self.timings=[];self.cache_refs=[]
        for s in sources:
            for phase in ['global','local']:
                self.features.update({(s['source_id'],t):f for t,f in features_from_npz(ORB/'index'/(s['sha256_recorded']+'_'+phase+'.npz')).items()})
        for s in embedding_manifest['sources']:
            for e in s['entries']:self.previews[(s['source_id'],e['timestamp_ms'])]=e['preview']
        CACHE.mkdir(parents=True,exist_ok=True);(CACHE/'frames').mkdir(exist_ok=True)

    def ensure(self,requests,phase):
        start=time.perf_counter();missing=sorted(set(requests)-set(self.features));jobs=[];cached=[]
        for sid in sorted({sid for sid,_ in missing}):
            ts=[t for s,t in missing if s==sid];path=CACHE/(phase+'_'+sid.split(':')[-1]+'.npz');meta=path.with_suffix('.json')
            if meta.exists():
                m=verify_seal(read(meta))
                if m['times']!=ts or sha(path)!=m['sha256']:raise ValueError('Bounded cache changed')
                self.features.update({(sid,t):f for t,f in features_from_npz(path).items()})
                self.previews.update({(sid,e['timestamp_ms']):e['preview'] for e in m['entries']});cached.append(sid);self.cache_refs.append(m)
            else:jobs.extend((sid,t) for t in ts)
        def decode(key):
            sid,t=key;s=self.sources[sid];cap=None;at=time.perf_counter()
            try:
                if s['frame_decoder']!='FFMPEG_SOFTWARE':cap=open_media(s['path'])
                frame,pts=decode_frame(s,cap,t)
            finally:
                if cap is not None:cap.release()
            seconds=time.perf_counter()-at;f=describe_frame(frame,t);h,w=frame.shape[:2];scale=min(512/w,512/h)
            preview=cv2.resize(frame,(round(w*scale),round(h*scale)));image=CACHE/'frames'/(digest(key)+'.png')
            if image.exists():
                if not np.array_equal(cv2.imread(str(image)),preview):raise ValueError('Existing preview differs')
            else:
                if not cv2.imwrite(str(image),preview):raise ValueError('Preview write failed')
                image.chmod(0o444)
            return key,f,{'timestamp_ms':t,'decoded_pts_ms':float(pts) if np.isfinite(pts) else None,'decode_seconds':seconds,
                'preview':{'path':str(image.relative_to(ROOT)),'sha256':sha(image)}}
        rows={}
        with ThreadPoolExecutor(max_workers=CONFIG['workers']) as executor:
            for i,(key,f,entry) in enumerate(executor.map(decode,jobs)):
                self.features[key]=f;self.previews[key]=entry['preview'];rows.setdefault(key[0],[]).append((key[1],f,entry))
                if i%100==0:print('BOUNDED_DECODE',phase,i+1,'/',len(jobs),flush=True)
        for sid,rs in rows.items():
            rs.sort(key=lambda r:r[0]);n=len(rs);points=np.zeros((n,900,2),np.float32);descriptors=np.zeros((n,900,32),np.uint8);counts=[]
            for i,(_,f,_) in enumerate(rs):
                count=len(f.points);counts.append(count);points[i,:count]=f.points
                if count:descriptors[i,:count]=f.descriptors
            path=CACHE/(phase+'_'+sid.split(':')[-1]+'.npz')
            with path.open('xb') as stream:np.savez_compressed(stream,times=np.array([r[0] for r in rs]),counts=np.array(counts),points=points,descriptors=descriptors)
            path.chmod(0o444)
            meta=seal_value({'source_id':sid,'phase':phase,'times':[r[0] for r in rs],'path':str(path.relative_to(ROOT)),
                'sha256':sha(path),'entries':[r[2] for r in rs]})
            write_new(path.with_suffix('.json'),meta);self.cache_refs.append(meta)
        timing={'phase':phase,'requested_frames':len(set(requests)),'new_decoded_frames':len(jobs),'cache_reused_source_groups':cached,
            'wall_seconds':time.perf_counter()-start,'decode_seconds_sum':sum(e['decode_seconds'] for rs in rows.values() for _,_,e in rs)}
        self.timings.append(timing);return timing


def run():
    protocol=check()
    if (OUT/'prediction_manifest.json').exists():raise ValueError('Predictions already sealed')
    started=time.perf_counter();cv2.setNumThreads(1);cv2.setRNGSeed(0)
    sources=read(OUT/'source_pool.json')['sources'];sm={s['source_id']:s for s in sources};queries=read(OUT/'query_manifest.json')['queries']
    emb=verify_seal(read(SSCD/'embedding_manifest.json'));selected=verify_seal(read(SSCD/'predictions_no_prior.json'));sscd_rows={r['query_id']:r for r in selected['rows']}
    load_start=time.perf_counter();store=FeatureStore(sources,emb)
    source_vectors={}
    for s in emb['sources']:
        path=ROOT/s['npz_path']
        if sha(path)!=s['npz_sha256']:raise ValueError('Embedding cache changed')
        with np.load(path,allow_pickle=False) as z:vectors=z['embeddings'].copy()
        source_vectors[s['source_id']]={t:v for t,v in zip(s['times'],vectors)}
    if sha(ROOT/emb['query_npz']['path'])!=emb['query_npz']['sha256']:raise ValueError('Query embedding cache changed')
    with np.load(ROOT/emb['query_npz']['path'],allow_pickle=False) as z:qvectors=z['embeddings'].copy()
    orb_scores={q['query_id']:{} for q in queries};original_times={q['query_id']:{} for q in queries}
    for mode in ['NO_PRIOR','RECORDED_PRIOR']:
        with gzip.open(ORB/('scores_'+mode.lower()+'.jsonl.gz'),'rt') as stream:
            for line in stream:
                r=json.loads(line);key=(r['candidate_source_id'],r['candidate_timestamp_ms'])
                orb_scores[r['query_id']][key]={'timestamp_ms':key[1],'score':r['score'],'good_matches':r['good_match_count']}
                if mode=='NO_PRIOR':original_times[r['query_id']].setdefault(key[0],[]).append(key[1])
    query_features={};query_shapes={};plans={};prior_requests=set();load_seconds=time.perf_counter()-load_start
    def score(qid,sid,t):
        key=(sid,t)
        if key not in orb_scores[qid]:
            f=query_features[qid];count=len(tentative(f,store.features[key]))
            orb_scores[qid][key]={'timestamp_ms':t,'score':count/max(1,len(f.points)),'good_matches':count}
        return orb_scores[qid][key]
    for i,q in enumerate(queries):
        qid=q['query_id'];sid,prior,prior_state=selected_identity(q,sscd_rows[qid]);duration=sm[sid]['sample_duration_ms']
        if prior is not None and not 0<=prior<duration:prior=None;prior_state='PRIOR_OUT_OF_BOUNDS'
        if sha(ROOT/q['image_path'])!=q['query_frame_id']:raise ValueError('Query pixels changed')
        region=crop(cv2.imread(str(ROOT/q['image_path'])),q['query_region']['bbox']);query_features[qid]=describe_frame(region);query_shapes[qid]=region.shape
        coarse_times=list(range(0,duration,CONFIG['coarse_step_ms']))
        b=ordered([score(qid,sid,t) for t in coarse_times]);coarse_cos=ordered([{'timestamp_ms':t,'score':float(source_vectors[sid][t]@qvectors[i])} for t in coarse_times])
        bt,bw=fine_times(b[:CONFIG['seeds']],CONFIG['global_radius_ms'],CONFIG['global_fine_step_ms'],duration)
        ct,cw=fine_times(coarse_cos[:CONFIG['seeds']],CONFIG['global_radius_ms'],CONFIG['global_fine_step_ms'],duration)
        bound=window(prior,CONFIG['prior_radius_ms'],duration) if prior is not None else None
        dt=grid(bound,CONFIG['prior_coarse_step_ms'],[prior]) if bound else []
        prior_requests.update((sid,t) for t in dt)
        plans[qid]={'source_id':sid,'prior_ms':prior,'prior_state':prior_state,'prior_bounds_ms':bound,
            'coarse_orb':b,'coarse_sscd':coarse_cos,'orb_fine_times':bt,'orb_windows_ms':bw,
            'sscd_fine_times':ct,'sscd_windows_ms':cw,'prior_coarse_times':dt}
    write_new(OUT/'coarse_plan.json',seal_value({'created_at':now(),'protocol_sha256':protocol['seal_sha256'],'queries':plans,'labels_accessed':False}))
    store.ensure(prior_requests,'prior_coarse')
    fine_requests=set()
    for q in queries:
        p=plans[q['query_id']];sid=p['source_id'];duration=sm[sid]['sample_duration_ms']
        d=ordered([score(q['query_id'],sid,t) for t in p['prior_coarse_times']])
        dt,dw=fine_times(d[:CONFIG['seeds']],CONFIG['prior_fine_radius_ms'],CONFIG['prior_fine_step_ms'],duration,p['prior_bounds_ms']) if d else ([],[])
        p.update(prior_coarse=d,prior_fine_times=dt,prior_fine_windows_ms=dw)
        fine_requests.update((sid,t) for t in p['orb_fine_times']+p['sscd_fine_times']+dt)
    write_new(OUT/'fine_plan.json',seal_value({'created_at':now(),'protocol_sha256':protocol['seal_sha256'],'queries':plans,'labels_accessed':False}))
    store.ensure(fine_requests,'fine')
    results={v:[] for v in VARIANTS};timings=[];geometry={};previews={}
    for i,q in enumerate(queries):
        qid=q['query_id'];p=plans[qid];sid=p['source_id'];f=query_features[qid]
        for variant in VARIANTS:
            t=time.perf_counter()
            if variant=='SSCD_ONLY':
                # Preserve the exact historical SSCD ranking, rather than fitting a new temporal score.
                ranked=[{'timestamp_ms':r['candidate_timestamp_ms'],'score':r['score']} for r in sscd_rows[qid]['candidates'] if r['candidate_source_id']==sid]
                bounds=[[0,sm[sid]['sample_duration_ms']-1]];coarse=p['coarse_sscd'];curve=[{'timestamp_ms':ms,'score':float(source_vectors[sid][ms]@qvectors[i])} for ms in sorted(original_times[qid][sid])]
            elif variant=='PRIOR_ONLY_CONTROL':
                ranked=[{'timestamp_ms':p['prior_ms'],'score':None}] if p['prior_ms'] is not None else []
                bounds=[p['prior_bounds_ms']] if p['prior_bounds_ms'] else [];coarse=[];curve=[]
            else:
                key={'ORB_COARSE_FINE':'orb','SSCD_COARSE_ORB_FINE':'sscd','RECORDED_PRIOR_ORB':'prior'}[variant]
                ranked=ordered([score(qid,sid,ms) for ms in p[key+'_fine_times']]);bounds=p[key+'_windows_ms'] if key!='prior' else p['prior_fine_windows_ms']
                coarse=p['coarse_sscd'] if key=='sscd' else p['coarse_orb'] if key=='orb' else p['prior_coarse'];curve=sorted(ranked,key=lambda r:r['timestamp_ms'])
            raw=ranked[0] if ranked and (variant in ['SSCD_ONLY','PRIOR_ONLY_CONTROL'] or ranked[0]['good_matches']>0) else None
            local_seconds=time.perf_counter()-t;vt=time.perf_counter();checks=[]
            for row in ranked[:CONFIG['verify_top']] if variant!='PRIOR_ONLY_CONTROL' else []:
                key=(qid,sid,row['timestamp_ms'])
                if key not in geometry:
                    sf=store.features[(sid,row['timestamp_ms'])];geometry[key]=verify(f,sf,tentative(f,sf),query_shapes[qid])
                checks.append({'timestamp_ms':row['timestamp_ms'],**geometry[key]})
            accepted=next((r for r in checks if r['accepted']),None)
            supported=bool(raw and (variant in ['SSCD_ONLY','PRIOR_ONLY_CONTROL'] or raw.get('good_matches',0)>=CONFIG['support_matches']))
            entry={'query_id':qid,'variant':variant,'source_id':sid,'raw_selected':raw,'verification_selected':accepted,
                'state':'UNVERIFIED_CANDIDATE' if raw else p['prior_state'] if variant in ['RECORDED_PRIOR_ORB','PRIOR_ONLY_CONTROL'] and p['prior_ms'] is None else 'NO_VISUAL_MATCHES',
                'support_gate_passed':supported,'source_prior_ms':p['prior_ms'] if variant in ['RECORDED_PRIOR_ORB','PRIOR_ONLY_CONTROL'] else None,
                'bounds_ms':bounds,'outer_prior_bounds_ms':p['prior_bounds_ms'] if variant=='RECORDED_PRIOR_ORB' else None,
                'coarse_candidates':coarse,'temporal_curve':curve,'ranked_candidates':ranked[:30],'verification':checks,
                'far_rival':next((r for r in ranked[1:] if raw and abs(r['timestamp_ms']-raw['timestamp_ms'])>=1500),None),
                'uncertainty':['Single query frame; no temporal sequence proof','Retrieval/localization candidate is not whole-region provenance']}
            results[variant].append(entry)
            timings.append({'query_id':qid,'variant':variant,'cached_localization_seconds':local_seconds,'verification_seconds':time.perf_counter()-vt})
            for row in ranked[:3]:
                key=(sid,row['timestamp_ms'])
                if key in store.previews:previews[sid+'@'+str(row['timestamp_ms'])]=store.previews[key]
        if i%20==0:print('LOCALIZE_VERIFY',i+1,'/',len(queries),flush=True)
    write_new(OUT/'predictions.json',seal_value({'schema_version':'bounded_temporal_predictions_v1','created_at':now(),
        'protocol_sha256':protocol['seal_sha256'],'variants':results,'previews':previews,'labels_accessed':False}))
    write_new(OUT/'cache_manifest.json',seal_value({'new_feature_caches':store.cache_refs,'reuse':'Original ORB descriptors and SSCD embeddings unchanged','embedding_calls':0}))
    runtime={'device':'CPU','gpu_used':False,'embedding_calls':0,'wall_seconds':time.perf_counter()-started,'cached_input_load_seconds':load_seconds,
        'source_decode_phases':store.timings,'queries':timings,'unique_geometry_fits':len(geometry),
        'new_cache_bytes':sum(p.stat().st_size for p in CACHE.rglob('*') if p.is_file()),'reused_embedding_npz_bytes':sum((ROOT/s['npz_path']).stat().st_size for s in emb['sources'])+(ROOT/emb['query_npz']['path']).stat().st_size,
        'cpu_self_seconds':resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime,
        'cpu_decoder_children_seconds':resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
        'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'timing_limit':'Localization and verifier caches reused across variants; cache lookup cost is not fresh extraction/inference. Decode sums overlap across workers. Timer excludes initial input verification.'}
    write_new(OUT/'runtime.json',runtime)
    write_new(OUT/'prediction_manifest.json',seal_value({'sealed_at':now(),'protocol_sha256':protocol['seal_sha256'],'labels_accessed':False,
        'files':{n:sha(OUT/n) for n in ['predictions.json','coarse_plan.json','fine_plan.json','cache_manifest.json','runtime.json']}}))
    return {'queries':len(queries),'variants':list(VARIANTS),'wall_seconds':runtime['wall_seconds'],'new_source_frames':sum(t['new_decoded_frames'] for t in store.timings)}
