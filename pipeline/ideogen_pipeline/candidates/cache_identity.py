"""Content identity for metadata-only candidate inputs, never media bytes."""
from __future__ import annotations
import hashlib
import json
import os

from ..artifact_paths import project_artifact

PROVIDER_FIELDS=('llm_mode','gemini_model','ollama_model','ollama_base_url','ollama_num_predict')


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')).hexdigest()


def candidate_input_identity(ctx):
    prior=ctx.prior or {}
    if not isinstance(prior,dict): return None
    events=prior.get('events') or {}
    source=prior.get('source_analysis') or prior.get('clipping_evidence') or {}
    ingest=prior.get('ingest') or {}
    if not all(isinstance(item,dict) for item in (events,source,ingest)): return None
    probe=ingest.get('probe') or {}
    if not isinstance(probe,dict): return None
    discovery_enabled=os.environ.get('IDEOGEN_DISCOVERY_WINDOWS')=='1'
    curves_path=events.get('curves_path')
    curves_identity=None
    # The checkpoint contains a path; rewriting that same JSON path must still
    # invalidate candidates. Bound reads and never hash source audio/video.
    if curves_path:
        if not isinstance(curves_path,(str,os.PathLike)): return None
        path = project_artifact(ctx.job_dir, os.fspath(curves_path))
        if path is None:
            return None
        try:
            if path.suffix.casefold()!='.json' or path.stat().st_size>64*1024*1024:
                return None
            with path.open('rb') as handle:
                h=hashlib.sha256(); size=0
                while chunk:=handle.read(65536):
                    size+=len(chunk)
                    if size>64*1024*1024: return None
                    h.update(chunk)
                curves_identity=h.hexdigest()
        except OSError:
            return None
    generation=getattr(ctx,'generation_config',None) or {}
    if not isinstance(generation,dict): return None
    clipping=prior.get('clipping_evidence') or {}
    if not isinstance(clipping,dict): return None
    payload={'version':1,'duration':probe.get('duration_sec'),
        'transcript':prior.get('diarize') or prior.get('asr'),
        'events':events,'curves_sha256':curves_identity,
        'story_semantics':source.get('story_semantics'),'source_editing':source.get('source_editing'),
        'chapter_map':(source.get('chapter_map') or clipping.get('chapter_map')) if discovery_enabled else None,
        'discovery_enabled':discovery_enabled,'generation_config':{key:generation.get(key) for key in ('clip_length','target_clip_count')},
        'provider':{key:getattr(ctx.settings,key,None) for key in PROVIDER_FIELDS}}
    try: return digest(payload)
    except (TypeError,ValueError,OverflowError): return None
