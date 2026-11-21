"""Object/style identity over cached OCR. No transcription or image model calls."""
from collections import Counter
from copy import deepcopy
from difflib import SequenceMatcher
import math
import re
from statistics import median
from ..video_intelligence.calibration import digest

VERSION='text_track_identity_v2.0'


def union(spans):
    result=[]
    for row in sorted(spans,key=lambda s:(s['start_ms'],s['end_ms'])):
        a,b=row['start_ms'],row['end_ms']
        if b<=a:continue
        if result and a<=result[-1]['end_ms']:result[-1]['end_ms']=max(result[-1]['end_ms'],b)
        else:result.append({'start_ms':a,'end_ms':b})
    return result


def duration(spans):return sum(s['end_ms']-s['start_ms'] for s in union(spans))
def intersection(spans,other):return duration([{'start_ms':max(a['start_ms'],b['start_ms']),'end_ms':min(a['end_ms'],b['end_ms'])} for a in spans for b in other])
def norm(text):return ' '.join(re.findall(r'\w+',str(text or '').lower()))
def sources(row):return sorted(set([str(row.get('event_id') or row.get('id') or digest(row)),*map(str,row.get('evidence_refs') or []),*map(str,row.get('source_observation_ids') or [])]))


def geometry(a,b):
    if not a or not b:return None
    if not all(k in a and k in b for k in ('x','y','width','height')):return None
    overlap=max(0,min(a['x']+a['width'],b['x']+b['width'])-max(a['x'],b['x']))*max(0,min(a['y']+a['height'],b['y']+b['height'])-max(a['y'],b['y']))
    iou=overlap/max(1e-8,a['width']*a['height']+b['width']*b['height']-overlap)
    distance=math.hypot(a['x']+a['width']/2-b['x']-b['width']/2,a['y']+a['height']/2-b['y']-b['height']/2)
    return iou,distance


def deduplicate(rows):
    output=[]
    for original in sorted(rows,key=lambda r:(r['start_ms'],r['end_ms'],digest(r))):
        row=deepcopy(original);row['_refs']=sources(row)
        same=None
        for p in reversed(output):
            if p['start_ms']<row['start_ms']-50:break
            g=geometry(p.get('bbox'),row.get('bbox'))
            identity=p.get('event_id') or p.get('id')
            same_id=bool(identity and identity==(row.get('event_id') or row.get('id'))) or bool(set(p.get('source_observation_ids') or [])&set(row.get('source_observation_ids') or []))
            if abs(p['end_ms']-row['end_ms'])<=50 and ((g and g[0]>=.85 and norm(p.get('text'))==norm(row.get('text'))) or same_id):
                same=p;break
        if same is not None:same['_refs']=sorted(set(same['_refs']+row['_refs']))
        else:output.append(row)
    return output,{'input_observations':len(rows),'logical_observations':len(output),'removed':len(rows)-len(output)}


def role(row,total,endcards):
    a,b=row['start_ms'],row['end_ms'];box=row.get('bbox') or {};old=str(row.get('role') or 'OTHER_TEXT').upper()
    speech=row.get('speech_lexical_overlap');span=b-a;txt=norm(row.get('text'));why=[]
    if any(a>=e['start_ms'] and a<e['end_ms'] for e in endcards):return 'END_CARD_TEXT',['Late text within independently observed end-card candidate']
    if old in {'WATERMARK','LOGO_TEXT','LOWER_THIRD','CALLOUT','END_CARD_TEXT'}:return old,['Cached semantic role preserved']
    if row.get('_speech_active_ratio')==0 and old in {'CAPTION','CAPTIONS'}:old='OTHER_TEXT'
    if ((old in {'CAPTION','CAPTIONS'} and span<=6000) or (isinstance(speech,(int,float)) and speech>=.6 and span<=4000)):
        return 'CAPTION',['Changing/short on-screen text with cached speech alignment or caption evidence']
    small=box.get('height',1)<.09 and box.get('width',1)<.4
    corner=box.get('x',.5)<.2 or box.get('x',.5)+box.get('width',0)>.8
    if span>=max(3000,total*.3) and small and corner and (speech is None or speech<.3):
        return 'WATERMARK',['Persistent small corner object; independent of changing speech; branding identity unverified']
    if old=='HEADLINE' or (span>=2000 and box.get('y',1)<.3 and box.get('width',0)>.3 and box.get('height',0)>.025 and speech is not None and speech<.3):
        return 'HEADLINE',['Persistent prominent top text with low speech overlap / cached headline evidence']
    return 'OTHER_TEXT',['Insufficient evidence to assign semantic text purpose']


def style_conflict(a,b):
    for key in ('capitalization','background_box','stroke','shadow','primary_color'):
        x=a.get(key);y=b.get(key)
        if x is not None and y is not None and x!=y:return True
    x=(a.get('style') or {}).get('dominant_text_color');y=(b.get('style') or {}).get('dominant_text_color')
    return bool(x is not None and y is not None and x!=y)


def affinity(a,b,semantic_role):
    if style_conflict(a,b):return False
    g=geometry(a.get('bbox'),b.get('bbox'))
    if not g:return bool(semantic_role=='CAPTION' and a.get('style') and a.get('style')==b.get('style') and a.get('zone')==b.get('zone') and max(0,b['start_ms']-a['end_ms'])<=1500)
    x,y=a['bbox'],b['bbox'];gap=max(0,b['start_ms']-a['end_ms'])
    gx=x['height']/max(1,a.get('line_count') or 1);gy=y['height']/max(1,b.get('line_count') or 1)
    height_ratio=max(gx,gy)/max(1e-6,min(gx,gy))
    width_ratio=max(x['width'],y['width'])/max(1e-6,min(x['width'],y['width']))
    if semantic_role=='CAPTION':
        # Word width changes naturally. Compare baseline and glyph height rather than phrase width.
        baseline=abs(x['y']+x['height']/2-y['y']-y['height']/2)
        return baseline<=.075 and height_ratio<=1.8
    if gap>2500 and not (semantic_role in {'WATERMARK','LOGO_TEXT'} and gap<=10000):return False
    if not (g[0]>=.35 or g[1]<=.035) or height_ratio>1.7 or width_ratio>1.8:return False
    if a.get('line_count') and b.get('line_count') and abs(a['line_count']-b['line_count'])>1:return False
    ta,tb=norm(a.get('text')),norm(b.get('text'))
    if ta and tb:
        similarity=SequenceMatcher(None,ta,tb,autojunk=False).ratio()
        if similarity<.6 and semantic_role in {'WATERMARK','LOGO_TEXT','HEADLINE'}:return False
        if similarity<.35 and semantic_role=='OTHER_TEXT':return False
    return True


def caption_fragments(rows):
    """Join words from the same OCR phrase before tracking its style."""
    output=[]
    for r in rows:
        match=next((p for p in reversed(output) if p['_role']==r['_role']=='CAPTION' and abs(p['start_ms']-r['start_ms'])<=250
            and abs(p['end_ms']-r['end_ms'])<=250 and geometry(p.get('bbox'),r.get('bbox'))
            and abs(p['bbox']['y']-r['bbox']['y'])<=.06 and not style_conflict(p,r)),None)
        if match:
            a,b=match['bbox'],r['bbox'];x=min(a['x'],b['x']);y=min(a['y'],b['y'])
            match['bbox']={'x':x,'y':y,'width':max(a['x']+a['width'],b['x']+b['width'])-x,'height':max(a['y']+a['height'],b['y']+b['height'])-y}
            match['_refs']=sorted(set(match['_refs']+r['_refs']));match['word_count']=(match.get('word_count') or 1)+(r.get('word_count') or 1)
        else:output.append(deepcopy(r))
    return output


def text_tracks(rows,*,duration_ms,speech,endcards=()):
    clean,stats=deduplicate(rows)
    for row in clean:
        row['_speech_active_ratio']=intersection([row],speech)/max(1,row['end_ms']-row['start_ms']) if speech else None
        row['_role'],row['_role_reasons']=role(row,duration_ms,endcards)
    captions=[r for r in clean if r['_role']=='CAPTION' and r.get('bbox')]
    lanes=Counter(round((r['bbox']['y']+r['bbox']['height']/2)/.075) for r in captions)
    if lanes and lanes.most_common(1)[0][1]>=5:
        lane=lanes.most_common(1)[0][0];primary=[r for r in captions if round((r['bbox']['y']+r['bbox']['height']/2)/.075)==lane]
        for row in clean:
            if row['_role']=='OTHER_TEXT' and affinity(primary[0],row,'CAPTION') and row.get('behavior')=='CHANGING_GEOMETRY' and (len(row.get('change_times_ms',[]))>=2 or (row.get('sample_hits') or 0)>=3) and (row.get('_speech_active_ratio') or 0)>=.6:
                row['_role']='CAPTION';row['_role_reasons']=['Changing glyph geometry follows established speech-caption lane; OCR text unavailable']
        for row in captions:
            if not affinity(primary[0],row,'CAPTION') and any(min(row['end_ms'],r['end_ms'])>max(row['start_ms'],r['start_ms']) for r in clean if r['_role']=='CAPTION' and affinity(primary[0],r,'CAPTION')):
                row['_role']='OTHER_TEXT';row['_role_reasons']=['Competing text object differs from simultaneous speech-caption lane']
    clean=caption_fragments(clean);groups=[]
    for row in clean:
        selected=None
        for group in groups:
            if group[-1]['_role']==row['_role'] and affinity(group[0] if row['_role']=='CAPTION' else group[-1],row,row['_role']):
                selected=group;break
        if selected is None:groups.append([row])
        else:selected.append(row)
    tracks=[]
    for group in groups:
        semantic=group[0]['_role'];observed=union(group);active=deepcopy(observed);gaps=[]
        for a,b in zip(observed,observed[1:]):
            gap={'start_ms':a['end_ms'],'end_ms':b['start_ms']};length=gap['end_ms']-gap['start_ms']
            speaking=intersection([gap],speech)/length if length else 0
            bridge=semantic=='CAPTION' and length<=1500 and speaking>=.8 and not any(intersection([gap],[e]) for e in endcards)
            gaps.append({**gap,'state':'SUPPORTED_BRIDGE' if bridge else 'UNKNOWN','basis':'Matching neighboring caption style + speech continuity' if bridge else 'No verified text observation in this gap'})
            if bridge:active.append(gap)
        active=union(active);observed_ms=duration(observed);active_ms=duration(active);speech_ms=duration(speech)
        confidence=[r['confidence'] for r in group if r.get('confidence') is not None]
        def vals(key):return [r[key] for r in group if r.get(key) is not None]
        def mode(key):return Counter(str(v) for v in vals(key)).most_common(1)[0][0] if vals(key) else None
        sizes=[(r.get('style') or {}).get('relative_font_size') or ((r.get('bbox') or {}).get('height') or 0)/max(1,r.get('line_count') or 1) for r in group];sizes=[v for v in sizes if v]
        evidence=sorted({ref for r in group for ref in r['_refs']});a=min(r['start_ms'] for r in group);b=max(r['end_ms'] for r in group)
        track={'schema_version':'text_track_identity_v2','event_id':'text_v2_'+digest([VERSION,semantic,evidence])[:20],
            'start_ms':a,'end_ms':b,'role':semantic,'zone':mode('zone') or 'unknown','active_intervals':active,'observed_intervals':observed,'gaps':gaps,
            'identity_basis':'Spatial/style affinity; OCR similarity for persistent objects; caption words may change',
            'role_reasons':sorted({why for r in group for why in r['_role_reasons']}),
            'bbox_samples':[r['bbox'] for r in group if r.get('bbox')],
            'placement_distribution':dict(Counter(r.get('zone','unknown') for r in group)),
            'relative_font_size_range':[min(sizes),max(sizes)] if sizes else None,
            'size_variation':max(sizes)/min(sizes) if sizes and min(sizes)>0 else None,
            'capitalization':mode('capitalization'),'line_count_distribution':dict(Counter(vals('line_count'))),
            'words_per_group':median(vals('word_count')) if vals('word_count') else None,
            'phrase_duration_ms':median(r['end_ms']-r['start_ms'] for r in group),
            'change_cadence_per_10s':(len({r['start_ms'] for r in group})-1)*10000/(b-a) if b>a and len(group)>1 else None,
            'primary_color':vals('primary_color') or [(r.get('style') or {}).get('dominant_text_color') for r in group if (r.get('style') or {}).get('dominant_text_color') is not None] or None,
            'highlight_color':vals('highlight_color') or None,'stroke':vals('stroke') or None,'shadow':vals('shadow') or None,
            'background':vals('background_box') or None,'animation_evidence':vals('behavior') or None,
            'dynamic_styles':[{'start_ms':r['start_ms'],'end_ms':r['end_ms'],**r['style']} for r in group if r.get('style')],
            'font_shortlist':vals('font_family_candidate') or None,'font_exact':'UNKNOWN',
            'confidence':min(confidence) if confidence else None,'evidence_refs':evidence,'fragment_count':len(group),
            'coverage':{'observed_ms':observed_ms,'inferred_ms':active_ms-observed_ms,'active_ms':active_ms,
                'video_ratio':active_ms/duration_ms if duration_ms else None,'observed_video_ratio':observed_ms/duration_ms if duration_ms else None,
                'speech_ratio':intersection(active,speech)/speech_ms if speech_ms else None},
            'uncertainty':['Track identity and bridged gaps remain unreviewed; grouping does not verify font, text content or continuous visibility']}
        tracks.append(track)
    stats['review_tracks']=len(tracks)
    return sorted(tracks,key=lambda r:(r['start_ms'],r['event_id'])),stats
