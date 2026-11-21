import json
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from ideogen_pipeline.captions.ass import Word, build_ass
from ideogen_pipeline.captions.styles import preset_style

def create_apple_emoji_card(text: str, emoji_char: str, out_path: Path) -> tuple[int, int]:
    font_size = 40
    font = ImageFont.truetype('/data/IDEOGEN/pipeline/ideogen_pipeline/captions/fonts/Inter-Bold.ttf', font_size)
    emoji_font = ImageFont.truetype('/data/IDEOGEN/pipeline/ideogen_pipeline/captions/fonts/AppleColorEmoji.ttf', 48)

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
    card_r = card_h // 2

    img_w = card_w + 16
    img_h = card_h + 16
    card_img = Image.new('RGBA', (img_w, img_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(card_img)

    cx = 8
    cy = 8
    draw.rounded_rectangle([cx+1, cy+2, cx + card_w+1, cy + card_h+2], radius=card_r, fill=(0, 0, 0, 55))
    draw.rounded_rectangle([cx, cy, cx + card_w, cy + card_h], radius=card_r, fill=(255, 255, 255, 255))

    text_y = cy + (card_h - t_h) // 2 - t_bbox[1]
    draw.text((cx + pad_x, text_y), text, font=font, fill=(18, 18, 18, 255))

    emoji_x = cx + pad_x + t_w + gap
    emoji_y = cy + (card_h - target_h) // 2
    card_img.paste(e_img, (emoji_x, emoji_y), e_img)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    card_img.save(out_path)
    return img_w, img_h

def build_slowdown_base_video(job_dir: Path, out_path: Path) -> tuple[float, list[dict]]:
    source_media = str(job_dir / 'media.mkv')
    diarize = json.loads((job_dir / 'diarize.json').read_text())['data']
    segments = diarize['segments']

    # Narrative ranges:
    retained_ranges = [
        (849.479, 852.050),
        (855.740, 857.450),
        (858.600, 866.300),
        (868.870, 870.300),
        (873.850, 880.350),
        (885.000, 887.100),
    ]

    # Time remapping function:
    # 849.479 to 849.950: speed 0.75x (dur = 0.628s)
    # 849.950 to 850.340: speed 0.60x (dur = 0.650s)
    # 850.340: hold for 0.160s (dur = 0.160s)
    # Total hook declaration = 1.438s!
    # 850.340 to 852.050: speed 1.0x (dur = 1.710s)
    def remap_time(t):
        if 849.479 <= t < 849.950:
            return (t - 849.479) / 0.75
        elif 849.950 <= t <= 850.340:
            return ((849.950 - 849.479) / 0.75) + ((t - 849.950) / 0.60)
        elif 850.340 < t <= 852.050:
            hook_end = ((849.950 - 849.479) / 0.75) + ((850.340 - 849.950) / 0.60) + 0.160
            return hook_end + (t - 850.340)
        
        hook_total = ((849.950 - 849.479) / 0.75) + ((850.340 - 849.950) / 0.60) + 0.160 + (852.050 - 850.340)
        cur_out = hook_total
        for (st, en) in retained_ranges[1:]:
            if st <= t <= en:
                return cur_out + (t - st)
            cur_out += (en - st)
        return cur_out

    # Collect remapped words
    words = []
    for seg in segments:
        for w in seg.get('words', []):
            st = float(w['start'])
            en = float(w['end'])
            if any(a <= st < b or a < en <= b for a, b in retained_ranges):
                words.append({
                    'word': w['word'],
                    'start': remap_time(st),
                    'end': remap_time(en),
                    'speaker': w.get('speaker', 0)
                })

    # Prepare SFX asset exclusively from the Cinematic folder (NO HIT):
    # Using 'Cinematic - Whoosh Reverse.mp3' for smooth tension swell across the hook slow-down
    cinematic_dir = Path('/data/IDEOGEN/media/audio/sfx_user_pack/VideoEditingSFX - Free Pack/Cinematic')
    cinematic_sfx_wav = Path('/tmp/lacy_cinematic_whoosh_rev.wav')
    subprocess.run([
        'ffmpeg', '-y', '-v', 'error',
        '-ss', '0.0', '-t', '2.6',
        '-i', str(cinematic_dir / 'Cinematic - Whoosh Reverse.mp3'),
        '-filter_complex', '[0:a]volume=0.95,afade=t=in:st=0:d=0.15,afade=t=out:st=1.8:d=0.75,aresample=48000[a]',
        '-map', '[a]', str(cinematic_sfx_wav)
    ], check=True)

    # Build filter complex for all video and audio pieces:
    # Video 9:16 portrait crop centered: crop=607:1080:656:0,scale=1080:1920
    crop_scale = 'crop=607:1080:656:0,scale=1080:1920:flags=lanczos'

    # Filter parts:
    # Part 0a: 849.479 to 849.950 (0.471s) -> speed 0.75x (dur = 0.628s)
    # Part 0b: 849.950 to 850.340 (0.390s) -> speed 0.60x (dur = 0.650s)
    # Part 0c: hold 850.335 to 850.340 for 0.160s
    # Part 0d: 850.340 to 852.050 (1.710s) -> speed 1.0x
    fc = [
        f"[0:v]trim=start=849.479:end=849.950,setpts=1.3333*(PTS-STARTPTS),{crop_scale}[v0a];",
        f"[0:a]atrim=start=849.479:end=849.950,asetpts=PTS-STARTPTS,atempo=0.75[a0a];",
        f"[0:v]trim=start=849.950:end=850.340,setpts=1.6667*(PTS-STARTPTS),{crop_scale}[v0b];",
        f"[0:a]atrim=start=849.950:end=850.340,asetpts=PTS-STARTPTS,atempo=0.60[a0b];",
        f"[0:v]trim=start=850.335:end=850.340,setpts=32.0*(PTS-STARTPTS),{crop_scale}[v0hold];",
        f"aevalsrc=0:d=0.160:s=48000[a0hold];",
        f"[0:v]trim=start=850.340:end=852.050,setpts=PTS-STARTPTS,{crop_scale}[v0c];",
        f"[0:a]atrim=start=850.340:end=852.050,asetpts=PTS-STARTPTS[a0c];",
    ]

    v_concat_labels = ['[v0a]', '[v0b]', '[v0hold]', '[v0c]']
    a_concat_labels = ['[a0a]', '[a0b]', '[a0hold]', '[a0c]']

    for idx, (st, en) in enumerate(retained_ranges[1:], start=1):
        fc.append(f"[0:v]trim=start={st:.3f}:end={en:.3f},setpts=PTS-STARTPTS,{crop_scale}[v{idx}];")
        fc.append(f"[0:a]atrim=start={st:.3f}:end={en:.3f},asetpts=PTS-STARTPTS[a{idx}];")
        v_concat_labels.append(f"[v{idx}]")
        a_concat_labels.append(f"[a{idx}]")

    num_parts = len(v_concat_labels)
    fc.append(f"{''.join(v_concat_labels)}concat=n={num_parts}:v=1:a=0[v_speech];")
    fc.append(f"{''.join(a_concat_labels)}concat=n={num_parts}:v=0:a=1,aresample=48000[a_speech];")

    total_dur = remap_time(887.100)

    # Overlay Dylan Apple Color Emoji Card (0.0s to 3.5s)
    card_path = Path('/data/IDEOGEN/artifacts/dylan_apple_card.png')
    create_apple_emoji_card('He went 12 for 12 in a food challenge', '👨‍🍳', card_path)

    # Mixing SFX exclusively from Cinematic (NO HIT):
    # 1: card PNG
    # 2: cinematic_sfx_wav (Cinematic - Whoosh Reverse) (delay=0)
    fc.append(f"[v_speech][1:v]overlay=x=(W-w)/2:y=H*0.14:enable='between(t,0,3.5)'[v_card];")
    fc.append(f"[2:a]volume=0.95,adelay=0|0,apad=whole_dur={total_dur:.2f}[sfx_cinematic];")
    fc.append(f"[a_speech][sfx_cinematic]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.92:attack=5:release=50[a_mixed];")

    # Render base video
    cmd = [
        'ffmpeg', '-y', '-v', 'error',
        '-i', source_media,
        '-i', str(card_path),
        '-i', str(cinematic_sfx_wav),
        '-filter_complex', ''.join(fc),
        '-map', '[v_card]',
        '-map', '[a_mixed]',
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '19',
        '-c:a', 'aac', '-b:a', '192k',
        str(out_path)
    ]
    print('Rendering base video with cinematic slow-down hook...')
    subprocess.run(cmd, check=True)
    return total_dur, words

def main():
    job_dir = Path('/data/.ideogen/jobs/20261029-195010-6cda2f')
    temp_base = Path('/tmp/lacy_cinematic_base.mp4')
    total_dur, words_list = build_slowdown_base_video(job_dir, temp_base)
    print(f'Base video rendered: {total_dur:.2f}s, words: {len(words_list)}')

    # Generate ASS captions
    words_ass = [Word(w['word'], w['start'], w['end'], False) for w in words_list]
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

    ass_path = Path('/data/IDEOGEN/artifacts/lacy_cinematic.ass')
    ass_text = build_ass(
        words=words_ass,
        events=[],
        preset_name='clean',
        style=clean_style,
        primary_color='white',
    )
    ass_path.write_text(ass_text)

    # Burn captions into final mp4
    out_final = Path('/data/ideagen/lacy_best_chef_retention.mp4')
    out_final.parent.mkdir(parents=True, exist_ok=True)

    print('Burning clean white Inter captions onto final video...')
    fonts_dir = '/data/IDEOGEN/pipeline/ideogen_pipeline/captions/fonts'
    cmd_sub = [
        'ffmpeg', '-y', '-v', 'error',
        '-i', str(temp_base),
        '-vf', f"subtitles={ass_path}:fontsdir={fonts_dir}",
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '19',
        '-c:a', 'copy',
        str(out_final)
    ]
    subprocess.run(cmd_sub, check=True)
    print(f'Successfully rendered to {out_final} ({out_final.stat().st_size / 1024 / 1024:.2f} MB)!')

if __name__ == '__main__':
    main()
