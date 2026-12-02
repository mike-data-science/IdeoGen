"""Read-only, standard-library checks before a VM video smoke test.

No inference, media decode, network requests, renderer or subprocess execution.
Usage: python scripts/check_clipping_readiness.py --job-dir /path/to/job
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

# Support direct execution from a source checkout before installing the package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'pipeline'))
from ideogen_pipeline.artifact_paths import project_artifact, source_artifact

# Maximum JSON file size: 8 MB.
_MAX_JSON_BYTES = 8 * 1024 * 1024
_MAX_SECONDS = 366 * 86400
_MAX_MS = _MAX_SECONDS * 1000


def finite(value):
    """True if value is a finite number within safe bounds, not bool."""
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    # Guard against giant int overflow when converting to float.
    if isinstance(value, int):
        try:
            f = float(value)
        except (OverflowError, ValueError):
            return False
        return math.isfinite(f) and abs(f) <= _MAX_MS
    return math.isfinite(value) and abs(value) <= _MAX_MS


def _read_json(path):
    """Read a JSON file with size limit and strict parsing (no NaN/Infinity)."""
    p = Path(path)
    size = p.stat().st_size
    if size > _MAX_JSON_BYTES:
        raise ValueError(f'{p.name} exceeds {_MAX_JSON_BYTES} byte limit ({size} bytes)')
    with p.open('rb') as handle:
        raw=handle.read(_MAX_JSON_BYTES+1)
    if len(raw)>_MAX_JSON_BYTES:
        raise ValueError(f'{p.name} exceeds the JSON byte limit')
    def invalid_constant(value): raise ValueError('Invalid nonfinite JSON number')
    def parse_float(value):
        number=float(value)
        if not math.isfinite(number): raise ValueError('Invalid overflowing JSON number')
        return number
    return json.loads(raw,parse_constant=invalid_constant,parse_float=parse_float)


def stage(directory, name):
    """Load a pipeline stage JSON, unwrap envelope, validate dict root."""
    path=(directory / f'{name}.json').resolve()
    if not path.is_relative_to(directory.resolve()): raise ValueError('Stage metadata escapes project directory')
    value = _read_json(path)
    if not isinstance(value, dict):
        raise ValueError(f'{name} must contain an object at the top level')
    result = value.get('data', value)
    if not isinstance(result, dict):
        raise ValueError(f'{name} must contain an object')
    return result


def _validate_legacy_chapters(chapter_map, source_duration, errors, warnings, prefix):
    """Validate optional clipping_evidence.chapter_map intervals."""
    if not isinstance(chapter_map, list):
        errors.append(f'{prefix}: chapter_map must be an array')
        return

    if not chapter_map:
        errors.append(f'{prefix}: chapter_map is empty')
        return

    seen_ids = set()
    prev_end = None
    total_coverage = 0.0

    for i, chapter in enumerate(chapter_map):
        if not isinstance(chapter, dict):
            errors.append(f'{prefix}: chapter_map[{i}] must be an object')
            continue

        cid = chapter.get('id')
        if cid is not None:
            if not isinstance(cid, str) or not cid:
                errors.append(f'{prefix}: chapter_map[{i}] has invalid id')
            elif cid in seen_ids:
                errors.append(f'{prefix}: chapter_map[{i}] duplicate id "{cid}"')
            else:
                seen_ids.add(cid)

        start = chapter.get('start')
        end = chapter.get('end')

        if not finite(start) or not finite(end):
            errors.append(f'{prefix}: chapter_map[{i}] has non-finite interval')
            continue

        start_f, end_f = float(start), float(end)
        if start_f < 0 or end_f <= start_f:
            errors.append(f'{prefix}: chapter_map[{i}] invalid interval [{start_f}, {end_f}]')
            continue

        # Check overlap with previous chapter
        if prev_end is not None and start_f < prev_end:
            errors.append(f'{prefix}: chapter_map[{i}] overlaps with previous chapter')
        prev_end = end_f

        total_coverage += (end_f - start_f)

        # Check against source duration
        if source_duration is not None and finite(source_duration) and float(source_duration) > 0:
            dur = float(source_duration)
            if end_f > dur + 0.05:
                errors.append(f'{prefix}: chapter_map[{i}] exceeds source duration')

    # Coverage check against source duration
    if source_duration is not None and finite(source_duration) and float(source_duration) > 0:
        dur = float(source_duration)
        coverage_ratio = total_coverage / dur
        if coverage_ratio < 0.5:
            warnings.append(f'{prefix}: chapter_map covers only {coverage_ratio:.0%} of source duration')


def _validate_chapter_map(value,duration,errors,warnings,prefix):
    """Validate the actual chapter-map-v2 millisecond object contract."""
    if isinstance(value,list):
        _validate_legacy_chapters(value,duration,errors,warnings,prefix)
        warnings.append('Legacy embedded chapter list; event/control coverage is unavailable.')
        return
    if not isinstance(value,dict):
        errors.append(f'{prefix}: chapter_map must be an object'); return
    if value.get('status')=='invalid_duration': errors.append(f'{prefix}: invalid source-map duration')
    if not finite(duration) or not 0<duration<=_MAX_SECONDS:
        errors.append(f'{prefix}: source duration is invalid'); return
    limit=duration*1000
    spans={}; all_ids=set()
    for group,maximum in [('chapters',120),('event_windows',40),('control_windows',12)]:
        rows=value.get(group)
        if not isinstance(rows,list) or len(rows)>maximum or (group=='chapters' and not rows):
            errors.append(f'{prefix}: invalid {group} list'); continue
        spans[group]=[]; previous_end=0
        for row in rows:
            if not isinstance(row,dict): errors.append(f'{prefix}: invalid {group} row'); continue
            identifier=row.get('id') or row.get('chapter_id') or row.get('event_window_id') or row.get('control_window_id')
            if not isinstance(identifier,str) or not identifier or len(identifier)>200:
                errors.append(f'{prefix}: invalid {group} id')
            elif identifier in all_ids: errors.append(f'{prefix}: duplicate id {identifier}')
            else: all_ids.add(identifier)
            a,b=row.get('start_ms'),row.get('end_ms')
            if not finite(a) or not finite(b) or not 0<=a<b<=limit+1:
                errors.append(f'{prefix}: {group} interval is invalid or exceeds source duration'); continue
            spans[group].append((a,b))
            if group=='chapters':
                if a<previous_end-1: errors.append(f'{prefix}: chapters overlap or are unordered')
                if a>previous_end+1: errors.append(f'{prefix}: chapter coverage has a gap')
                previous_end=b
        if group=='chapters' and abs(previous_end-limit)>1:
            errors.append(f'{prefix}: chapters do not cover the source ending')
    if any(min(b,d)>max(a,c) for a,b in spans.get('control_windows',[]) for c,d in spans.get('event_windows',[])):
        errors.append(f'{prefix}: control windows overlap local events')


def assess(directory):
    directory = Path(directory).resolve()
    errors, warnings, clips = [], [], []
    report = {
        'schema_version': 1,
        'scope': 'cached_metadata_only',
        'job_dir': str(directory),
        'status': 'blocked',
        'errors': errors,
        'warnings': warnings,
        'clips': clips,
        'video_quality_verified': False,
        'render_started': False,
        'editorial_map_available': False,
    }
    try:
        ingest, score = stage(directory, 'ingest'), stage(directory, 'score')
        duration = (ingest.get('probe') or {}).get('duration_sec')
        if not finite(duration) or not 0 < duration <= _MAX_SECONDS:
            errors.append('Missing or invalid source duration.')
        if source_artifact(directory, ingest.get('media_path')) is None:
            errors.append('Source media is missing; restore it before rendering.')

        selected = score.get('clips')
        if not isinstance(selected, list) or not selected:
            errors.append('No scored source moments are available.')
            selected = []
        if len(selected)>1000: raise ValueError('Too many scored source moments')

        # --- Validate optional clipping_evidence ---
        evidence_path=directory/'clipping_evidence.json'
        clipping_evidence = stage(directory,'clipping_evidence') if evidence_path.exists() else score.get('clipping_evidence')
        if isinstance(clipping_evidence, dict):
            if 'chapter_map' in clipping_evidence:
                before=len(errors)
                _validate_chapter_map(clipping_evidence['chapter_map'], duration, errors, warnings, 'clipping_evidence')
                report['editorial_map_available']=len(errors)==before
            else: warnings.append('Source chapter map unavailable in legacy evidence; editorial mapping is not verified.')
        elif clipping_evidence is not None:
            errors.append('clipping_evidence must be an object when present')
        else: warnings.append('Source chapter map unavailable; legacy source metadata only.')

        candidates = stage(directory, 'candidates') if (directory / 'candidates.json').exists() else {}
        portfolio=candidates.get('portfolio',[])
        if not isinstance(portfolio,list) or len(portfolio)>1000: raise ValueError('Invalid bounded candidate portfolio')
        seed_by_id = {c.get('candidate_id'): c for c in portfolio if isinstance(c, dict)}
        for index, clip in enumerate(selected):
            if not isinstance(clip, dict):
                errors.append(f'Clip {index}: invalid record.')
                continue
            start, end = clip.get('start'), clip.get('end')
            valid = finite(start) and finite(end) and 0 <= start < end
            if not valid or (finite(duration) and end > duration + .05):
                errors.append(f'Clip {index}: source bounds are invalid.')
            seed = seed_by_id.get(clip.get('candidate_id'), clip)
            if (seed.get('completeness') or {}).get('context_present') is False:
                errors.append(f'Clip {index}: recorded required context is missing.')
            clips.append({
                'clip': index,
                'source_start': start if finite(start) else None,
                'source_end': end if finite(end) else None,
                'headline': clip.get('headline') if isinstance(clip.get('headline'), str) else None,
                'visual_review': [
                    'Opening is understandable',
                    'Setup and payoff survive',
                    'Names and numbers in captions are correct',
                    'Faces and captions do not overlap',
                    'Ending and audio joins sound natural',
                ],
            })

        rendered = stage(directory, 'render') if (directory / 'render.json').exists() else {}
        outputs = rendered.get('outputs') or []
        if not isinstance(outputs, list):
            raise ValueError('render outputs must be an array')
        if len(outputs)>1000: raise ValueError('Too many rendered outputs')
        rendered_indices = set()
        output_ids=set()
        for output in outputs:
            if not isinstance(output, dict):
                raise ValueError('render output must be an object')
            index = output.get('clip')
            if not isinstance(index,int) or isinstance(index,bool) or index<0 or index in output_ids:
                errors.append('Invalid or duplicate output clip index.')
            else: output_ids.add(index)
            source_index = output.get('source_clip_index', index)
            if not isinstance(source_index, int) or isinstance(source_index, bool) or not 0 <= source_index < len(selected):
                errors.append(f'Output {index}: source clip index is invalid.')
            else:
                rendered_indices.add(source_index)
            if project_artifact(directory, output.get('path'), preferred_directory='clips') is None:
                errors.append(f'Output {index}: rendered media is missing.')
            document = project_artifact(directory, output.get('edit_timeline'), preferred_directory='clips')
            if not document:
                warnings.append(f'Output {index}: saved cut mapping unavailable; transcript uses legacy continuous timing.')
                continue
            timeline = _read_json(document)
            if not isinstance(timeline,dict): raise ValueError('Saved timeline must be an object')
            unapplied = (timeline.get('caption_corrections') or {}).get('unapplied') or []
            if unapplied:
                warnings.append(f'Output {index}: {len(unapplied)} saved caption corrections did not match the selected source words; review the caption audit.')
            ranges = (timeline.get('edit_decisions') or {}).get('retained_ranges_ms')
            if not isinstance(ranges, list) or not ranges or len(ranges)>10000 or not all(isinstance(row, list) and len(row) == 2 and all(finite(v) for v in row) and 0 <= row[0] < row[1] for row in ranges):
                errors.append(f'Output {index}: invalid retained-range mapping.')
                continue
            total = sum(b - a for a, b in ranges)
            if any(ranges[i][0]<ranges[i-1][1] for i in range(1,len(ranges))):
                errors.append(f'Output {index}: retained ranges overlap or are unordered.')
            saved_duration = timeline.get('duration_ms')
            if not finite(saved_duration) or abs(total - saved_duration) > max(50, len(ranges)):
                errors.append(f'Output {index}: cut mapping and timeline duration disagree.')
            if finite(duration) and any(b > duration * 1000 + 50 for _, b in ranges):
                errors.append(f'Output {index}: saved cuts exceed source duration.')
            if finite(output.get('duration')) and abs(output['duration'] * 1000 - total) > 250:
                warnings.append(f'Output {index}: reported media duration differs from saved cuts; inspect before review.')
        if outputs and len(rendered_indices) < len(selected):
            warnings.append('Some selected moments have no rendered output yet.')
        report['status'] = 'blocked' if errors else 'ready_for_visual_review' if outputs and len(rendered_indices) == len(selected) else 'ready_for_vm_render'
        warnings.append('Metadata checks cannot establish editorial quality, caption accuracy, loudness or actual media decodability.')
    except (OSError, ValueError, TypeError, AttributeError, KeyError, OverflowError, RecursionError) as exc:
        errors.append(f'Metadata check could not complete: {type(exc).__name__}: {exc}')
        report['status'] = 'blocked'
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--job-dir', required=True, type=Path)
    args = parser.parse_args()
    report = assess(args.job_dir)
    print(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False))
    return 2 if report['errors'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
