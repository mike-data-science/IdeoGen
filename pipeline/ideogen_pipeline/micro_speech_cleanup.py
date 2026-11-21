"""Conservative word/pause cleanup. Unknown alignment or unsafe joins remain KEEP."""
import math
import re

FILLERS={'um','uh','erm'}
MIN_CUT_MS=180
PADDING_MS=40


def timed_words(segments):
    words=[]
    for segment in segments:
        for word in segment.get('words') or []:
            try:a=float(word.get('start',-1));b=float(word.get('end',-1))
            except (TypeError,ValueError):continue
            if not(math.isfinite(a) and math.isfinite(b)) or not 0<=a<b:continue
            confidence=word.get('score',word.get('probability',word.get('confidence')))
            words.append({**word,'word':str(word.get('word',word.get('text',''))),'speaker':word.get('speaker',segment.get('speaker')),'start_ms':round(a*1000),'end_ms':round(b*1000),'alignment_confidence':confidence})
    return sorted(words,key=lambda w:(w['start_ms'],w['end_ms']))


def cleanup(segments, retained, *, rms=(), grid_sec=.1, units=(), max_pause_ms=650, retention_pacing=False):
    all_words=timed_words(segments);cuts=[];kept=[]
    def norm(w):return re.sub(r'^[^\w]+|[^\w]+$','',w['word']).casefold()
    def confident(ws, min_conf=.8):return bool(ws) and all(isinstance(w['alignment_confidence'],(int,float)) and not isinstance(w['alignment_confidence'],bool) and math.isfinite(w['alignment_confidence']) and min_conf<=w['alignment_confidence']<=1 and w['end_ms']-w['start_ms']>=40 for w in ws)
    def accept(a,b,reason,ws,left,right):
        min_conf = .65 if reason == 'dead_air' else .8
        min_cut = 120 if retention_pacing and reason == 'dead_air' else MIN_CUT_MS
        if b-a<min_cut or not confident(ws+([left] if left else [])+([right] if right else []), min_conf=min_conf):
            kept.append({'source_start_ms':a,'source_end_ms':b,'reason':reason,'decision':'keep','join_risk':'insufficient_alignment_or_tiny_cut'});return
        actors=[w['speaker'] for w in ws+([left] if left else [])+([right] if right else [])]
        if not actors or any(actor is None or actor!=actors[0] for actor in actors):return
        eff_pad = 20 if retention_pacing else PADDING_MS
        if left and a<left['end_ms']+eff_pad or right and b>right['start_ms']-eff_pad:return
        if ws and (a>ws[0]['start_ms'] or b<ws[-1]['end_ms']):return
        if any(a<c['source_end_ms'] and b>c['source_start_ms'] for c in cuts):return
        cuts.append({'type':'micro_speech_cleanup','source_start_ms':a,'source_end_ms':b,'reason':reason,'confidence':min(float(w['alignment_confidence']) for w in ws+([left] if left else [])+([right] if right else [])),'join_risk':'low','audio_crossfade_ms':20,'boundary_padding_ms':eff_pad,'removed_transcript':' '.join(w['word'] for w in ws),'provenance':{'method':'cached_asr_words_and_pause_safety_v1'}})
    for span in retained:
        lo,hi=span['start_ms'],span['end_ms'];words=[w for w in all_words if lo<=w['start_ms'] and w['end_ms']<=hi]
        for i,w in enumerate(words):
            left=words[i-1] if i else None;right=words[i+1] if i+1<len(words) else None
            if norm(w) in FILLERS and left and right and norm(left) not in {'um','uh','erm'} and norm(right) not in {'um','uh','erm','huh','hum'} and not w['word'].endswith(('!','?','.')):
                if norm(left)==norm(right):
                    before=words[i-2] if i>=2 else None
                    accept(before['end_ms']+PADDING_MS if before else lo,right['start_ms']-PADDING_MS,'repeated_false_start',[left,w],before,right)
                else:accept(w['start_ms']-20,w['end_ms']+20,'filler',[w],left,right)
            # Exact adjacent repetitions only; contrast/numeric emphasis is not a stutter.
            if right and norm(w)==norm(right) and norm(w) not in {'no','never','very','so','yes','more','that','had','will','can','may','do'} and not any(c.isdigit() for c in norm(w)) and not w['word'].endswith(('.','!','?')):
                a=left['end_ms']+PADDING_MS if left else lo
                accept(a,right['start_ms']-PADDING_MS,'repeated_word',[w],left,right)
            for count in (3,2):
                if i+2*count>len(words):continue
                first,second=words[i:i+count],words[i+count:i+2*count]
                if [norm(x) for x in first]!=[norm(x) for x in second] or any(x['word'].endswith(('!','?','.')) for x in first):continue
                if any(norm(x) in {'not','never','no'} or any(c.isdigit() for c in norm(x)) for x in first):continue
                a=left['end_ms']+PADDING_MS if left else lo
                accept(a,second[0]['start_ms']-PADDING_MS,'repeated_phrase',first,left,second[0]);break
            pause_thresh = min(max_pause_ms, 200) if retention_pacing else max_pause_ms
            if left and w['start_ms']-left['end_ms']>=pause_thresh and left['speaker']==w['speaker']:
                if left['word'].endswith(('?','!','…','...')):continue
                protected=any(u.get('primary_story_role') in {'hook','question','reveal','payoff','reaction','conflict','surprise','contrast'} and u.get('start_ms',0)<=w['start_ms'] and u.get('end_ms',0)>=left['end_ms'] for u in units)
                if protected:continue
                if not retention_pacing and not rms:continue
                pad = 40 if retention_pacing else (160 if w['start_ms']-left['end_ms']>=1000 else 120)
                a,b=left['end_ms']+pad,w['start_ms']-pad
                if not retention_pacing:
                    energies=list(rms[max(0,int(a/1000/grid_sec)):int(b/1000/grid_sec)])
                    if not energies or max(energies)>.045:continue
                elif rms:
                    energies=list(rms[max(0,int(a/1000/grid_sec)):int(b/1000/grid_sec)])
                    if energies and max(energies)>.055:continue
                accept(a,b,'dead_air',[],left,w)
    return {'schema_version':1,'cuts':sorted(cuts,key=lambda c:c['source_start_ms']),'kept_candidates':kept,'policy':{'minimum_cut_ms':MIN_CUT_MS,'boundary_padding_ms':PADDING_MS,'missing_confidence':'keep','meaningful_hesitation':'keep','retention_pacing':retention_pacing}}
