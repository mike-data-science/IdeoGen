"""Renderer-neutral caption presets, font metrics and shared safe placement."""
from __future__ import annotations

import copy
import json
import subprocess
from functools import lru_cache
from pathlib import Path

STYLES = json.loads(Path(__file__).with_name('styles_v2.json').read_text())
DEFAULT_CAPTION_PRESET = STYLES['default_preset']
STYLE_PRESETS = {s['caption_preset_id']: s for s in STYLES['presets']}
FONTS_DIR = Path(__file__).with_name('fonts')
FONT_FILES = {s['font_family']: s['font_file'] for s in STYLES['presets']}
FONT_FILES['Montserrat'] = 'Montserrat-Black.ttf'
FONT_FILES = {s['font_family']: s['font_file'] for s in STYLES['presets']}
FONT_FILES.update({
    'Inter': 'Inter-Bold.ttf',
    'Inter-Bold': 'Inter-Bold.ttf',
    'InterBold': 'Inter-Bold.ttf',
    'Sport Sans': 'Inter-Bold.ttf',
    'Sportsans': 'Inter-Bold.ttf',
    'ZY Modern': 'Inter-Bold.ttf',
    'ZY Elegant': 'Inter-Bold.ttf',
    'ZY Palette': 'Inter-Bold.ttf',
    'Montserrat': 'Montserrat-Black.ttf',
    'Montserrat Black': 'Montserrat-Black.ttf',
    'Montserrat-Black': 'Montserrat-Black.ttf',
    'MontserratBlack': 'Montserrat-Black.ttf',
    'Archivo Black': 'ArchivoBlack-Regular.ttf',
    'ArchivoBlack': 'ArchivoBlack-Regular.ttf',
    'Bebas Neue': 'BebasNeue-Regular.ttf',
    'BebasNeue': 'BebasNeue-Regular.ttf',
    'Bebas': 'BebasNeue-Regular.ttf',
    'Bangers': 'Bangers-Regular.ttf',
    'Obelix Pro': 'ObelixPro.ttf',
    'ObelixPro': 'ObelixPro.ttf',
    'Obelix': 'ObelixPro.ttf',
    'Anton': 'Anton-Regular.ttf',
    'Anton-Regular': 'Anton-Regular.ttf',
})


def preset_style(name):
    return copy.deepcopy(STYLE_PRESETS.get(name, STYLE_PRESETS[STYLES['default_preset']]))


def resolve_font_path(family: str) -> Path:
    """Resolve font family to a valid TTF file in FONTS_DIR with fuzzy key normalization."""
    # 1. Direct dictionary match
    if family in FONT_FILES:
        p = FONTS_DIR / FONT_FILES[family]
        if p.is_file():
            return p
    # 2. Key normalization match
    norm = str(family).lower().replace('-', '').replace(' ', '').replace('_', '')
    for k, v in FONT_FILES.items():
        if norm == k.lower().replace('-', '').replace(' ', '').replace('_', ''):
            p = FONTS_DIR / v
            if p.is_file():
                return p
    for f in FONTS_DIR.glob('*.ttf'):
        f_norm = f.stem.lower().replace('-', '').replace(' ', '').replace('_', '')
        if norm in f_norm or f_norm in norm:
            return f
    # 3. System match or default Inter-Bold
    try:
        found = subprocess.run(['fc-match', '-f', '%{file}', family], capture_output=True, text=True, timeout=2)
        p = Path(found.stdout.strip())
        if p.is_file() and p.suffix.lower() in {'.ttf', '.otf'}:
            return p
    except (OSError, subprocess.TimeoutExpired):
        pass
    return FONTS_DIR / 'Inter-Bold.ttf'


@lru_cache(maxsize=64)
def font_metrics(family, size):
    from PIL import ImageFont
    path = resolve_font_path(family)
    return ImageFont.truetype(str(path), max(16, round(size)))


def wrap_text(text, family, size, max_width, max_lines=2):
    """Balanced explicit lines; adapt font only for an oversized single token."""
    font = font_metrics(family, size)
    tokens = text.split()
    if not tokens:
        return '', size
    if font.getlength(text) <= max_width:
        return text, size
    if max_lines > 1 and len(tokens) > 1:
        split = min(range(1, len(tokens)), key=lambda i: max(font.getlength(' '.join(tokens[:i])), font.getlength(' '.join(tokens[i:]))))
        lines = [' '.join(tokens[:split]), ' '.join(tokens[split:])]
    else:
        lines = [text]
    width = max(font.getlength(line) for line in lines)
    fitted = min(size, max(16, int(size * max_width / max(width, 1))))
    return '\n'.join(lines), fitted


def caption_placement(style, headline, observations, trajectory, source_width, source_height, clip_start, ranges, viewport):
    """Use recorded faces only inside retained source time; protect the whole face."""
    position = dict(style['position'])
    safe = STYLES['safe_area']
    position['x'] = max(.18, min(.82, position['x']))
    position['y'] = max(.35, min(1-safe['bottom'], position['y']))
    height = (style['size'] * 1.35 * style['max_lines'] + 2 * style['stroke_width']) / 1920
    face_ranges = []
    frames = trajectory.get('frames') or []
    if frames and source_width and source_height:
        fps = float(trajectory.get('fps') or 25)
        for obs in observations or []:
            t = float(obs.get('timestamp', -1))
            if not any(a <= t <= b for a,b in ranges):
                continue
            mapped_t = sum(max(0, min(t,b)-a) for a,b in ranges if t >= a)
            frame = frames[min(len(frames)-1, max(0, round(mapped_t*fps)))]
            cx,cy,cw,ch = frame[:4]
            if cw <= 0 or ch <= 0:
                continue
            for face in obs.get('faces') or []:
                box = face.get('bbox') or {}
                if not {'x','y','width','height'} <= box.keys():
                    continue
                # Discard faces outside this crop, then map through the actual output viewport.
                if box['x']*source_width >= cx+cw or (box['x']+box['width'])*source_width <= cx:
                    continue
                top = (box['y']*source_height-cy)/ch
                bottom = ((box['y']+box['height'])*source_height-cy)/ch
                vy = viewport['position']['y'] - viewport['height']/2
                face_ranges.append((vy+top*viewport['height']-.025, vy+bottom*viewport['height']+.035))
    blocks = list(face_ranges)
    if headline:
        h = (headline['style']['size'] * headline.get('scale',1) * 2.5) / 1920
        blocks.append((max(safe['top'],headline['position']['y']-h), headline['position']['y']+.04))
    if style.get('auto_position', True):
        for y in dict.fromkeys([position['y'], .78, .73, .66, .58, .48, .38]):
            if y <= 1-safe['bottom'] and not any(y > a and y-height < b for a,b in blocks):
                position['y'] = y
                break
    style['position'] = position
    style['position_explicit'] = True
    style['placement_provenance'] = {'source':'cached_face_and_safe_area' if face_ranges else 'safe_area',
                                     'recorded_face_count':len(face_ranges),
                                     'collision_unresolved':any(position['y'] > a and position['y']-height < b for a,b in blocks)}
    return style


def caption_width(style):
    x=style["position"]["x"]
    left,right=STYLES["safe_area"]["left"],1-STYLES["safe_area"]["right"]
    alignment=style.get("alignment","center")
    fraction=(right-x if alignment=="left" else x-left if alignment=="right" else 2*min(x-left,right-x))
    return max(80,min(right-left,fraction)*STYLES["canvas"]["width"])-2*style["stroke_width"]
