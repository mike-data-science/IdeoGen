"""Per-clip edit state, persisted as <job_dir>/clip_edits.json.

The app writes this file directly (Rust fs) and the pipeline reads it at
render-clip time — artifacts-are-truth, same as every checkpoint. Defaults
for a clip that has never been edited come from the score checkpoint."""

from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from ..atomic_files import replace_file
from ..file_locks import acquire_file_lock, release_file_lock
from .timeline import ClipEdit

_locks: dict[str, threading.RLock] = {}
_locks_guard = threading.Lock()
MAX_EDIT_BYTES = 8 * 1024 * 1024
MAX_CLIP_INDEX = 100000
_CUT_FIELDS = ('start', 'end', 'remove_dead_space', 'disabled_cuts', 'kept_pauses')


def _clip_key(key):
    return isinstance(key, str) and key.isascii() and key.isdigit() and len(key) <= 6 and str(int(key)) == key and int(key) <= MAX_CLIP_INDEX


def _json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate saved edit field')
        result[key] = value
    return result


def _json_float(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError('Nonfinite saved edit value')
    return result


def _invalid_constant(value):
    raise ValueError('Nonfinite saved edit value')


class EditStateError(ValueError):
    """Existing edits cannot be read safely; keep the original file intact."""


class EditConflict(ValueError):
    """The clip has been saved since the caller loaded it."""


def edit_revision(raw_edit):
    payload = json.dumps(raw_edit, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return '"' + hashlib.sha256(payload.encode('ascii')).hexdigest() + '"'


def _read_raw(job_dir):
    path=path_for(job_dir)
    if not path.exists():
        return {}
    try:
        with path.open('rb') as handle:
            raw = handle.read(MAX_EDIT_BYTES + 1)
        if len(raw) > MAX_EDIT_BYTES:
            raise ValueError('Saved edits exceed the metadata limit')
        value=json.loads(raw.decode('utf-8'), object_pairs_hook=_json_object,
                         parse_constant=_invalid_constant, parse_float=_json_float)
    except (OSError,ValueError,RecursionError) as exc:
        raise EditStateError('Saved clip edits are unreadable. Restore or repair the file before saving.') from exc
    if not isinstance(value,dict) or len(value)>1000 or not all(_clip_key(k) and isinstance(v,dict) for k,v in value.items()):
        raise EditStateError('Saved clip edits have an invalid structure. The file was preserved.')
    return value


@contextmanager
def _write_lock(job_dir):
    key=str(Path(job_dir).resolve())
    with _locks_guard:
        lock=_locks.setdefault(key,threading.RLock())
    with lock:
        with (Path(job_dir)/'.clip_edits.lock').open('a+b') as handle:
            if handle.seek(0,2)==0:
                handle.write(b'0'); handle.flush()
            deadline=time.monotonic()+5
            while True:
                try:
                    acquire_file_lock(handle, blocking=False, first_byte=True)
                    break
                except BlockingIOError:
                    if time.monotonic()>=deadline:
                        raise TimeoutError('Clip edits are busy. Retry saving.')
                    time.sleep(.025)
            try:
                yield
            finally:
                release_file_lock(handle, first_byte=True)


def _atomic_write(job_dir,value):
    try:
        payload = json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False).encode('utf-8')
    except (ValueError,TypeError,RecursionError) as exc:
        raise ValueError('Clip edits must contain finite JSON values') from exc
    if len(payload) > MAX_EDIT_BYTES:
        raise ValueError('Clip edits exceed the metadata limit')
    temporary=None
    try:
        with tempfile.NamedTemporaryFile(mode='wb',dir=job_dir,prefix='.clip_edits.',suffix='.tmp',delete=False) as handle:
            temporary=Path(handle.name)
            handle.write(payload)
            handle.flush(); os.fsync(handle.fileno())
        replace_file(temporary, path_for(job_dir))
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def merge_patch(job_dir, updates, *, expected_revision=None):
    """Serialize read/merge/replace, preserving other clips and unknown fields."""
    if not isinstance(updates,dict) or len(updates)>1000:
        raise ValueError('Edits must be an object containing clip updates')
    if expected_revision is not None and len(updates) != 1:
        raise ValueError('A clip edit revision requires exactly one clip update')
    with _write_lock(job_dir):
        current=_read_raw(job_dir)
        for key,patch in updates.items():
            if not _clip_key(key) or not isinstance(patch,dict):
                raise ValueError('Each edit requires a nonnegative clip index and an object')
            if expected_revision is not None and expected_revision != edit_revision(current.get(key)):
                raise EditConflict('This clip changed in another editor. Reload the saved edit before saving again.')
            merged={**current.get(key,{}),**patch}
            if key in current and 'cut_policy' not in patch and any(field in patch and patch[field]!=current.get(key,{}).get(field) for field in _CUT_FIELDS):
                merged.update(cut_policy='manual',retained_ranges=None)
            try:
                ClipEdit.from_json(merged)
            except (KeyError,TypeError,ValueError,OverflowError) as exc:
                raise ValueError('Invalid clip edit: '+str(exc)) from exc
            current[key]=merged
        if len(current) > 1000:
            raise ValueError('Too many saved clip edits')
        _atomic_write(job_dir,current)
    return current


def path_for(job_dir: Path) -> Path:
    return job_dir / "clip_edits.json"


def load(job_dir: Path) -> dict[str, ClipEdit]:
    return _decode_edits(_read_raw(job_dir))


def _decode_edits(raw):
    try:
        return {k: ClipEdit.from_json(v) for k, v in raw.items()}
    except (KeyError,TypeError,ValueError,OverflowError) as exc:
        raise EditStateError('Saved clip edits contain invalid settings. The file was preserved.') from exc


def save(job_dir: Path, edits: dict[str, ClipEdit]) -> None:
    merge_patch(job_dir,{k:e.to_json() for k,e in edits.items()})


def add_overlays(job_dir, clip_index, default_edit, overlays, *, verify_timing=False):
    """Append overlays, with a draft check for timing-dependent suggestions."""
    with _write_lock(job_dir):
        current=_read_raw(job_dir)
        key=str(clip_index)
        raw=current.get(key,default_edit.to_json())
        edit=ClipEdit.from_json(raw)
        if verify_timing and any(getattr(edit, field) != getattr(default_edit, field)
                                 for field in (*_CUT_FIELDS, 'cut_policy', 'retained_ranges', 'caption_corrections')):
            raise ValueError('The clip timing or transcript changed while planning visuals. Try again.')
        known={o.id for o in edit.overlays}
        for overlay in overlays:
            if overlay.id not in known:
                edit.overlays.append(overlay); known.add(overlay.id)
        if len(known) > len(raw.get('overlays', [])):
            current[key]={**raw,**edit.to_json()}
            _atomic_write(job_dir,current)
        return edit


def _migrate_overlays(edit: ClipEdit) -> ClipEdit:
    """Overlays still sitting on RETIRED defaults get moved to the
    face-safe band; user-customized values are untouched."""
    for o in edit.overlays:
        if abs(o.y - 0.28) < 0.02 or abs(o.y - 0.10) < 0.02:
            o.y = 0.04
        if abs(o.scale - 0.62) < 0.02 or abs(o.scale - 0.42) < 0.02:
            o.scale = 0.38
    return edit


def edit_for_clip(job_dir: Path, clip_idx: int, score_clip: dict) -> ClipEdit:
    """The stored edit, or defaults derived from the run."""
    edit, _ = edit_snapshot(job_dir, clip_idx, score_clip)
    return edit


def edit_snapshot(job_dir: Path, clip_idx: int, score_clip: dict) -> tuple[ClipEdit, str]:
    raw = _read_raw(job_dir)
    key = str(clip_idx)
    edit = _decode_edits(raw).get(key)
    if edit is None:
        edit = ClipEdit(start=float(score_clip["start"]), end=float(score_clip["end"]))
    else:
        edit = _migrate_overlays(edit)
    return edit, edit_revision(raw.get(key))
