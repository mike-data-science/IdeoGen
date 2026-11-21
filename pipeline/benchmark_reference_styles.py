"""Cached style projection + optional clearly labeled, non-production previews."""
from pathlib import Path
import argparse
import json
import subprocess
import time

from ideogen_pipeline.video_intelligence.style_learning import (
    style_registry, build_profiles, persist_styles, apply_style_timeline,
)
from ideogen_pipeline.video_intelligence.calibration import baseline_result
from ideogen_pipeline.video_intelligence.automated.assets import Assets
from ideogen_pipeline.dataset_factory.registry import sha256_file
from ideogen_pipeline.edit_timeline import resolve_timeline, save_timeline
from ideogen_pipeline.captions import ass
from ideogen_pipeline.edits.timeline import TimeRemap
from ideogen_pipeline.render import renderer, ffmpeg_bin

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'artifacts/reference_style_learning_v1'


def read(path): return json.loads(Path(path).read_text())
def write(name, value): (OUT/name).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+'\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--render-reviewed', action='store_true')
    parser.add_argument('--unvalidated-previews', action='store_true', help='Explicitly authorize artifact-only unreviewed previews; never enables normal CREATE')
    args = parser.parse_args(); OUT.mkdir(parents=True, exist_ok=True)
    reg = style_registry(); assets = Assets(reg); baselines = {b['reference_id']: b for b in reg.read('calibration_baselines')}
    immutable = {str(p): sha256_file(p) for p in reg.root.glob('*.jsonl') if not p.name.startswith('learned_style') and p.name != 'local_cache_index_v1.jsonl'}
    start = time.perf_counter()
    entries = [(b, baseline_result(reg, b)) for b in baselines.values()]
    profiles = build_profiles(entries, reg.read('observation_reviews'))
    projection_ms = (time.perf_counter()-start)*1000
    start = time.perf_counter(); templates = persist_styles(reg, profiles)
    template_ms = (time.perf_counter()-start)*1000
    write('style_profiles.json', profiles); write('learned_templates.json', templates)
    candidates = [t for t in templates if t['population'] == 'DoubleCoverage' and 'Insufficient' not in t['name']]
    runtime = {'profile_projection_ms': projection_ms, 'template_generation_and_persistence_ms': template_ms,
               'asr_calls': 0, 'analyzer_calls': 0, 'model_calls': 0, 'human_review_count': len(reg.read('observation_reviews')), 'examples': []}
    comparisons = []
    source_timeline = read(ROOT/'artifacts/editor_brain_v2_1/rendered/normal/edit_timeline_v1.json')
    source = source_timeline['tracks']['video'][0]['source']
    first = source_timeline['edit_decisions']['retained_ranges_ms'][0][0]/1000
    last = min(first+8, source_timeline['edit_decisions']['retained_ranges_ms'][0][1]/1000)
    ranges = [(first, last)]; remap = TimeRemap(ranges)
    segments = read(ROOT/'artifacts/editor_brain_v2_1/normal/source_asr.json')['data']['segments']
    source_words = [w for s in segments for w in s.get('words', [])]
    words = [ass.Word(w.get('word', w.get('text', '')), w['start'], w['end']) for w in remap.remap_words(source_words)]
    source_dir = Path(source['asset']).parent
    analysis = read(source_dir/'source_analysis.json').get('data', {}) if (source_dir/'source_analysis.json').is_file() else {}
    for i, template in enumerate(candidates[:2]):
        label = 'a' if i == 0 else 'b'; reference = baselines[template['source_references'][0]]
        ref_media = assets.path(reference['media'])
        allowed = args.unvalidated_previews or args.render_reviewed and template['execution_enabled']
        if not allowed:
            comparisons.append({'style': label, 'template_id': template['template_id'], 'reference_id': reference['reference_id'],
                                'status': 'NEEDS_HUMAN_REVIEW' if not template['execution_enabled'] else 'RENDER_NOT_REQUESTED'})
            continue
        reference_output = OUT/f'reference_style_{label}.mp4'
        subprocess.run([ffmpeg_bin.ffmpeg(), '-nostdin', '-v', 'error', '-y', '-i', str(ref_media), '-t', str(last-first), '-c', 'copy', str(reference_output)], check=True, timeout=60)
        config = {'layout': {'title_space': 'overlay'}, 'captions': {'enabled': True, 'preset_id': 'clean'},
                  'title_hook': {'enabled': True, 'mode': 'manual', 'manual_text': '300 million ARR in two months'},
                  'user_overrides': {}}
        start = time.perf_counter()
        tl = resolve_timeline(config=config, media_path=source['asset'], clip_start=first, clip_end=last, retained_ranges=ranges,
            words=words, events=[], trajectory={}, source_job_id=source_timeline['source_job_id'], generation_run_id=None,
            source_width=source['width'], source_height=source['height'])
        tl['render_profile'] = {'id': 'reference_style_preview_1080', 'width': 1080, 'height': 1920}
        tl['canvas'].update(width=1080, height=1920)
        timeline_ms = (time.perf_counter()-start)*1000; start = time.perf_counter()
        apply_style_timeline(tl, template, preview=not template['execution_enabled'], observations=analysis.get('raw_visual_observations') or ())
        framing_ms = (time.perf_counter()-start)*1000
        output = OUT/f'generated_style_{label}{"_unvalidated_preview" if not template["execution_enabled"] else ""}.mp4'
        save_timeline(tl, output.with_suffix('.edit_timeline_v1.json'))
        head = next(iter(tl['tracks']['headline']), None); caption = tl['tracks']['captions'][0]
        ass_path = output.with_suffix('.ass'); ass_path.write_text(ass.build_ass(words, [], style=caption['style'], preset_name='clean', headline=head))
        start = time.perf_counter(); renderer.render_timeline(tl, output, ass_path, ass.FONTS_DIR, timeout=600)
        render_ms = (time.perf_counter()-start)*1000
        validation = renderer.verify_output(output, last-first)
        video = tl['tracks']['video'][0]; media = template['preview_rules' if not template['execution_enabled'] else 'rules']['media']
        actual = {'x': video['viewport']['position']['x']-video['viewport']['width']/2, 'y': video['viewport']['position']['y']-video['viewport']['height']/2,
                  'width': video['viewport']['width'], 'height': video['viewport']['height']}
        expected = {'x': media['left'], 'y': media['top'], 'width': media['width'], 'height': media['height']}
        comparisons.append({'style': label, 'template_id': template['template_id'], 'reference_id': reference['reference_id'],
            'reference_video': str(reference_output.relative_to(ROOT)), 'generated_video': str(output.relative_to(ROOT)),
            'status': 'REVIEWED_STYLE' if template['execution_enabled'] else 'UNVALIDATED_PREVIEW_ONLY',
            'expected_media_bbox': expected, 'timeline_media_bbox': actual,
            'max_normalized_media_bbox_error': max(abs(expected[k]-actual[k]) for k in actual),
            'face_framing': video['camera']['meta'], 'headline_anchor': head['position'] if head else None,
            'caption_anchor': caption['style']['position'], 'render_validation': validation,
            'geometry_basis': 'compiled observational box vs canonical timeline; not image-level likeness or font accuracy'})
        runtime['examples'].append({'style': label, 'timeline_ms': timeline_ms, 'face_aware_framing_ms': framing_ms, 'render_ms': render_ms})
    write('geometry_comparison.json', comparisons); write('runtime.json', runtime)
    assert all(sha256_file(Path(path)) == value for path, value in immutable.items()), 'Existing canonical evidence changed'
    print(json.dumps({'profiles': len(profiles), 'eligible': sum(t['execution_enabled'] for t in templates), 'examples': comparisons, 'runtime': runtime}, indent=2))


if __name__ == '__main__': main()
