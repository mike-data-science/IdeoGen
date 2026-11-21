"""Render immutable v2.1 artifacts without importing or invoking semantic inference.

Run: PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_rendered_edits.py
"""
import copy
import json
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from ideogen_pipeline import edit_timeline
from ideogen_pipeline.edit_receipt import audit_joins, build_receipt, sha256, verify_freeze
from ideogen_pipeline.generation_config import system_default_config
from ideogen_pipeline.render import ffmpeg_bin, renderer
from ideogen_pipeline.retention_edit_production import MicroSpeechCleanupStage, RetentionSafetyStage
from ideogen_pipeline.reverse_edit.preparation import file_fingerprint
from ideogen_pipeline.source_crop import centered_crop

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'artifacts/editor_brain_v2_1'
OUTPUT = INPUT / 'rendered'
JOB = Path('/data/ideogen/jobs/20261012-214402-57cfed')


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def pcm(media, start, duration):
    proc = subprocess.run([ffmpeg_bin.ffmpeg(), '-nostdin', '-v', 'error', '-ss', str(max(0, start)),
        '-i', str(media), '-t', str(duration), '-vn', '-ac', '1', '-ar', '48000',
        '-f', 'f32le', '-'], capture_output=True, check=True, timeout=90)
    return np.frombuffer(proc.stdout, dtype='<f4')


def waveform_evidence(media, rendered, spans):
    output_ms = 0
    result = []
    for left, right in zip(spans, spans[1:]):
        output_ms += left[1] - left[0]
        a = pcm(media, left[1] / 1000 - .08, .08)
        b = pcm(media, right[0] / 1000, .08)
        joined = pcm(rendered, output_ms / 1000 - .12, .24)
        center = round(.12 * 48000)
        rms = lambda x: float(np.sqrt(np.mean(x * x))) if len(x) else None
        level = rms(joined)
        step = float(abs(joined[center] - joined[center - 1])) if len(joined) > center else None
        neighborhood = joined[max(0, center - 960):center + 960]
        peak_step = float(np.max(np.abs(np.diff(neighborhood)))) if len(neighborhood) > 1 else None
        result.append({'left_rms': rms(a), 'right_rms': rms(b), 'window_ms': 80,
            'source_silence_basis': 'local RMS, not phoneme/VAD verification',
            'rendered_sample_step': step, 'rendered_local_rms': level,
            'peak_sample_step_40ms': peak_step,
            'sample_step_local_rms_ratio': peak_step / max(level, 1e-7) if peak_step is not None and level is not None else None,
            'sample_rate': 48000})
    return result


def protected_hashes():
    paths = list((ROOT / 'data/dataset_registry/ideogen_dataset').glob('*'))
    paths += list(JOB.glob('*.json'))
    paths += [ROOT / 'gold' / (n + 'v1') / 'source/source.mp4' for n in ('Anton', 'Boxer', 'Lacy')]
    paths += [JOB / 'media.mkv', INPUT / 'freeze_hashes.json']
    paths += [INPUT / n / 'source_asr.json' for n in ('anton', 'boxer', 'lacy', 'normal')]
    paths += list((ROOT / 'data/video_intelligence').glob('*'))
    return {str(p): sha256(p) for p in paths if p.is_file()}


def render_case(row, hashes):
    name = row['case']
    plan_dir = INPUT / name / 'plan'
    work = OUTPUT / name
    work.mkdir(parents=True, exist_ok=True)
    if name == 'normal':
        media = Path(read(JOB / 'ingest.json')['data']['media_path'])
        source_id = JOB.name
        source_binding_asr = JOB / 'diarize.json'
    else:
        signature = next((ROOT / 'gold' / (name.capitalize() + 'v1') / 'results/reverse_edit/signatures').glob('source*.json'))
        fingerprint = read(signature)['input_fingerprint']
        media = Path(fingerprint['media']['path'])
        assert file_fingerprint(media)['sample_sha256'] == fingerprint['media']['sample_sha256']
        source_id = signature.name.split('.source_signature')[0]
        source_binding_asr = Path(fingerprint['asr']['path'])
    asr = INPUT / name / 'source_asr.json'
    assert sha256(asr) == row['source_asr_sha256']
    segments = read(asr)['data']['segments']
    assert segments == read(source_binding_asr)['data']['segments'], 'Frozen ASR/source binding differs'
    plan = read(plan_dir / 'retention_edit_plan.json')
    variants = read(plan_dir / 'edit_variants_v2.json')['variants']
    critic = read(plan_dir / 'edit_critic_v1.json')
    analysis = read(plan_dir / 'semantic_edit_analysis_v2.json')
    assert plan['selected_variant'] == critic['selected_variant'] == row['critic_winner']
    frozen = next(v for v in row['variants'] if v['variant'] == row['critic_winner'])
    assert [[s['start_ms'], s['end_ms']] for s in plan['retained_spans']] == [[round(a * 1000), round(b * 1000)] for a, b in frozen['spans']]
    # Existing cleanup writes artifacts: bind only the execution copy to this directory.
    plan['artifact_path'] = str(work / 'winner_retention_edit_plan.json')
    guard = read(plan['guard_plan_path'])
    guard['generation_inputs']['source_asr'] = str(asr)
    write(work / 'frozen_guard_copy.json', guard)
    plan['guard_plan_path'] = str(work / 'frozen_guard_copy.json')
    config = system_default_config()
    config['captions']['enabled'] = False
    config['title_hook']['enabled'] = False
    config['layout'].update(frame_aspect_ratio='16:9', fit_mode='contain')
    config['user_overrides']['background'] = '#000000'
    prior = {'retention_edit_planner': {'candidates': [copy.deepcopy(plan)]}, 'diarize': {'segments': segments}}
    if name == 'normal':
        prior['events'] = read(JOB / 'events.json')['data']
        prior['source_analysis'] = read(JOB / 'source_analysis.json')['data']
    else:
        prior['clipping_evidence'] = {'story_semantics': {'semantic_units': []}}
    ctx = SimpleNamespace(prior=prior, job_dir=work, generation_config=config, emit=lambda *_: None)
    started = time.perf_counter()
    prior['micro_speech_cleanup'] = MicroSpeechCleanupStage().run(ctx)
    executed = RetentionSafetyStage().run(ctx)
    cleanup_ms = (time.perf_counter() - started) * 1000
    execution = executed['candidates'][0]
    plan = executed['retention_edit_plans'][0]
    spans = [[s['start_ms'], s['end_ms']] for s in execution['final_retained_ranges']]
    info = json.loads(subprocess.run([ffmpeg_bin.ffprobe(), '-v', 'error', '-show_streams', '-of', 'json', str(media)], capture_output=True, check=True, text=True).stdout)
    video = next(s for s in info['streams'] if s['codec_type'] == 'video')
    w, h = video['width'], video['height']
    # Explicit source crop bypasses the legacy portrait camera pre-scale.
    config['source_crop'] = centered_crop(w, h, 'free')
    raw = plan['raw_selected_candidate']
    timeline = edit_timeline.resolve_timeline(config=config, media_path=str(media), clip_start=raw['start'],
        clip_end=raw['end'], retained_ranges=[(a / 1000, b / 1000) for a, b in spans], words=[], events=[],
        trajectory={'fps': 25, 'frames': [[0, 0, w, h]], 'meta': {'method': 'full_source_no_presentation_effects'}},
        source_job_id=source_id, generation_run_id=None, candidate_id=raw['candidate_id'],
        source_width=w, source_height=h, executed_removals=execution['executed_removals'])
    timeline['render_profile'] = {'id': 'benchmark_minimal_1080', 'width': 1080, 'height': 1920}
    timeline_path = work / 'edit_timeline_v1.json'
    edit_timeline.save_timeline(timeline, timeline_path)
    destination = OUTPUT / (name + '.mp4')
    started = time.perf_counter()
    renderer.render_timeline(timeline, destination, None, None)
    render_ms = (time.perf_counter() - started) * 1000
    validation = renderer.verify_clipping_output(destination, timeline['duration_ms'] / 1000)
    waveforms = waveform_evidence(media, destination, spans)
    joins = audit_joins(spans, segments, waveforms=waveforms, crossfade_ms=20)
    for j in joins:
        subprocess.run([ffmpeg_bin.ffmpeg(), '-nostdin', '-v', 'error', '-y', '-ss', str(max(0, j['output_ms'] / 1000 - 2)),
            '-i', str(destination), '-t', '4', '-vn', '-acodec', 'pcm_s16le', str(work / (j['join_id'] + '.wav'))], check=True)
    artifact_hashes = {k: v for k, v in hashes.items() if k.startswith(name + '/') or k == 'frozen_winners.json'}
    artifact_hashes.update(source_media=sha256(media), source_asr=sha256(asr), rendered=sha256(destination), edit_timeline=sha256(timeline_path))
    receipt = build_receipt(source={'source_identity_id': None, 'source_artifact_id': source_id,
        'job_id': JOB.name if name == 'normal' else None, 'media_path': str(media),
        'identity_note': 'No verified canonical SourceIdentity in the saved benchmark inputs; no identity merge inferred'},
        analysis=analysis, variants=variants, critic=critic, plan=plan, execution=execution, timeline=timeline,
        joins=joins, render_validation=validation, artifact_hashes=artifact_hashes,
        runtime={'cleanup_ms': round(cleanup_ms, 3), 'render_ms': round(render_ms, 3), 'benchmark_semantic_calls': 0})
    write(work / 'edit_receipt_v1.json', receipt)
    write(work / 'render_validation.json', validation)
    cold = row['cold_semantic_measurement']
    bench = {'case': name, 'original_duration': row['original_duration_s'], 'winner_duration': frozen['duration_s'],
        'executed_duration': timeline['duration_ms'] / 1000, 'compression_ratio': frozen['duration_s'] / row['original_duration_s'],
        'semantic_model_calls': cold['http_model_calls'], 'semantic_model_ms': cold['model_wall_ms'],
        'benchmark_semantic_model_calls': 0, **{k: row['timing'][k] for k in ('variant_build_ms', 'safety_ms', 'critic_ms')},
        'internal_join_count': len(joins), 'clean_join_count': sum(j['classification'] in {'CLEAN', 'LIKELY_CLEAN'} for j in joins),
        'review_join_count': sum(j['classification'] == 'REVIEW' for j in joins),
        'rejected_join_count': sum(j['classification'] == 'REJECT' for j in joins),
        'render_ms': round(render_ms, 3), 'human_review_required': True, 'qa_status': receipt['qa']['publishability'],
        'rendered': str(destination), 'receipt': str(work / 'edit_receipt_v1.json'),
        'winner_exactly_executed': receipt['execution']['winner_exactly_executed']}
    print(json.dumps(bench), flush=True)
    return bench


def structural_comparison(rows):
    """Post-execution only; professional artifacts never participate in selection."""
    old_root = ROOT / 'artifacts/retention_edit_production_v1'
    gold_index = read(INPUT / 'gold_comparison.json')['cases']
    results = []
    for row in rows:
        name = row['case']
        current = read(OUTPUT / name / 'winner_retention_edit_plan.json')
        previous_path = old_root / ('normal_project/retention_edit_plan.json' if name == 'normal' else f'gold/{name}/plan/retention_edit_plan.json')
        previous = read(previous_path)
        if name == 'normal':
            previous = next(c for c in previous['candidates'] if c['candidate_id'] == current['candidate_id'])
        spans = lambda p: [[s['start_ms'], s['end_ms']] for s in p['retained_spans']]
        old_spans = spans(previous)
        original = row['original_duration']
        historical_duration = sum(b - a for a, b in old_spans) / 1000
        record = {'case': name, 'current_v2_1': {'duration_s': row['executed_duration'], 'retained_spans_ms': spans(current),
            'opening': current['transcripts']['hook_after'], 'internal_cuts': len(spans(current)) - 1,
            'payoff_preservation': current['critic']['per_dimension_evidence'][current['selected_variant']]['payoff_preservation'],
            'retained_fraction': row['compression_ratio']},
            'historical_source_only': {'artifact': str(previous_path.relative_to(ROOT)), 'duration_s': historical_duration,
                'retained_spans_ms': old_spans, 'opening_source_ms': old_spans[0][0], 'internal_cuts': len(old_spans) - 1,
                'payoff_preservation': 'Not independently verified by this benchmark', 'retained_fraction': historical_duration / original,
                'equivalent_input': name == 'normal',
                'warning': 'Different decision policy' if name == 'normal' else 'Prebuilt retained spans in historical input; not equivalent automatic planning'} }
        reference = next((r.get('closest_recorded_reference') for r in gold_index if r['case'] == name), None)
        if reference:
            professional = read(ROOT / reference['artifact'])
            aligned = [a for a in professional['alignment'] if a.get('source_start_ms') is not None and a.get('source_end_ms') is not None]
            runs = []
            for a in aligned:
                if runs and 0 <= a['source_start_ms'] - runs[-1][1] <= 300:
                    runs[-1][1] = max(runs[-1][1], a['source_end_ms'])
                else:
                    runs.append([a['source_start_ms'], a['source_end_ms']])
            record['professional_gold'] = {'artifact': reference['artifact'], 'duration_s': professional['short_duration_ms'] / 1000,
                'retained_source_spans_ms': runs, 'opening': professional.get('story', {}).get('hook', []),
                'inferred_internal_cuts': max(0, len(runs) - 1), 'payoff_evidence': professional.get('story', {}).get('payoff', []),
                'retained_fraction_relative_to_benchmark_window': professional['short_duration_ms'] / 1000 / original,
                'warning': 'Approximate/partial reverse alignment and different opening/window; not a like-for-like compression score',
                'limitations': professional.get('limitations', [])}
        else:
            record['professional_gold'] = {'status': 'NONE', 'reason': 'No matched professional reference for this normal story'}
        results.append(record)
    write(OUTPUT / 'structural_comparison.json', {'after_render': True, 'gold_influenced_winner': False, 'cases': results})


def main():
    manifest = read(INPUT / 'freeze_hashes.json')
    hashes = verify_freeze(INPUT, manifest)
    protected = protected_hashes()
    OUTPUT.mkdir(exist_ok=True)
    write(OUTPUT / 'protected_hashes_before.json', protected)
    rows = [render_case(row, hashes) for row in read(INPUT / 'frozen_winners.json')['cases']]
    verify_freeze(INPUT, manifest)
    after = protected_hashes()
    assert protected == after, 'Read-only input or Dataset changed'
    write(OUTPUT / 'data_safety_verification.json', {'unchanged': True, 'files_checked': len(protected), 'hashes': after})
    write(INPUT / 'benchmark.json', {'schema_version': 'rendered_edit_benchmark_v1', 'cases': rows,
        'semantic_timing_basis': 'Prior cold v2.1 measurement; benchmark makes zero semantic calls',
        'human_rating_basis': 'Unscored: actual human playback required'})
    structural_comparison(rows)


if __name__ == '__main__':
    main()
