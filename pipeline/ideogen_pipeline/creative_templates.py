"""Shared production layouts; demo template families live in the frontend."""
import copy
import json
from pathlib import Path

from .source_crop import centered_crop

DOCUMENT = json.loads(Path(__file__).with_name('templates_v1.json').read_text())
TEMPLATES = {template['id']: template for template in DOCUMENT['templates']}


def render_variants(config, clips):
    template = (config.get('layout') or {}).get('template_id')
    ids = DOCUMENT['fanout'] if template == 'ideogen' else [template]
    if any(template_id is not None and template_id not in TEMPLATES for template_id in ids):
        raise ValueError('Unsupported template')
    return [(index, clip, template_id) for index, clip in enumerate(clips) for template_id in ids]


def apply_template(config, width=None, height=None):
    """Copy a template config, retaining explicit caption and branding choices.

    Legacy configs are returned unchanged, including their object identity.
    """
    template_id = (config.get('layout') or {}).get('template_id')
    if not template_id:
        return config
    template = TEMPLATES[DOCUMENT['fanout'][0] if template_id == 'ideogen' else template_id]
    cfg = copy.deepcopy(config)
    media, caption, hook = template['media'], template['caption'], template['hook']
    cfg['layout'].update(
        target_aspect_ratio='9:16', frame_aspect_ratio=media['ratio'],
        fit_mode='contain', title_space='overlay', render_profile='fast',
    )
    if template.get('clipping_style'):
        cfg['layout']['clipping_style'] = template['clipping_style']
    cfg['source_crop'] = centered_crop(width or 1920, height or 1080, media['ratio'])
    overrides = cfg.setdefault('user_overrides', {})
    overrides.update(
        background=template['background'], source_crop_pending=not (width and height),
        style_owned_crop=True, media_fit='fit', side_inset=media['left'] * 100,
    )
    overrides.pop('caption_placement', None)
    overrides.setdefault('positions', {}).update(
        headline={'x': hook['x'] * 100, 'y': hook['y'] * 100},
        caption={'x': caption['x'] * 100, 'y': caption['y'] * 100},
    )
    overrides.setdefault('scales', {}).update(headline=1, caption=1)
    # Legacy manual positioning is honored only by legacy configs, never by templates.
    settings = overrides.get('caption_settings') or {}
    manual = overrides.get('manual_choices') or {}
    fields = overrides.get('caption_settings_manual_fields')
    kept = {
        key: value for key, value in settings.items()
        if key in (fields or []) or (key == 'font' and manual.get('font'))
    }
    overrides['caption_settings'] = {**kept, 'autoPosition': False}
    cfg.setdefault('captions', {}).update(
        preset_id=caption['preset'], fill='white', highlight_color=caption['accent'],
    )
    cfg.setdefault('title_hook', {}).update(
        preset_id='boxed' if hook['card'] else 'clean', font=hook['font'],
        size=hook['size'], fill=hook['fill'],
    )
    return cfg


def resolve_template(timeline):
    """Apply template geometry and typography to an existing timeline in place."""
    config = timeline['generation_config_snapshot']
    template_id = (config.get('layout') or {}).get('template_id')
    if not template_id:
        return timeline
    template = copy.deepcopy(TEMPLATES[DOCUMENT['fanout'][0] if template_id == 'ideogen' else template_id])
    media, cap, hook = template['media'], template['caption'], template['hook']
    timeline['template_plan'] = {
        'schema_version': 1, 'template_id': template['id'],
        'reference': template['reference'], 'rules': template,
    }
    timeline['canvas']['background'] = template['background']
    viewport = timeline['tracks']['video'][0]['viewport']
    viewport.update(
        position={'x': media['left'] + media['width'] / 2, 'y': media['top'] + media['height'] / 2},
        width=media['width'], height=media['height'], corner_radius=media['radius'], fit_mode='fit',
    )
    for item in timeline['tracks']['captions']:
        from .edit_timeline import caption_color
        style = item['style']
        settings = (config.get('user_overrides') or {}).get('caption_settings') or {}
        style.update(
            font=settings.get('font') or cap['font'],
            size=round(float(settings.get('size', cap['size'] / 5.625)) * 5.625),
            position={'x': cap['x'], 'y': cap['y']}, auto_position=False,
            position_explicit=True, max_lines=2, words_per_group=cap['max_words'],
            max_characters=cap['max_characters'], uppercase=cap['uppercase'],
            base_color=caption_color(settings.get('text'), cap['color']),
            active_color=caption_color(settings.get('active'), cap['accent']),
            emphasis_color=caption_color(settings.get('active'), cap['accent']),
            background_style='none', stroke_width=2, shadow=1,
        )
        # Templates draw letters with outline + shadow only; stale colours must not become boxes.
        style.update(background=None, background_opacity=0.0)
        for key in (
            'stroke_width', 'shadow', 'shadow_color', 'shadow_opacity', 'active_word_style',
            'display_mode', 'words_per_phrase', 'emphasis_per_group', 'animation_style', 'letter_spacing',
        ):
            if key in cap:
                style[key] = cap[key]
        style.pop('layout_positions', None)
        style['placement_provenance'] = {'source': 'template', 'template_id': template['id']}
    for item in timeline['tracks']['headline']:
        item.update(position={'x': hook['x'], 'y': hook['y']}, scale=1)
        item['style'].update(
            font=hook['font'], size=hook['size'], fill=hook['fill'],
            background='#ffffff' if hook['card'] else '#000000',
            stroke=hook['fill'], shadow='#000000', template_hook=hook,
        )
    return timeline


def fit_hook(text, hook):
    """Font-measured wrapping inside the template's fixed width and height with casing support."""
    from .captions.styles import font_metrics
    casing = hook.get('casing', 'upper' if hook.get('uppercase') else 'natural')
    raw_s = str(text)
    if casing == 'title':
        # Clean title casing, preserving all-caps acronyms like UFC, MMA, 99%, etc.
        words = raw_s.split()
        tokens = [w if (w.isupper() and len(w) <= 4) or any(c.isdigit() for c in w) else w.capitalize() for w in words]
    elif casing == 'upper' or hook.get('uppercase'):
        tokens = raw_s.upper().split()
    else:
        tokens = raw_s.split()

    width = 1080 * hook.get('max_width', 0.86)
    height = 1920 * hook.get('max_height', 0.14) - 2 * hook.get('card_padding', 0)
    max_lines = hook.get('max_lines', 2)
    start_size = int(hook.get('size', 76))
    for size in range(start_size, 23, -1):
        font = font_metrics(hook.get('font', 'Inter-Bold'), size)
        lines = []
        line = []
        for token in tokens:
            if line and font.getlength(' '.join(line + [token])) > width:
                lines.append(' '.join(line))
                line = []
            line.append(token)
        if line:
            lines.append(' '.join(line))
        if len(lines) <= max_lines and len(lines) * size * 1.2 <= height and all(font.getlength(l) <= width for l in lines):
            return '\n'.join(lines), size
    font = font_metrics(hook.get('font', 'Inter-Bold'), 24)
    lines = lines[:max_lines]
    if lines:
        lines[-1] = lines[-1].rstrip(' .') + '…'
        for i, line in enumerate(lines):
            while line and font.getlength(line) > width:
                line = line[:-2] + '…' if len(line) > 1 else ''
            lines[i] = line
    return '\n'.join(lines), 24


def source_index_for_output(job_dir, output_index):
    """Resolve a rendered variant back to its original selected source moment."""
    path = Path(job_dir) / 'render.json'
    if path.is_file():
        body = json.loads(path.read_text())
        body = body.get('data', body)
        output = next((item for item in body.get('outputs', []) if item.get('clip') == output_index), None)
        if output:
            return int(output.get('source_clip_index', output_index))
    return output_index
