"""Sampled audio-timeline evidence; every pass remains pending human review.

Six anchors cannot prove identical content between anchors or visual equivalence.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from scipy.signal import fftconvolve

from ..file_hash import sha256_file

SR = 8000
CRITERIA = dict(duration_diff_s=.25, min_ncc=.5, max_abs_offset_s=.05, max_drift_s=.03)


def anchors(ref, candidate, *, win_s=8., search_s=6., n=6):
    width, search = round(win_s * SR), round(search_s * SR)
    if width <= 0 or n < 2 or len(ref) < width or search < 0:
        raise ValueError('Insufficient reference audio or invalid anchor settings')
    result = []
    for frac in np.linspace(.05, .95, n):
        t = int(frac * (len(ref) - width))
        window = np.asarray(ref[t:t+width], dtype=np.float64)
        window -= window.mean()
        energy = np.dot(window, window)
        lo, hi = max(0, t-search), t+width+search
        segment = np.asarray(candidate[lo:hi], dtype=np.float64)
        if energy / width < 1e-8 or len(segment) < width:
            result.append(dict(t_ref_s=t/SR, offset_s=None, ncc=0., note='silent or insufficient audio'))
            continue
        corr = fftconvolve(segment, window[::-1], mode='valid')
        squares = np.r_[0., np.cumsum(segment**2)]
        sums = np.r_[0., np.cumsum(segment)]
        local_energy = np.maximum(0., squares[width:] - squares[:-width]
                                  - (sums[width:] - sums[:-width])**2 / width)
        denom = np.sqrt(local_energy * energy)
        ncc = np.divide(corr, denom, out=np.zeros_like(corr), where=denom > 1e-9)
        i = int(np.argmax(ncc))
        result.append(dict(t_ref_s=t/SR, offset_s=(lo+i-t)/SR,
                           ncc=float(np.clip(ncc[i], -1., 1.))))
    return result


def evidence_passes(value):
    """Recompute gates from unrounded measurements; do not trust a status label."""
    try:
        rows = value['anchors']
        offsets = [r['offset_s'] for r in rows]
        finite = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and np.isfinite(x)
        durations = [value['reference_duration_s'], value['candidate_duration_s']]
        return bool(len(rows) >= 6 and all(finite(d) and d > 0 for d in durations)
                    and abs(durations[0]-durations[1]) <= CRITERIA['duration_diff_s']
                    and all(finite(o) and abs(o) <= CRITERIA['max_abs_offset_s'] for o in offsets)
                    and max(offsets)-min(offsets) <= CRITERIA['max_drift_s']
                    and all(finite(r['ncc']) and CRITERIA['min_ncc'] <= r['ncc'] <= 1 for r in rows))
    except (KeyError, TypeError, ValueError):
        return False


def verify(reference, candidate):
    before = [sha256_file(reference), sha256_file(candidate)]
    with tempfile.TemporaryDirectory(prefix='ideogen-equivalence-') as temp:
        signals = []
        for i, path in enumerate([reference, candidate]):
            dest = Path(temp) / f'{i}.f32'
            subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(path), '-map', '0:a:0',
                            '-vn', '-ac', '1', '-ar', str(SR), '-f', 'f32le', str(dest)],
                           check=True, capture_output=True, timeout=600)
            if not dest.stat().st_size:
                raise ValueError('Empty decoded audio')
            signals.append(np.memmap(dest, dtype=np.float32, mode='r'))
        ref, cand = signals
        result = dict(reference_sha256=before[0], candidate_sha256=before[1],
                      reference_duration_s=len(ref)/SR, candidate_duration_s=len(cand)/SR,
                      anchors=anchors(ref, cand), criteria=CRITERIA.copy(),
                      assurance='sampled_audio_only',
                      review=dict(status='pending', reviewer=None, date=None))
        del ref, cand, signals
    if before != [sha256_file(reference), sha256_file(candidate)]:
        raise ValueError('Input media changed during verification')
    offsets = [r['offset_s'] for r in result['anchors'] if r['offset_s'] is not None]
    result.update(max_abs_offset_s=max(map(abs, offsets)) if offsets else None,
                  drift_s=max(offsets)-min(offsets) if offsets else None,
                  status='equivalent' if evidence_passes(result) else 'not_equivalent')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--json', required=True, type=Path)
    args = parser.parse_args()
    result = verify(args.reference, args.candidate)
    args.json.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'equivalent' else 1


if __name__ == '__main__':
    raise SystemExit(main())
