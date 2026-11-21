"""Bounded transcript-window retrieval. Similarity never establishes source identity."""
from collections import Counter
from difflib import SequenceMatcher
from math import log
import hashlib,json,re,unicodedata
from time import perf_counter
from .integrity import atomic_json
from ...reverse_edit.transcript_alignment import STOPWORDS
VERSION='asr_window_retrieval_v2.2'
NOISE=STOPWORDS|{'um','uh','erm','hmm','yeah','okay','ok','know','mean','well','just','really','like','right','get','got','going','thing','things'}
NUMBERS=dict(zip('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety'.split(),list(range(21))+[30,40,50,60,70,80,90]))
SCALES={'hundred':100,'thousand':1000,'million':1000000,'billion':1000000000}
def sha(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def normalized(words):
    output=[];i=0
    def token(w):return re.sub(r"[^\w.]",'',unicodedata.normalize('NFKC',str(w.get('token') or w.get('word') or '')).casefold()).strip('.')
    while i<len(words):
        t=token(words[i]);start=i
        if t in {'um','uh','erm'} or not t:i+=1;continue
        if t in NUMBERS or t in SCALES or t.replace('.','',1).isdigit():
            total=current=0;count=0;previous=None
            while i<len(words):
                v=token(words[i])
                if v in NUMBERS or v.replace('.','',1).isdigit():
                    value=NUMBERS[v] if v in NUMBERS else float(v)
                    if previous is not None and (previous in NUMBERS or previous.replace('.','',1).isdigit()):
                        last=NUMBERS[previous] if previous in NUMBERS else float(previous)
                        if not (last in {20,30,40,50,60,70,80,90} and value<10):break
                    current+=value;count+=1
                elif v=='hundred':current=max(1,current)*100
                elif v in SCALES:total+=max(1,current)*SCALES[v];current=0
                else:break
                previous=v;i+=1
            value=total+current;t=str(int(value)) if value==int(value) else str(value)
        else:i+=1
        row={'token':t,'start_ms':words[start]['start_ms'],'end_ms':words[i-1]['end_ms']}
        if output and output[-1]['token']==t:output[-1]['end_ms']=row['end_ms']
        else:output.append(row)
    return output


def content(words):return [w for w in normalized(words) if w['token'] not in NOISE]


def pair_windows(query,source,source_duration):
    """Find an opening anchor, then search residual reference words in the SAME source."""
    q=[w['token'] for w in query];s=[w['token'] for w in source]
    if len(set(q))<3 or len(s)<3:return {'windows':[],'matched_query_indices':[],'phrase_indices':[]}
    remaining=list(q);used=set();phrases=set();windows=[]
    for _ in range(4):
        blocks=[]
        for block in SequenceMatcher(None,s,remaining,autojunk=False).get_matching_blocks():
            first=0
            for j in range(1,block.size+1):
                if j==block.size or source[block.a+j]['start_ms']-source[block.a+j-1]['end_ms']>3000:
                    if j-first>=2:blocks.append(type(block)(block.a+first,block.b+first,j-first))
                    first=j
        if not blocks:break
        best=max(blocks,key=lambda b:(b.size,-b.a,-b.b))
        # Expand around supporting blocks, not a guessed timestamp or the whole source.
        a=max(0,source[best.a]['start_ms']-3000);b=min(source_duration,source[best.a+best.size-1]['end_ms']+3000)
        nearby=[x for x in blocks if source[x.a]['start_ms']<=b and source[x.a+x.size-1]['end_ms']>=a]
        matched=set()
        for block in nearby:
            matched.update(range(block.b,block.b+block.size));phrases.update(range(block.b,block.b+block.size-1))
            a=min(a,max(0,source[block.a]['start_ms']-3000));b=max(b,min(source_duration,source[block.a+block.size-1]['end_ms']+3000))
        used.update(matched);windows.append({'start_ms':a,'end_ms':b,'matched_query_indices':sorted(matched)})
        for index in matched:remaining[index]='__matched_query_'+str(index)
    merged=[]
    for row in sorted(windows,key=lambda w:w['start_ms']):
        if merged and row['start_ms']<=merged[-1]['end_ms']:
            merged[-1]['end_ms']=max(merged[-1]['end_ms'],row['end_ms']);merged[-1]['matched_query_indices']=sorted(set(merged[-1]['matched_query_indices'])|set(row['matched_query_indices']))
        else:merged.append(row)
    return {'windows':merged,'matched_query_indices':sorted(used),'phrase_indices':sorted(phrases)}


class TranscriptIndex:
    def __init__(self,sources):
        self.sources={s.asset_id:s for s in sources};self.words={s.asset_id:content(s.transcript_words) for s in sources}
        self.hashes={s.asset_id:sha(s.transcript_words) for s in sources}
        self.df=Counter(t for rows in self.words.values() for t in set(w['token'] for w in rows))
    def retrieve(self,short,*,cache=None,top_k=3):
        started=perf_counter();query=content(short.transcript_words);qhash=sha(short.transcript_words);candidates=[];hits=misses=0;search_ms=0
        weights=[(1+log((len(self.sources)+1)/(self.df[w['token']]+1)))*(2 if any(c.isdigit() for c in w['token']) else 1) for w in query];total=sum(weights) or 1
        for sid,source in self.sources.items():
            key=sha([VERSION,qhash,self.hashes[sid]]);path=cache/(key+'.json') if cache else None;pair=None
            if path and path.is_file():
                try:
                    saved=json.loads(path.read_text())
                    if saved['key']==key and saved['sha256']==sha(saved['pair']):pair=saved['pair'];hits+=1
                except (OSError,ValueError,KeyError):pass
            if pair is None:
                t=perf_counter();pair=pair_windows(query,self.words[sid],source.duration_ms);search_ms+=(perf_counter()-t)*1000;misses+=1
                if path:atomic_json(path,{'key':key,'sha256':sha(pair),'pair':pair,'negative':not pair['windows']})
            matched=pair['matched_query_indices'];text_score=sum(weights[i] for i in matched)/total
            phrase_score=len(pair['phrase_indices'])/max(1,len(query)-1)
            distinct=len({query[i]['token'] for i in matched});score=.7*text_score+.3*phrase_score
            if distinct<4 or text_score<.3 or score<.28:continue
            windows=[]
            for row in pair['windows']:
                local=sum(weights[i] for i in row['matched_query_indices'])/total
                windows.append({'source_id':sid,'start_ms':row['start_ms'],'end_ms':row['end_ms'],'text_score':round(local,4),'ordered_phrase_score':round(phrase_score,4)})
            candidates.append({'source_id':sid,'score':round(score,4),'text_score':round(text_score,4),'ordered_phrase_score':round(phrase_score,4),
                'windows':windows,'evidence':[{'kind':'asr_weighted_overlap','value':round(text_score,4),'method':'rare_terms_numbers_and_residual_phrase_windows'},
                {'kind':'asr_ordered_phrase_overlap','value':round(phrase_score,4),'method':'bounded_residual_blocks'}]})
        ranked=sorted(candidates,key=lambda r:(-r['score'],-r['ordered_phrase_score'],r['source_id']))[:top_k]
        return ranked,{'asr_retrieval_ms':round((perf_counter()-started)*1000,3),'window_search_ms':round(search_ms,3),'retrieval_cache_hits':hits,'retrieval_cache_misses':misses,'sources_searched':len(self.sources),'candidate_count':len(ranked)}
