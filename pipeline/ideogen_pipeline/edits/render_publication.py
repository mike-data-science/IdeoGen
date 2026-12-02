"""Publish verified manual renders without overwriting the previous generation.

Only file metadata and the small render manifest are read. No media is decoded.
"""
from __future__ import annotations
import json
import os
from pathlib import Path
import tempfile
import uuid
from .store import _write_lock

MAX_MANIFEST_BYTES=8*1024*1024


def _clip_index(value):
    if isinstance(value,bool) or not isinstance(value,int) or not 0<=value<=100000:
        raise ValueError('Invalid clip index for render publication')
    return value


def new_render_paths(job_dir,clip_index):
    base=Path(job_dir).resolve()
    if not base.is_dir(): raise FileNotFoundError('Project directory is missing')
    directory=base/'clips'
    directory.mkdir(exist_ok=True)
    if not directory.resolve().is_relative_to(base): raise ValueError('Clip directory escapes project')
    stem=f'clip_{_clip_index(clip_index):02d}_edit_{uuid.uuid4().hex}'
    return {'out_path':directory/f'{stem}.mp4','ass_path':directory/f'{stem}.ass',
        'timeline_path':directory/f'{stem}.edit_timeline_v1.json'}


def _artifact(base,value):
    if not isinstance(value,str) or not value: raise ValueError('Missing rendered artifact path')
    path=Path(value)
    if not path.is_absolute(): path=base/path
    path=path.resolve()
    if not path.is_relative_to(base/'clips') or not path.is_file() or path.stat().st_size==0:
        raise ValueError('Rendered artifact must be a nonempty project clip file')


def publish_render_entry(job_dir,entry):
    """Atomically update one output after caller's renderer verification succeeds.

    Versioned files are immutable. Failed/unpublished files are retained for
    diagnosis; this function never deletes old media or rewrites source evidence.
    """
    if not isinstance(entry,dict): raise ValueError('Render entry must be an object')
    index=_clip_index(entry.get('clip'))
    duration=entry.get('duration')
    if isinstance(duration,bool) or not isinstance(duration,(int,float)) or not 0<duration<=366*86400:
        raise ValueError('Rendered duration is invalid')
    base=Path(job_dir).resolve()
    for field in ('path','ass','edit_timeline'):
        _artifact(base,entry.get(field))
    if entry.get('thumbnail_path'): _artifact(base,entry['thumbnail_path'])
    manifest=base/'render.json'
    with _write_lock(base):
        with manifest.open('rb') as handle: raw=handle.read(MAX_MANIFEST_BYTES+1)
        if len(raw)>MAX_MANIFEST_BYTES: raise ValueError('Render manifest exceeds metadata limit')
        def invalid_constant(value): raise ValueError('Nonfinite value in render manifest')
        document=json.loads(raw,parse_constant=invalid_constant)
        if not isinstance(document,dict): raise ValueError('Render manifest must be an object')
        data=document.get('data',document)
        if not isinstance(data,dict): raise ValueError('Render manifest data must be an object')
        outputs=data.get('outputs')
        if not isinstance(outputs,list) or len(outputs)>1000: raise ValueError('Render outputs must be a bounded list')
        seen=set(); updated=[]; replaced=False
        for output in outputs:
            if not isinstance(output,dict): raise ValueError('Invalid existing render output')
            existing=_clip_index(output.get('clip'))
            if existing in seen: raise ValueError('Ambiguous duplicate clip output')
            seen.add(existing)
            if existing==index: updated.append(dict(entry)); replaced=True
            else: updated.append(output)
        if not replaced: updated.append(dict(entry))
        data['outputs']=updated
        temporary=None
        try:
            with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=base,prefix='.render.',suffix='.tmp',delete=False) as handle:
                temporary=Path(handle.name)
                json.dump(document,handle,ensure_ascii=False,allow_nan=False)
                handle.flush(); os.fsync(handle.fileno())
            os.replace(temporary,manifest)
        finally:
            if temporary is not None:
                try: temporary.unlink(missing_ok=True)
                except OSError: pass
    return entry
