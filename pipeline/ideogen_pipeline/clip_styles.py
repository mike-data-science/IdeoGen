"""Coherent bounded creative defaults. Explicit user choices always win."""
import copy
import json
from pathlib import Path

from .source_crop import centered_crop

PRESETS = {p['id']: p for p in json.loads(Path(__file__).with_name('clip_styles_v1.json').read_text())['presets']}


def apply_clip_style(config, width=None, height=None, *, faces=(), source_start=0):
    if (config.get('layout') or {}).get('learned_template_id'):
        from .video_intelligence.style_learning import configure_learned
        return configure_learned(config)
    if (config.get("layout") or {}).get("template_id"):
        from .creative_templates import apply_template
        return apply_template(config,width,height)
    result = copy.deepcopy(config)
    layout = result.setdefault('layout', {})
    style_id = layout.get('clip_style_preset_id')
    if not style_id:
        return result
    if style_id == 'automatic':
        style_id = 'ideogen_clean'  # Setup/edit fallback without per-clip evidence.
    if style_id not in PRESETS:
        raise ValueError('Unsupported Clip Style preset')
    style = PRESETS[style_id]
    overrides = result.setdefault('user_overrides', {})
    manual = overrides.get('manual_choices') or {}
    variant = overrides.get('creative_variant_plan') or {}
    old_manual_crop = result.get('source_crop') and manual.get('crop') is not False and not overrides.get('style_owned_crop')
    layout.update(target_aspect_ratio=style['canvas_ratio'], clipping_style=style['dynamic_layout'],
                  render_profile=layout.get('render_profile') or 'fast', title_space=style['title_space'])
    if not manual.get('layout') and not manual.get('crop') and not old_manual_crop:
        crop = centered_crop(width or 1920, height or 1080, style['media_format'])
        if width and height and style['crop_policy'] == 'speaker_position':
            observations = [o for o in faces if abs(o.get('timestamp', -10)-source_start) <= 1.25]
            face = next((f for o in observations for f in o.get('faces', [])
                         if f.get('confidence', 0) >= .8 and {'x','width'} <= (f.get('bbox') or {}).keys()), None)
            if face and face['bbox']['width'] <= crop['width']:
                crop['x'] = max(0, min(1-crop['width'], face['bbox']['x']+face['bbox']['width']/2-crop['width']/2))
        result['source_crop'] = crop
        overrides.update(style_owned_crop=True, source_crop_pending=not (width and height), media_fit='fit')
        layout.update(frame_aspect_ratio=style['media_format'], fit_mode='contain')
    for key, value in [('side_inset',style['inset']),('corner_radius',style['corners']),('background',style['background'])]:
        if not manual.get(key) and not manual.get('layout'):
            overrides[key] = value
    if variant:
        if not manual.get('caption'):
            result.setdefault('captions', {})['preset_id'] = variant['caption_preset']
        fields = overrides.get('caption_settings_manual_fields')
        settings = overrides.get('caption_settings') or {}
        if fields is not None:
            overrides['caption_settings'] = {k:v for k,v in settings.items() if k in fields or k == 'font' and manual.get('font')}
        elif not any(manual.get(k) for k in ('caption','font','caption_settings')):
            overrides.pop('caption_settings', None)
    if not any(manual.get(k) for k in ('caption','font','caption_settings')):
        result.setdefault('captions', {}).update(preset_id=variant.get('caption_preset', style['caption_preset']), enabled=True)
        overrides.pop('caption_settings', None)
        overrides.setdefault('positions', {})['caption'] = copy.deepcopy(style['caption_position'])
    if not manual.get('caption_placement') and not (any(manual.get(k) for k in ('caption','font','caption_settings','crop','layout')) and 'caption_placement' not in overrides):
        overrides['caption_placement'] = style['caption_placement']
    if not manual.get('headline'):
        result.setdefault('title_hook', {}).update(enabled=variant.get('headline_enabled',True), mode='generated', preset_id=style['headline'])
        if variant:
            overrides.setdefault('positions', {})['headline'] = copy.deepcopy(variant['headline_position'])
    return result
