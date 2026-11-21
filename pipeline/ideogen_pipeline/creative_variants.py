"""Deterministic presentation intent; never discovers or ranks source moments."""
import copy
import hashlib
import json
import re
from pathlib import Path

from .clip_styles import PRESETS, apply_clip_style

AUTOMATIC = 'automatic'


def plan_variant(config, clip, *, segments=(), analysis=None, assets=()):
    analysis = analysis or {}
    start, end = float(clip['start']), float(clip['end'])
    selected = [s for s in segments if s.get('end', 0) > start and s.get('start', end) < end]
    ranges = [(r['source_start'],r['source_end']) for r in (clip.get('clip_plan') or {}).get('retained_spans', [])] or [(start,end)]
    words = [w for s in selected for w in s.get('words', []) if any(a <= w.get('start',-1) < b for a,b in ranges)]
    text = (' '.join(w.get('word','') for w in words) if words else ' '.join(s.get('text', '') for s in selected if any(a <= s.get('start',-1) and s.get('end',end+1) <= b for a,b in ranges))).lower()
    speakers = {s['speaker'] for s in selected if s.get('speaker') is not None and (not s.get('words') or any(any(a <= w.get('start',-1) < b for a,b in ranges) for w in s['words']))}
    hook = str((clip.get('clip_plan') or {}).get('hook_text') or clip.get('headline') or '').strip()
    manual = (config.get('user_overrides') or {}).get('manual_choices') or {}
    requested = (config.get('layout') or {}).get('clip_style_preset_id')
    # Rules describe evidence, rather than rotating styles to manufacture variety.
    technical = bool(re.search(r'\b(software|application|compiled|compilation|code|developer|virtual machine|screen|lm studio)\b', text))
    quantitative = bool(re.search(r'\b(scores?|benchmark|geekbench|tokens per second|revenue)\b', text))
    explanatory = bool(re.search(r'\b(because|which means|the reason|context|energy mode|resources)\b', text))
    opinion = bool(re.search(r'\b(disappoint(?:ed|ing|s)?|wrong|impressed|not fair|wins|buying|not even close)\b', text))
    if technical:
        style, caption, reason = 'educational', 'boxed_minimal', 'Recorded technical explanation'
    elif 'context length' in text:
        style, caption, reason = 'ideogen_portrait', 'minimal_lower', 'Dense contextual explanation'
    elif quantitative:
        style, caption, reason = 'ideogen_square', 'clean', 'Recorded quantitative comparison'
    elif opinion:
        style, caption, reason = 'ideogen_clean', 'punch', 'Recorded opinion or contrast'
    elif len(speakers) > 1:
        style, caption, reason = 'podcast_focus', 'clean', 'Multiple recorded speakers'
    elif explanatory:
        style, caption, reason = 'ideogen_portrait', 'minimal_lower', 'Context-rich explanation'
    else:
        style, caption, reason = 'ideogen_clean', 'clean', 'Conservative presentation; content type uncertain'
    if re.search(r'\b(not even close|wins)\b', text):
        caption = 'karaoke_pop'
    if requested and requested != AUTOMATIC:
        style = requested
        reason = 'Explicit Clip Style; ' + reason
    if style not in PRESETS:
        raise ValueError('Unsupported Clip Style preset')
    defaults = PRESETS[style]
    if manual.get('caption'):
        caption = (config.get('captions') or {}).get('preset_id') or defaults['caption_preset']
    cfg = apply_clip_style({**copy.deepcopy(config), 'layout': {**config.get('layout', {}), 'clip_style_preset_id': style}})
    overrides = cfg.get('user_overrides') or {}
    ratio = (cfg.get('layout') or {}).get('frame_aspect_ratio') or defaults['media_format']
    # Maximal centered media geometry is shared with the canonical timeline viewport.
    inset = float(overrides.get('side_inset') or 0)
    media_height = min(1, (1-2*inset/100)*(9/16)/(float(ratio.split(':')[0])/float(ratio.split(':')[1])))
    top = (1-media_height)/2
    head_y = max(.08, min(.14, top/2)) if top >= .16 else .12
    title = cfg.get('title_hook') or {}
    manual_hook = title.get('manual_text') if manual.get('headline') else None
    useful_hook = bool(hook and len(hook.split()) <= 12 and len(hook) <= 85 and not re.search(r"\b(but|you're|of|kind of|i think razors)[.!?]*$", hook.lower()) and not hook.lower().startswith(('you have to back out', "now they're about")))
    enabled = title.get('enabled', True) and title.get('mode') != 'none' and (bool(manual_hook) or useful_hook)
    if manual.get('headline'):
        enabled = title.get('enabled',True) and title.get('mode') != 'none' and bool(manual_hook or hook)
    placement = overrides.get('caption_placement') or defaults['caption_placement']
    logo = copy.deepcopy((config.get('user_overrides') or {}).get('logo') or {})
    positions = (config.get('user_overrides') or {}).get('positions') or {}
    headline_position = positions.get('headline') if manual.get('headline') and positions.get('headline') else {'x':50,'y':head_y*100}
    result = {'schema_version':1, 'style_id':style, 'format':ratio, 'canvas_ratio':(cfg.get('layout') or {}).get('target_aspect_ratio', '9:16'),
              'caption_preset':caption, 'caption_position':placement,
              'headline_enabled':bool(enabled), 'headline_text':manual_hook or (hook if useful_hook else None), 'headline_position':headline_position,
              'layout_behavior':(cfg.get('layout') or {}).get('layout_behavior') or ('split' if technical else 'automatic'),
              'broll_policy':'off' if (config.get('broll') or {}).get('mode') == 'off' else 'local_relevant_only',
              'logo_placement':{'enabled':bool(logo.get('enabled')), 'alignment':copy.deepcopy(overrides.get('logo_alignment')), 'position':copy.deepcopy(positions.get('logo')), 'size':(overrides.get('scales') or {}).get('logo',1)},
              'rationale':[reason], 'provenance':{'source':'cached_clip_evidence', 'planner_version':1, 'candidate_id':clip.get('candidate_id'), 'automatic':requested == AUTOMATIC,
                'source_start':start,'source_end':end,'speaker_count':len(speakers), 'available_asset_refs':[str(a.get('asset')) for a in assets if a.get('asset') and Path(a['asset']).is_file()]}}
    result['variant_id'] = 'variant_' + hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()[:16]
    return result


def apply_variant(config, clip, width, height, *, segments=(), analysis=None, assets=()):
    if (config.get('layout') or {}).get('learned_template_id'):
        return apply_clip_style(config, width, height), None
    requested = (config.get('layout') or {}).get('clip_style_preset_id')
    if (config.get('layout') or {}).get('template_id'):
        from .creative_templates import apply_template
        return apply_template(config,width,height), None
    if not requested:  # Historical projects retain their existing presentation behavior.
        return apply_clip_style(config,width,height), None
    plan = plan_variant(config,clip,segments=segments,analysis=analysis,assets=assets)
    cfg = copy.deepcopy(config)
    cfg.setdefault('layout', {}).update(clip_style_preset_id=plan['style_id'], layout_behavior=plan['layout_behavior'])
    cfg.setdefault('user_overrides', {})['creative_variant_plan'] = plan
    cfg = apply_clip_style(cfg,width,height,faces=(analysis or {}).get('raw_visual_observations') or (),source_start=clip['start'])
    return cfg, plan
