"""One source-unit analysis per story; variants and Critic never call a model."""
import copy
import json
import math
import time

VERSION = 'semantic_edit_analysis_v2_1'
NATIVE_VERSIONS = {'semantic_edit_analysis_v2', VERSION}
ROLES = ['hook','setup','required_context','proof','escalation','payoff','reaction',
         'transition','redundancy','filler_like','uncertain']
VALUES = ['required','useful','optional','removable','uncertain']
DEPENDENCIES = ['required_before','required_after','antecedent','causal','none','uncertain']

def is_dialogic_reaction_turn(text: str, duration_s: float = 0.0) -> bool:
    import re
    t = text.strip().lower()
    if duration_s > 4.5:
        return False
    if any(p in t for p in ('?', '!')):
        return True
    keywords = {'what', 'how', 'concerning', 'crazy', 'insane', 'really', 'wow', 'valid', 'damn', 'whoa', 'no way', 'yeah', 'yes', 'exactly', 'true', 'right', 'totally'}
    words_set = set(re.findall(r'\b\w+\b', t))
    return bool(words_set & keywords)
UNIT = {'type':'object','additionalProperties':False,'properties':{
    'unit_id':{'type':'string'}, 'semantic_role':{'type':'string','enum':ROLES},
    'information_gain':{'type':'string','enum':['low','medium','high','unknown']},
    'dependency':{'type':'string','enum':DEPENDENCIES},
    'depends_on':{'type':'array','items':{'type':'string'}},
    'editorial_value':{'type':'string','enum':VALUES},
    'opening_value':{'type':'string','enum':['strong','possible','weak','unsafe']},
    'removal_confidence':{'type':'number','minimum':0,'maximum':1},
    'reason':{'type':'string','maxLength':120}},'required':[]}
UNIT['required'] = list(UNIT['properties'])
CATEGORIES = ('required_core','required_context','useful_optional','redundant','reaction','transition','filler_like','uncertain')
IDS = {'type':'array','items':{'type':'string'}}
SCHEMA = {'type':'object','additionalProperties':False,'properties':{
    'opening_unit_id':{'type':'string'}, 'payoff_unit_id':{'type':'string'},
    'unit_classes':{'type':'object','additionalProperties':False,'properties':{},'required':[]},
    'removals':{'type':'array','maxItems':32,'items':{'type':'object','additionalProperties':False,
        'properties':{'unit_id':{'type':'string'},'surviving_unit_ids':copy.deepcopy(IDS)},
        'required':['unit_id','surviving_unit_ids']}},
    'dependencies':{'type':'array','maxItems':32,'items':{'type':'object','additionalProperties':False,
        'properties':{'unit_id':{'type':'string'},'kind':{'type':'string','enum':['antecedent','causal','required_before','required_after']},
            'requires':copy.deepcopy(IDS)},'required':['unit_id','kind','requires']}}},
    'required':['opening_unit_id','payoff_unit_id','unit_classes','removals','dependencies']}
PROMPT = '''Analyze ONE already-selected story COMPARATIVELY. No story scoring, variants, new words or timestamps.
Response sanity policy v1 requires distinct claims, context and payoff to be classified separately from reactions.
Classify ALL supplied IDs once in unit_classes: one ID key, one primary category value per unit.
Cover the whole story, not only its first units. Do not list a unit in multiple categories.
REQUIRED_CORE: distinct claim/proof/payoff. REQUIRED_CONTEXT: specific missing entity, antecedent or cause.
USEFUL_OPTIONAL: a distinct useful fact that is not needed for this payoff. REDUNDANT: surviving units already
supply the SAME information/function. REACTION/TRANSITION/FILLER_LIKE: no new fact, cause, metric or subject.
UNCERTAIN: genuinely unclear function, not merely unmentioned. New profitability is NOT the same as growth.
Compare NEW vs DUPLICATED information, causal/antecedent necessity, proof, payoff, opening value and gain/second.
The lexical evidence is ADVISORY: visits vs people may need clarification; topic overlap is not equivalence.
Select the strongest self-contained EXISTING opening; sufficient context is not zero. Keep source order.
The original first unit is not automatically required: an outcome-first answer can replace a question
when the answer independently names the subject. Distinct numeric milestones and qualifiers are NEW facts.
removals contains ONLY affirmatively supported optional/removable IDs: the surviving story must still
contain their information/function. For REDUNDANT name surviving_unit_ids that supply it; keep those peers.
For standalone no-fact reactions/transitions peers may be empty. Merely having a low lexical gain does not
justify removal. Keep new facts, meaningful hesitation, causal setup, entity introduction, proof and payoff.
Separate semantic value from safety: removals are PROPOSALS; existing source/audio guards decide safety.
Dependencies are ONLY actual causal/antecedent requirements. NEVER chain chronological neighbors mechanically.
If a unit needs an earlier ID, put that earlier ID in requires; do not mistake optional speech using context
for context required by the surviving story. A question can be optional if the surviving answer names its subject.
Do not invent confidence probabilities or repeat speech/reasons. Output the compact JSON contract only.
Omitted units stay for now, but independently source-verified optional evidence can later resolve omissions.
Eligible professional references guide editorial structure only, never source wording or forced duration.'''



def source_units(candidate, segments):
    start,end=candidate['start'],candidate['end'];units=[]
    for s in segments:
        ws=[w for w in s.get('words',[]) if start<=w['start'] and w['end']<=end]
        current=[]
        for w in ws:
            current.append(w)
            if w['word'].endswith(('.','!','?')):
                units.append({'unit_id':f'u{len(units)}','source_s':[current[0]['start'],current[-1]['end']],
                    'text':' '.join(x['word'] for x in current),'speaker':s.get('speaker'),'sentence_closed':True});current=[]
        if current:units.append({'unit_id':f'u{len(units)}','source_s':[current[0]['start'],current[-1]['end']],
            'text':' '.join(x['word'] for x in current),'speaker':s.get('speaker'),'sentence_closed':s['end']<=end})
    return units


def uncertain(uid):
    return {'unit_id':uid,'semantic_role':'uncertain','information_gain':'unknown',
        'dependency':'uncertain','depends_on':[],'editorial_value':'uncertain',
        'opening_value':'unsafe','removal_confidence':0,'reason':'No supported removal decision; KEEP'}


def normalize_analysis(plan, *, units=None, candidate_id=None):
    """Immutable v1 reader plus strict v2 validation; omitted decisions cannot authorize cuts."""
    source=copy.deepcopy(units if units is not None else plan['source_units'])
    known={u['unit_id'] for u in source}
    if not known or len(known)!=len(source): raise ValueError('Invalid source unit IDs')
    decisions={}
    legacy=plan.get('schema_version') not in NATIVE_VERSIONS
    for item in plan.get('units',[]):
        uid=item.get('unit_id')
        if uid not in known or uid in decisions: raise ValueError('Unknown/duplicate source unit ID')
        if legacy:
            required=item.get('classification') in {'required_core','required_context'}
            item={**uncertain(uid), 'semantic_role':'required_context' if required else 'redundancy' if item.get('classification')=='redundant' else 'reaction',
                'editorial_value':'required' if required else 'removable' if item.get('action')=='remove' and item.get('classification') in {'redundant','useful_optional'} else 'uncertain',
                'information_gain':'high' if required else 'low',
                'dependency':'required_before' if item.get('depends_on') else 'none',
                'depends_on':item.get('depends_on') or [], 'removal_confidence':item.get('confidence',0),
                'reason':item.get('reason') or 'Historical decision'}
        if any(dep not in known or dep==uid for dep in item.get('depends_on',[])): raise ValueError('Invalid dependency ID')
        for key,allowed in [('semantic_role',ROLES),('editorial_value',VALUES),('dependency',DEPENDENCIES),
                            ('information_gain',['low','medium','high','unknown']),('opening_value',['strong','possible','weak','unsafe'])]:
            if item.get(key) not in allowed: raise ValueError('Invalid '+key)
        confidence=item.get('removal_confidence')
        if isinstance(confidence,bool) or not isinstance(confidence,(int,float)) or not math.isfinite(confidence) or not 0<=confidence<=1: raise ValueError('Invalid removal confidence')
        if not isinstance(item.get('reason'),str) or not item['reason'].strip(): raise ValueError('Missing reason')
        if not isinstance(item.get('depends_on'),list): raise ValueError('Invalid dependencies')
        if item['dependency'] in {'required_before','required_after','antecedent','causal'} and not item['depends_on']:
            item={**item,'dependency':'uncertain','editorial_value':'uncertain'}
        u_obj = next((u for u in source if u['unit_id'] == uid), None)
        if u_obj and item.get('editorial_value') == 'removable':
            u_text = u_obj.get('text', '')
            u_dur = float(u_obj.get('source_s', [0, 0])[1]) - float(u_obj.get('source_s', [0, 0])[0])
            if is_dialogic_reaction_turn(u_text, u_dur):
                item['editorial_value'] = 'required'
                item['semantic_role'] = 'reaction'
                item['removal_confidence'] = 0.0
                item['reason'] = 'Conversational dialogue reaction / retention anchor; KEEP'
        decisions[uid]=copy.deepcopy(item)
    omitted=plan.get('provenance',{}).get('omitted_unit_ids')
    if omitted is None:omitted=sorted(known-set(decisions))
    for uid in known: decisions.setdefault(uid,uncertain(uid))
    for key in ('opening_unit_id','payoff_unit_id'):
        if plan.get(key) not in known: raise ValueError('Unknown '+key)
    return {**{key:copy.deepcopy(plan[key]) for key in ('information_gain_evidence','timing') if key in plan},
        'schema_version':VERSION,'candidate_id':candidate_id or plan.get('candidate_id'),
        'opening_unit_id':plan['opening_unit_id'],'payoff_unit_id':plan['payoff_unit_id'],
        'units':[decisions[u['unit_id']] for u in source],'source_units':source,
        'provenance':{**plan.get('provenance',{}),'compatibility':'v1_read_only_adapter' if legacy else 'native_v2', 'omitted_unit_ids':omitted}}


def legacy_decision(analysis):
    """Use existing removal validator without giving it broader authority."""
    entries=[]
    for d in analysis['units']:
        removable=(d['editorial_value'] in {'optional','removable'} and d['dependency']=='none'
                   and d['removal_confidence']>0)
        confirm_reaction=analysis['provenance'].get('response_contract')=='comparative_categories_v2_1' and d['semantic_role'] in {'reaction','transition','filler_like'}
        entries.append({'unit_id':d['unit_id'],'classification':'required_context' if d['editorial_value']=='required' or d['semantic_role'] in {'proof','payoff','required_context'} else 'redundant' if d['semantic_role']=='redundancy' or confirm_reaction else 'useful_optional' if removable else 'uncertain',
            'action':'remove' if removable else 'keep','confidence':d['removal_confidence'],
            'reason':d['reason'],'depends_on':d['depends_on'],'surviving_unit_ids':d.get('surviving_unit_ids',[])})
    return {**analysis,'units':entries}


def reference_hints(references, candidate, *, source_id=None, job_id=None):
    from .dataset_factory.reference_dna import retrieve_references
    selected=retrieve_references(references,candidate,'retention_reference',exclusions={
        'source_ids':[source_id] if source_id else [],'job_ids':[job_id] if job_id else []})
    by_id={r['reference_id']:r for r in references};result=[]
    for match in selected:
        ref=by_id[match['reference_id']];edit=ref['edit'];order=edit.get('reorder_evidence') or {}
        if ref['trust'].get('tier')!='A' or ref['trust'].get('professional_provenance')!='verified' or ref['trust'].get('generated'):
            continue
        result.append({'reference_id':ref['reference_id'],'operation':'retention_reference',
            'trust':ref['trust'],'eligibility':ref['eligibility']['retention_reference'],
            'structure':{'retained_unit_count':len(edit['retained_units']),
                'verified_removal_count':len(edit['verified_removed_units']),
                'compression_ratio':edit.get('compression_ratio'),'final_duration_s':edit.get('final_duration_s'),
                'source_order_preserved':order.get('source_order_preserved'),
                'opening_type':ref['story'].get('opening_type')},
            'provenance':{'review_id':ref['trust'].get('latest_review_id'),
                'evidence_refs':ref['provenance'].get('evidence_refs')},
            'relevance_reason':match['relevance_reason']})
    return result


def decode_categories(response, units):
    """Compact semantic proposals; source guards, not categories, certify removal safety."""
    known={u['unit_id']:u for u in units};seen={}
    if 'unit_classes' in response:
        classes=response['unit_classes']
        if not isinstance(classes,dict) or set(classes)-set(known) or any(c not in CATEGORIES for c in classes.values()):raise ValueError('Invalid unit class map')
        categories={c:[uid for uid,value in classes.items() if value==c] for c in CATEGORIES}
    else:categories=response['categories']
    if set(categories)!=set(CATEGORIES):raise ValueError('Invalid semantic categories')
    for category,ids in categories.items():
        if not isinstance(ids,list):raise ValueError('Category requires unit IDs')
        for uid in ids:
            if uid not in known or uid in seen:raise ValueError('Unknown/duplicate categorical unit')
            seen[uid]=category
    removals={};dependencies={};held=[]
    for removal in response['removals']:
        uid=removal['unit_id'];peers=removal['surviving_unit_ids']
        if uid not in seen or uid in removals or not isinstance(peers,list) or any(p not in known or p==uid for p in peers):raise ValueError('Invalid removal/peer IDs')
        if seen[uid] in {'required_core','required_context','uncertain'} or uid in {response['opening_unit_id'],response['payoff_unit_id']}:
            held.append({'unit_id':uid,'reason':'protected_opening_core_context_or_payoff'});continue
        if seen[uid]=='redundant' and not peers:
            held.append({'unit_id':uid,'reason':'redundancy_has_no_surviving_information'});continue
        removals[uid]=peers
    conflicting={uid for uid,peers in removals.items() if any(p in removals for p in peers)}
    conflicting.update(p for uid in list(conflicting) for p in removals[uid] if p in removals)
    for uid in sorted(conflicting):
        held.append({'unit_id':uid,'reason':'removal_would_delete_supporting_information'});removals.pop(uid)
    for dependency in response['dependencies']:
        uid=dependency['unit_id'];refs=dependency['requires'];kind=dependency['kind']
        if uid not in known or uid in dependencies or kind not in DEPENDENCIES or kind in {'none','uncertain'} or not refs or any(p not in known or p==uid for p in refs):raise ValueError('Invalid actual dependency')
        dependencies[uid]=(kind,refs)
    if len(removals)>32 or len(dependencies)>32:raise ValueError('Bounded decision contract exceeded')
    mapped={'required_core':'proof','required_context':'required_context','useful_optional':'setup',
        'redundant':'redundancy','reaction':'reaction','transition':'transition','filler_like':'filler_like','uncertain':'uncertain'}
    decisions=[]
    for uid in known:
        if uid not in seen:continue
        category=seen[uid]
        proposed=uid in removals;dep,refs=dependencies.get(uid,('none',[]))
        value='required' if category in {'required_core','required_context'} else 'uncertain' if category=='uncertain' else 'removable' if proposed else 'optional'
        role=mapped[category]
        if uid==response['opening_unit_id']:role='hook';value='required'
        if uid==response['payoff_unit_id']:role='payoff';value='required'
        decisions.append({'unit_id':uid,'semantic_role':role,'editorial_value':value,
            'information_gain':'low' if proposed else 'unknown' if category=='uncertain' else 'high' if value=='required' else 'medium',
            'dependency':dep,'depends_on':refs,'opening_value':'strong' if uid==response['opening_unit_id'] else 'possible',
            'removal_confidence':.95 if proposed else 0,
            'reason':('Comparative '+category+' proposal; surviving story retains its information/function') if proposed else 'Comparative '+category+'; KEEP',
            'surviving_unit_ids':removals.get(uid,[]),'semantic_category':category,
            'removal_safety':'not_validated' if proposed else 'no_removal_proposed'})
    return {**response,'schema_version':VERSION,'units':decisions,
        'provenance':{'response_contract':'comparative_categories_v2_1','confidence_basis':'categorical proposal support, not safety probability',
            'held_model_proposals':held}}


def thesis_context(candidate, units, semantics):
    """Use explicit source IDs and full coverage; ambiguous boundary units abstain."""
    from .candidates.clip_plan import thesis_enabled
    if not thesis_enabled() or not candidate.get("editorial_thesis"):
        return None
    thesis = candidate["editorial_thesis"]
    durable = {u["semantic_unit_id"]: u for u in (semantics or {}).get("semantic_units", [])}
    wanted = set(thesis["spine_unit_ids"] + thesis["digression_unit_ids"])
    mapping = {}
    for uid in sorted(wanted):
        if uid not in durable:
            return None
        source = durable[uid]; a, b = source["start_ms"] / 1000, source["end_ms"] / 1000
        matches = [u for u in units if u["source_s"][0] < b and u["source_s"][1] > a]
        if not matches or any(
                u.get("source_semantic_unit_ids") != [uid]
                or u["source_s"][0] < a - .02 or u["source_s"][1] > b + .02
                for u in matches):
            return None
        # Every referenced span must be fully covered; no partial or missing mappings.
        spans = sorted([max(a, u["source_s"][0]), min(b, u["source_s"][1])] for u in matches)
        cursor = a
        for x, y in spans:
            if x > cursor + .02:
                return None
            cursor = max(cursor, y)
        if cursor < b - .02:
            return None
        mapping[uid] = [u["unit_id"] for u in matches]
    spine = sorted({i for uid in thesis["spine_unit_ids"] for i in mapping[uid]})
    hints = sorted({i for uid in thesis["digression_unit_ids"] for i in mapping[uid]} - set(spine))
    return {**thesis, "durable_to_retention_ids": mapping,
            "retention_spine_ids": spine, "hinted_digression_ids": hints}


THESIS_RETENTION_PROMPT = """
A source-grounded thesis excerpt, its COMPLETE basis, and an explicit ID map are
provided. Verify that the thesis preserves the source meaning before using it.
Mappings require explicit durable source IDs and reject sentences crossing unit boundaries.
Judge usefulness relative to the thesis; a self-contained side story may be
USEFUL_OPTIONAL even when interesting. Verify hinted digressions independently.
Preserve all mapped spine units, qualifications, negations, uncertainty, causal
links and referents. Never treat a hint or an excerpt as removal authority.
If the thesis is misleading, ignore its hints and keep uncertain speech.
Existing source and join guards still govern every proposed deletion.
"""


class SemanticResponseError(ValueError):
    def __init__(self, attempts):
        self.attempts = attempts
        super().__init__('Degenerate semantic class map after two attempts')


def response_sanity(response, units):
    classes = response.get('unit_classes')
    if not isinstance(classes, dict) or len(units) < 3:
        return []
    non_content = {'reaction', 'transition', 'filler_like'}
    if classes and set(classes.values()) <= non_content and sum(len(u['text'].split()) for u in units) >= 20:
        return ['All speech classified as reaction/transition/filler with no claim, context or payoff']
    return []


def evaluate(clips, segments, client, hints=(), semantics=None, *, diagnostics=None):
    if len(clips)!=1: raise ValueError('One bounded semantic analysis per selected story')
    candidate=clips[0];units=source_units(candidate,segments)
    if not units:return {}
    for unit in units:
        a,b=unit['source_s']
        matches=[u for u in (semantics or {}).get('semantic_units',[]) if u['start_ms']/1000<=a+.01 and b<=u['end_ms']/1000+.01]
        if matches:
            source=min(matches,key=lambda u:u['end_ms']-u['start_ms'])
            unit['source_story_evidence']={'role':source.get('primary_story_role'),'confidence':source.get('confidence'),'evidence':source.get('evidence')}
            unit['source_semantic_unit_ids']=[u['semantic_unit_id'] for u in matches]
    ids=[u['unit_id'] for u in units];schema=copy.deepcopy(SCHEMA)
    for key in ('opening_unit_id','payoff_unit_id'):schema['properties'][key]['enum']=ids
    schema['properties']['unit_classes']['properties']={uid:{'type':'string','enum':list(CATEGORIES)} for uid in ids}
    schema['properties']['unit_classes']['required']=ids
    for key,peer_key in [('removals','surviving_unit_ids'),('dependencies','requires')]:
        schema['properties'][key]['items']['properties']['unit_id']['enum']=ids
        schema['properties'][key]['items']['properties'][peer_key]['items']['enum']=ids
        schema['properties'][key]['items']['properties'][peer_key]['maxItems']=len(ids)
    safe_hints=[h for h in hints if h.get('operation')=='retention_reference'
        and (h.get('eligibility') or {}).get('eligible') and h.get('trust',{}).get('tier')=='A'
        and h.get('trust',{}).get('professional_provenance')=='verified' and not h.get('trust',{}).get('generated')]
    from .semantic_information_gain import information_gain
    from .retention_planner.opening_self_containment_v1 import assess_opening
    gains=information_gain(units)
    payload={'candidate_id':candidate['candidate_id'],'units':[{'unit_id':u['unit_id'],'text':u['text'],
        'speaker':u['speaker'],'duration_s':round(u['source_s'][1]-u['source_s'][0],3),
        'source_story_evidence':u.get('source_story_evidence'),
        'opening_check':assess_opening(u['text'])['classification']} for u in units],
        'advisory_information_gain':[{'unit_id':g['unit_id'],'terms_per_second':g['content_terms_per_second'],
            'best_peer':g['comparisons'][0] if g['comparisons'] else None} for g in gains]}
    thesis = thesis_context(candidate, units, semantics)
    if thesis:
        payload['editorial_thesis'] = thesis
    prompt=(PROMPT + THESIS_RETENTION_PROMPT if thesis else PROMPT)+'\nEligible structural references: '+json.dumps(safe_hints)+'\nSelected source units: '+json.dumps(payload,ensure_ascii=False,separators=(',',':'))
    model_started = time.perf_counter()
    attempts = []
    request_prompt = prompt
    for attempt in range(2):
        response = client.generate_json(request_prompt, schema)
        plan = (response.get('plans') or [response])[0]
        problems = response_sanity(plan, units)
        attempts.append({'attempt': attempt + 1, 'sanity_issues': problems,
                         'class_counts': {c: list(plan.get('unit_classes', {}).values()).count(c) for c in CATEGORIES}})
        if not problems:
            break
        request_prompt = prompt + '\nCorrect the rejected class map. ' + ' '.join(problems) + '\nRe-read the supplied speech and classify its actual claims, context and payoff. Keep uncertain units.'
    else:
        raise SemanticResponseError(attempts)
    if diagnostics is not None:
        diagnostics['attempts'] = attempts
    model_ms=(time.perf_counter()-model_started)*1000;parse_started=time.perf_counter()
    # Accept historical provider fixtures/artifacts through the same versioned reader.
    plan=(response.get('plans') or [response])[0]
    try:
        compact='unit_classes' in plan or 'categories' in plan
        if compact:plan=decode_categories(plan,units)
        if thesis:
            for decision in plan.get('units', []):
                if decision['unit_id'] in thesis['retention_spine_ids']:
                    decision.update(editorial_value='required', removal_confidence=0,
                                    reason='Mapped thesis spine; KEEP')
        historical=not compact and any('classification' in item for item in plan.get('units',[]))
        if not compact and not historical and (len(plan.get('units',[]))>8 or any(
            set(item)-set(UNIT['properties']) or len(item.get('reason',''))>120 for item in plan.get('units',[]))):
            raise ValueError('Response exceeds bounded semantic contract')
        result=normalize_analysis({**plan,'schema_version':1 if historical else VERSION},units=units,candidate_id=candidate['candidate_id'])
    except (ValueError,KeyError,TypeError) as error:
        if diagnostics is not None:
            diagnostics['error'] = 'Semantic response validation failed: ' + str(error)
        return {}
    result['provenance'].update(source='cached_source_speech',prompt_version=VERSION,model=client.model,
        backend=client.backend,model_calls=len(attempts),response_sanity_attempts=attempts,
        effective_generation=getattr(client, 'generation_metadata', lambda: {})(),
        retention_reference_ids=[h['reference_id'] for h in safe_hints])
    if thesis:
        result['provenance']['thesis_experiment'] = thesis
    result['information_gain_evidence']=gains
    result['timing']={'prompt_chars':len(prompt),'estimated_input_tokens':round((len(prompt)+len(json.dumps(schema)))/4),
        'output_chars':len(json.dumps(response)),'estimated_output_tokens':round(len(json.dumps(response))/4),
        'model_wall_ms':round(model_ms,3),'parse_ms':round((time.perf_counter()-parse_started)*1000,3)}
    return {candidate['candidate_id']:result}
