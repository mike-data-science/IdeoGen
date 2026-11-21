"""Isolated SSCD worker. Only recorded pixels/schedules enter ranking, never truth."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import gzip
import json
import resource
import threading
import time

import cv2
import numpy as np

from .orb_source_retrieval_v1 import (
    OUT as ORB, ROOT, MODES, CONFIG as ORB_CONFIG, read, now, write_new,
    seal_value, verify_seal, check_inputs, open_media, decode_frame, build_features,
    describe_frame, crop, tentative, verify,
)
from .retrieval_benchmark_v1 import digest, sha

OUT = ROOT / 'artifacts/sscd_source_retrieval_baseline_v1'
CACHE = ROOT / 'data/experiments/sscd_source_retrieval_baseline_v1'
MODEL = CACHE / 'models/sscd_disc_mixup.torchscript.pt'
VERSION = 'sscd_source_retrieval_baseline_v1'
PREPROCESS = {'resize': [320, 320], 'interpolation': 'PIL_BILINEAR', 'antialias': True,
              'color': 'RGB', 'mean': [.485, .456, .406], 'std': [.229, .224, .225]}


def schedules():
    """Per-query ORB frame sets, not the union of other queries' refinements."""
    result = {}
    for mode in MODES:
        queries = {}
        with gzip.open(ORB / ('scores_' + mode.lower() + '.jsonl.gz'), 'rt') as stream:
            for line in stream:
                r = json.loads(line)
                queries.setdefault(r['query_id'], []).append((r['candidate_source_id'], r['candidate_timestamp_ms']))
        for q, frames in queries.items():
            if len(frames) != len(set(frames)):
                raise ValueError('Duplicate source frame in ORB schedule: ' + q)
            queries[q] = sorted(frames)
        result[mode] = queries
    return result


def preprocess(bgr):
    from PIL import Image
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    image = Image.fromarray(rgb).resize((320, 320), Image.Resampling.BILINEAR)
    x = np.asarray(image, dtype=np.float32).transpose(2, 0, 1) / 255
    return (x - np.array(PREPROCESS['mean'], np.float32)[:, None, None]) / np.array(PREPROCESS['std'], np.float32)[:, None, None]


def normalize(vectors):
    vectors = np.asarray(vectors, np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    if vectors.ndim != 2 or not np.isfinite(vectors).all() or np.any(norms <= 0):
        raise ValueError('Invalid embedding: cannot create a candidate')
    return vectors / norms


def rank_embeddings(query, vectors, frames):
    """Cosine only. Geometry, priors and labels are not score ingredients."""
    scores = vectors @ query
    return sorted([{'candidate_source_id': sid, 'candidate_timestamp_ms': ms, 'score': float(s)}
                   for (sid, ms), s in zip(frames, scores)],
                  key=lambda r: (-r['score'], r['candidate_source_id'], r['candidate_timestamp_ms']))


def prepare():
    baseline = check_inputs(ORB)
    for mode in MODES:
        pred = verify_seal(read(ORB / ('predictions_' + mode.lower() + '.json')))
        if sha(ORB / pred['score_log']['path']) != pred['score_log']['sha256']:
            raise ValueError('ORB score log changed')
    for n, key in [('source_pool.json', 'source_pool_sha256'), ('query_manifest.json', 'query_manifest_sha256')]:
        if sha(OUT / n) != baseline[key]:
            raise ValueError('Comparison manifest differs: ' + n)
    if not MODEL.is_file():
        raise ValueError('One canonical SSCD checkpoint must be provided explicitly')
    schedule = schedules()
    model = {'name': 'sscd_disc_mixup', 'architecture': 'ResNet50', 'format': 'TorchScript', 'dimensions': 512,
             'path': str(MODEL.relative_to(ROOT)), 'sha256': sha(MODEL), 'size_bytes': MODEL.stat().st_size,
             'source': 'https://github.com/facebookresearch/sscd-copy-detection',
             'checkpoint_url': 'https://dl.fbaipublicfiles.com/sscd-copy-detection/sscd_disc_mixup.torchscript.pt',
             'license': 'Official repository MIT; https://github.com/facebookresearch/sscd-copy-detection/blob/main/LICENSE',
             'preprocess': PREPROCESS, 'score': 'L2-normalized cosine dot product; no centering, whitening or calibration',
             'selection': 'Official recommended default, chosen before benchmark evaluation. No other model downloaded.'}
    protocol = seal_value({'schema_version': VERSION, 'created_at': now(), 'HEAD': read(OUT/'input_audit.json')['HEAD'],
        **{k: baseline[k] for k in ['truth_manifest_sha256', 'source_pool_sha256', 'query_manifest_sha256']},
        'orb_protocol_sha256': sha(ORB/'protocol.json'), 'model_sha256': model['sha256'],
        'worker_sha256': sha(Path(__file__)), 'preprocess': PREPROCESS, 'mask_policy': 'NONE',
        'schedule_sha256': digest(schedule), 'sampling': 'Exact original ORB per-query/per-mode global and refinement sets. No new timestamps.',
        'selection_bias': 'Refinement windows were selected by ORB, not SSCD. Representation comparison conditional on this ORB-selected frame pool.',
        'abstention': 'No similarity threshold: raw ranking only, all finite embeddings ranked. No score is a provenance confidence.',
        'verification': 'Existing unchanged ORB900/RANSAC after ranking, top 10 frame hits; no score fusion.',
        'metrics': 'Call unchanged ORB evaluator score_rows; same 62/35/27 video denominators and 22/17/5 T4 diagnostics.',
        'truth_access': 'Both prediction files sealed before evaluator loads private truth. Worker has no truth dependency.',
        'paired_comparison': 'Eligible positives only; win means better correct-video rank; BOTH_FAIL means both top-1 wrong. No hybrid implementation.',
        'timing_failure_diagnostic_ms': 15000, 'batch_size': 32, 'workers': 4})
    write_new(OUT/'model_manifest.json', model)
    write_new(OUT/'protocol.json', protocol)
    return protocol


def check():
    p = verify_seal(read(OUT/'protocol.json'))
    b = check_inputs(ORB)
    for name, key in [('source_pool.json','source_pool_sha256'), ('query_manifest.json','query_manifest_sha256')]:
        if sha(OUT/name) != p[key] or p[key] != b[key]:
            raise ValueError('Pinned manifest changed')
    if sha(ORB/'protocol.json') != p['orb_protocol_sha256'] or sha(MODEL) != p['model_sha256'] or sha(Path(__file__)) != p['worker_sha256']:
        raise ValueError('Pinned implementation/model changed')
    if digest(schedules()) != p['schedule_sha256']:
        raise ValueError('Per-query candidate frame sets changed')
    return p


def run():
    import torch
    protocol = check()
    if (OUT/'prediction_manifest.json').exists():
        raise ValueError('Predictions already sealed')
    start = time.perf_counter()
    cv2.setNumThreads(1)
    cv2.setRNGSeed(0)
    torch.set_num_threads(1)
    torch.manual_seed(0)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    if device == 'cuda': torch.cuda.reset_peak_memory_stats()
    load_start = time.perf_counter()
    model = torch.jit.load(str(MODEL), map_location=device).eval()
    model_load = time.perf_counter() - load_start
    lock = threading.Lock()
    infer_seconds = []
    def embed(tensors):
        with lock, torch.inference_mode():
            t = time.perf_counter()
            batch = torch.from_numpy(np.stack(tensors)).to(device)
            vectors = normalize(model(batch).float().cpu().numpy())
            infer_seconds.append(time.perf_counter() - t)
            return vectors

    schedule = schedules()
    sources = read(OUT/'source_pool.json')['sources']
    queries = read(OUT/'query_manifest.json')['queries']
    union = {s['source_id']: set() for s in sources}
    for qs in schedule.values():
        for pairs in qs.values():
            for sid, ms in pairs: union[sid].add(ms)
    CACHE.mkdir(parents=True, exist_ok=True)
    (CACHE/'frames').mkdir(exist_ok=True)
    (CACHE/'embeddings').mkdir(exist_ok=True)
    def source_cache(source):
        sid = source['source_id']; times = sorted(union[sid]); t = time.perf_counter()
        path = CACHE/'embeddings'/(source['sha256_recorded']+'.npz')
        meta = path.with_suffix('.json')
        if meta.exists():
            m = verify_seal(read(meta))
            if m['model_sha256'] != protocol['model_sha256'] or m['times'] != times or sha(path) != m['npz_sha256']:
                raise ValueError('Embedding cache invalid')
            return m, np.load(path, allow_pickle=False)['embeddings'].copy()
        features = {}
        for phase in ['global','local']:
            p = ORB/'index'/(source['sha256_recorded']+'_'+phase+'.npz')
            with np.load(p, allow_pickle=False) as z:
                rows, _ = build_features(source, z['times'].tolist(), ORB, phase)
            features.update(rows)
        cap = open_media(source['path']); entries = []; vectors = []; tensors = []; decode_seconds = 0.; preprocess_seconds = 0.
        try:
            for i, ms in enumerate(times):
                dt = time.perf_counter(); frame, pts = decode_frame(source, cap, ms); decode_seconds += time.perf_counter()-dt
                f = describe_frame(frame, ms); old = features[ms]['feature']
                replay = np.array_equal(f.points, old.points) and (np.array_equal(f.descriptors, old.descriptors))
                if not replay: raise ValueError('Decoded pixels fail ORB feature replay: '+sid+' @ '+str(ms))
                pt = time.perf_counter(); tensor = preprocess(frame); preprocess_seconds += time.perf_counter()-pt
                tensors.append(tensor)
                # Cache a lossless preview only; SSCD receives the original decoded frame, not this resized preview.
                h,w = frame.shape[:2]; ratio = min(512/w,512/h)
                preview = cv2.resize(frame, (round(w*ratio), round(h*ratio)))
                key = digest([sid,ms]); image = CACHE/'frames'/(key+'.png')
                if not image.exists():
                    if not cv2.imwrite(str(image),preview): raise ValueError('Preview write failed')
                    image.chmod(0o444)
                entries.append({'frame_id': key, 'source_id': sid, 'timestamp_ms': ms,
                    'decoded_pts_ms': float(pts) if np.isfinite(pts) else None,
                    'decoded_pixel_sha256': __import__('hashlib').sha256(frame.tobytes()).hexdigest(),
                    'tensor_sha256': __import__('hashlib').sha256(tensor.tobytes()).hexdigest(),
                    'preview': {'path': str(image.relative_to(ROOT)), 'sha256': sha(image)}, 'orb_replay_identical': replay})
                if len(tensors)==32 or i==len(times)-1:
                    vectors.extend(embed(tensors)); tensors=[]
                if i%100==0: print('EMBED',source['source_family'],i+1,'/',len(times),flush=True)
        finally: cap.release()
        matrix = np.asarray(vectors,np.float32)
        with path.open('xb') as f: np.savez_compressed(f, embeddings=matrix, timestamps=np.array(times))
        path.chmod(0o444)
        for entry, vector in zip(entries,matrix):
            entry['embedding_sha256'] = __import__('hashlib').sha256(vector.tobytes()).hexdigest()
        m = seal_value({'source_id': sid, 'times': times, 'model_sha256': protocol['model_sha256'],
            'npz_path': str(path.relative_to(ROOT)), 'npz_sha256': sha(path), 'entries': entries,
            'decode_seconds': decode_seconds, 'preprocess_seconds': preprocess_seconds, 'wall_seconds': time.perf_counter()-t})
        write_new(meta,m)
        return m,matrix

    cache_start=time.perf_counter()
    with ThreadPoolExecutor(max_workers=4) as executor:
        source_results=list(executor.map(source_cache,sources))
    query_tensors=[]; query_features={}; shapes={}; query_entries=[]
    for q in queries:
        if sha(ROOT/q['image_path'])!=q['query_frame_id']:raise ValueError('Pinned query image changed')
        frame=crop(cv2.imread(str(ROOT/q['image_path'])),q['query_region']['bbox'])
        query_tensors.append(preprocess(frame));query_features[q['query_id']]=describe_frame(frame);shapes[q['query_id']]=frame.shape
        query_entries.append({'query_id':q['query_id'],'frame_id':q['query_frame_id'],'region':q['query_region'],
            'tensor_sha256':__import__('hashlib').sha256(query_tensors[-1].tobytes()).hexdigest()})
    query_vectors=np.concatenate([embed(query_tensors[i:i+32]) for i in range(0,len(queries),32)])
    qpath=CACHE/'embeddings/queries.npz'
    with qpath.open('xb') as f:np.savez_compressed(f,embeddings=query_vectors)
    qpath.chmod(0o444)
    for entry,vector in zip(query_entries,query_vectors):entry['embedding_sha256']=__import__('hashlib').sha256(vector.tobytes()).hexdigest()
    embedding_wall=time.perf_counter()-cache_start
    vectors={};entries={};source_features={}
    for source,(meta,matrix) in zip(sources,source_results):
        sid=source['source_id'];source_features[sid]={}
        for phase in ['global','local']:
            p=ORB/'index'/(source['sha256_recorded']+'_'+phase+'.npz')
            with np.load(p,allow_pickle=False) as z: rows,_=build_features(source,z['times'].tolist(),ORB,phase)
            source_features[sid].update(rows)
        for entry,vector in zip(meta['entries'],matrix):
            key=(sid,entry['timestamp_ms']);vectors[key]=vector;entries[key]=entry
    embedding_manifest=seal_value({'created_at':now(),'model_sha256':protocol['model_sha256'],'dimensions':512,
        'source_count':len(sources),'source_frame_count':len(vectors),'query_count':len(queries),
        'query_npz':{'path':str(qpath.relative_to(ROOT)),'sha256':sha(qpath)},'queries':query_entries,
        'sources':[m for m,_ in source_results], 'schedule_sha256':protocol['schedule_sha256'],
        'orb_feature_replay':'All source frames match original ORB points and descriptors byte-for-byte.'})
    write_new(OUT/'embedding_manifest.json',embedding_manifest)
    all_timings=[];previews={sid+'@'+str(ms):entry['preview'] for (sid,ms),entry in entries.items()}
    for mode in MODES:
        result=[]
        for q,vector in zip(queries,query_vectors):
            t=time.perf_counter();pairs=schedule[mode][q['query_id']]
            matrix=np.asarray([vectors[k] for k in pairs]);st=time.perf_counter();ranked=rank_embeddings(vector,matrix,pairs);similarity=time.perf_counter()-st
            videos={}
            for r in ranked:videos.setdefault(r['candidate_source_id'],r)
            vt=time.perf_counter();verification=[];f=query_features[q['query_id']]
            for r in ranked[:10]:
                sf=source_features[r['candidate_source_id']][r['candidate_timestamp_ms']]['feature']
                verification.append({'candidate_source_id':r['candidate_source_id'],'candidate_timestamp_ms':r['candidate_timestamp_ms'],
                                     **verify(f,sf,tentative(f,sf),shapes[q['query_id']])})
            elapsed=time.perf_counter()-vt
            result.append({'query_id':q['query_id'],'mode':mode,'state':'CANDIDATES','abstention_policy':'NONE_UNCALIBRATED',
                'candidate_frames_scored':len(pairs),'sources_searched':len(videos),'top_score':ranked[0]['score'],
                'second_score':ranked[1]['score'],'margin':ranked[0]['score']-ranked[1]['score'],
                'ranked_sources':list(videos.values()),'candidates':[dict(r,rank=i+1) for i,r in enumerate(ranked[:30])], 'verification':verification})
            all_timings.append({'query_id':q['query_id'],'mode':mode,'cached_retrieval_seconds':vt-t,'similarity_and_sort_seconds':similarity,'verification_seconds':elapsed})
        write_new(OUT/('predictions_'+mode.lower()+'.json'),seal_value({'schema_version':VERSION,'mode':mode,
            'protocol_sha256':protocol['seal_sha256'],'created_at':now(),'rows':result,'previews':previews,'labels_accessed':False}))
    runtime={'device':device,'gpu_name':torch.cuda.get_device_name(0) if device=='cuda' else None,
        'model_load_seconds':model_load,'embedding_inference_seconds':sum(infer_seconds),'embedding_decode_preprocess_wall_seconds':embedding_wall,
        'source_decode_seconds_sum':sum(m['decode_seconds'] for m,_ in source_results),
        'source_preprocess_seconds_sum':sum(m['preprocess_seconds'] for m,_ in source_results),
        'total_cold_wall_seconds':time.perf_counter()-start,'queries':all_timings,
        'embedding_cache_bytes':sum(p.stat().st_size for p in (CACHE/'embeddings').glob('*.npz')),
        'preview_cache_bytes':sum(p.stat().st_size for p in (CACHE/'frames').glob('*.png')),
        'model_bytes':MODEL.stat().st_size,'peak_vram_allocated_bytes':torch.cuda.max_memory_allocated() if device=='cuda' else None,
        'peak_vram_reserved_bytes':torch.cuda.max_memory_reserved() if device=='cuda' else None,
        'peak_process_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'limit':'Source decode sums overlap across four threads; not additive wall time. Cached retrieval excludes model inference and RANSAC.'}
    write_new(OUT/'runtime.json',runtime)
    write_new(OUT/'prediction_manifest.json',seal_value({'sealed_at':now(),'protocol_sha256':protocol['seal_sha256'],
        'labels_accessed':False,'files':{n:sha(OUT/n) for n in ['predictions_no_prior.json','predictions_recorded_prior.json','embedding_manifest.json','runtime.json']}}))
    return {'prediction_sealed':True,'queries':80,'source_frames':len(vectors),'runtime':runtime['total_cold_wall_seconds']}
