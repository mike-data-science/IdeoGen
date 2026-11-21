import subprocess
import os
import json
from pathlib import Path
from PIL import Image, ImageFont
import numpy as np

OUTPUT_DIR = Path('/data/IDEOGEN/artifacts/canes_campaign')
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
SELECTS_DIR = Path('/data/IDEOGEN/media/campaigns/raising-canes/selects')
FONTS_DIR = Path('/data/IDEOGEN/pipeline/ideogen_pipeline/captions/fonts')
BRAIN_DIR = Path('/home/mike/.gemini/antigravity-cli/brain/4d39b2e5-80ba-4fea-b43d-ebe284587b2d')
SCRATCH_DIR = OUTPUT_DIR / 'scratch'
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)

def build_hook_and_captions_ass(
    hook_lines,
    captions,
    duration_s,
    hook_dur_s=3.4,
    font_size=72,
    pad_x=22,
    pad_y=14,
    r=16,
    pos_y=300
):
    pil_size = round(font_size / 1.2258)
    font_file = FONTS_DIR / 'Inter-Bold.ttf'
    font = ImageFont.truetype(str(font_file), pil_size)
    k = 0.55228475
    c = (1.0 - k) * r
    
    num_lines = len(hook_lines)
    cap_h = font_size * 0.72
    h_line = round(cap_h + 2 * pad_y) # 80px
    total_h = num_lines * h_line
    top_y = pos_y - total_h / 2
    
    dialogues = []
    line_metrics = []
    for line_str in hook_lines:
        clean_text = ''.join(ch for ch in line_str if ord(ch) < 0x10000)
        emoji_count = len(line_str) - len(clean_text)
        base_len = font.getlength(clean_text)
        text_len = base_len + emoji_count * (font_size * 0.85)
        w_line = round(text_len + 2 * pad_x)
        line_metrics.append((w_line, text_len))
        
    for i, line_str in enumerate(hook_lines):
        w_line, text_len = line_metrics[i]
        center_y = top_y + (i + 0.5) * h_line
        y_pill = center_y - h_line / 2
        x_pill = 540 - w_line / 2
        h_pill = h_line + (2 if i < num_lines - 1 else 0)
        
        path = (
            f'm {r:.1f} 0 '
            f'l {w_line - r:.1f} 0 '
            f'b {w_line - c:.1f} 0 {w_line:.1f} {c:.1f} {w_line:.1f} {r:.1f} '
            f'l {w_line:.1f} {h_pill - r:.1f} '
            f'b {w_line:.1f} {h_pill - c:.1f} {w_line - c:.1f} {h_pill:.1f} {w_line - r:.1f} {h_pill:.1f} '
            f'l {r:.1f} {h_pill:.1f} '
            f'b {c:.1f} {h_pill:.1f} 0 {h_pill - c:.1f} 0 {h_pill - r:.1f} '
            f'l 0 {r:.1f} '
            f'b 0 {c:.1f} {c:.1f} 0 {r:.1f} 0'
        )
        dialogues.append(
            f'Dialogue: 1,0:00:00.00,0:00:{hook_dur_s:05.2f},Head,,0,0,0,'
            f'{{\\an7\\pos({x_pill:.1f},{y_pill:.1f})\\p1\\bord0\\shad0\\1c&HFFFFFF&}}{path}'
        )
        dialogues.append(
            f'Dialogue: 2,0:00:00.00,0:00:{hook_dur_s:05.2f},Head,,0,0,0,'
            f'{{\\an5\\pos(540,{center_y:.1f})\\bord0\\shad0\\1c&H111111&}}{line_str}'
        )
        
    # Append dynamic captions
    for cap in captions:
        t0_m = int(cap['start'] // 60)
        t0_s = cap['start'] % 60
        t1_m = int(cap['end'] // 60)
        t1_s = cap['end'] % 60
        t0_str = f"0:{t0_m:02d}:{t0_s:05.2f}"
        t1_str = f"0:{t1_m:02d}:{t1_s:05.2f}"
        text = cap['text']
        dialogues.append(
            f'Dialogue: 3,{t0_str},{t1_str},Cap,,0,0,0,'
            f'{{\\an2\\pos(540,1520)\\bord4\\shad2\\1c&H00FFFFFF&}}{text}'
        )

    ass_content = f'''[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Head,Inter,72,&H00111111&,&H00111111&,&H00000000&,&H00FFFFFF&,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
Style: Cap,Montserrat Black,72,&H00FFFFFF&,&H00FFFFFF&,&H00000000&,&H80000000&,-1,0,0,0,100,100,0,0,1,4,2,2,0,0,240,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Text
''' + '\n'.join(dialogues) + '\n'
    return ass_content

def make_ken_burns_clip(img_path, duration, out_path, zoom_direction='in'):
    # Fast GPU/CPU Ken Burns motion
    if zoom_direction == 'in':
        zp = f"zoompan=z='min(zoom+0.0018,1.15)':d={int(duration*25)}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=25"
    else:
        zp = f"zoompan=z='if(lte(zoom,1.0),1.15,max(1.001,zoom-0.0018))':d={int(duration*25)}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=25"
        
    cmd = [
        'ffmpeg', '-y', '-loop', '1', '-i', str(img_path),
        '-vf', f'scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,{zp},fps=25,format=yuv420p',
        '-t', str(duration), '-r', '25', '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', str(out_path)
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

print("Helper functions ready.")

def render_video_1():
    print("\n--- Rendering Video 1 (Angle 1: 'Wait, How Heavy?!') ---")
    v_out = OUTPUT_DIR / 'canes_clip_01_wait_how_heavy.mp4'
    v_dir = SCRATCH_DIR / 'v1'
    v_dir.mkdir(parents=True, exist_ok=True)
    
    # 1. Audio slices
    # Slice A: IG 0.0 -> 7.8
    # Slice B: IG 25.0 -> 30.6
    # Slice C: Upload 75.6 -> 83.3
    subprocess.run(['ffmpeg', '-y', '-ss', '0.0', '-t', '7.8', '-i', '/data/IDEOGEN/media/campaigns/raising-canes/instagram_reel.mp4', '-vn', '-c:a', 'pcm_s16le', str(v_dir / 'a1.wav')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    subprocess.run(['ffmpeg', '-y', '-ss', '25.0', '-t', '5.6', '-i', '/data/IDEOGEN/media/campaigns/raising-canes/instagram_reel.mp4', '-vn', '-c:a', 'pcm_s16le', str(v_dir / 'a2.wav')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    subprocess.run(['ffmpeg', '-y', '-ss', '75.6', '-t', '7.7', '-i', '/data/IDEOGEN/media/campaigns/raising-canes/upload.mp4', '-vn', '-c:a', 'pcm_s16le', str(v_dir / 'a3.wav')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    
    # Concat audio
    with open(v_dir / 'audio_list.txt', 'w') as f:
        f.write(f"file '{v_dir}/a1.wav'\nfile '{v_dir}/a2.wav'\nfile '{v_dir}/a3.wav'\n")
    full_audio = v_dir / 'full_audio.wav'
    subprocess.run(['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', str(v_dir / 'audio_list.txt'), '-c:a', 'pcm_s16le', str(full_audio)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    
    # Total duration = 7.8 + 5.6 + 7.7 = 21.1s
    # 2. Visual clips
    # Clip 1: IG video 0.0 -> 4.0
    subprocess.run(['ffmpeg', '-y', '-ss', '0.0', '-t', '4.0', '-i', '/data/IDEOGEN/media/campaigns/raising-canes/instagram_reel.mp4', '-an', '-vf', 'scale=1080:1920,fps=25,format=yuv420p', '-r', '25', '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', str(v_dir / 'c1.mp4')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    # Clip 2: Photo 09 (Daytime scale 3,156 lbs) 3.8s
    make_ken_burns_clip(SELECTS_DIR / '09_WorldRecordHeaviestJackOLantern_RaisingCanes.jpeg', 3.8, v_dir / 'c2.mp4', 'in')
    # Clip 3: Photo 06 (Todd with Guinness certificate) 3.6s
    make_ken_burns_clip(SELECTS_DIR / '06_WorldRecordHeaviestJackOLantern_RaisingCanes.jpg', 3.6, v_dir / 'c3.mp4', 'out')
    # Clip 4: Photo 22 (Native vertical Todd certificate) 3.0s
    make_ken_burns_clip(SELECTS_DIR / '22_WorldRecordHeaviestJackOLantern_RaisingCanes.jpg', 3.0, v_dir / 'c4.mp4', 'in')
    # Clip 5: Upload.mp4 Todd talking 3.7s
    subprocess.run(['ffmpeg', '-y', '-ss', '75.6', '-t', '3.7', '-i', '/data/IDEOGEN/media/campaigns/raising-canes/upload.mp4', '-an', '-vf', 'crop=1215:2160:1312:0,scale=1080:1920,fps=25,format=yuv420p', '-r', '25', '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', str(v_dir / 'c5.mp4')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    # Clip 6: Photo 01 (Night glow 3,156 lb jack-o-lantern) 3.0s
    make_ken_burns_clip(SELECTS_DIR / '01_WorldRecordHeaviestJackOLantern_RaisingCanes.jpg', 3.0, v_dir / 'c6.mp4', 'in')
    
    # Concat video
    with open(v_dir / 'video_list.txt', 'w') as f:
        for i in range(1, 7):
            f.write(f"file '{v_dir}/c{i}.mp4'\n")
    raw_video = v_dir / 'raw_video.mp4'
    subprocess.run(['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', str(v_dir / 'video_list.txt'), '-c', 'copy', str(raw_video)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    
    # 3. Hook & Captions ASS
    captions = [
        {'start': 0.0, 'end': 3.5, 'text': 'We broke the world record!'},
        {'start': 3.5, 'end': 7.8, 'text': 'Heaviest jack-o\'-lantern at 3,156 pounds!'},
        {'start': 7.8, 'end': 11.5, 'text': 'Todd Graves and Raising Cane\'s!'},
        {'start': 11.5, 'end': 13.4, 'text': 'Chicken fingers! Officially Amazing!'},
        {'start': 13.4, 'end': 17.5, 'text': 'It\'s as legit as it gets, very special for us!'},
        {'start': 17.5, 'end': 21.1, 'text': 'So many kids are gonna be inspired!'}
    ]
    ass_content = build_hook_and_captions_ass(['Wait, How Heavy?! 🎃', '3,156-Pound Record! 🤯'], captions, 21.1, hook_dur_s=3.4)
    ass_path = v_dir / 'subs.ass'
    ass_path.write_text(ass_content)
    
    # Final mux with subtitles and audio loudnorm
    cmd = [
        'ffmpeg', '-y', '-i', str(raw_video), '-i', str(full_audio),
        '-vf', f"ass={ass_path}:fontsdir={FONTS_DIR}",
        '-c:v', 'libx264', '-preset', 'fast', '-crf', '18',
        '-c:a', 'aac', '-b:a', '192k',
        '-t', '21.1', str(v_out)
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    print(f"Video 1 rendered: {v_out.stat().st_size} bytes")

def render_video_2():
    print("\n--- Rendering Video 2 (Angle 2: 'Todd Made Halloween History') ---")
    v_out = OUTPUT_DIR / 'canes_clip_02_todd_halloween_history.mp4'
    v_dir = SCRATCH_DIR / 'v2'
    v_dir.mkdir(parents=True, exist_ok=True)
    
    # 1. Audio slices
    # Slice A: IG 25.0 -> 30.6 ("Todd Graves & Raising Cane's Chicken Fingers... Officially amazing!") (5.6s)
    # Slice B: IG 7.9 -> 14.0 ("Probably about 32 hours of carving between Saturday night and last night... 123 days he's grown this pumpkin") (6.1s)
    # Slice C: Upload 137.8 -> 146.5 ("It's all about dreaming right... thinking that way helped me start my business, and continue growing, like you dream and do") (8.7s)
    # Slice D: Upload 48.0 -> 54.5 ("3,156 pounds! It's a new Guinness World Records title, congratulations!") (6.5s)
    subprocess.run(['ffmpeg', '-y', '-ss', '25.0', '-t', '5.6', '-i', '/data/IDEOGEN/media/campaigns/raising-canes/instagram_reel.mp4', '-vn', '-c:a', 'pcm_s16le', str(v_dir / 'a1.wav')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    subprocess.run(['ffmpeg', '-y', '-ss', '7.9', '-t', '6.1', '-i', '/data/IDEOGEN/media/campaigns/raising-canes/instagram_reel.mp4', '-vn', '-c:a', 'pcm_s16le', str(v_dir / 'a2.wav')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    subprocess.run(['ffmpeg', '-y', '-ss', '137.8', '-t', '8.7', '-i', '/data/IDEOGEN/media/campaigns/raising-canes/upload.mp4', '-vn', '-c:a', 'pcm_s16le', str(v_dir / 'a3.wav')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    subprocess.run(['ffmpeg', '-y', '-ss', '48.0', '-t', '6.5', '-i', '/data/IDEOGEN/media/campaigns/raising-canes/upload.mp4', '-vn', '-c:a', 'pcm_s16le', str(v_dir / 'a4.wav')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    
    with open(v_dir / 'audio_list.txt', 'w') as f:
        f.write(f"file '{v_dir}/a1.wav'\nfile '{v_dir}/a2.wav'\nfile '{v_dir}/a3.wav'\nfile '{v_dir}/a4.wav'\n")
    full_audio = v_dir / 'full_audio.wav'
    subprocess.run(['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', str(v_dir / 'audio_list.txt'), '-c:a', 'pcm_s16le', str(full_audio)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    
    # Total duration = 5.6 + 6.1 + 8.7 + 6.5 = 26.9s
    # Visuals:
    # Clip 1: Photo 22 (Todd with certificate portrait) 4.0s
    make_ken_burns_clip(SELECTS_DIR / '22_WorldRecordHeaviestJackOLantern_RaisingCanes.jpg', 4.0, v_dir / 'c1.mp4', 'in')
    # Clip 2: Photo 08 (Todd carving action portrait) 3.5s
    make_ken_burns_clip(SELECTS_DIR / '08_WorldRecordHeaviestJackOLantern_RaisingCanes.jpg', 3.5, v_dir / 'c2.mp4', 'in')
    # Clip 3: Photo 11 (Todd carving details) 3.5s
    make_ken_burns_clip(SELECTS_DIR / '11_WorldRecordHeaviestJackOLantern_RaisingCanes.jpg', 3.5, v_dir / 'c3.mp4', 'out')
    # Clip 4: Upload.mp4 Todd talking (dreaming and starting business) 8.7s
    subprocess.run(['ffmpeg', '-y', '-ss', '137.8', '-t', '8.7', '-i', '/data/IDEOGEN/media/campaigns/raising-canes/upload.mp4', '-an', '-vf', 'crop=1215:2160:1312:0,scale=1080:1920,fps=25,format=yuv420p', '-r', '25', '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', str(v_dir / 'c4.mp4')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    # Clip 5: Photo 06 (Certificate award) 3.7s
    make_ken_burns_clip(SELECTS_DIR / '06_WorldRecordHeaviestJackOLantern_RaisingCanes.jpg', 3.7, v_dir / 'c5.mp4', 'in')
    # Clip 6: Photo 02 (Night glowing finished pumpkin) 3.5s
    make_ken_burns_clip(SELECTS_DIR / '02_WorldRecordHeaviestJackOLantern_RaisingCanes.jpg', 3.5, v_dir / 'c6.mp4', 'in')
    
    with open(v_dir / 'video_list.txt', 'w') as f:
        for i in range(1, 7):
            f.write(f"file '{v_dir}/c{i}.mp4'\n")
    raw_video = v_dir / 'raw_video.mp4'
    subprocess.run(['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', str(v_dir / 'video_list.txt'), '-c', 'copy', str(raw_video)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    
    captions = [
        {'start': 0.0, 'end': 3.5, 'text': 'Todd Graves & Raising Cane\'s!'},
        {'start': 3.5, 'end': 5.6, 'text': 'Chicken fingers! Officially Amazing!'},
        {'start': 5.6, 'end': 9.2, 'text': 'Todd helped carve the giant pumpkin!'},
        {'start': 9.2, 'end': 11.7, 'text': '32 hours of carving!'},
        {'start': 11.7, 'end': 16.5, 'text': 'Thinking that way helped me start my business!'},
        {'start': 16.5, 'end': 20.4, 'text': 'You dream and you do, that\'s the fun part!'},
        {'start': 20.4, 'end': 24.0, 'text': '3,156-pound Heaviest Jack-O\'-Lantern!'},
        {'start': 24.0, 'end': 26.9, 'text': 'A new world record title!'}
    ]
    ass_content = build_hook_and_captions_ass(['Todd Made History 🏆', '3,156 Lb World Record 🎃'], captions, 26.9, hook_dur_s=3.4)
    ass_path = v_dir / 'subs.ass'
    ass_path.write_text(ass_content)
    
    cmd = [
        'ffmpeg', '-y', '-i', str(raw_video), '-i', str(full_audio),
        '-vf', f"ass={ass_path}:fontsdir={FONTS_DIR}",
        '-c:v', 'libx264', '-preset', 'fast', '-crf', '18',
        '-c:a', 'aac', '-b:a', '192k',
        '-t', '26.9', str(v_out)
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    print(f"Video 2 rendered: {v_out.stat().st_size} bytes")

def render_video_3():
    print("\n--- Rendering Video 3 (Angle 3: 'Salem Has A New World Record') ---")
    v_out = OUTPUT_DIR / 'canes_clip_03_salem_world_record.mp4'
    v_dir = SCRATCH_DIR / 'v3'
    v_dir.mkdir(parents=True, exist_ok=True)
    
    # 1. Audio slices
    # Slice A: IG 58.9 -> 62.5 ("Right here in Salem for the 400th, we couldn't think of a better place to do this. This is the Halloween capital of the world!") (3.6s)
    # Slice B: Upload 44.0 -> 55.0 ("Todd and Raising Cane's, this jack-o'-lantern was 3,156 pounds! New title, congratulations!") (11.0s)
    # Slice C: Upload 78.8 -> 83.3 ("So many kids are gonna hear about this and be inspired and have fun with it. Thank you so much!") (4.5s)
    # Slice D: IG 71.5 -> 76.5 ("Halloween is cool, and so are pumpkins!") (5.0s)
    subprocess.run(['ffmpeg', '-y', '-ss', '58.9', '-t', '3.6', '-i', '/data/IDEOGEN/media/campaigns/raising-canes/instagram_reel.mp4', '-vn', '-c:a', 'pcm_s16le', str(v_dir / 'a1.wav')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    subprocess.run(['ffmpeg', '-y', '-ss', '44.0', '-t', '11.0', '-i', '/data/IDEOGEN/media/campaigns/raising-canes/upload.mp4', '-vn', '-c:a', 'pcm_s16le', str(v_dir / 'a2.wav')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    subprocess.run(['ffmpeg', '-y', '-ss', '78.8', '-t', '4.5', '-i', '/data/IDEOGEN/media/campaigns/raising-canes/upload.mp4', '-vn', '-c:a', 'pcm_s16le', str(v_dir / 'a3.wav')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    subprocess.run(['ffmpeg', '-y', '-ss', '71.5', '-t', '5.0', '-i', '/data/IDEOGEN/media/campaigns/raising-canes/instagram_reel.mp4', '-vn', '-c:a', 'pcm_s16le', str(v_dir / 'a4.wav')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    
    with open(v_dir / 'audio_list.txt', 'w') as f:
        f.write(f"file '{v_dir}/a1.wav'\nfile '{v_dir}/a2.wav'\nfile '{v_dir}/a3.wav'\nfile '{v_dir}/a4.wav'\n")
    full_audio = v_dir / 'full_audio.wav'
    subprocess.run(['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', str(v_dir / 'audio_list.txt'), '-c:a', 'pcm_s16le', str(full_audio)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    
    # Total duration = 3.6 + 11.0 + 4.5 + 5.0 = 24.1s
    # Visuals:
    # Clip 1: Photo 12 (Salem Common crowd & massive pumpkin) 4.0s
    make_ken_burns_clip(SELECTS_DIR / '12_WorldRecordHeaviestJackOLantern_RaisingCanes.jpg', 4.0, v_dir / 'c1.mp4', 'in')
    # Clip 2: Photo 10 (Daytime scale shot 3,156 lbs) 4.5s
    make_ken_burns_clip(SELECTS_DIR / '10_WorldRecordHeaviestJackOLantern_RaisingCanes.jpg', 4.5, v_dir / 'c2.mp4', 'out')
    # Clip 3: Photo 21 (Todd celebrating in Salem Common with certificate) 4.0s
    make_ken_burns_clip(SELECTS_DIR / '21_WorldRecordHeaviestJackOLantern_RaisingCanes.jpg', 4.0, v_dir / 'c3.mp4', 'in')
    # Clip 4: Photo 15 (Crowds & kids at Salem Common portrait) 4.0s
    make_ken_burns_clip(SELECTS_DIR / '15_WorldRecordHeaviestJackOLantern_RaisingCanes.jpg', 4.0, v_dir / 'c4.mp4', 'in')
    # Clip 5: Photo 05 (Epic glowing jack-o'-lantern night shot) 4.0s
    make_ken_burns_clip(SELECTS_DIR / '05_WorldRecordHeaviestJackOLantern_RaisingCanes.jpg', 4.0, v_dir / 'c5.mp4', 'in')
    # Clip 6: Photo 30 (Portrait glowing night shot) 3.6s
    make_ken_burns_clip(SELECTS_DIR / '30_WorldRecordHeaviestJackOLantern_RaisingCanes (1).jpg', 3.6, v_dir / 'c6.mp4', 'out')
    
    with open(v_dir / 'video_list.txt', 'w') as f:
        for i in range(1, 7):
            f.write(f"file '{v_dir}/c{i}.mp4'\n")
    raw_video = v_dir / 'raw_video.mp4'
    subprocess.run(['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', str(v_dir / 'video_list.txt'), '-c', 'copy', str(raw_video)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    
    captions = [
        {'start': 0.0, 'end': 3.6, 'text': 'Right here in Salem, Halloween capital of the world!'},
        {'start': 3.6, 'end': 8.5, 'text': 'Todd Graves and Raising Cane\'s!'},
        {'start': 8.5, 'end': 12.0, 'text': 'This jack-o\'-lantern was 3,156 pounds!'},
        {'start': 12.0, 'end': 14.6, 'text': 'A brand new world record title!'},
        {'start': 14.6, 'end': 19.1, 'text': 'Kids are gonna hear about this and be inspired!'},
        {'start': 19.1, 'end': 24.1, 'text': 'Halloween is cool, and so are giant pumpkins!'}
    ]
    ass_content = build_hook_and_captions_ass(['Salem\'s New World Record 🎃', '3,156-Pound Pumpkin 🔥'], captions, 24.1, hook_dur_s=3.4)
    ass_path = v_dir / 'subs.ass'
    ass_path.write_text(ass_content)
    
    cmd = [
        'ffmpeg', '-y', '-i', str(raw_video), '-i', str(full_audio),
        '-vf', f"ass={ass_path}:fontsdir={FONTS_DIR}",
        '-c:v', 'libx264', '-preset', 'fast', '-crf', '18',
        '-c:a', 'aac', '-b:a', '192k',
        '-t', '24.1', str(v_out)
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    print(f"Video 3 rendered: {v_out.stat().st_size} bytes")

render_video_1()
render_video_2()
render_video_3()
print("All 3 Campaign Videos Rendered Successfully!")
