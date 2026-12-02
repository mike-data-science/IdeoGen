"""Reuse an explicitly selected cached source; never infer media identity from titles."""
import hashlib
import json
import copy
from .artifact_paths import source_artifact

SOURCE_STAGES = {'ingest','asr','diarize','events','source_analysis'}


def _resolve_cached_ingest(job_dir, ingest):
    paths = {key: source_artifact(job_dir, ingest.get(key)) for key in ('media_path', 'audio_path')}
    if any(path is None for path in paths.values()):
        raise ValueError('Cached source media/audio is unavailable')
    ingest.update({key: str(path) for key, path in paths.items()})


def read_cached_source(job, source):
    provenance = json.loads(job.source_provenance_json or '{}')
    if source not in {job.source, provenance.get('original_source_url'), provenance.get('canonical_url')}:
        raise ValueError('Cached source belongs to a different input')
    documents = {}
    for name in sorted(SOURCE_STAGES | {'curves'}):
        path = job.dir / f'{name}.json'
        if not path.is_file():
            raise ValueError(f'Cached source lacks {name}; analyze it separately')
        body = json.loads(path.read_bytes())
        data = body.get('data',body)
        if not isinstance(data,dict):
            raise ValueError(f'Unreadable cached {name}')
        documents[name] = body
    ingest = documents['ingest'].get('data',documents['ingest'])
    _resolve_cached_ingest(job.dir, ingest)
    analysis = documents['source_analysis'].get('data',documents['source_analysis'])
    if not (analysis.get('story_semantics') or {}).get('semantic_units'):
        raise ValueError('Cached story semantics are unavailable')
    return documents


def seed_cached_source(target, source_job, documents, *, clipping_only=False):
    documents = copy.deepcopy(documents)
    if clipping_only:documents.pop("source_analysis",None)
    events = documents['events'].get('data',documents['events'])
    events['curves_path'] = str(target.dir/'curves.json')
    hashes = {}
    for name, body in documents.items():
        raw = json.dumps(body,ensure_ascii=False).encode()
        (target.dir/f'{name}.json').write_bytes(raw)
        hashes[name] = hashlib.sha256(raw).hexdigest()
    for name in ('scenes.json','media.info.json'):
        path = source_job.dir/name
        if path.is_file():
            (target.dir/name).write_bytes(path.read_bytes())
    (target.dir/'cached_source_v1.json').write_text(json.dumps({
        'schema_version':1,'source_job_id':source_job.id,'checkpoint_hashes':hashes,
        'cache_hits':sorted(SOURCE_STAGES & documents.keys()),'cache_misses':[],
        'policy':'Explicit cached evidence reused with its original analysis provenance; no source-stage execution.'},indent=2)+'\n')


def cached_prior(job_dir):
    path = job_dir/'cached_source_v1.json'
    if not path.is_file():
        return {}
    manifest = json.loads(path.read_text())
    result = {}
    for name in set(manifest.get('cache_hits',SOURCE_STAGES)) | {'curves'}:
        raw = (job_dir/f'{name}.json').read_bytes()
        if hashlib.sha256(raw).hexdigest() != manifest['checkpoint_hashes'].get(name):
            raise ValueError('Cached evidence changed; refusing automatic source reanalysis')
        body = json.loads(raw)
        if name in SOURCE_STAGES:
            result[name] = body.get('data',body)
    ingest=result['ingest']
    _resolve_cached_ingest(job_dir, ingest)
    return result
