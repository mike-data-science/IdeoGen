import copy
import json
from pathlib import Path
from ideogen_pipeline import config, edit_timeline, generation_config
from ideogen_pipeline.render import renderer
from ideogen_pipeline.sound_design import build_sound_design_plan
from ideogen_pipeline.captions.ass import Word, build_ass
from ideogen_pipeline.creative_templates import TEMPLATES
from ideogen_pipeline.edits.timeline import TimeRemap

job_dir = Path('/data/.ideogen/jobs/20261029-195010-6cda2f')
diarize = json.loads((job_dir / 'diarize.json').read_text())['data']
segments = diarize['segments']
source_media = str(job_dir / 'media.mkv')
traj_data = json.loads((job_dir / 'trajectory_01.json').read_text())

# Set 1080x1920 vertical profile
renderer.OUT_W = 1080
renderer.OUT_H = 1920

# High-retention non-contiguous cuts matching Lacy gold cut (Best Chef)
retained_ranges = [
    (849.479, 852.500),
    (855.740, 857.800),
    (862.000, 869.600),
    (870.375, 878.120),
]

remap = TimeRemap(retained_ranges)
duration = remap.output_duration
print(f'Total output duration: {duration:.2f}s')

# Collect source words
raw_source_words = []
for seg in segments:
    for w in seg.get('words', []):
        st = float(w.get('start', 0))
        en = float(w.get('end', 0))
        if any(a <= st < b or a < en <= b for a, b in retained_ranges):
            raw_source_words.append({'word': w.get('word', ''), 'start': st, 'end': en, 'speaker': w.get('speaker', 0)})

remapped_dict_words = remap.remap_words(raw_source_words)
words_ass = [Word(w['word'], w['start'], w['end'], False) for w in remapped_dict_words]
print(f'Remapped words count: {len(words_ass)}')

# Remap camera trajectory with fixed crop box to prevent dimension stalls on CPU
fps = traj_data.get('fps', 25)
frames = traj_data['frames']
w0, h0 = frames[0][2], frames[0][3]
fixed_frames = [[f[0], f[1], w0, h0] for f in frames]
remapped_frames = remap.remap_trajectory(fixed_frames, fps, clip_start=849.479)
print(f'Remapped frames count: {len(remapped_frames)}')

# Build timeline document
cfg = generation_config.system_default_config()
tl = edit_timeline.resolve_timeline(
    config=cfg,
    media_path=source_media,
    clip_start=849.479,
    clip_end=878.120,
    retained_ranges=retained_ranges,
    words=words_ass,
    events=[],
    trajectory={'fps': fps, 'frames': remapped_frames},
    source_job_id=job_dir.name,
    generation_run_id='retention_test_run',
    candidate_id='candidate_best_chef',
    clip_plan={'hook_text': 'IS LACY THE BEST CHEF? 👨‍🍳', 'provenance': {'source': 'retention_bridge_v1'}},
    source_width=1920,
    source_height=1080,
)
# Full-bleed 9:16 vertical filling the screen (1:1 Dylan style)
tl['tracks']['video'][0]['viewport']['width'] = 1.0
tl['tracks']['video'][0]['viewport']['height'] = 1.0
tl['tracks']['video'][0]['viewport']['position'] = {'x': 0.5, 'y': 0.5}
tl['render_profile'] = {'id': 'hd_1080', 'width': 1080, 'height': 1920}
tl['canvas'].update(width=1080, height=1920)

# Apply 1:1 Dylan DNA template styling for the hook card
dylan_tmpl = copy.deepcopy(TEMPLATES['dylan_dna'])
hook_cfg = dylan_tmpl['hook']
hook_cfg['size'] = 62

headline_doc = {
    'id': 'hook_card_dylan',
    'text': 'IS LACY THE BEST CHEF? 👨‍🍳',
    'start_ms': 0,
    'end_ms': 3200,
    'scale': 1.0,
    'position': {'x': hook_cfg['x'], 'y': hook_cfg['y']},
    'style': {
        'font': hook_cfg['font'],
        'fill': hook_cfg['fill'],
        'background': '#FFFFFF',
        'template_hook': hook_cfg,
    }
}
tl['tracks']['headline'] = [headline_doc]

# Add sound design: tension riser at 0.0s - 3.0s
sfx_res = build_sound_design_plan(
    timeline=tl,
    words=words_ass,
    events=[],
    cache_dir=Path('/data/.ideogen/cache/sfx_v1'),
    retention_riser=True,
)
print('Scheduled SFX:', [s['kind'] for s in sfx_res['scheduled']])

# Build ASS subtitles with per-line rounded card & Dylan styling
ass_text = build_ass(
    words=words_ass,
    events=[],
    preset_name='hormozi',
    emoji_ok=True,
    headline=headline_doc,
)
out_dir = Path('/data/IDEOGEN/artifacts/rendered_test_clips')
out_dir.mkdir(parents=True, exist_ok=True)
ass_path = out_dir / 'lacy_best_chef.ass'
ass_path.write_text(ass_text)

# Render clip!
out_path = out_dir / 'lacy_best_chef_retention.mp4'
print('Rendering timeline to:', out_path)
renderer.render_timeline(tl, out_path, ass_path, None, timeout=180)
check = renderer.verify_output(out_path, duration)
print('Verification check:', check)
print('ALL DONE! Rendered successfully to:', out_path)
