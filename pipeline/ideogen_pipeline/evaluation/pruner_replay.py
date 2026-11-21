"""Interval removal diagnostics against v4/v5 fixtures. Unknown time is never truth."""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import math
from pathlib import Path

from ..file_hash import sha256_file

EXPOSURE = {'pruner': {'pruner_regexes'}, 'selection': {'selection_literals'},
            'headline': {'headline_templates'}}
ID_FIELDS = ('semantic_unit_ids', 'setup_context_unit_ids', 'payoff_reveal_unit_ids',
             'hook_basis_unit_ids', 'required_context_unit_ids')


def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def intervals(rows):
    result = []
    for row in rows:
        if (not isinstance(row, (list, tuple)) or len(row) != 2
                or not all(number(x) for x in row) or row[1] <= row[0]):
            raise ValueError(f'Invalid interval: {row!r}')
        result.append(list(map(float, row)))
    return result


def union(rows):
    out = []
    for a, b in sorted(intervals(rows)):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def length(rows):
    return sum(b-a for a, b in union(rows))


def inter(left, right):
    out = []
    for a, b in union(left):
        for c, d in union(right):
            if max(a, c) < min(b, d):
                out.append([max(a, c), min(b, d)])
    return union(out)


def minus(left, right):
    result = union(left)
    for c, d in union(right):
        next_result = []
        for a, b in result:
            if d <= a or c >= b:
                next_result.append([a, b])
            else:
                if a < c:
                    next_result.append([a, c])
                if d < b:
                    next_result.append([d, b])
        result = next_result
    return result


def boundary_bands(keep, remove, tol):
    if not number(tol) or tol < 0:
        raise ValueError('Tolerance must be finite and nonnegative')
    if tol == 0:
        return []
    return union([[x-tol, x+tol] for a, b in keep+remove for x in (a, b)])


def validate_truth(edit, tol):
    region = intervals([edit['scored_region_s']])
    raw_keep, raw_remove = intervals(edit['verified_keep_s']), intervals(edit['verified_remove_s'])
    keep, remove = inter(raw_keep, region), inter(raw_remove, region)
    if inter(keep, remove):
        raise ValueError('KEEP and REMOVE conflict')
    boundary_bands(keep, remove, tol)
    return region, keep, remove


def sha256_string(value):
    return isinstance(value, str) and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def replay_inputs(entry, expected_hash, equivalents=()):
    """Fail before invoking any pruner on invalid supplied replay inputs."""
    if not isinstance(entry, dict) or not sha256_string(expected_hash):
        raise ValueError('Missing expected source identity or replay entry')
    units, candidate, prov = entry.get('units'), entry.get('candidate'), entry.get('provenance')
    if not isinstance(units, list) or not units or not isinstance(candidate, dict) or not isinstance(prov, dict):
        raise ValueError('Nonempty units, candidate and provenance required')
    ids, previous = set(), -math.inf
    for unit in units:
        uid = unit.get('semantic_unit_id')
        if not isinstance(uid, str) or not uid or uid in ids:
            raise ValueError('Missing/duplicate unit ID')
        ids.add(uid)
        a, b = unit.get('start_ms'), unit.get('end_ms')
        if not number(a) or not number(b) or a < 0 or b <= a or a < previous:
            raise ValueError('Invalid/unordered unit times')
        if not isinstance(unit.get('transcript'), str):
            raise ValueError('Missing unit transcript')
        previous = a
    wanted = candidate.get('semantic_unit_ids')
    if not isinstance(wanted, list) or not wanted or len(set(wanted)) != len(wanted):
        raise ValueError('Candidate membership required and unique')
    for field in ID_FIELDS:
        refs = candidate.get(field, [])
        if not isinstance(refs, list) or any(not isinstance(i, str) or i not in ids for i in refs):
            raise ValueError(f'Invalid candidate references: {field}')
    for field in ('hook_unit_id',):
        if candidate.get(field) is not None and candidate[field] not in ids:
            raise ValueError(f'Invalid candidate reference: {field}')
    actual = prov.get('source_sha256')
    if not sha256_string(actual):
        raise ValueError('Invalid source SHA256')
    if actual != expected_hash:
        from .equivalent_media import evidence_passes
        accepted = False
        for copy in equivalents:
            v, review = copy.get('verification') or {}, copy.get('review') or {}
            if (copy.get('sha256') == actual == v.get('candidate_sha256')
                    and v.get('reference_sha256') == expected_hash and v.get('status') == 'equivalent'
                    and review.get('status') == 'approved' and review.get('reviewer') and review.get('date')
                    and evidence_passes(v)):
                accepted = True
        if not accepted or prov.get('source_time_basis') != 'reference':
            raise ValueError('Source mismatch: approved, hash-bound equivalence and reference time basis required')
    if candidate.get('source_sha256', actual) != actual:
        raise ValueError('Candidate and replay source identities disagree')
    for field in ('transcript_version', 'code_revision'):
        if not isinstance(prov.get(field), str) or not prov[field].strip():
            raise ValueError(f'Missing provenance: {field}')
    if not sha256_string(prov.get('code_content_hash')):
        raise ValueError('Code content SHA256 required, including dirty source changes')
    if not isinstance(prov.get('settings'), dict) or not prov['settings']:
        raise ValueError('Settings required')
    if prov.get('timing_quality') not in ('word_level_asr', 'forced_alignment'):
        raise ValueError('Word timing provenance required')
    return candidate, {u['semantic_unit_id']: u for u in units}


def predictions(rows):
    if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows):
        raise ValueError('Pruner output must be a list of removal dictionaries')
    return intervals([[r.get('source_start'), r.get('source_end')] for r in rows])


def review_blockers(edit, media_dir=None):
    errors = []
    hashes = (edit.get('alignment') or {}).get('edit_file_sha256')
    files = edit.get('edit_files')
    if (not isinstance(hashes, dict) or not hashes or not files
            or set(hashes) != set(files) or not all(sha256_string(h) for h in hashes.values())):
        return ['Alignment must bind every declared edited file to a valid SHA256']
    if media_dir is not None:
        root = Path(media_dir).resolve()
        for name, expected in hashes.items():
            path = (root / name).resolve()
            if not path.is_relative_to(root) or not path.is_file():
                errors.append('Edited file missing or outside media directory: ' + name)
            elif sha256_file(path) != expected:
                errors.append('Edited file hash mismatch: ' + name)
    return errors


def evaluate(prune, edit, fixtures, entry=None, component='pruner', *, smoke=False, media_dir=None):
    if component not in EXPOSURE:
        raise ValueError('Unsupported component')
    region, keep, remove = validate_truth(edit, fixtures['boundary_tolerance_s'])
    if entry is not None:
        source = fixtures.get('sources', {}).get(edit['source_group'], {})
        candidate, units = replay_inputs(entry, source.get('expected_source_sha256'), source.get('equivalent_media', []))
    else:
        if not smoke:
            raise ValueError('Production replay missing; synthetic inputs require explicit smoke=True')
        approx = edit.get('smoke_units_approx')
        if not approx:
            raise ValueError('No production replay or approximate smoke units supplied')
        units = {f'u{i}': dict(semantic_unit_id=f'u{i}', transcript=u['text'],
                    start_ms=u['source_start_s']*1000, end_ms=u['source_end_s']*1000,
                    primary_story_role='question' if u['text'].endswith('?') else 'other')
                 for i, u in enumerate(approx)}
        candidate = {'semantic_unit_ids': list(units)}
    pred = inter(predictions(prune(candidate, units)), region)
    band = boundary_bands(keep, remove, fixtures['boundary_tolerance_s'])
    verified = union(keep+remove)
    sk, sr = minus(keep, band), minus(remove, band)
    unknown, excluded = minus(region, verified), inter(verified, band)
    tp, fp, fn = length(inter(pred, sr)), length(inter(pred, sk)), length(minus(sr, pred))
    p = tp/(tp+fp) if tp+fp else None
    recall = tp/length(sr) if sr else None
    f1 = 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None
    rv, pieces = edit.get('review', {}), edit.get('piece_evidence', [])
    reviewed = (entry is not None and rv.get('status') == 'approved'
                and bool(rv.get('reviewer')) and bool(rv.get('date')) and bool(pieces)
                and all(p.get('review_status') == 'approved' for p in pieces))
    review_errors = review_blockers(edit, media_dir)
    reviewed = reviewed and not review_errors
    # Every edit sharing an original source inherits its development exposure.
    exposure = {x for e in fixtures['edits'] if e['source_group'] == edit['source_group']
                for x in e.get('exposure', [])}
    exposed = sorted(exposure & EXPOSURE[component])
    result = dict(id=edit['id'], replay_ready=entry is not None, pruner_called=True,
                  review_blockers=review_errors, edited_media_verified=bool(media_dir and not review_errors),
                  reviewed_evaluation=bool(reviewed),
                  generalization_evaluation=bool(reviewed and not exposed and edit.get('holdout_attested') is True),
                  exposure_for_component=exposed,
                  timing_quality=entry['provenance']['timing_quality'] if entry else 'approximate_proportional',
                  region_s=length(region), scored_keep_s=length(sk), scored_remove_s=length(sr),
                  unknown_s=length(unknown), boundary_excluded_s=length(excluded),
                  pred_s=length(pred), pred_in_unknown_s=length(inter(pred, unknown)),
                  pred_in_boundary_s=length(inter(pred, excluded)), tp_s=tp, false_removal_s=fp,
                  false_removal_rate=fp/length(sk) if sk else None,
                  intervals_fully_erased_by_tolerance=[x for x in keep+remove if not minus([x], band)])
    if sr:
        result.update(precision=p, recall=recall, f1=f1)
    uncertain = inter([[a, b] for a, b, *_ in edit.get('uncertain_sentence_regions_s', [])], region)
    uncertain = minus(uncertain, union(verified+band))
    result.update(uncertain_region_s=length(uncertain), uncertain_overlap_s=length(inter(pred, uncertain)))
    if not math.isclose(sum(result[k] for k in ('scored_keep_s', 'scored_remove_s', 'unknown_s', 'boundary_excluded_s')),
                        result['region_s'], abs_tol=1e-8):
        raise AssertionError('Evaluation time accounting failed')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixtures', required=True)
    parser.add_argument('--module', default='ideogen_pipeline.candidates.clip_plan:detect_smart_pruning')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--units')
    mode.add_argument('--smoke', action='store_true')
    parser.add_argument('--media-dir')
    parser.add_argument('--component', choices=sorted(EXPOSURE), default='pruner')
    parser.add_argument('--json', required=True)
    args = parser.parse_args()
    fx = json.loads(Path(args.fixtures).read_text())
    doc = json.loads(Path(args.units).read_text()) if args.units else {'edits': {}}
    module, function = args.module.split(':', 1)
    prune = getattr(importlib.import_module(module), function)
    out = []
    for edit in fx['edits']:
        entry = doc.get('edits', {}).get(edit['id'])
        if args.units and entry is None:
            raise ValueError(f'Missing supplied replay: {edit["id"]}')
        out.append(evaluate(prune, edit, fx, entry, args.component, smoke=args.smoke, media_dir=args.media_dir))
    Path(args.json).write_text(json.dumps({'fixture_sha256': hashlib.sha256(Path(args.fixtures).read_bytes()).hexdigest(),
                                         'component': args.component, 'results': out}, indent=2)+'\n')
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    main()
