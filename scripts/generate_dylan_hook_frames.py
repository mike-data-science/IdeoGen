import subprocess
import os
import re
from pathlib import Path
from PIL import Image, ImageFont
import numpy as np
import cv2

FONTS_DIR = Path('/data/IDEOGEN/pipeline/ideogen_pipeline/captions/fonts')
BRAIN_DIR = Path('/home/mike/.gemini/antigravity-cli/brain/4d39b2e5-80ba-4fea-b43d-ebe284587b2d')
SCRATCH_DIR = BRAIN_DIR / 'scratch'
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)

# Base background frame: let's extract a clean 1080x1920 background from dylan_gold_frame1.png
# (without Dylan's original hook, by taking the background or blurring/inpainting or using our clean test_bg.png)
bg_path = SCRATCH_DIR / 'test_dark_bg.png'
if not bg_path.exists():
    bg = Image.new('RGB', (1080, 1920), (24, 25, 30))
    bg.save(bg_path)

def build_dylan_hook_ass(
    lines_list,
    font_family='Inter',
    font_size=72,
    pad_x=22,
    pad_y=14,
    r=16,
    pos_y=300,
    accent_words=0,
    accent_color='#111111',
    fill_color='#111111'
):
    pil_size = round(font_size / 1.2258)
    font_file = FONTS_DIR / 'Inter-Bold.ttf'
    font = ImageFont.truetype(str(font_file), pil_size)
    
    k = 0.55228475
    c = (1.0 - k) * r # ~0.4477 * r
    
    num_lines = len(lines_list)
    cap_h = font_size * 0.72
    h_line = round(cap_h + 2 * pad_y) # 80px
    
    total_h = num_lines * h_line
    top_y = pos_y - total_h / 2
    
    dialogues = []
    line_metrics = []
    for line_str in lines_list:
        clean_text = ''.join(ch for ch in line_str if ord(ch) < 0x10000)
        emoji_count = len(line_str) - len(clean_text)
        base_len = font.getlength(clean_text)
        text_len = base_len + emoji_count * (font_size * 0.85)
        w_line = round(text_len + 2 * pad_x)
        line_metrics.append((w_line, text_len))
        
    for i, line_str in enumerate(lines_list):
        w_line, text_len = line_metrics[i]
        center_y = top_y + (i + 0.5) * h_line
        y_pill = center_y - h_line / 2
        x_pill = 540 - w_line / 2
        
        path = (
            f'm {r:.1f} 0 '
            f'l {w_line - r:.1f} 0 '
            f'b {w_line - c:.1f} 0 {w_line:.1f} {c:.1f} {w_line:.1f} {r:.1f} '
            f'l {w_line:.1f} {h_line - r:.1f} '
            f'b {w_line:.1f} {h_line - c:.1f} {w_line - c:.1f} {h_line:.1f} {w_line - r:.1f} {h_line:.1f} '
            f'l {r:.1f} {h_line:.1f} '
            f'b {c:.1f} {h_line:.1f} 0 {h_line - c:.1f} 0 {h_line - r:.1f} '
            f'l 0 {r:.1f} '
            f'b 0 {c:.1f} {c:.1f} 0 {r:.1f} 0'
        )
        dialogues.append(
            f'Dialogue: 1,0:00:00.00,0:00:05.00,Head,,0,0,0,'
            f'{{\\an7\\pos({x_pill:.1f},{y_pill:.1f})\\p1\\bord0\\shad0\\1c&HFFFFFF&}}{path}'
        )
        
        dialogues.append(
            f'Dialogue: 2,0:00:00.00,0:00:05.00,Head,,0,0,0,'
            f'{{\\an5\\pos(540,{center_y:.1f})\\bord0\\shad0\\1c&H111111&}}{line_str}'
        )
        
    ass_content = f'''[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Head,{font_family},{font_size},&H00111111&,&H00111111&,&H00000000&,&H00FFFFFF&,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Text
''' + '\n'.join(dialogues) + '\n'

    return ass_content

test_cases = [
    {
        "id": "case1_dylan_2lines",
        "title": "Case 1: Dylan Exact 2-Lines ('Ladies 99% Make This / Mistake')",
        "lines": ["Ladies 99% Make This", "Mistake"],
        "ref": BRAIN_DIR / "gold1_pill_crop.png"
    },
    {
        "id": "case2_inverted_2lines",
        "title": "Case 2: Inverted 2-Lines ('Do You Think You\\'re / A Different Animal?!')",
        "lines": ["Do You Think You're", "A Different Animal?!"],
        "ref": None
    },
    {
        "id": "case3_students_gov",
        "title": "Case 3: Students Question Their Government ('Students Question Their / Government')",
        "lines": ["Students Question Their", "Government"],
        "ref": None
    },
    {
        "id": "case4_single_line",
        "title": "Case 4: Single Line ('The Truth About Ryan Garcia')",
        "lines": ["The Truth About Ryan Garcia"],
        "ref": None
    },
    {
        "id": "case5_upcoming_fight",
        "title": "Case 5: Boxing Upcoming Fight ('Talk To Me About / This Upcoming Fight')",
        "lines": ["Talk To Me About", "This Upcoming Fight"],
        "ref": None
    }
]

print("Rendering test cases with FFmpeg and libass...")
results = []

for tc in test_cases:
    ass_str = build_dylan_hook_ass(tc["lines"], font_size=72, pad_x=22, pad_y=14, r=16, pos_y=300)
    ass_path = SCRATCH_DIR / f"{tc['id']}.ass"
    ass_path.write_text(ass_str)
    
    out_img = SCRATCH_DIR / f"{tc['id']}.png"
    cmd = [
        'ffmpeg', '-y', '-loop', '1', '-i', str(bg_path),
        '-vf', f'ass={ass_path}:fontsdir={FONTS_DIR}',
        '-vframes', '1', str(out_img)
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    # Analyze rendered pixels
    img = cv2.imread(str(out_img))
    # Hook region y: 180..420, x: 80..1000
    crop = img[180:420, 80:1000]
    crop_path = BRAIN_DIR / f"render_{tc['id']}_crop.png"
    cv2.imwrite(str(crop_path), crop)
    
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    white = gray > 240
    
    # Measure metrics for each line
    line_reports = []
    num_l = len(tc["lines"])
    h_line = 80
    top_y_crop = (300 - 180) - (num_l * h_line) / 2
    
    for l_idx, l_str in enumerate(tc["lines"]):
        mid_y = int(top_y_crop + (l_idx + 0.5) * h_line)
        row_white = np.where(gray[mid_y, :] > 200)[0]
        if len(row_white):
            p_l, p_r = row_white[0], row_white[-1]
            p_w = p_r - p_l + 1
            # Text inside pill
            sub = gray[mid_y-25:mid_y+25, p_l+2:p_r-1]
            dark = np.where(sub < 100)
            if len(dark[1]):
                txt_l = dark[1].min() + 2
                txt_r = dark[1].max() + 2
                txt_w = txt_r - txt_l + 1
                pad_l = txt_l
                pad_r = p_w - 1 - txt_r
            else:
                txt_w, pad_l, pad_r = 0, 0, 0
            line_reports.append({
                "line": l_str,
                "pill_w": p_w,
                "text_w": txt_w,
                "pad_l": pad_l,
                "pad_r": pad_r,
                "diff": pad_l - pad_r
            })
            
    # Check junction continuity if 2 lines
    junction_gap = False
    if num_l == 2:
        j_y = int(top_y_crop + h_line) # junction row
        # Check white pixels across middle 200px of junction
        j_slice = gray[j_y-2:j_y+3, 400:600]
        if np.any(j_slice < 200):
            junction_gap = True
            
    results.append({
        "tc": tc,
        "crop_path": crop_path,
        "line_reports": line_reports,
        "junction_gap": junction_gap
    })
    print(f"Rendered {tc['id']}: {len(line_reports)} lines measured.")

print("All cases rendered successfully!")
