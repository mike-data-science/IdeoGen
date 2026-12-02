"""Persistent portrait gaming splits with explicit, disjoint source regions."""
import copy
import math
from pathlib import Path

VERSION = 'gaming_split_v1'
MAX_TOP_SHARE = .60
DEFAULT_FACECAM_SHARE = .40


def camera_exclusion(width, height, facecam):
    margin = max(8, int(min(width, height) * .008) // 2 * 2)
    x, y, w, h = facecam
    left, top = max(0, x - margin), max(0, y - margin)
    right, bottom = min(width, x + w + margin), min(height, y + h + margin)
    return [left, top, right - left, bottom - top]


def rect(value, label):
    if not isinstance(value, (list, tuple)) or len(value)!=4:
        raise ValueError(f'{label} requires normalized [x, y, width, height]')
    if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in value):
        raise ValueError(f'{label} must contain finite numbers')
    x,y,w,h=map(float,value)
    if x<0 or y<0 or w<=0 or h<=0 or x+w>1.0000001 or y+h>1.0000001:
        raise ValueError(f'{label} must stay within the source frame')
    return [x,y,w,h]


def validate(options):
    if not isinstance(options,dict):raise ValueError('gaming_split must be an object')
    result=copy.deepcopy(options);mode=result.get('mode','facecam_game')
    if mode not in {'facecam_game','source_gameplay'}:raise ValueError('Unknown gaming split mode')
    ratio=result.get('top_share',DEFAULT_FACECAM_SHARE if mode=='facecam_game' else .5)
    if isinstance(ratio,bool) or not isinstance(ratio,(int,float)) or not math.isfinite(ratio) or not .2<=ratio<=MAX_TOP_SHARE:
        raise ValueError('top_share must be between 0.2 and 0.6')
    result.update(mode=mode,top_share=float(ratio))
    if mode=='facecam_game':
        result['facecam']=rect(result.get('facecam'),'facecam (select the entire camera panel, not just the face)')
        if result.get('game_crop') is not None:result['game_crop']=rect(result['game_crop'],'game_crop')
        if not isinstance(result.get('adaptive_fit', True), bool):
            raise ValueError('adaptive_fit must be a boolean')
        result.setdefault('gameplay_view', 'crop' if result.get('game_crop') else 'center')
        result.setdefault('adaptive_fit', False)
        if result['gameplay_view'] not in {'center', 'full', 'crop'}:
            raise ValueError('gameplay_view must be center, full or crop')
        if result['gameplay_view'] != 'crop' and result.get('game_crop'):
            raise ValueError('An explicit gameplay crop requires the crop view')
    else:
        if not isinstance(result.get('gameplay_asset'),str) or not result['gameplay_asset'].strip():raise ValueError('Choose a local gameplay video')
        if result.get('source_crop') is not None:result['source_crop']=rect(result['source_crop'],'source_crop')
    offset=result.get('gameplay_start_s',0.)
    if isinstance(offset,bool) or not isinstance(offset,(int,float)) or not math.isfinite(offset) or offset<0:
        raise ValueError('gameplay_start_s must be non-negative')
    result['gameplay_start_s']=float(offset)
    return result


def pixels(box, width, height):
    x,y,w,h=rect(box,'crop')
    # Round outward: exclusion must include all camera-panel pixels.
    left=max(0,int(math.floor(x*width/2))*2);top=max(0,int(math.floor(y*height/2))*2)
    right=min(width//2*2,int(math.ceil((x+w)*width/2))*2)
    bottom=min(height//2*2,int(math.ceil((y+h)*height/2))*2)
    if right-left<2 or bottom-top<2:raise ValueError('Crop is smaller than two pixels')
    return [left,top,right-left,bottom-top]


def overlaps(a,b):
    return min(a[0]+a[2],b[0]+b[2])>max(a[0],b[0]) and min(a[1]+a[3],b[1]+b[3])>max(a[1],b[1])


def fit_inside(box, ratio, center=None):
    x,y,w,h=box
    cw=min(w,int(h*ratio)//2*2);ch=min(h,int(cw/ratio)//2*2)
    if cw<2 or ch<2:raise ValueError('No usable gameplay region remains')
    if center is None:
        center = (x + w / 2, y + h / 2)
    left = max(x, min(x + w - cw, round((center[0] - cw / 2) / 2) * 2))
    top = max(y, min(y + h - ch, round((center[1] - ch / 2) / 2) * 2))
    return [left, top, cw, ch]


def game_region(width,height,facecam,ratio,manual=None):
    # An eight-pixel minimum margin guards borders and scaling bleed.
    x, y, w, h = camera_exclusion(width, height, facecam)
    ex = [x, y, x + w, y + h]
    if manual is not None:
        crop=pixels(manual,width,height)
        exclusion=[ex[0],ex[1],ex[2]-ex[0],ex[3]-ex[1]]
        if overlaps(crop,exclusion):raise ValueError('Gameplay crop includes the facecam exclusion region')
        return fit_inside(crop,ratio)
    candidates=[[0,0,ex[0]//2*2,height//2*2],[(ex[2]+1)//2*2,0,(width-(ex[2]+1)//2*2)//2*2,height//2*2],
                [0,0,width//2*2,ex[1]//2*2],[0,(ex[3]+1)//2*2,width//2*2,(height-(ex[3]+1)//2*2)//2*2]]
    fitted=[]
    center = (width / 2, height / 2)
    for box in candidates:
        try:fitted.append(fit_inside(box,ratio,center))
        except ValueError:pass
    if not fitted:raise ValueError('Facecam covers the source; choose a smaller panel or another clip')
    # Keep the center of the game when it is outside the camera panel, then
    # prefer the largest crop to preserve the widest available action area.
    def rank(box):
        left, top, crop_width, crop_height = box
        contains_center = left <= center[0] < left + crop_width and top <= center[1] < top + crop_height
        distance = abs(left + crop_width / 2 - center[0]) + abs(top + crop_height / 2 - center[1])
        return contains_center, crop_width * crop_height, -distance

    return max(fitted, key=rank)


def resolve_gameplay_fit(source_size, facecam, options, out_w, out_h):
    def crop_for(top):
        return game_region(*source_size, facecam, out_w / (out_h - top), options.get('game_crop'))

    requested = max(2, int(out_h * options['top_share']) // 2 * 2)
    base = crop_for(requested)
    if not options.get('adaptive_fit', True):
        return requested, base

    # A shorter gameplay pane is wider in source coordinates. Only widen it
    # when doing so preserves gameplay area and at least 90% of its height.
    eligible = [(requested, base)]
    ceiling = int(out_h * MAX_TOP_SHARE) // 2 * 2
    step = max(2, round(out_h / 200) * 2)
    for top in [*range(requested + step, ceiling, step), ceiling]:
        if top <= requested:
            continue
        try:
            crop = crop_for(top)
        except ValueError:
            continue
        if crop[3] >= .90 * base[3] and crop[2] * crop[3] >= base[2] * base[3]:
            eligible.append((top, crop))
    widest = max(crop[2] for _, crop in eligible)
    if widest < 1.05 * base[2]:
        return requested, base
    return next((top, crop) for top, crop in eligible if crop[2] >= max(1.05 * base[2], .98 * widest))


def facecam_geometry(source_size, facecam, options, out_w, out_h):
    if options.get('gameplay_view') == 'crop':
        top, crop = resolve_gameplay_fit(source_size, facecam, options, out_w, out_h)
        return top, crop, None

    width, height = source_size
    top = max(2, int(out_h * options['top_share']) // 2 * 2)
    if options.get('gameplay_view') == 'center':
        bounds = [0, 0, width // 2 * 2, height // 2 * 2]
        return top, fit_inside(bounds, out_w / (out_h - top)), None

    mask = camera_exclusion(width, height, facecam)
    if mask[2:] == [width, height]:
        raise ValueError('Facecam covers the source; choose a smaller panel or another clip')
    return top, [0, 0, width, height], mask


def attach(timeline, options, *, project_dir=None):
    options=validate(options);video=timeline['tracks']['video'][0];source=video['source']
    w,h=int(source['width']),int(source['height'])
    plan={'version':VERSION,'options':options,'source_size':[w,h],'source_audio_only':True,
          'background_time_basis':'continuous_output_time','facecam_geometry':'explicit_static_panel'}
    if options['mode']=='facecam_game':
        plan['primary_crop_px']=pixels(options['facecam'],w,h)
        top, plan['game_crop_px'], plan['gameplay_mask_px'] = facecam_geometry((w, h), plan['primary_crop_px'], options, 1080, 1920)
        plan['effective_top_share'] = top / 1920
    else:
        if project_dir is not None:
            from .artifact_paths import require_creative_asset
            path = require_creative_asset(project_dir, options['gameplay_asset'], 'Gameplay video')
        else:
            path = Path(options['gameplay_asset']).expanduser().resolve()
        if not path.is_file():raise ValueError('Gameplay video does not exist')
        if path==Path(source['asset']).expanduser().resolve():raise ValueError('Use facecam_game for two crops of the same source; background mode requires a separate gameplay video')
        from .ingest.normalize import probe
        media=probe(path)
        if options['gameplay_start_s']>=media.duration_sec:raise ValueError('Gameplay offset exceeds video duration')
        plan['gameplay_asset']=str(path);plan['gameplay_size']=[media.width,media.height]
        plan['primary_crop_px']=pixels(options.get('source_crop',[0,0,1,1]),w,h)
    timeline['gaming_split']=plan
    timeline['render_profile']={'id':'gaming_split_1080','width':1080,'height':1920}
    # The persistent gaming layout owns geometry; existing captions/audio/overlays remain tracks.
    video['viewport'].update(position={'x':.5,'y':.5},width=1.,height=1.,corner_radius=0,fit_mode='fill',crop={})
    video.pop('source_crop',None)
    timeline.pop('layout_plan',None);timeline.pop('dynamic_layout_plan',None)
    headlines = timeline['tracks'].get('headline') or []
    if headlines:
        timeline['thumbnail_headline'] = {**headlines[0], 'position': {'x': .5, 'y': .78}}
        timeline['tracks']['headline'] = []
    for item in timeline['tracks'].get('captions',[]):
        seam = plan.get('effective_top_share', options['top_share'])
        item['style'].update(position={'x':.5,'y':seam+.045},layout_positions=[],auto_position=False,position_explicit=True)
    return timeline


def graph(plan, out_w, out_h, background_index):
    opts=plan['options'];top=max(2,int(out_h*opts['top_share'])//2*2)
    primary=plan['primary_crop_px'];x,y,w,h=primary
    filters=[];assets=[]
    mask = None
    if opts['mode']=='facecam_game':
        filters.append('[vc]split=2[gaming-primary][gaming-background]')
        top, secondary, mask = facecam_geometry(plan['source_size'], primary, opts, out_w, out_h)
    else:
        filters.append('[vc]null[gaming-primary]')
        filters.append(f'[{background_index}:v]setpts=PTS-STARTPTS,trim=duration={{duration}}[gaming-background]')
        secondary=[0,0,*plan['gameplay_size']]
        assets=[({'asset':plan['gameplay_asset'],'kind':'video','loop_for_gaming':True,'source_start_s':opts['gameplay_start_s']},{'start_s':0,'end_s':0})]
    bottom = out_h - top
    plan['render_geometry']={'output_size':[out_w,out_h],'top_height':top,'bottom_height':bottom,'primary_crop_px':primary,'game_crop_px':secondary,'gameplay_mask_px':mask}
    primary_fit='increase' if opts['mode']=='facecam_game' else 'decrease'
    tail=f'crop={out_w}:{top}' if primary_fit=='increase' else f'pad={out_w}:{top}:(ow-iw)/2:(oh-ih)/2:color=black'
    filters.append(f'[gaming-primary]crop={w}:{h}:{x}:{y},scale={out_w}:{top}:force_original_aspect_ratio={primary_fit},{tail},setsar=1,fps=30,settb=AVTB[gaming-top]')
    x,y,w,h=secondary
    if mask:
        mx, my, mw, mh = mask
        fit = min(out_w / w, bottom / h)
        cover = max(out_w / w, bottom / h)
        zoom = min(1.12, cover / fit)
        foreground_w = max(2, round(w * fit * zoom / 2) * 2)
        foreground_h = max(2, round(h * fit * zoom / 2) * 2)
        plan['render_geometry'].update(gameplay_foreground_zoom=round(zoom, 4), gameplay_fill='solid_padding')
        gameplay = (
            f'[gaming-background]drawbox=x={mx}:y={my}:w={mw}:h={mh}:color=0x111318:t=fill,'
            f'scale={foreground_w}:{foreground_h},'
            f'crop=w=\'min(iw,{out_w})\':h=\'min(ih,{bottom})\','
            f'pad={out_w}:{bottom}:(ow-iw)/2:(oh-ih)/2:color=0x111318,setsar=1'
        )
    else:
        gameplay = f'[gaming-background]crop={w}:{h}:{x}:{y},scale={out_w}:{bottom}:force_original_aspect_ratio=increase,crop={out_w}:{bottom},setsar=1'
    filters.append(f'{gameplay},fps=30,settb=AVTB[gaming-bottom]')
    filters.append('[gaming-top][gaming-bottom]vstack=inputs=2:shortest=1[camera]')
    return filters,assets
