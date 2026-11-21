"""Isolated CPU candidate generator. Receives recorded queries/pool, never evaluation labels."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import gzip,json,time,subprocess
from pathlib import Path
import cv2
import numpy as np
from ..reverse_edit.visual_alignment import describe_frame,FrameFeatures
from .local_verify import tentative,verify
from .fingerprint import crop
from .schema import POLICY
from .retrieval_benchmark_v1 import digest,sha
from .retrieval_foundation_store_v1 import ROOT,OUT as FOUNDATION,validate

OUT=ROOT/'artifacts/orb_source_retrieval_baseline_v1'
VERSION='orb_source_retrieval_baseline_v1'
MODES=('NO_PRIOR','RECORDED_PRIOR')
CONFIG={'global_step_ms':15000,'refine_radius_ms':15000,'refine_step_ms':1000,'refine_seeds':2,
        'prior_radius_ms':1000,'prior_step_ms':250,'orb_features':900,'ratio_test':.77,'hamming_max':72,
        'min_tentative_matches':16,'verify_top_frames':10,'retain_top_frames':30,'preview_top_sources':3,'workers':4}


def read(p):return json.loads(Path(p).read_text())
def now():return datetime.now(timezone.utc).isoformat()
def seal_value(value):return {**value,'seal_sha256':digest(value)}
def verify_seal(value):
    if value['seal_sha256']!=digest({k:v for k,v in value.items() if k!='seal_sha256'}):raise ValueError('Seal mismatch')
    return value

def write_new(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')
    path.chmod(0o444)

def schedule(duration,step):
    if duration<=0 or step<=0:raise ValueError('Positive sampling duration and step required')
    return list(range(0,duration,step))

def prior_schedule(query,mode,duration):
    if mode!='RECORDED_PRIOR' or query.get('recorded_prior_ms') is None:return []
    t=query['recorded_prior_ms']
    return [v for v in range(t-CONFIG['prior_radius_ms'],t+CONFIG['prior_radius_ms']+1,CONFIG['prior_step_ms']) if 0<=v<duration]

def retrieval_score(count,query_descriptors,candidate_descriptors):
    return {'good_match_count':count,'score':count/max(1,query_descriptors),'query_descriptor_count':query_descriptors,
            'candidate_descriptor_count':candidate_descriptors,'query_keypoint_count':query_descriptors,'candidate_keypoint_count':candidate_descriptors}

def rank_rows(rows):
    return sorted(rows,key=lambda r:(-r['score'],-r['good_match_count'],r['candidate_source_id'],r['candidate_timestamp_ms']))

def open_media(path):
    cap=cv2.VideoCapture(str(path),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
    if not cap.isOpened():raise ValueError('Registered source cannot be opened: '+str(path))
    return cap

def prepare(output,truth_manifest_sha256):
    validate(FOUNDATION);output=Path(output)
    if (output/'protocol.json').exists():raise ValueError('Protocol already exists; do not silently replace preregistration')
    dataset=read(FOUNDATION/'dataset_manifest.json');original=read(FOUNDATION/'query_manifest.json')
    pool=[]
    for s in dataset['sources']:
        p=Path(s['path'])
        if not p.is_file() or p.stat().st_size!=s['size_bytes']:raise ValueError('Registered source missing/changed: '+str(p))
        cap=open_media(p);fps=cap.get(cv2.CAP_PROP_FPS);count=cap.get(cv2.CAP_PROP_FRAME_COUNT);cap.release()
        duration=round(count/fps*1000) if fps>0 else s['duration_ms']
        if not duration:raise ValueError('Cannot deterministically sample source with unknown duration')
        probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=codec_name','-of','json',str(p)],text=True))
        codec=probe['streams'][0]['codec_name']
        pool.append({**s,'codec':codec,'frame_decoder':'FFMPEG_SOFTWARE' if codec=='av1' else 'OPENCV_FFMPEG','sample_duration_ms':duration,'duration_basis':'Container frame count / FPS','mtime_ns':p.stat().st_mtime_ns})
    pool=sorted(pool,key=lambda s:s['source_id']);samples={s['sample_id']:s for s in dataset['samples']}
    queries=[{**{k:q[k] for k in ['query_id','query_frame_id','query_timestamp_ms','query_region','image_url','recorded_prior_ms']},
              'image_path':original['assets'][q['query_frame_id']]['path'],'title':samples[q['sample_id']]['title'],
              'recorded_candidate_source_id':samples[q['sample_id']]['recorded_candidate_source_id']} for q in original['queries']]
    source_pool={'schema_version':VERSION,'sources':pool,'selection':'ALL registered source assets, including four hard-negative pool-only assets; no human source identity filtering.'}
    query_manifest={'queries':queries,'mask_policy':'NONE','rule':'Only frozen pre-review media/region/machine prior fields. No provenance answers, confirmed times or holdout labels.'}
    write_new(output/'source_pool.json',source_pool);write_new(output/'query_manifest.json',query_manifest)
    code=[Path(__file__),Path(__file__).with_name('local_verify.py'),ROOT/'pipeline/ideogen_pipeline/reverse_edit/visual_alignment.py',Path(__file__).with_name('schema.py')]
    protocol=seal_value({'schema_version':VERSION,'created_at':now(),'HEAD':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'config':CONFIG,'source_pool_sha256':sha(output/'source_pool.json'),'query_manifest_sha256':sha(output/'query_manifest.json'),
        'truth_manifest_sha256':truth_manifest_sha256,'foundation_protocol_sha256':read(FOUNDATION/'retrieval_protocol_v1.json')['protocol_sha256'],
        'code_hashes':{str(p.relative_to(ROOT)):sha(p) for p in code},'opencv':cv2.__version__,'numpy':np.__version__,
        'score_formula':'ratio/Hamming good tentative matches divided by query descriptor count; tie: count desc, source ID asc, timestamp asc. No RANSAC feature.',
        'decoder':'AV1 uses CPU FFmpeg/libdav1d; others OpenCV single-thread FFmpeg. Decode failure aborts instead of silently losing a pool source. Fallback native PTS UNKNOWN.',
        'supersedes_decoder_attempt':sha(output/'attempt_01_cv2_decoder_failure/protocol.json') if (output/'attempt_01_cv2_decoder_failure/protocol.json').exists() else None,
        'sampling':'15s uniform all-source scan, then two highest-ranked machine frame seeds per query, +/-15s at 1s. Recorded-prior variant additionally samples the original machine-nominated source +/-1s at 250ms. No hint narrows global pool.',
        'abstention':'<16 good matches (existing experimental ORB threshold), or no descriptors. Raw ranking metrics remain separate from this support gate; not calibrated confidence.',
        'verifier':'Existing local_verify.verify unchanged, after ranking, top 10 frame hits. Not whole-region provenance.',
        'truth_access':'Evaluator joins frozen answers only after both prediction seals and manifest are written. Startup verification does not pass answers to worker.',
        'metrics':'Video rankings deduplicate frames by each source best tentative score. Point error uses highest-ranked correct-video frame, never closest-to-answer frame. No source-window metric.'})
    write_new(output/'protocol.json',protocol)
    return protocol

def check_inputs(output):
    p=verify_seal(read(output/'protocol.json'))
    for name,key in [('source_pool.json','source_pool_sha256'),('query_manifest.json','query_manifest_sha256')]:
        if sha(output/name)!=p[key]:raise ValueError('Pinned input mismatch: '+name)
    if p['config']!=CONFIG:raise ValueError('Frozen config differs')
    for name,h in p['code_hashes'].items():
        if sha(ROOT/name)!=h:raise ValueError('Pinned implementation changed: '+name)
    for source in read(output/'source_pool.json')['sources']:
        stat=Path(source['path']).stat()
        if stat.st_size!=source['size_bytes'] or stat.st_mtime_ns!=source['mtime_ns']:raise ValueError('Source asset changed')
    return p

def decode_frame(source,cap,timestamp):
    if source['frame_decoder']!='FFMPEG_SOFTWARE':
        cap.set(cv2.CAP_PROP_POS_MSEC,timestamp);ok,frame=cap.read()
        if ok:return frame,cap.get(cv2.CAP_PROP_POS_MSEC)
    proc=subprocess.run(['ffmpeg','-v','error','-hwaccel','none','-threads','1','-ss',f'{timestamp/1000:.3f}','-i',source['path'],
        '-frames:v','1','-vf','scale=512:512:force_original_aspect_ratio=decrease:flags=area','-threads','1','-f','image2pipe','-vcodec','png','pipe:1'],capture_output=True,timeout=60)
    frame=cv2.imdecode(np.frombuffer(proc.stdout,np.uint8),cv2.IMREAD_COLOR) if proc.returncode==0 and proc.stdout else None
    if frame is None:raise ValueError('Source frame cannot be decoded: '+source['source_id']+' @ '+str(timestamp))
    return frame,float('nan')

def build_features(source,timestamps,output,phase):
    path=output/'index'/(source['sha256_recorded']+'_'+phase+'.npz');times=sorted(set(timestamps));started=time.perf_counter()
    if path.exists():
        with np.load(path,allow_pickle=False) as z:
            if z['times'].tolist()!=times:raise ValueError('Cached sample schedule changed')
            result={int(t):{'feature':FrameFeatures(int(t),z['points'][i,:int(z['counts'][i])].copy(),z['descriptors'][i,:int(z['counts'][i])].copy() if z['counts'][i] else None),
                            'decoded_pts_ms':float(z['pts'][i]),'decode_ok':bool(z['ok'][i])} for i,t in enumerate(z['times'])}
        return result,{'source_id':source['source_id'],'phase':phase,'frames':len(times),'cache_hit':True,'wall_seconds':time.perf_counter()-started}
    cap=open_media(source['path']);result={};points=np.zeros((len(times),900,2),np.float32);desc=np.zeros((len(times),900,32),np.uint8);counts=[];pts=[];oks=[]
    try:
        for i,t in enumerate(times):
            frame,actual=decode_frame(source,cap,t);ok=True
            f=describe_frame(frame,t)
            n=len(f.points);points[i,:n]=f.points
            if n:desc[i,:n]=f.descriptors
            counts.append(n);pts.append(actual);oks.append(ok);result[t]={'feature':f,'decoded_pts_ms':actual,'decode_ok':ok}
    finally:cap.release()
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream:np.savez_compressed(stream,times=np.array(times),points=points,descriptors=desc,counts=np.array(counts),pts=np.array(pts),ok=np.array(oks))
    path.chmod(0o444)
    return result,{'source_id':source['source_id'],'phase':phase,'frames':len(times),'failed':oks.count(False),'cache_hit':False,'wall_seconds':time.perf_counter()-started,'index_bytes':path.stat().st_size}

def match_row(qfeature,source,timestamp,record):
    f=record['feature'];matches=tentative(qfeature,f)
    return {'candidate_source_id':source,'candidate_timestamp_ms':timestamp,'decoded_pts_ms':record['decoded_pts_ms'] if np.isfinite(record['decoded_pts_ms']) else None,
            **retrieval_score(len(matches),len(qfeature.points),len(f.points))}

def run(output=OUT):
    output=Path(output);protocol=check_inputs(output)
    if (output/'prediction_manifest.json').exists():raise ValueError('Predictions already sealed')
    cv2.setNumThreads(1);cv2.setRNGSeed(0);started=time.perf_counter();sources=read(output/'source_pool.json')['sources'];queries=read(output/'query_manifest.json')['queries']
    features={};timings=[]
    def build(source,times,phase):return build_features(source,times,output,phase)
    with ThreadPoolExecutor(max_workers=CONFIG['workers']) as executor:
        futures=[executor.submit(build,s,schedule(s['sample_duration_ms'],CONFIG['global_step_ms']),'global') for s in sources]
        for s,future in zip(sources,futures):
            rows,timing=future.result();features[s['source_id']]=rows;timings.append(timing);print('GLOBAL_INDEX',s['source_family'],len(rows),flush=True)
    query_features={};shapes={};global_rows={};query_times={}
    for q in queries:
        img=cv2.imread(str(ROOT/q['image_path']))
        if img is None or sha(ROOT/q['image_path'])!=q['query_frame_id']:raise ValueError('Pinned query image missing/changed')
        region=crop(img,q['query_region']['bbox']);shapes[q['query_id']]=region.shape;query_features[q['query_id']]=describe_frame(region)
    def global_match(q):
        t=time.perf_counter();f=query_features[q['query_id']]
        rows=rank_rows([match_row(f,s['source_id'],ms,r) for s in sources for ms,r in features[s['source_id']].items()])
        return rows,time.perf_counter()-t
    with ThreadPoolExecutor(max_workers=CONFIG['workers']) as executor:
        for i,(q,result) in enumerate(zip(queries,executor.map(global_match,queries))):
            global_rows[q['query_id']],query_times[q['query_id']]=result
            if i%10==0:print('GLOBAL_MATCH',i+1,'/',len(queries),flush=True)
    requests={mode:{} for mode in MODES};extra={s['source_id']:set() for s in sources};duration={s['source_id']:s['sample_duration_ms'] for s in sources}
    for mode in MODES:
        for q in queries:
            wanted={s['source_id']:set() for s in sources}
            seeds=[r for r in global_rows[q['query_id']] if r['good_match_count']>0][:CONFIG['refine_seeds']]
            for r in seeds:
                ms=r['candidate_timestamp_ms'];sid=r['candidate_source_id']
                wanted[sid].update(t for t in range(ms-CONFIG['refine_radius_ms'],ms+CONFIG['refine_radius_ms']+1,CONFIG['refine_step_ms']) if 0<=t<duration[sid])
            if mode=='RECORDED_PRIOR':
                sid=q['recorded_candidate_source_id']
                if sid in wanted:wanted[sid].update(prior_schedule(q,mode,duration[sid]))
            for sid,ts in wanted.items():extra[sid].update(ts-set(features[sid]))
            requests[mode][q['query_id']]=wanted
    with ThreadPoolExecutor(max_workers=CONFIG['workers']) as executor:
        futures=[executor.submit(build,s,extra[s['source_id']],'local') for s in sources]
        for s,future in zip(sources,futures):
            rows,timing=future.result();features[s['source_id']].update(rows);timings.append(timing);print('LOCAL_INDEX',s['source_family'],len(rows),flush=True)
    predictions={};preview_requests={s['source_id']:set() for s in sources};query_runtime=[]
    for mode in MODES:
        result=[];logpath=output/('scores_'+mode.lower()+'.jsonl.gz')
        with logpath.open('xb') as raw,gzip.GzipFile(fileobj=raw,mode='wb',mtime=0) as log:
            for i,q in enumerate(queries):
                t=time.perf_counter();f=query_features[q['query_id']];rows=list(global_rows[q['query_id']]);used={(r['candidate_source_id'],r['candidate_timestamp_ms']) for r in rows}
                for sid,ts in requests[mode][q['query_id']].items():
                    rows.extend(match_row(f,sid,ms,features[sid][ms]) for ms in sorted(ts) if (sid,ms) not in used)
                ranked=rank_rows(rows)
                for row in ranked:log.write((json.dumps({'query_id':q['query_id'],**row},allow_nan=False)+'\n').encode())
                video_best={}
                for r in ranked:
                    if r['good_match_count']>0:video_best.setdefault(r['candidate_source_id'],r)
                videos=list(video_best.values());top=ranked[0] if ranked else None
                state='CANDIDATES' if top and top['good_match_count']>=CONFIG['min_tentative_matches'] else 'NO_RELIABLE_CANDIDATE'
                retained=[dict(r,rank=n+1) for n,r in enumerate(ranked[:CONFIG['retain_top_frames']])]
                verification=[];vt=time.perf_counter()
                for r in ranked[:CONFIG['verify_top_frames']]:
                    sf=features[r['candidate_source_id']][r['candidate_timestamp_ms']]['feature']
                    verification.append({'candidate_source_id':r['candidate_source_id'],'candidate_timestamp_ms':r['candidate_timestamp_ms'],
                                         **verify(f,sf,tentative(f,sf),shapes[q['query_id']])})
                verification_seconds=time.perf_counter()-vt
                for r in videos[:CONFIG['preview_top_sources']]:preview_requests[r['candidate_source_id']].add(r['candidate_timestamp_ms'])
                result.append({'query_id':q['query_id'],'mode':mode,'state':state,'query_descriptor_count':len(f.points),'candidate_frames_scored':len(rows),
                    'sources_searched':len(sources),'top_score':top['score'] if top else None,'second_score':ranked[1]['score'] if len(ranked)>1 else None,
                    'margin':top['score']-ranked[1]['score'] if len(ranked)>1 else None,'ranked_sources':videos,'candidates':retained,'verification':verification})
                query_runtime.append({'query_id':q['query_id'],'mode':mode,'shared_global_match_seconds':query_times[q['query_id']],
                    'local_match_rank_verify_log_seconds':time.perf_counter()-t,'verification_seconds':verification_seconds})
                if i%20==0:print('RANK_VERIFY',mode,i+1,'/',len(queries),flush=True)
        predictions[mode]=result
    # Persist only real top-source previews; no synthetic candidates or duplicate videos.
    preview_dir=output/'frames';preview_dir.mkdir(exist_ok=True);previews={}
    for s in sources:
        cap=open_media(s['path'])
        try:
            for ms in sorted(preview_requests[s['source_id']]):
                img,_=decode_frame(s,cap,ms)
                h,w=img.shape[:2];img=cv2.resize(img,(round(w*min(512/w,512/h)),round(h*min(512/w,512/h))))
                key=digest([s['source_id'],ms]);path=preview_dir/(key+'.jpg')
                if not cv2.imwrite(str(path),img):raise ValueError('Failed preview write')
                path.chmod(0o444);previews[s['source_id']+'@'+str(ms)]={'path':str(path.relative_to(ROOT)),'sha256':sha(path)}
        finally:cap.release()
    for mode in MODES:
        write_new(output/('predictions_'+mode.lower()+'.json'),seal_value({'schema_version':VERSION,'mode':mode,'protocol_sha256':protocol['seal_sha256'],
            'created_at':now(),'rows':predictions[mode],'previews':previews,'score_log':{'path':'scores_'+mode.lower()+'.jsonl.gz','sha256':sha(output/('scores_'+mode.lower()+'.jsonl.gz'))},'labels_accessed':False}))
    write_new(output/'runtime.json',{'device':'CPU','gpu_used':False,'wall_seconds':time.perf_counter()-started,'index_builds':timings,'queries':query_runtime,
        'index_bytes':sum(p.stat().st_size for p in (output/'index').glob('*.npz')),'source_minutes':sum(s['sample_duration_ms'] for s in sources)/60000})
    write_new(output/'prediction_manifest.json',seal_value({'sealed_at':now(),'protocol_sha256':protocol['seal_sha256'],'files':{n:sha(output/n) for n in ['predictions_no_prior.json','predictions_recorded_prior.json','runtime.json']},'labels_accessed':False}))
    return {'queries':len(queries),'sources':len(sources),'wall_seconds':time.perf_counter()-started,'prediction_sealed':True}
