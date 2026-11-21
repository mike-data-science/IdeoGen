"""Bounded opt-in whole-unit group review; model approval never certifies a cut."""
import hashlib
import json
import re
import time

from .edit_integrity import assess_retained_support, QUALIFICATION
from .retention_semantic_decision import source_units
from .retention_planner.semantic_continuity_guard_v1 import assess_cut
from .retention_planner.planner_safety_pass_v1 import speech, words_in

VERSION = 'structured_groups_v1'
LIMIT = 12
FAMILIES = ('low_relevance', 'topic_shift', 'repeated_opening', 'host_interjection')
PROMPT = '''Review candidate deletions from ONE source clip. Use supplied group IDs only.
Approve a group only when deleting its ENTIRE text preserves the central answer, its
necessary context, qualifications, numbers, causes, references and payoff. A self-contained
side story can be optional without repeating information elsewhere. Low lexical similarity
is only a discovery hint, never evidence of irrelevance. Reject or abstain when unsure.
Return one decision per group: approve/reject/abstain, integer preference rank (lower is
preferred; ties allowed), reason, and evidence_quote copied exactly from that group's text.
Never propose other cuts, timestamps, reordered or rewritten speech. Prefer faithful speech
to shorter duration. Do not approve two alternatives merely to reach a target length.'''
SCHEMA = {'type':'object','properties':{'decisions':{'type':'array','maxItems':LIMIT,'items':{
    'type':'object','properties':{'group_id':{'type':'string'},'decision':{'type':'string','enum':['approve','reject','abstain']},
    'rank':{'type':'integer','minimum':0},'reason':{'type':'string'},'evidence_quote':{'type':'string'}},
    'required':['group_id','decision','rank','reason','evidence_quote'],'additionalProperties':False}}},
    'required':['decisions'],'additionalProperties':False}


def subtract(spans, removal):
    a,b=removal
    return [[x,y] for lo,hi in spans for x,y in [(lo,min(hi,a)),(max(lo,b),hi)] if y>x]


def guard(candidate, spans, group, segments, semantics):
    a,b=group['source_s']
    if not any(x<=a and b<=y for x,y in spans): return {'approved':False,'reason':'not_wholly_retained'}
    trial=subtract(spans,[a,b])
    if not trial or trial[0][0]!=candidate['start'] or trial[-1][1]!=candidate['end']:
        return {'approved':False,'reason':'endpoint_protection'}
    support=assess_retained_support(candidate,trial,segments,semantics)
    if not support['approved']: return {'approved':False,'reason':'source_support','evidence':support}
    if QUALIFICATION.search(group['text']): return {'approved':False,'reason':'qualification_review_required'}
    left=' '.join(speech(segments,x,min(y,a)) for x,y in trial if x<a)
    right=' '.join(speech(segments,max(x,b),y) for x,y in trial if y>b)
    continuity=assess_cut(left,group['text'],right,words_in(segments,a,b))
    return {'approved':continuity['classification']=='safe','reason':'continuity','evidence':continuity}


def discover(candidate, segments, semantics):
    """TF-IDF is lexical relevance, not a learned semantic relevance claim."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    units=source_units(candidate,segments)
    durable=(semantics or {}).get('semantic_units',[])
    for u in units:
        a,b=u['source_s']
        matches=[d for d in durable if d['start_ms']/1000<=a and b<=d['end_ms']/1000]
        u['durable_unit_id']=matches[0]['semantic_unit_id'] if len(matches)==1 else None
    hook_ids=set(candidate.get('hook_basis_unit_ids') or [])
    hook=' '.join(d.get('transcript','') for d in durable if d['semantic_unit_id'] in hook_ids)
    hook=hook or next((u['text'] for u in units if '?' in u['text']),units[0]['text'] if units else '')
    signals={'low_relevance':{'available':False},'topic_shift':{'available':False},
             'repeated_opening':{'available':True},'host_interjection':{'available':True}}
    relevance=[1.]*len(units);adjacent=[1.]*len(units)
    try:
        matrix=TfidfVectorizer(stop_words='english',ngram_range=(1,2)).fit_transform([hook]+[u['text'] for u in units])
        relevance=(matrix[1:]@matrix[0].T).toarray().ravel().tolist()
        adjacent=[1.]+[float((matrix[i]@matrix[i+1].T).toarray()[0,0]) for i in range(1,len(units))]
        signals['low_relevance']={'available':True,'method':'local_tfidf_word_1_2','threshold':.15,'scores':relevance,'hook':hook}
        signals['topic_shift']={'available':True,'method':'adjacent_tfidf','threshold':.08,'scores':adjacent}
    except ValueError: signals['low_relevance']['reason']=signals['topic_shift']['reason']='empty_vocabulary'
    pools={f:[] for f in FAMILIES};seen={}
    def add(family, members, strength):
        if not members or len(members)>8:return
        a,b=members[0]['source_s'][0],members[-1]['source_s'][1]
        if b-a>30:return
        key=(a,b)
        if key not in seen:
            identity=[VERSION,hashlib.sha256(json.dumps(segments,sort_keys=True).encode()).hexdigest(),candidate.get('source_sha256'),candidate.get('source_id'),candidate.get('candidate_id'),[(u['durable_unit_id'],u['source_s'],u['text']) for u in members]]
            seen[key]={'group_id':hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()[:20],
                'source_s':[a,b],'unit_ids':[u['unit_id'] for u in members],'durable_unit_ids':[u['durable_unit_id'] for u in members],
                'text':' '.join(u['text'] for u in members),'families':[],'strength':strength,
                'mapping_valid':all(u['durable_unit_id'] and u['sentence_closed'] for u in members)}
        g=seen[key]
        if family not in g['families']:g['families'].append(family);pools[family].append(g)
    protected=set().union(*(set(candidate.get(k) or []) for k in ('hook_basis_unit_ids','setup_context_unit_ids','required_context_unit_ids','payoff_reveal_unit_ids')))
    # Maximal low-relevance runs; bounded chunks, not every sliding window.
    run=[]
    for i,u in enumerate(units):
        if relevance[i]<=.15 and u['durable_unit_id'] not in protected:run.append(u)
        else:
            for n in range(0,len(run),8):add('low_relevance',run[n:n+8],1-min(relevance or [1]))
            run=[]
    for n in range(0,len(run),8):add('low_relevance',run[n:n+8],1.)
    for i,u in enumerate(units):
        prefix=re.findall(r'\w+',u['text'].casefold())[:4]
        if len(prefix)>=3 and any(re.findall(r'\w+',v['text'].casefold())[:4]==prefix for v in units[i+1:]):add('repeated_opening',[u],1.)
        if i and len(u['text'].split())<=8 and u.get('speaker')!=units[i-1].get('speaker'):add('host_interjection',[u],1.)
        if i and adjacent[i]<.08:
            end=next((j for j in range(i+1,min(i+8,len(units))) if adjacent[j]<.08),min(i+8,len(units)))
            add('topic_shift',units[i:end],1-adjacent[i])
    all_groups=list(seen.values());spans=[[candidate['start'],candidate['end']]]
    for g in all_groups:
        g['prefilter']=guard(candidate,spans,g,segments,semantics) if g['mapping_valid'] else {'approved':False,'reason':'unresolved_durable_mapping'}
    eligible=[]
    for f in FAMILIES:
        pools[f]=sorted([g for g in pools[f] if g['prefilter']['approved']],key=lambda g:(-g['strength'],g['source_s'][0],g['group_id']))
    while any(pools.values()) and len(eligible)<LIMIT:
        for f in FAMILIES:
            while pools[f]:
                g=pools[f].pop(0)
                if g not in eligible:eligible.append(g);break
            if len(eligible)==LIMIT:break
    for f in FAMILIES:signals[f]['generated']=sum(f in g['families'] for g in all_groups)
    return {'version':VERSION,'units':units,'signals':signals,'groups':all_groups,'eligible':eligible,
            'cap_excluded_ids':[g['group_id'] for g in all_groups if g['prefilter']['approved'] and g not in eligible],
            'prefilter_eligible_count':sum(g['prefilter']['approved'] for g in all_groups)}


def validate(response, groups):
    decisions=response['decisions'];known={g['group_id']:g for g in groups};seen=set()
    for index,d in enumerate(decisions):
        gid=d['group_id'];rank=d['rank']
        if gid not in known or gid in seen or d['decision'] not in {'approve','reject','abstain'}:raise ValueError('Unknown, duplicate or invalid group decision')
        if isinstance(rank,bool) or not isinstance(rank,int) or rank<0:raise ValueError('Invalid rank')
        if not isinstance(d['reason'],str) or not isinstance(d['evidence_quote'],str):raise ValueError('Invalid evidence')
        if not d['evidence_quote'] or d['evidence_quote'] not in known[gid]['text']:raise ValueError('Ungrounded quote')
        # An approval whose own explanation says the cut harms the story is
        # an editorial abstention, not a schema failure or a reason to retry.
        if d['decision']=='approve' and re.search(r'provides essential|remov\w*.*(?:significantly|negatively)|would.*(?:harm|lose)|should.*(?:keep|retain)', d['reason'], re.I):
            d=dict(d,decision='abstain',consistency_hold='approval_reason_describes_harm')
            decisions[index]=d
        seen.add(gid)
    if seen!=set(known):raise ValueError('Every group needs a decision')
    return sorted(decisions,key=lambda d:(d['rank'],d['group_id']))


def review(candidate, segments, semantics, client, execute_gate=None):
    started=time.perf_counter();result=discover(candidate,segments,semantics)
    groups=result['eligible'];attempts=[];decisions=[]
    prompt=PROMPT+'\n'+json.dumps({'transcript':result['units'],'groups':groups},ensure_ascii=False)
    if groups:
        for _ in range(2):
            attempt={'prompt':prompt,'schema':SCHEMA};attempts.append(attempt)
            try:
                attempt['response']=client.generate_json(prompt,SCHEMA)
                decisions=validate(attempt['response'],groups);break
            except Exception as e:attempt['error']=f'{type(e).__name__}: {e}'
    spans=[[candidate['start'],candidate['end']]];audit=[];by_id={g['group_id']:g for g in groups}
    for d in decisions:
        g=by_id[d['group_id']];row={**d,'source_s':g['source_s'],'executed':False};audit.append(row)
        if d['decision']!='approve':continue
        check=guard(candidate,spans,g,segments,semantics);row['cumulative_guard']=check
        if not check['approved']:continue
        trial=subtract(spans,g['source_s'])
        if execute_gate is not None:
            row['execution_gate']=execute_gate(trial)
            if not row['execution_gate']['approved']:continue
        spans=trial;row['executed']=True
    eligible_count=result['prefilter_eligible_count']
    result.update(retained_spans=spans,attempts=attempts,audit=audit,calls=len(attempts),
        cap_exclusion_rate=len(result['cap_excluded_ids'])/eligible_count if eligible_count else 0.,
        effective_generation=client.generation_metadata() if hasattr(client,'generation_metadata') else {},
        wall_seconds=time.perf_counter()-started)
    return result
