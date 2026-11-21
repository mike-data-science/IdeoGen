"""Ground a selected moment's ending and optional thesis in supplied source IDs."""
import copy
import json
import re
import time

from .clip_plan import validated_thesis

VERSION = 'continuation_relations_and_automatic_thesis_v3'
PROMPT = """Classify how EACH continuation relates to the CURRENT ANSWER.
same_answer_outcome: carries out or concludes the same promise, prediction,
argument or story. closing_qualification: a final qualification of that outcome.
Comparative clauses describing how the outcome is achieved are closing
qualifications, including a rhetorical question tag. They are not new reasons.
new_reason_or_backstory: begins explaining why, past history or a new anecdote
after the answer. new_topic: changes subject. uncertain: cannot determine.
A short emphatic sentence does not imply later outcomes are a new topic.
Judge actual meaning; never guess from punctuation. Return relations mapping
EVERY continuation ID to one label. Use supplied IDs only. Return JSON only.
"""
THESIS_PROMPT = """Identify the central claim or outcome of ONE source moment.
If there is a specific opening question, select the speaker's actual answer to
that question. A quotation about a side event must not replace the main answer.
Ignore a small-talk opening. Read the entire moment before selecting a claim.
Return a
thesis of at most 18 words quoted contiguously from thesis_basis_unit_id.
Choose substantive speech, never a filler, reaction, vague pronoun or rhetorical
question. Prefer the speaker's own claim over somebody else's quoted praise.
Preserve uncertainty, attribution, negation, numbers and necessary conditions.
spine_unit_ids carry the claim, needed context, proof, qualifications and payoff.
Keep the spine minimal; do not mark every unit essential just because it is interesting.
digression_unit_ids are whole self-contained side stories unrelated to that
claim, not merely repetitive wording. Keep IDs within the chosen ending.
Hints do not authorize deletion. If no faithful thesis is available, return an
empty thesis and empty ID lists. Never copy a reference edit or invent facts.
"""


def refine_moment(candidate, semantics, client, *, include_thesis=False):
    original = copy.deepcopy(candidate)
    ceiling = min(candidate['end'] + 20, candidate['start'] +
                  ((candidate.get('duration_contract') or {}).get('max_duration_ms') or 90000)/1000)
    if candidate.get('next_topic_boundary_ms'):
        ceiling = min(ceiling, candidate['next_topic_boundary_ms']/1000)
    story = next((s for s in semantics.get('story_segments', []) if s['story_id']==candidate['story_id']), {})
    permitted = set(story.get('semantic_unit_ids') or candidate['semantic_unit_ids'])
    units = sorted((u for u in semantics['semantic_units'] if u['semantic_unit_id'] in permitted
                    and u['start_ms']/1000 >= candidate['start'] and u['end_ms']/1000 <= ceiling), key=lambda u:u['start_ms'])
    current = [u for u in units if u['end_ms']/1000 <= candidate['end'] + .001]
    if not current: return original, {'status':'abstained','reason':'no complete source units'}
    following = [u for u in units if u['end_ms'] > current[-1]['end_ms']]
    row = lambda u: {'id':u['semantic_unit_id'],'text':u.get('transcript',''),'role':u.get('primary_story_role')}
    started = time.perf_counter()
    target, relations, calls = current[-1], {}, 0
    if following:
        labels = ['same_answer_outcome','closing_qualification','new_reason_or_backstory','new_topic','uncertain']
        properties = {u['semantic_unit_id']:{'type':'string','enum':labels} for u in following}
        schema = {'type':'object','properties':{'relations':{'type':'object','properties':properties,'required':list(properties)}},'required':['relations']}
        speech = lambda u: {'id':u['semantic_unit_id'],'text':u.get('transcript','')}
        payload = {'opening':[speech(u) for u in current[:2]],'answer_tail':[speech(u) for u in current[-4:]],
                   'continuations':[speech(u) for u in following]}
        response = client.generate_json(PROMPT+'\nSOURCE:\n'+json.dumps(payload,ensure_ascii=False),schema)
        calls += 1
        relations = response.get('relations')
        if not isinstance(relations,dict) or set(relations)!=set(properties) or any(v not in labels for v in relations.values()):
            raise ValueError('invalid or missing continuation relations')
        # Never skip an intervening new topic or uncertain unit to reach a later payoff.
        for unit in following:
            if relations[unit['semantic_unit_id']] not in {'same_answer_outcome','closing_qualification'}: break
            target = unit
    inside = [u for u in units if u['end_ms'] <= target['end_ms']]
    end = max(candidate['end'],target['end_ms']/1000)
    original.update(end=end,end_ms=round(end*1000),likely_semantic_end_ms=round(end*1000),semantic_unit_ids=[u['semantic_unit_id'] for u in inside],
                    source_transcript=' '.join(u.get('transcript','') for u in inside))
    trace = {'version':VERSION,'status':'accepted','before_source_s':[candidate['start'],candidate['end']],
             'after_source_s':[candidate['start'],end], 'ending_unit_id':target['semantic_unit_id'],
             'continuation_relations':relations,'thesis_status':'disabled','calls':calls,
             'generation':client.generation_metadata()}
    if end > candidate['end']:
        original['payoff_reveal_unit_ids'] = list(dict.fromkeys([*original.get('payoff_reveal_unit_ids',[]),target['semantic_unit_id']]))
        plan = original.get('clip_plan')
        if plan:
            plan.update(source_end=end,retained_spans=[{'source_start':candidate['start'],'source_end':end}],
                        planned_duration_s=end-candidate['start'])
    if include_thesis:
        original.pop('editorial_thesis',None)
        try:
            ids = [u['semantic_unit_id'] for u in inside]
            properties = dict(thesis={'type':'string'}, thesis_basis_unit_id={'type':'string','enum':['']+ids},
                spine_unit_ids={'type':'array','items':{'type':'string','enum':ids}},
                digression_unit_ids={'type':'array','items':{'type':'string','enum':ids}})
            schema = {'type':'object','properties':properties,'required':list(properties)}
            trace['calls'] += 1
            raw = client.generate_json(THESIS_PROMPT+'\nSOURCE:\n'+json.dumps([row(u) for u in inside],ensure_ascii=False),schema)
            thesis = validated_thesis(raw,inside)
            if thesis:
                text = re.findall(r"[a-z']+|\d+(?:\.\d+)?",thesis['thesis'].lower())
                filler = {"let's","just","say","yeah","man","it","you","know","well","i","mean","that","this","is","the","a","and","to","of","we","he","she","they","our","his","her","their","in","on","with","for","was","are","as","an","at"}
                basis = next(u for u in inside if u['semantic_unit_id']==thesis['basis_unit_id'])
                content = set(text)-filler
                numeric = any(re.search(r'\d',t) or t in {'one','two','three','four','five','six','seven','eight','nine','ten','eleven','twelve','hundred','thousand','million','billion'} for t in text)
                if (len(content)<3 and not (len(content)>=2 and numeric)) or basis.get('primary_story_role') in {'reaction','transition','question','filler'}:
                    raise ValueError('thesis lacks a substantive source claim')
                original['editorial_thesis'] = {**thesis,'origin':'automatic_source_moment','review_status':'unreviewed'}
            trace['thesis_status'] = 'source_grounded_unreviewed' if thesis else 'abstained'
        except Exception as error:
            trace.update(thesis_status='rejected',thesis_error=str(error))
    trace['wall_ms'] = round((time.perf_counter()-started)*1000,3)
    original['moment_refinement'] = trace
    return original,trace


def refine_portfolio(selection, semantics, client, *, include_thesis=False):
    started = time.perf_counter()
    rows, output = [], []
    for candidate in selection['portfolio']:
        try:
            revised, trace = refine_moment(candidate,semantics,client,include_thesis=include_thesis)
        except Exception as error:
            revised, trace = copy.deepcopy(candidate), {'status':'abstained','calls':1,'error':f'{type(error).__name__}: {error}'}
            if include_thesis: revised.pop('editorial_thesis',None)
        output.append(revised)
        rows.append({'candidate_id':candidate['candidate_id'],**trace})
    selection['portfolio'] = output
    selection['moment_refinement'] = {'version':VERSION,'calls':sum(r.get('calls',0) for r in rows),'wall_ms':round((time.perf_counter()-started)*1000,3),'decisions':rows}
