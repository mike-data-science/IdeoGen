import copy
import json
import os
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from ideogen_pipeline import config, edit_timeline, generation_config
from ideogen_pipeline.render import renderer
from ideogen_pipeline.captions.ass import Word, build_ass
from ideogen_pipeline.creative_templates import TEMPLATES
from ideogen_pipeline.edits.timeline import TimeRemap
from ideogen_pipeline.sound_design import build_sound_design_plan

def create_apple_emoji_card(text: str, emoji_char: str, out_path: Path) -> tuple[int, int]:
    font_size = 40
    font = ImageFont.truetype('/data/IDEOGEN/pipeline/ideogen_pipeline/captions/fonts/Inter-Bold.ttf', font_size)
    emoji_font = ImageFont.truetype('/data/IDEOGEN/pipeline/ideogen_pipeline/captions/fonts/AppleColorEmoji.ttf', 48)

    # Render emoji to image
    e_img = Image.new('RGBA', (80, 80), (0, 0, 0, 0))
    e_draw = ImageDraw.Draw(e_img)
    e_draw.text((10, 10), emoji_char, font=emoji_font, embedded_color=True)
    bbox = e_img.getbbox()
    if bbox:
        e_img = e_img.crop(bbox)

    target_h = 36
    scale = target_h / max(1, e_img.height)
    target_w = int(e_img.width * scale)
    e_img = e_img.resize((target_w, target_h), Image.Resampling.LANCZOS)

    dummy = Image.new('RGBA', (1, 1), (0, 0, 0, 0))
    d = ImageDraw.Draw(dummy)
    t_bbox = d.textbbox((0, 0), text, font=font)
    t_w = t_bbox[2] - t_bbox[0]
    t_h = t_bbox[3] - t_bbox[1]

    gap = 12
    pad_x = 22
    pad_y = 10

    card_w = t_w + gap + target_w + 2 * pad_x
    card_h = max(t_h, target_h) + 2 * pad_y
    card_r = card_h // 2  # Clean rounded pill

    img_w = card_w + 16
    img_h = card_h + 16
    card_img = Image.new('RGBA', (img_w, img_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(card_img)

    cx = 8
    cy = 8
    # Subtle drop shadow
    draw.rounded_rectangle([cx+1, cy+2, cx + card_w+1, cy + card_h+2], radius=card_r, fill=(0, 0, 0, 55))
    # Crisp white card body
    draw.rounded_rectangle([cx, cy, cx + card_w, cy + card_h], radius=card_r, fill=(255, 255, 255, 255))

    # Text in dark charcoal
    text_y = cy + (card_h - t_h) // 2 - t_bbox[1]
    draw.text((cx + pad_x, text_y), text, font=font, fill=(18, 18, 18, 255))

    # Apple Color Emoji
    emoji_x = cx + pad_x + t_w + gap
    emoji_y = cy + (card_h - target_h) // 2
    card_img.paste(e_img, (emoji_x, emoji_y), e_img)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    card_img.save(out_path)
    return img_w, img_h

def main():
    job_dir = Path('/data/.ideogen/jobs/20261029-195010-6cda2f')
    diarize = json.loads((job_dir / 'diarize.json').read_text())['data']
    segments = diarize['segments']
    source_media = str(job_dir / 'media.mkv')
    traj_data = json.loads((job_dir / 'trajectory_01.json').read_text())

    renderer.OUT_W = 1080
    renderer.OUT_H = 1920

    # Exact narrative cuts: single clean delivery of each line with zero repetitions
    retained_ranges = [
        (849.479, 852.050),  # "I might be the best chef. Everything I've ever made turns out good."
        (855.740, 857.450),  # "I'm like an expertise when it comes to food."
        (858.600, 866.300),  # "I just did a restaurant blind ranking video where we had 12 of the most popular meals from 12 of the most popular restaurants."
        (868.870, 870.300),  # "I went 12 for 12. You did what?"
        (873.850, 880.350),  # "I had a blindfold on and the meal would be put in front of me and I could feel it and eat it or smell it and I just had to say what meal it was and from where."
        (885.000, 887.100),  # Interlocutor reaction & humor coda: "That's slightly concerning." -> "Yeah."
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

    # Remap camera trajectory
    fps = traj_data.get('fps', 25)
    frames = traj_data['frames']
    w0, h0 = frames[0][2], frames[0][3]
    fixed_frames = [[f[0], f[1], w0, h0] for f in frames]
    remapped_frames = remap.remap_trajectory(fixed_frames, fps, clip_start=849.479)

    # Render pixel-perfect Apple Color Emoji card
    card_path = Path('/data/IDEOGEN/artifacts/dylan_apple_card.png')
    card_w, card_h = create_apple_emoji_card('He went 12 for 12 in a food challenge', '👨‍🍳', card_path)

    cfg = generation_config.system_default_config()
    tl = edit_timeline.resolve_timeline(
        config=cfg,
        media_path=source_media,
        clip_start=849.479,
        clip_end=887.100,
        retained_ranges=retained_ranges,
        words=words_ass,
        events=[],
        trajectory={'fps': fps, 'frames': remapped_frames},
        source_job_id=job_dir.name,
        generation_run_id='retention_v2_run',
        candidate_id='candidate_best_chef_v2',
        clip_plan={'provenance': {'source': 'retention_bridge_v1'}},
        source_width=1920,
        source_height=1080,
    )

    tl['tracks']['video'][0]['viewport']['width'] = 1.0
    tl['tracks']['video'][0]['viewport']['height'] = 1.0
    tl['tracks']['video'][0]['viewport']['position'] = {'x': 0.5, 'y': 0.5}
    tl['render_profile'] = {'id': 'hd_1080', 'width': 1080, 'height': 1920}
    tl['canvas'].update(width=1080, height=1920)

    # Overlay: Dylan style Apple Color Emoji pill card (0.0s to 3.4s)
    tl['tracks']['overlay'] = [{
        'id': 'dylan_hook_card',
        'asset': str(card_path),
        'start_ms': 0,
        'end_ms': 3400,
        'position': {'x': 0.5, 'y': 0.16},
        'width_fraction': float(card_w) / 1080.0,
        'opacity': 1.0,
        'pre_framed': True,
        'animation': 'pop',
    }]

    # Real cinematic riser sound design: builds whoosh tension 0.0s - 2.8s, followed by punch impact
    sfx_res = build_sound_design_plan(
        timeline=tl,
        words=words_ass,
        events=[],
        cache_dir=Path('/data/.ideogen/cache/sfx_v1'),
        retention_riser=True,
    )
    print('Scheduled SFX:', [s['kind'] for s in sfx_res['scheduled']])

    from ideogen_pipeline.captions.styles import preset_style

    clean_style = preset_style('clean')
    clean_style['font'] = 'Inter'
    clean_style['font_family'] = 'Inter'
    clean_style['font_weight'] = 800
    clean_style['size'] = 66
    clean_style['font_size'] = 66
    clean_style['base_color'] = '#ffffff'
    clean_style['active_color'] = '#ffffff'
    clean_style['emphasis_color'] = '#ffffff'
    clean_style['stroke_color'] = '#000000'
    clean_style['stroke_width'] = 2.8
    clean_style['shadow'] = 2
    clean_style['uppercase'] = True
    clean_style['display_mode'] = 'phrase'
    clean_style['words_per_phrase'] = 2
    clean_style['words_per_group'] = 2
    clean_style['max_characters'] = 20
    clean_style['animation_style'] = 'chunk_pop'
    clean_style['style_schema_version'] = 2
    clean_style['letter_spacing'] = 0
    clean_style['position'] = {'x': 0.5, 'y': 0.76}

    ass_path = Path('/data/IDEOGEN/artifacts/lacy_v2.ass')
    ass_text = build_ass(
        words=words_ass,
        events=[],
        preset_name='clean',
        style=clean_style,
        primary_color='white',
    )
    ass_path.write_text(ass_text)

    out_mp4 = Path('/data/ideagen/lacy_best_chef_retention.mp4')
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    print('Rendering updated clip with real cinematic riser, Apple Color Emoji card, and clipping white Inter-Bold captions...')
    renderer.render_timeline(
        timeline=tl,
        out_path=out_mp4,
        ass_path=ass_path,
        fonts_dir=Path('/data/IDEOGEN/pipeline/ideogen_pipeline/captions/fonts'),
        timeout=180,
    )
    print(f'Rendered successfully to {out_mp4} ({out_mp4.stat().st_size / 1024 / 1024:.2f} MB)!')

if __name__ == '__main__':
    main()
