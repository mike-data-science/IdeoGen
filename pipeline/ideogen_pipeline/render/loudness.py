"""Measure and normalize the final audio mix while copying the encoded video."""
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile

from . import ffmpeg_bin


def measure(path, target=-14., peak=-1.):
    process = subprocess.run([ffmpeg_bin.ffmpeg(), '-nostdin', '-hide_banner', '-i', str(path),
        '-map', '0:a:0', '-af', f'loudnorm=I={target}:TP={peak}:LRA=11:print_format=json',
        '-f', 'null', '-'], capture_output=True, text=True, timeout=120)
    matches = re.findall(r'\{\s*"input_i".*?\}', process.stderr, flags=re.S)
    if process.returncode or not matches:
        raise RuntimeError('Final audio loudness measurement failed: ' + process.stderr[-400:])
    return {k: float(v) for k, v in json.loads(matches[-1]).items() if k != 'normalization_type'}


def normalize_final_mix(path, target=-14., peak=-1.):
    if not math.isfinite(target) or not -70 <= target <= -5 or not math.isfinite(peak) or not -9 <= peak <= 0:
        raise ValueError('Invalid loudness target')
    path = Path(path)
    before = measure(path, target, peak)
    if not all(math.isfinite(before[k]) for k in ('input_i', 'input_tp', 'input_lra', 'input_thresh')):
        return {'status': 'unmeasurable_audio', 'before': {k:v if math.isfinite(v) else None for k,v in before.items()}, 'target_lufs': target}
    if abs(before['input_i'] - target) <= .3 and before['input_tp'] <= peak:
        return {'status': 'within_target', 'before': before, 'after': before, 'target_lufs': target, 'true_peak_db': peak}
    # Linear mode preserves dynamics when the measured peak allows it.
    lra = min(50., max(11., before['input_lra']))
    # AAC encoding can create intersample peaks. Meter the encoded result below.
    loudnorm = (f"loudnorm=I={target}:TP={max(-9., peak-1.)}:LRA={lra}:"
                f"measured_I={before['input_i']}:measured_TP={before['input_tp']}:"
                f"measured_LRA={before['input_lra']}:measured_thresh={before['input_thresh']}:"
                f"offset={before['target_offset']}:linear=true")
    with tempfile.TemporaryDirectory(prefix='loudness-', dir=path.parent) as directory:
        corrected = Path(directory) / path.name
        normalized = Path(directory) / 'normalized.wav'
        process = subprocess.run([ffmpeg_bin.ffmpeg(), '-nostdin', '-v', 'error', '-i', str(path),
            '-map', '0:a:0', '-af', loudnorm, '-c:a', 'pcm_f32le', '-ar', '48000', str(normalized)],
            capture_output=True, text=True, timeout=180)
        if process.returncode:
            raise RuntimeError('Final audio normalization failed: ' + process.stderr[-400:])
        gain_db = 0.
        limiter_peak = peak - .7
        for attempt in range(5):
            audio_filter = f'volume={gain_db:.4f}dB'
            if attempt >= 2:
                # Limit peaks after gain so a transient cannot force the whole mix below target.
                # Oversample before limiting and leave headroom for AAC overshoot.
                limit = 10 ** (limiter_peak / 20)
                audio_filter += (
                    f',aresample=192000,alimiter=limit={limit:.6f}:level=false:latency=true'
                    ',aresample=48000'
                )
            # Encode from the same PCM on every attempt.
            process = subprocess.run([ffmpeg_bin.ffmpeg(), '-nostdin', '-y', '-v', 'error',
                '-i', str(path), '-i', str(normalized), '-map', '0:v:0', '-map', '1:a:0',
                '-c:v', 'copy', '-af', audio_filter, '-c:a', 'aac', '-b:a', '192k',
                '-ar', '48000', '-movflags', '+faststart', str(corrected)],
                capture_output=True, text=True, timeout=180)
            if process.returncode:
                raise RuntimeError('Final audio encoding failed: ' + process.stderr[-400:])
            after = measure(corrected, target, peak)
            if not all(math.isfinite(after[k]) for k in ('input_i','input_tp')):
                raise RuntimeError('Final encoded audio is unmeasurable')
            if abs(after['input_i'] - target) <= .5 and after['input_tp'] <= peak + .2:
                break
            loudness_error = target - after['input_i']
            if attempt == 0:
                gain_db += min(loudness_error, peak - .1 - after['input_tp'])
            else:
                gain_db += loudness_error
                if attempt >= 2:
                    limiter_peak -= max(0., after['input_tp'] - (peak - .1))
        else:
            raise RuntimeError(f'Final audio missed loudness target: {after}')
        corrected.replace(path)
    return {'status': 'normalized_final_mix', 'before': before, 'after': after,
            'target_lufs': target, 'true_peak_db': peak, 'encoding_attempts': attempt + 1,
            'pcm_gain_correction_db': gain_db}
