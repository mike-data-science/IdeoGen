"""Sparse, local copy fingerprints. Retrieval evidence, never source-match verdicts."""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import json
import re
import time
import subprocess
import cv2
import numpy as np
from ..video_intelligence.calibration import digest
from ..video_intelligence.automated.integrity import atomic_json

VERSION = 'media_fingerprint_v1.2'


def perceptual(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
    small = cv2.resize(gray, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
    coeff = cv2.dct(small)[:8, :8].flatten()[1:]
    return {'phash': format(sum(int(v > np.median(coeff)) << i for i, v in enumerate(coeff)), '016x'),
            'texture': round(float(small.std()), 3)}


def visual_fingerprint(frame):
    """Full image + center crop + panes; compact hashes contain no frame pixels."""
    h, w = frame.shape[:2]
    crops = {'full': frame, 'center': frame[int(h*.15):int(h*.85), int(w*.15):int(w*.85)],
             'top': frame[:h//2], 'bottom': frame[h//2:]}
    return {name: perceptual(crop) for name, crop in crops.items() if crop.size}


def visual_compare(left, right):
    candidates = []
    for a, x in left.items():
        for b, y in right.items():
            if min(x['texture'], y['texture']) < 12:
                continue  # A flat image has an uninformative hash, not a known copy.
            distance = (int(x['phash'], 16) ^ int(y['phash'], 16)).bit_count()
            candidates.append((distance, a, b))
    if not candidates:
        return {'state': 'UNKNOWN', 'distance': None, 'panels': None}
    d, a, b = min(candidates)
    return {'state': 'MATCH_CANDIDATE' if d <= 6 else 'MISMATCH_CANDIDATE' if d >= 22 else 'UNKNOWN',
            'distance': d, 'panels': [a, b], 'warning': 'Perceptual similarity is supporting copy evidence, not verified identity'}


def audio_continuity(left, right):
    """Reuse 250 ms Reverse Edit spectral vectors; silence is unknown."""
    a, b = np.asarray(left), np.asarray(right)
    if a.ndim != 2 or b.shape != a.shape or len(a) < 3:
        return {'state': 'UNKNOWN', 'cosine': None}
    norms = np.linalg.norm(a, axis=1)*np.linalg.norm(b, axis=1)
    valid = norms > 1e-6
    if valid.sum() < 3:
        return {'state': 'UNKNOWN', 'cosine': None}
    score = float(np.mean(np.sum(a[valid]*b[valid], axis=1)/norms[valid]))
    return {'state': 'SUPPORTED' if score >= .90 else 'UNKNOWN', 'cosine': round(score, 5)}


def transcript_fingerprint(words):
    tokens = [re.sub(r"[^\w']", '', str(w.get('token') or w.get('word') or '').lower()) for w in words]
    tokens = [w for w in tokens if w]
    grams = Counter(' '.join(tokens[i:i+3]) for i in range(max(0, len(tokens)-2)))
    return {'ordered_words_sha256': digest(tokens), 'word_count': len(tokens),
            'ordered_ngrams': sorted(grams), 'numbers': sorted(set(w for w in tokens if any(c.isdigit() for c in w))),
            'timestamps_ref': 'cached:transcript_words', 'normalization': 'case/punctuation only; no meaningful word deletion'}


def build(assets, *, media_ref, media_id, duration_ms, words=(), signature=None, step_ms=1000, sample_times=None):
    """Content/version cache. Existing signatures and ASR are inputs, never regenerated."""
    if not 250 <= step_ms <= 10000 or duration_ms <= 0:
        raise ValueError('Invalid bounded sampling configuration')
    key = digest({'media': media_ref['sha256'], 'version': VERSION, 'step_ms': step_ms,
                  'sample_times': sample_times, 'asr': digest(list(words)), 'audio': digest(signature or {})})
    index = assets.registry.root/'analysis_work/media_fingerprint_v1'/f'{key}.json'
    started = time.perf_counter()
    if index.exists():
        ref = json.loads(index.read_text());payload = assets.read(ref)
        return payload, {'cache_hit': True, 'payload_ref': ref, 'wall_ms': (time.perf_counter()-started)*1000}
    path = assets.path(media_ref)
    frames = []
    times = sorted(set(sample_times if sample_times is not None else range(0, duration_ms, step_ms)))
    if any(not 0 <= t < duration_ms for t in times):raise ValueError('Sample outside media')
    if sample_times is None:
        # One streaming decode, not one GOP seek per sample. No sampled images are persisted.
        command=['ffmpeg','-nostdin','-v','error','-threads','2','-i',str(path),'-an','-vf',
                 f'fps={1000/step_ms}:start_time=0,scale=256:256','-pix_fmt','bgr24','-f','rawvideo','-']
        proc=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        try:
            for t in times:
                chunk=proc.stdout.read(256*256*3)
                if len(chunk)!=256*256*3:break
                frame=np.frombuffer(chunk,np.uint8).reshape(256,256,3)
                frames.append({'start_ms':t,'end_ms':min(t+step_ms,duration_ms),'visual':visual_fingerprint(frame)})
        finally:
            proc.stdout.close()
            if proc.poll() is None:proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
    else:
        # Decode each contiguous source window once, rather than seeking once per frame.
        groups=[]
        for t in times:
            if groups and t-groups[-1][-1]<=2500:groups[-1].append(t)
            else:groups.append([t])
        for group in groups:
            base=group[0];wanted={}
            for t in group:wanted.setdefault(round((t-base)/step_ms),[]).append(t)
            last=max(wanted)
            command=['ffmpeg','-nostdin','-v','error','-threads','2','-ss',str(base/1000),'-i',str(path),
                     '-t',str((last+1)*step_ms/1000),'-an','-vf',f'fps={1000/step_ms}:start_time=0,scale=256:256',
                     '-pix_fmt','bgr24','-f','rawvideo','-']
            proc=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
            try:
                for i in range(last+1):
                    chunk=proc.stdout.read(256*256*3)
                    if len(chunk)!=256*256*3:break
                    if i in wanted:
                        frame=np.frombuffer(chunk,np.uint8).reshape(256,256,3);visual=visual_fingerprint(frame)
                        for t in wanted[i]:frames.append({'start_ms':t,'end_ms':min(t+step_ms,duration_ms),
                            'sampled_source_ms':base+i*step_ms,'timing_uncertainty_ms':step_ms//2,'visual':visual})
            finally:
                proc.stdout.close()
                if proc.poll() is None:proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
    if not frames:raise ValueError('No readable fingerprint frames; failed decode is not a valid empty index')
    sig = signature or {}
    payload = {'schema_version': 'media_fingerprint_payload_v1', 'media_hash': media_ref['sha256'],
               'duration_ms': duration_ms, 'sampling_ms': step_ms, 'visual': frames,
               'visual_status':'COMPLETE' if len(frames)==len(times) else 'PARTIAL', 'requested_sample_count':len(times),
               'asr': transcript_fingerprint(words), 'audio': {'method': 'existing_reverse_edit_spectral_250ms',
                   'audio_frames': sig.get('audio_frames', []), 'audio_hashes': sig.get('audio_hashes', []),
                   'state': 'AVAILABLE' if sig.get('audio_frames') else 'UNKNOWN'},
               'version': VERSION, 'stage_key': key}
    ref = assets.json(payload, 'media_fingerprint_payload_v1');atomic_json(index, ref)
    return payload, {'cache_hit': False, 'payload_ref': ref, 'wall_ms': (time.perf_counter()-started)*1000}


def descriptor(payload, payload_ref, media_id):
    return {'schema_version': 'media_fingerprint_v1', 'media_hash': payload['media_hash'], 'media_id': media_id,
            'start_ms': 0, 'end_ms': payload['duration_ms'], 'fingerprint_type': 'ASR_AUDIO_VISUAL',
            'fingerprint_version': VERSION, 'fingerprint_payload_ref': payload_ref,
            'provenance': {'sampling_ms': payload['sampling_ms'], 'stage_key': payload['stage_key'], 'model_calls': 0}}


def visual_origin(start_ms, end_ms, *, verified_pair, comparison, audio_supported=False, asr_supported=False, mixed=False):
    state = 'UNKNOWN';evidence = []
    if verified_pair:
        if comparison['state'] == 'MATCH_CANDIDATE':
            state = 'MIXED_LAYOUT' if mixed else 'SOURCE_VISUAL';evidence.append('perceptual_copy_candidate')
        elif comparison['state'] == 'MISMATCH_CANDIDATE' and audio_supported and asr_supported:
            state = 'MIXED_LAYOUT' if mixed else 'INSERTED_VISUAL';evidence += ['aligned_source_audio', 'aligned_source_asr', 'comparable_visual_mismatch']
    return {'start_ms': start_ms, 'end_ms': end_ms, 'origin': state, 'verification_state': 'SUPPORTED' if state != 'UNKNOWN' else 'UNKNOWN',
            'confidence': .7 if state != 'UNKNOWN' else None, 'evidence_refs': evidence,
            'comparison': comparison, 'uncertainty': ['Sparse perceptual comparisons are not independent human verification']}


def record_assets(assets, media_ref, media_id, frames):
    """Persistent exact fingerprint reuse index. Similarity never merges asset identities."""
    from datetime import datetime, timezone
    root = assets.registry.root/'analysis_work/known_visual_assets_v1'
    from ..video_intelligence.automated.integrity import artifact_lock
    records = []
    for row in frames:
        content = digest(row['visual']);target = root/(content+'.json')
        with artifact_lock(root, content):
            old = json.loads(target.read_text()) if target.exists() else {}
            usage = {'media_sha256': media_ref['sha256'], 'media_id': media_id, 'start_ms': row['start_ms']}
            refs = old.get('source_refs', [])
            if usage not in refs:refs.append(usage)
            value = {'schema_version': 'known_visual_asset_v1', 'asset_id': 'visual_'+content[:20],
                     'content_hash': None, 'visual_fingerprint': row['visual'], 'fingerprint_hash': content,
                     'identity_state': 'FINGERPRINT_CANDIDATE', 'duration_ms': None,
                     'first_seen': old.get('first_seen') or datetime.now(timezone.utc).isoformat(),
                     'usage_count': len(refs), 'source_refs': refs,
                     'semantic_description_state': 'UNKNOWN', 'semantic_description_ref': None}
            atomic_json(target, value);records.append(value)
    return records


def persist_knowledge(assets, *, media_hash, kind, version, value, input_sha256):
    from ..dataset_factory.media_knowledge_contracts import MediaKnowledgeRecord
    from ..video_intelligence.automated.integrity import artifact_lock
    ref=assets.json(value,kind+'_v1');key='knowledge_'+digest([kind,version,media_hash,ref['sha256']])[:28]
    with artifact_lock(assets.registry.root/'analysis_work/media_fingerprint_v1',key):
        if not any(r['record_id']==key for r in assets.registry.read('media_knowledge')):
            assets.registry.append('media_knowledge',MediaKnowledgeRecord(key,media_hash,kind,version,ref,input_sha256))
    return ref


def lookup_visual_assets(assets, visual, *, limit=5, exclude_media_hash=None):
    if not 1 <= limit <= 20:raise ValueError('Asset lookup limit must be 1..20')
    candidates=[]
    for path in (assets.registry.root/'analysis_work/known_visual_assets_v1').glob('*.json'):
        row=json.loads(path.read_text())
        if exclude_media_hash and all(r['media_sha256']==exclude_media_hash for r in row['source_refs']):continue
        match=visual_compare(visual,row['visual_fingerprint'])
        if match['state']=='MATCH_CANDIDATE':candidates.append({'asset_id':row['asset_id'],'fingerprint_hash':row['fingerprint_hash'],
            'distance':match['distance'],'state':'COPY_CANDIDATE','source_refs':row['source_refs'],
            'warning':'Candidate only; probable copies are not merged or assigned semantic descriptions'})
    return sorted(candidates,key=lambda r:(r['distance'],r['asset_id']))[:limit]
