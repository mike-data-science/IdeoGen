"""Population-scoped style projections and a bounded bridge to existing templates.

Observations never become approvals. No media, wording or source edit decisions
are transferred; unknown properties use ordinary IDEOGEN defaults.
"""
from collections import Counter, defaultdict
from copy import deepcopy
import json
from statistics import median

from .calibration import digest, predictions, latest_reviews
from .reference_style import box

FIELDS = {
    'framing': ('aspect_ratio', 'media_bbox', 'face_scale', 'face_position', 'crop_behavior', 'corner_radius_class', 'background'),
    'headline': ('enabled', 'bbox', 'zone', 'width_class', 'line_count', 'capitalization', 'persistence', 'font_class', 'background_box'),
    'captions': ('bbox', 'zone', 'phrase_length', 'cadence', 'capitalization', 'line_count', 'active_word_emphasis', 'background_box', 'stroke', 'shadow', 'size_class', 'font_class'),
    'motion': ('punch_ins_per_10s', 'zoom_magnitude_class', 'reframe_behavior', 'events_per_10s'),
    'layout': ('family', 'transitions'),
    'broll': ('events_per_10s', 'average_duration_ms', 'mode', 'semantic_relation'),
    'audio': ('music_present', 'music_level_relation', 'sfx_per_10s', 'sfx_types'),
    'pacing': ('cuts_per_10s', 'visual_changes_per_10s', 'average_static_interval_ms', 'opening_behavior'),
}
STATES = {'CONFIRMED', 'SUPPORTED', 'UNREVIEWED', 'UNKNOWN'}


def field(value=None, state='UNKNOWN', *, support=0, samples=0, confidence=None, refs=()):
    return {'value': value, 'state': state, 'support_count': support, 'sample_count': samples,
            'confidence': confidence, 'evidence_refs': sorted(set(refs))}


def _reference(b, result, reviews, dimensions):
    out = {section: {name: field(samples=1) for name in names} for section, names in FIELDS.items()}
    rows = []
    for o in predictions(result):
        p = o['prediction']; review = reviews.get((b['baseline_id'], o['observation_id']))
        if review and review['prediction_sha256'] != o['prediction_sha256']:
            raise ValueError('Review disagrees with frozen style evidence')
        if review and review['human_verdict'] != 'CORRECT': continue
        if not 0 <= p['start_ms'] < p['end_ms'] <= b['duration_ms']: continue
        rows.append((o, review))

    def put(section, name, value, o, review):
        if value is None or str(value).lower() in {'unknown', 'unavailable'}: return
        refs = [b['artifacts']['result']['uri'], b['reference_id'] + '/' + o['observation_id']]
        if review: refs.append(review['review_id'])
        out[section][name] = field(value, 'CONFIRMED' if review else 'UNREVIEWED', support=1, samples=1,
                                   confidence=o['prediction_confidence'], refs=refs)

    def representative(modality, role=None):
        selected = [(o, review) for o, review in rows if o['modality'] == modality and
                    (role is None or o['prediction'].get('role') in role)]
        return sorted(selected, key=lambda r: (not bool(r[1]), -(r[0]['prediction']['end_ms'] - r[0]['prediction']['start_ms']), r[0]['observation_id']))[:1]

    for o, review in representative('Layout'):
        p = o['prediction']; put('framing', 'media_bbox', box(p.get('content_bbox')), o, review)
        put('layout', 'family', p.get('layout'), o, review)
        # Face geometry must be attached to the reviewed layout observation.
        faces = [box(f.get('bbox')) for f in p.get('faces') or [] if isinstance(f, dict)]
        faces = [f for f in faces if f]
        if len(faces) == 1:
            media = box(p.get('content_bbox'))
            if media and media['x'] <= faces[0]['x'] and faces[0]['x'] + faces[0]['width'] <= media['x'] + media['width'] and media['y'] <= faces[0]['y'] and faces[0]['y'] + faces[0]['height'] <= media['y'] + media['height']:
                f = faces[0]
                put('framing', 'face_scale', f['height'] / media['height'], o, review)
                put('framing', 'face_position', {'x': (f['x'] + f['width']/2 - media['x'])/media['width'],
                                                'y': (f['y'] + f['height']/2 - media['y'])/media['height']}, o, review)
    for section, roles in [('captions', {'CAPTION', 'CAPTIONS'}), ('headline', {'HEADLINE'})]:
        for o, review in representative('Caption/Text', roles):
            p = o['prediction']
            for name, source in [('bbox', 'bbox'), ('zone', 'zone'), ('line_count', 'line_count'), ('capitalization', 'capitalization'),
                                 ('background_box', 'background_box'), ('size_class', 'size_class'), ('font_class', 'font_class'),
                                 ('stroke', 'stroke'), ('shadow', 'shadow'), ('active_word_emphasis', 'active_word_highlighting'),
                                 ('phrase_length', 'word_count'), ('cadence', 'behavior'), ('persistence', 'persistence')]:
                if name in out[section]: put(section, name, box(p.get(source)) if name == 'bbox' else p.get(source), o, review)
            if section == 'headline': put(section, 'enabled', True, o, review)
    for modality, section in [('Motion', 'motion'), ('B-roll', 'broll'), ('Music', 'audio'), ('SFX', 'audio')]:
        group = [(o, review) for o, review in rows if o['modality'] == modality]
        all_predictions = [o for o in predictions(result) if o['modality'] == modality]
        if not group: continue
        o, review = group[0]
        if modality == 'Music': put('audio', 'music_present', True, o, review)
        if modality == 'B-roll':
            put('broll', 'mode', o['prediction'].get('mode'), o, review)
            put('broll', 'semantic_relation', o['prediction'].get('semantic_type'), o, review)
        if modality == 'SFX': put('audio', 'sfx_types', sorted({r['label'] for r, _ in group}), o, review)
        # A cadence requires complete verified observations and cached modality coverage.
        coverage_key = {'Motion': 'motion', 'B-roll': 'broll', 'Music': 'audio', 'SFX': 'audio'}[modality]
        coverage = (result.get('coverage') or {}).get(coverage_key) or {}
        if not isinstance(coverage, dict) or coverage.get('state', coverage.get('status')) != 'COMPLETE': continue
        if not all(rv for _, rv in group) or len(group) != len(all_predictions): continue
        duration = b['duration_ms']/1000
        name = {'Motion': 'events_per_10s', 'B-roll': 'events_per_10s', 'SFX': 'sfx_per_10s'}.get(modality)
        if name: put(section, name, round(len(group)*10/duration, 4), o, review)
        if modality == 'B-roll': put('broll', 'average_duration_ms', median(r['prediction']['end_ms']-r['prediction']['start_ms'] for r, _ in group), o, review)
        if modality == 'Motion': put('motion', 'punch_ins_per_10s', sum(r['label'].upper() == 'PUNCH_IN' for r, _ in group)*10/duration, o, review)
    if dimensions and dimensions.get('width', 0) > 0 and dimensions.get('height', 0) > 0:
        out['framing']['aspect_ratio'] = field(round(dimensions['width']/dimensions['height'], 6), 'CONFIRMED',
            support=1, samples=1, confidence=1, refs=[b['media']['uri'] + '#stream_dimensions'])
    return {'reference_id': b['reference_id'], 'baseline_id': b['baseline_id'], 'population': b['population'],
            'title': b['title'], 'fields': out, 'artifacts': b['artifacts']}


def _cluster_key(reference):
    f = reference['fields']; bbox = f['framing']['media_bbox']['value']
    family = 'framed' if bbox and bbox['height'] < .85 else 'full'
    caption = f['captions']['bbox']['value']
    zone = f['captions']['zone']['value']
    if caption:
        center = caption['y'] + caption['height']/2
        zone = 'end' if center >= .82 else 'near_end' if center >= .65 else 'center' if center >= .35 else 'top'
    return family + ':' + (zone or 'unknown')


def build_profiles(entries, reviews, dimensions=None):
    """Deterministic coarse clustering; small populations stay a single profile."""
    latest = latest_reviews(reviews); populations = defaultdict(list)
    for b, result in sorted(entries, key=lambda p: (p[0]['population'], p[0]['reference_id'])):
        if b['reference_id'] != result['reference_id']: raise ValueError('Foreign style evidence')
        populations[b['population']].append(_reference(b, result, latest, (dimensions or {}).get(b['reference_id'])))
    output = []
    for population, references in sorted(populations.items()):
        groups = defaultdict(list)
        for r in references: groups[_cluster_key(r)].append(r)
        substantial = {key: rows for key, rows in groups.items() if len(rows) >= 2}
        if len(references) < 5 or len(substantial) < 2: groups = {'population': references}
        else:
            # Rare observations do not create a purported reusable style of their own.
            groups = {**substantial, **({'insufficient': [r for k, rs in groups.items() if k not in substantial for r in rs]} if len(substantial) != len(groups) else {})}
        for key, members in sorted(groups.items()):
            sections = {}
            for section, names in FIELDS.items():
                sections[section] = {}
                for name in names:
                    fields = [r['fields'][section][name] for r in members]
                    known = [f for f in fields if f['state'] != 'UNKNOWN']
                    confirmed = [f for f in known if f['state'] == 'CONFIRMED']
                    eligible = confirmed or known
                    if not eligible:
                        sections[section][name] = field(samples=len(members)); continue
                    counts = Counter(digest(f['value']) for f in eligible)
                    winner = sorted(counts, key=lambda k: (-counts[k], k))[0]
                    support = [f for f in eligible if digest(f['value']) == winner]
                    # Average only neighboring boxes; distant geometry is a contradiction.
                    if name in {'bbox', 'media_bbox'}:
                        neighbors = [[f for f in eligible if max(abs(f['value'][k]-anchor['value'][k]) for k in ('x','y','width','height')) <= .08] for anchor in eligible]
                        support = sorted(neighbors, key=lambda group: (-len(group), digest(group)))[0]
                        value = {k: round(median(f['value'][k] for f in support), 6) for k in ('x', 'y', 'width', 'height')}
                        value = box(value)
                    else: value = support[0]['value']
                    state = 'CONFIRMED' if confirmed and len(support) == len(eligible) else 'SUPPORTED' if confirmed else 'UNREVIEWED'
                    if confirmed and len(support)*2 <= len(eligible): state = 'UNKNOWN'
                    if value is None: state = 'UNKNOWN'
                    if state == 'UNKNOWN': value = None
                    conf = [f['confidence'] for f in support if f['confidence'] is not None]
                    sections[section][name] = field(value, state, support=len(support), samples=len(members),
                        confidence=round(median(conf), 4) if conf else None, refs=[ref for f in support for ref in f['evidence_refs']])
            profile = {'schema_version': 'reference_style_profile_v1', 'population': population, 'cluster': key,
                'name': population + ' — ' + key.replace(':', ' / ').replace('_', ' ').title(),
                'source_references': [r['reference_id'] for r in members], **sections,
                'provenance': {'baseline_ids': [r['baseline_id'] for r in members], 'method': 'coarse_geometry_caption_zone_v1',
                               'model_calls': 0, 'review_ids': sorted({ref for s in sections.values() for f in s.values() for ref in f['evidence_refs'] if ref.startswith('observation_review_')})}}
            profile['profile_id'] = 'reference_style_profile_' + digest(profile)[:24]
            output.append(profile)
    return output


def learned_template(profile):
    from ..creative_templates import TEMPLATES
    def compile_rules(preview=False):
        rules = deepcopy(TEMPLATES['mid_card_overlay'])
        rules.update(id=profile['profile_id'], name=profile['name'], reference=profile['source_references'][0])
        rules['hook'].update(card=False, fill='#ffffff', y=.12, size=72, max_height=.14, max_width=.88, max_lines=3)
        rules['caption'].update(y=.78, max_words=5, size=84)
        def value(section, name):
            f = profile[section][name]
            return f['value'] if f['state'] in ({'CONFIRMED', 'SUPPORTED', 'UNREVIEWED'} if preview else {'CONFIRMED', 'SUPPORTED'}) else None
        bbox = value('framing', 'media_bbox')
        if bbox:
            ratio = bbox['width']*(9/16)/bbox['height']
            rules['media'].update(left=bbox['x'], top=bbox['y'], width=bbox['width'], height=bbox['height'], radius=0, ratio='free', aspect_ratio=ratio)
        else: rules['media']['aspect_ratio'] = 9/16
        for section, destination in [('captions', rules['caption']), ('headline', rules['hook'])]:
            bbox = value(section, 'bbox')
            if bbox:
                # Existing ASS text and HTML previews share a bottom-center anchor.
                destination.update(x=round(bbox['x']+bbox['width']/2, 6), y=round(bbox['y']+bbox['height'], 6))
                if section == 'headline': destination.update(max_width=min(.92, bbox['width']), max_height=min(.24, max(.08, bbox['height'])))
            lines = value(section, 'line_count')
            if section == 'headline' and isinstance(lines, int): destination['max_lines'] = max(1, min(3, lines))
            if section == 'captions':
                n = value(section, 'phrase_length')
                if isinstance(n, (int, float)): destination['max_words'] = max(1, min(7, round(n)))
                size = value(section, 'size_class')
                destination['size'] = {'small': 60, 'medium': 84, 'large': 112}.get(str(size).lower(), 84)
            capital = value(section, 'capitalization')
            if capital: destination['uppercase'] = str(capital).lower() in {'uppercase', 'upper', 'all_caps'}
            if section == 'headline':
                destination['card'] = value(section, 'background_box') is True
                destination['x'] = max(.04+destination['max_width']/2, min(.96-destination['max_width']/2, destination['x']))
        return rules
    active = [(s, k) for s in ('framing', 'headline', 'captions') for k, f in profile[s].items()
              if k != 'aspect_ratio' and f['state'] in {'CONFIRMED', 'SUPPORTED'}]
    template = {'schema_version': 'learned_creative_template_v1', 'profile_id': profile['profile_id'], 'population': profile['population'],
        'name': profile['name'], 'source_references': profile['source_references'], 'execution_enabled': bool(active),
        'canvas': {'aspect_ratio': '9:16'}, 'rules': compile_rules(), 'preview_rules': compile_rules(True),
        'logo_geometry': None, 'motion_preferences': {'max_zoom': 1.12, 'max_events_per_10s': 2, 'observed': deepcopy(profile['motion'])},
        'layout_behavior': deepcopy(profile['layout']), 'broll_preferences': deepcopy(profile['broll']), 'audio_preferences': deepcopy(profile['audio']),
        'field_states': {s: {k: f['state'] for k, f in profile[s].items()} for s in FIELDS},
        'framing_targets': {k: deepcopy(profile['framing'][k]) for k in ('face_scale', 'face_position')},
        'caption_grammar': deepcopy(profile['captions']),
        'warnings': ['Unknown font maps to a supported IDEOGEN font.', 'No reference wording, media, music or motion timestamps are copied.',
                     'Unreviewed measurements are preview-only.', 'Unsupported motion/audio preferences remain advisory.']}
    template['template_id'] = 'learned_' + digest(template)[:24]
    # Keep the compiled template identical to its persisted JSON representation.
    return json.loads(json.dumps(template))


def face_crop(width, height, ratio, faces, target_scale=None, target_position=None):
    from ..source_crop import validate_crop
    w = min(1., height*ratio/width); h = min(1., width*w/ratio/height)
    valid = [f for f in faces if box(f)]
    reason = 'center_fallback'; cx = cy = .5
    if len(valid) == 1:
        f = valid[0]; reason = 'single_face'
        if isinstance(target_scale, (int, float)) and .1 <= target_scale <= .65:
            h = min(h, max(f['height']*1.2, f['height']/target_scale)); w = h*height*ratio/width
        position = target_position or {'x': .5, 'y': .4}
        cx = f['x']+f['width']/2 + (.5-position['x'])*w
        cy = f['y']+f['height']/2 + (.5-position['y'])*h
    elif len(valid) > 1:
        reason = 'two_person_context'
        # Keep both speakers; fit the full source into the learned viewport.
        w = h = 1.; cx = cy = .5
    crop = {'crop_version': 1, 'preset': 'free', 'x': max(0., min(1-w, cx-w/2)), 'y': max(0., min(1-h, cy-h/2)),
            'width': w, 'height': h, 'rotation_deg': 0}
    if len(valid) == 1:
        f = valid[0]
        if not (crop['x'] <= f['x'] and crop['y'] <= f['y'] and crop['x']+w >= f['x']+f['width'] and crop['y']+h >= f['y']+f['height']):
            crop.update(x=0., y=0., width=1., height=1.); reason='face_does_not_fit_target'
    return validate_crop(crop), reason


def _preference(value):
    return value['value'] if value['state'] in {'CONFIRMED', 'SUPPORTED'} else None


def _layout_preferences(timeline, template, manual):
    plan = timeline.get('layout_plan')
    if not plan or not plan.get('events') or manual.get('layout') or manual.get('broll'): return
    prefs = template['broll_preferences']; rate = _preference(prefs['events_per_10s'])
    length = _preference(prefs['average_duration_ms']); mode = _preference(prefs['mode'])
    count = 0; limit = min(6, max(0, round(rate*timeline['duration_ms']/10000))) if isinstance(rate, (int, float)) else None
    result = []
    for original in plan['events']:
        event = deepcopy(original)
        if event.get('secondary_media'):
            count += 1
            if limit is not None and count > limit:
                event.update(layout_id='full_subject', layout='speaker_full', secondary_media=None, secondary_asset_id=None, reason='Learned B-roll density limit')
            else:
                if str(mode).upper() == 'FULL': event.update(layout_id='full_broll', layout='broll_full')
                elif str(mode).upper() == 'SPLIT': event.update(layout_id='split_top_broll', layout='split')
                if isinstance(length, (int, float)):
                    end = min(event['end_s'], event['start_s']+max(1., min(5., length/1000)))
                    if event['end_s']-end >= .1:
                        tail = {**event, 'start_s': end, 'start_ms': round(end*1000), 'layout_id': 'full_subject', 'layout': 'speaker_full',
                                'secondary_media': None, 'secondary_asset_id': None, 'reason': 'Return to speaker after learned B-roll duration'}
                        event.update(end_s=end, end_ms=round(end*1000)); result.extend([event, tail]); continue
        result.append(event)
    plan['events'] = result
    if timeline.get('dynamic_layout_plan'):
        timeline['dynamic_layout_plan']['events'] = [{k: e.get(k) for k in ('start_ms', 'end_ms', 'layout', 'secondary_asset_id', 'secondary_media', 'reason', 'confidence', 'semantic_trigger')} for e in result]


def apply_style_timeline(timeline, template, *, preview=False, faces=(), observations=()):
    """Map into the existing EditTimeline; renderer and source edits stay untouched."""
    cfg = timeline.get('generation_config_snapshot') or {}
    overrides = cfg.get('user_overrides') or {}; manual = overrides.get('manual_choices') or {}
    allow_preview = bool(preview or overrides.get('allow_preview_style'))
    if not template['execution_enabled'] and not allow_preview:
        raise ValueError('Style needs human review before CREATE')
    rules = template['preview_rules' if allow_preview else 'rules']
    video = timeline['tracks']['video'][0]; m = rules['media']; cap = rules['caption']; hook = rules['hook']
    if observations:
        retained = (timeline.get('edit_decisions') or {}).get('retained_ranges_ms') or [[0, timeline.get('duration_ms', 10000)]]
        observations = [o for o in observations if isinstance(o.get('timestamp'), (int, float)) and
                        any(a/1000-1.25 <= o['timestamp'] <= b/1000+1.25 for a, b in retained)]
    _layout_preferences(timeline, template, manual)
    if not manual.get('layout') and not manual.get('crop'):
        viewport = video['viewport']
        viewport.update(position={'x': m['left']+m['width']/2, 'y': m['top']+m['height']/2}, width=m['width'], height=m['height'],
                        corner_radius=m['radius'], fit_mode='fit')
        timeline['canvas']['background'] = rules['background']
        width = video['source'].get('width'); height = video['source'].get('height')
        if width and height:
            def target(key):
                f = template['framing_targets'][key]
                return f['value'] if f['state'] in ({'CONFIRMED', 'SUPPORTED', 'UNREVIEWED'} if allow_preview else {'CONFIRMED', 'SUPPORTED'}) else None
            crop, basis = face_crop(width, height, m.get('aspect_ratio', 9/16), faces, target('face_scale'), target('face_position'))
            from ..source_crop import crop_pixels
            video['source_crop'] = crop
            video['viewport'].pop('crop', None)
            existing_cam = video.get('camera') or {}
            existing_frames = existing_cam.get('frames') or []
            camera_meta = existing_cam.get('meta') or {}
            preserve_camera_mode = bool(existing_frames and (
                camera_meta.get('speaker_change') == 'locked' or
                manual.get('camera') and camera_meta.get('speaker_change') in {'cut', 'pan'}
            ))
            has_authoritative_tracking = preserve_camera_mode or (
                len(existing_frames) > 1
                and camera_meta.get('method') not in {'explicit_source_crop', 'learned_face_geometry', 'cached_faces_v1'}
            )
            if has_authoritative_tracking:
                from ..clipping_styles import compose_camera_trajectory, MAX_TOTAL_ZOOM
                rate = _preference(template['motion_preferences']['observed']['punch_ins_per_10s'])
                peaks = []
                if isinstance(rate, (int, float)) and not preserve_camera_mode and not manual.get('camera') and not manual.get('motion'):
                    limit = min(6, round(min(2., rate)*timeline['duration_ms']/10000))
                    for t in (timeline.get('layout_plan') or {}).get('meaningful_beats_s') or []:
                        if 1 <= t <= timeline['duration_ms']/1000-1 and all(abs(t-p) >= 4 for p in peaks): peaks.append(t)
                        if len(peaks) >= limit: break
                    if limit == 0: peaks = []
                style_zoom = min(MAX_TOTAL_ZOOM, float(template['motion_preferences'].get('max_zoom') or 1.08))
                composed = compose_camera_trajectory(
                    existing_cam,
                    beats_output_s=peaks,
                    style_zoom_cap=style_zoom,
                    aspect_ratio=float(m.get('aspect_ratio', 9/16)),
                    src_w=int(width),
                    src_h=int(height),
                    style='podcast_dynamic',
                )
                composed['meta'] = {
                    **(composed.get('meta') or {}),
                    'method': 'learned_face_geometry',
                    'basis': basis,
                    'authoritative_speaker_tracking_preserved': True,
                    'model_calls': 0,
                    'contextual_punch_peaks_s': peaks,
                }
                video['camera'] = composed
            else:
                video['camera'] = {'fps': 25, 'frames': [crop_pixels(crop, width, height, even=True)], 'meta': {'method': 'learned_face_geometry', 'basis': basis}}
                if observations:
                    from ..clipping_styles import source_time
                    ranges = [(a/1000, b/1000) for a, b in (timeline.get('edit_decisions') or {}).get('retained_ranges_ms') or [[0, timeline.get('duration_ms', 10000)]]]
                    frames = []; counts = Counter()
                    rate = _preference(template['motion_preferences']['observed']['punch_ins_per_10s'])
                    peaks = []
                    if isinstance(rate, (int, float)) and not manual.get('camera') and not manual.get('motion'):
                        limit = min(6, round(min(2., rate)*timeline['duration_ms']/10000))
                        for t in (timeline.get('layout_plan') or {}).get('meaningful_beats_s') or []:
                            if 1 <= t <= timeline['duration_ms']/1000-1 and all(abs(t-p) >= 4 for p in peaks): peaks.append(t)
                            if len(peaks) >= limit: break
                        if limit == 0: peaks = []
                    for index in range(max(1, round(timeline['duration_ms']/40))):
                        source_t = source_time(index/25, ranges)
                        obs = min(observations, key=lambda o: abs(o['timestamp']-source_t))
                        face_boxes = [f['bbox'] for f in obs.get('faces') or [] if f.get('confidence', 0) >= .8 and box(f.get('bbox'))] if abs(obs['timestamp']-source_t) <= 1.25 else []
                        c, why = face_crop(width, height, m.get('aspect_ratio', 9/16), face_boxes, target('face_scale'), target('face_position'))
                        if len(face_boxes) == 1 and peaks:
                            pulse = max(max(0., 1-abs(index/25-p)/.7) for p in peaks)
                            factor = 1+min(.08, template['motion_preferences']['max_zoom']-1)*pulse
                            zoom = {**c, 'width': c['width']/factor, 'height': c['height']/factor}
                            zoom.update(x=c['x']+(c['width']-zoom['width'])/2, y=c['y']+(c['height']-zoom['height'])/2)
                            f = face_boxes[0]
                            if zoom['x'] <= f['x'] and zoom['y'] <= f['y'] and zoom['x']+zoom['width'] >= f['x']+f['width'] and zoom['y']+zoom['height'] >= f['y']+f['height']: c = zoom
                        frames.append(crop_pixels(c, width, height, even=True)); counts[why] += 1
                    video['camera'] = {'fps': 25, 'frames': frames, 'meta': {'method': 'learned_face_geometry', 'basis': dict(counts), 'model_calls': 0, 'contextual_punch_peaks_s': peaks}}
                    if counts['two_person_context'] or counts['face_does_not_fit_target']:
                        # Without speaker attribution, never crop the conversation to an arbitrary person.
                        full, _ = face_crop(width, height, width/height, [], None, None)
                        video['source_crop'] = full
                        video['camera']['frames'] = [crop_pixels(full, width, height, even=True)]
                        video['camera']['meta'].update(fallback='full_context_for_face_safety', contextual_punch_peaks_s=[])
    if not manual.get('caption'):
        for item in timeline['tracks']['captions']:
            explicit = overrides.get('caption_settings_manual_fields') or []
            style = item['style']; names = {'font': 'font', 'size': 'size', 'text': 'base_color', 'active': 'active_color', 'stroke': 'stroke_color', 'shadow': 'shadow_color'}
            preserved = {dest: style[dest] for key, dest in names.items() if dest in style and (key in explicit or manual.get('caption_settings') or key == 'font' and manual.get('font'))}
            if manual.get('caption_placement'):
                preserved.update({k: style[k] for k in ('position', 'layout_positions') if k in style})
            style.update(font=cap['font'], size=cap['size'], position={'x': cap['x'], 'y': cap['y']}, auto_position=False, position_explicit=True,
                         max_lines=2, words_per_group=cap['max_words'], words_per_phrase=cap['max_words'], max_characters=32,
                         uppercase=cap['uppercase'], base_color=cap['color'], active_color=cap['accent'], background_style='none', stroke_width=2, shadow=1)
            grammar = template['caption_grammar']
            for key, dest in [('line_count', 'max_lines'), ('stroke', 'stroke_width'), ('shadow', 'shadow')]:
                f = grammar[key]
                if f['state'] in {'CONFIRMED', 'SUPPORTED'} and isinstance(f['value'], (int, float)) and not isinstance(f['value'], bool):
                    style[dest] = max(1, min(3, round(f['value'])))
            if grammar['background_box']['state'] in {'CONFIRMED', 'SUPPORTED'} and grammar['background_box']['value'] is True: style['background_style'] = 'soft_box'
            emphasis = grammar['active_word_emphasis']
            if emphasis['state'] in {'CONFIRMED', 'SUPPORTED'} and isinstance(emphasis['value'], bool):
                style['active_word_style'] = 'color' if emphasis['value'] else 'none'
            style.pop('layout_positions', None); style.update(preserved)
            style['placement_provenance'] = {'source': 'learned_template', 'template_id': template['template_id'], 'preview_only': allow_preview}
    if not manual.get('headline'):
        for item in timeline['tracks']['headline']:
            item.update(position={'x': hook['x'], 'y': hook['y']}, scale=1)
            item['style'].update(font=hook['font'], size=hook['size'], fill=hook['fill'], template_hook=hook)
    timeline['learned_style_plan'] = {'schema_version': 'reference_style_create_bridge_v1', 'template_id': template['template_id'],
        'profile_id': template['profile_id'], 'preview_only': allow_preview, 'field_states': deepcopy(template['field_states']),
        'source_face_boxes': deepcopy(list(faces)),
        'source_face_observations': deepcopy(list(observations)),
        'preferences': {k: deepcopy(template[k]) for k in ('motion_preferences', 'layout_behavior', 'broll_preferences', 'audio_preferences')},
        'warnings': template['warnings']}
    return timeline


def style_registry():
    import os
    from pathlib import Path
    from ..dataset_factory.registry import DatasetRegistry
    return DatasetRegistry(os.environ.get('IDEOGEN_DATASET_REGISTRY', str(Path(__file__).resolve().parents[3]/'data/dataset_registry/ideogen_dataset')))


def persist_styles(registry, profiles):
    from ..dataset_factory.calibration_contracts import LearnedStyleRecord, LearnedStyleCatalogRecord
    from .automated.assets import Assets
    assets = Assets(registry); existing = {r['template_id'] for r in registry.read('learned_styles')}
    templates = []
    for profile in profiles:
        template = learned_template(profile); templates.append(template)
        if template['template_id'] in existing: continue
        registry.append('learned_styles', LearnedStyleRecord(template_id=template['template_id'], profile_id=profile['profile_id'],
            population=profile['population'], cluster=profile['cluster'], profile=assets.json(profile, 'reference_style_profile_v1'),
            template=assets.json(template, 'learned_creative_template_v1'), baseline_ids=profile['provenance']['baseline_ids']))
        existing.add(template['template_id'])
    ids = [t['template_id'] for t in templates]; catalog_id = 'style_catalog_' + digest(ids)[:24]
    history = registry.read('learned_style_catalogs')
    if not history or history[-1]['template_ids'] != ids:
        # Re-publishing an older set is a new catalog event, not a profile rewrite.
        registry.append('learned_style_catalogs', LearnedStyleCatalogRecord(catalog_id+'_'+str(len(history)), ids))
    return templates


def load_template(template_id, registry=None):
    import re
    from .calibration import asset
    if not isinstance(template_id, str) or not re.fullmatch(r'learned_[a-f0-9]{24}', template_id): raise ValueError('Invalid learned template ID')
    reg = registry or style_registry()
    row = next((r for r in reg.read('learned_styles') if r['template_id'] == template_id), None)
    if not row: raise ValueError('Learned style is unavailable; select another template')
    template = asset(reg, row['template'])
    if template['template_id'] != template_id: raise ValueError('Learned template identity mismatch')
    return template


def style_catalog(registry):
    from .calibration import asset
    history = registry.read('learned_style_catalogs')
    if not history: return []
    rows = {r['template_id']: r for r in registry.read('learned_styles')}
    return [asset(registry, rows[identifier]['template']) for identifier in history[-1]['template_ids']]


def rebuild_styles(registry):
    from .calibration import baseline_result
    # Frozen Analyzer outputs only. No detector/model invocation, even on rebuild.
    baselines = {b['reference_id']: b for b in registry.read('calibration_baselines')}
    profiles = build_profiles([(b, baseline_result(registry, b)) for b in baselines.values()], registry.read('observation_reviews'))
    return persist_styles(registry, profiles)


def resolve_learned(timeline, *, faces=(), observations=()):
    template_id = (timeline['generation_config_snapshot'].get('layout') or {}).get('learned_template_id')
    if not template_id: return timeline
    plan = timeline.get('learned_style_plan') or {}
    return apply_style_timeline(timeline, load_template(template_id), faces=faces or plan.get('source_face_boxes') or (),
                                observations=observations or plan.get('source_face_observations') or ())


def configure_learned(config):
    """Use existing policies; never choose new media or enable unavailable assets."""
    result = deepcopy(config); layout = result.setdefault('layout', {})
    template = load_template(layout['learned_template_id'])
    overrides = result.setdefault('user_overrides', {}); manual = overrides.get('manual_choices') or {}
    if not template['execution_enabled'] and not overrides.get('allow_preview_style'):
        raise ValueError('Learned style needs human review before CREATE')
    if not manual.get('layout'):
        layout.update(target_aspect_ratio='9:16', clipping_style='talking_head', render_profile='fast', title_space='overlay')
        layout.pop('clip_style_preset_id', None)
    if not manual.get('crop'): result.pop('source_crop', None)
    if not manual.get('caption'):
        result.setdefault('captions', {})['preset_id'] = template['rules']['caption']['preset']
    # Preferences stay soft: the existing semantic layout planner selects relevant local assets.
    mode = template['broll_preferences']['mode']
    if mode['state'] in {'CONFIRMED', 'SUPPORTED'} and not manual.get('broll'):
        result.setdefault('broll', {}).setdefault('presentation', {'FULL': 'replace', 'full': 'replace', 'OVERLAY': 'overlay', 'overlay': 'overlay'}.get(mode['value'], 'mixed'))
    return result
