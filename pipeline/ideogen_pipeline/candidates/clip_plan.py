"""Source-story selection and headline judgment; historical edit proposals remain readable."""
from __future__ import annotations

import copy
import json
import math
import os
import re
import time

PROMPT_VERSION = "clip-selection-v3.6-isolated-context-grounded-quantities"

_ITEM = {
    "type": "object", "properties": {
        "candidate_id": {"type": "string"},
        "variant": {"type": "string", "enum": ["conservative", "retention_optimized"]},
        "retained_unit_ids": {"type": "array", "items": {"type": "string"}},
        "optional_removal_candidates": {"type": "array", "items": {"type": "object", "properties": {
            "semantic_unit_id": {"type": "string"}, "reason": {"type": "string"},
            "confidence": {"type": "number"}}, "required": ["semantic_unit_id", "reason", "confidence"]}},
        **{key: {"type": "string"} for key in ("hook_type", "hook_text", "hook_source_basis",
             "minimum_context_reason", "payoff_reason", "titleability", "discussion_potential")},
        "confidence": {"type": "number"},
    },
}
_ITEM["required"] = list(_ITEM["properties"])
SCHEMA = {"type": "object", "properties": {"plans": {"type": "array", "maxItems": 10, "items": _ITEM}}, "required": ["plans"]}

# Keep apply_plans as the historical v2 reader; new selection never owns internal edits.
PROMPT = """Select compelling SOURCE MOMENTS, not edit constructions.
Use candidate_id only to select a candidate. Every speech reference must use an
ID from that candidate's units[*].id; never use story_id as a speech reference.
Assess hook and payoff potential, self-containedness,
value/novelty, stakes and source story progression. Judge SOURCE MOMENT QUALITY separately from
FINAL EDIT POTENTIAL: potential is a rationale, not an instruction to cut speech.
Preserve causal context, antecedents, clear subjects and a supported payoff in story boundaries.
Every unit marked protected must remain inside the proposed first and last boundaries.
Respect supplied duration limits and distinct-story diversity. Never invent timestamps or facts.
Choose boundary_option_id from that candidate's boundary_options. Code has
validated its duration and required context. unit_ids are its first and last
speech IDs; ALL intervening speech remains intact. Never invent boundaries.
Do not propose internal removals, filler cleanup, sentence compression, retained spans or variants.
Generate a grounded 4–9 word textual headline, with hook_source_basis referencing its source unit.
Do not copy a long sentence as the headline. Headlines cannot invent numbers or
unsupported outcomes. Each reason is at most 10 words. Return compact JSON only.
"""
for _key in ('variant', 'retained_unit_ids', 'optional_removal_candidates'):
    _ITEM['properties'].pop(_key)
_ITEM['properties']['story_unit_ids'] = {'type': 'array', 'items': {'type': 'string'}}
_ITEM['required'] = list(_ITEM['properties'])


def thesis_enabled():
    return os.environ.get("IDEOGEN_THESIS_EDITING", "0") == "1"


def selection_policy():
    return {"version": PROMPT_VERSION, "thesis_editing": thesis_enabled()}


def validated_thesis(raw, inside):
    text = raw.get("thesis", "")
    if not text:
        return None
    by_id = {u["semantic_unit_id"]: u for u in inside}
    basis = raw.get("thesis_basis_unit_id")
    spine, hints = raw.get("spine_unit_ids"), raw.get("digression_unit_ids")
    if (not isinstance(text, str) or len(text.split()) > 18 or not isinstance(spine, list)
            or not isinstance(hints, list) or not spine or basis not in spine
            or not set(spine + hints) <= set(by_id) or set(spine) & set(hints)
            or text.casefold() not in by_id[basis].get("transcript", "").casefold()):
        raise ValueError("Invalid thesis grounding or unit IDs")
    # Store the entire basis too: excerpt matching alone cannot certify meaning.
    return {"thesis": text, "basis_unit_id": basis,
            "basis_text": by_id[basis]["transcript"],
            "spine_unit_ids": list(dict.fromkeys(spine)),
            "digression_unit_ids": list(dict.fromkeys(hints)), "version": "thesis_excerpt_v1"}


def candidate_pool(selection, story_semantics):
    units = {u["semantic_unit_id"]: u for u in story_semantics.get("semantic_units", [])}
    stories = {s["story_id"]: s for s in story_semantics.get("story_segments", [])}
    pool = []
    for c in sorted(selection["candidates"], key=lambda c: (-c["score"], c["start_ms"])):
        if sum(p["story_id"] == c["story_id"] and bool(p['boundary_options']) for p in pool) >= 2:
            continue
        # Surrounding speech is model context, not a rewrite of a scored seed.
        # In particular, provider failure must preserve the original fallback.
        c = copy.deepcopy(c)
        protected = set(c.get("setup_context_unit_ids", [])) | set(c.get("payoff_reveal_unit_ids", []))
        protected.update(uid for uid in c['semantic_unit_ids'] if uid in units
                         and units[uid].get('primary_story_role') in {'hook', 'payoff', 'reveal'})
        if c.get("hook_unit_id"):
            protected.add(c["hook_unit_id"])
        seed_start, seed_end = c['start_ms'], c['end_ms']
        # Seed scores discover moments; supply surrounding story so judgment can assess a payoff.
        story_units = [units[uid] for uid in stories.get(c["story_id"], {}).get("semantic_unit_ids", []) if uid in units]
        maximum = (c.get("duration_contract") or {}).get("max_duration_ms") or 90000
        if story_units:
            seed_start, seed_end = c["start_ms"], c["end_ms"]
            if story_units[-1]["end_ms"] - story_units[0]["start_ms"] <= min(maximum, 65000):
                context = story_units
            else:
                context = [u for u in story_units if u["start_ms"] >= max(story_units[0]["start_ms"], seed_start-12000)
                           and u["end_ms"] <= seed_end+35000]
            if context and context[-1]["end_ms"] - context[0]["start_ms"] <= maximum:
                c["semantic_unit_ids"] = [u["semantic_unit_id"] for u in context]
                c.update(start_ms=context[0]["start_ms"],end_ms=context[-1]["end_ms"],
                         start=context[0]["start_ms"]/1000,end=context[-1]["end_ms"]/1000)
        rows = [{"id": uid, "start_s": units[uid]["start_ms"] / 1000,
                 "end_s": units[uid]["end_ms"] / 1000, "text": units[uid].get("transcript", ""),
                 "role": units[uid].get("primary_story_role"), "protected": uid in protected}
                for uid in c["semantic_unit_ids"] if uid in units]
        valid = []
        minimum = (c.get('duration_contract') or {}).get('min_duration_ms') or 10000
        for i, first in enumerate(rows):
            for j in range(i,len(rows)):
                duration = round((rows[j]['end_s']-first['start_s'])*1000)
                if minimum <= duration <= maximum and protected <= {u['id'] for u in rows[i:j+1]}:
                    valid.append((i,j,duration))
        options = []
        if valid:
            choices = [min(valid,key=lambda x:x[2]),
                       min(valid,key=lambda x:abs(rows[x[0]]['start_s']*1000-seed_start)+abs(rows[x[1]]['end_s']*1000-seed_end)),
                       max(valid,key=lambda x:x[2])]
            for i,j,duration in dict.fromkeys(choices):
                options.append({'id':f"{c['candidate_id']}:b{len(options)}",'unit_ids':list(dict.fromkeys([rows[i]['id'],rows[j]['id']])),
                                'duration_s':duration/1000})
        pool.append({"candidate_id": c["candidate_id"], "story_id": c["story_id"], "units": rows,
                     "duration_limits": c.get("duration_contract"),'boundary_options':options})
    return pool


def selection_batches(pool, maximum_chars=16000, maximum_candidates=6):
    batches, current = [], []
    for item in pool:
        if current and (len(current) >= maximum_candidates or len(json.dumps(current + [item], ensure_ascii=False)) > maximum_chars):
            batches.append(current)
            current = []
        current.append(item)
    if current:
        batches.append(current)
    return batches


def _confidence(value):
    if isinstance(value, bool):
        raise ValueError("invalid confidence")
    value = float(value)
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("invalid confidence")
    return value


def _numbers(text):
    text = text.casefold().replace(",", "")
    for word, digit in zip(("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"), range(11)):
        text = re.sub(r"\b" + word + r"\b", str(digit), text)
    for word, suffix in (("thousand", "k"), ("million", "m"), ("billion", "b")):
        text = re.sub(r"\b" + word + r"\b", suffix, text)
    return {float(number) * {"": 1, "k": 1000, "m": 1000000, "b": 1000000000}[suffix]
            for number, suffix in re.findall(r"(\d+(?:\.\d+)?)\s*([kmb]?)\b", text)}


def _headline_quantities(text):
    """Conservative number/unit signatures, not a semantic truth certificate."""
    text = text.casefold().replace(',', '').replace('\u2212', '-').replace('\u2019', "'")
    text = re.sub(r'([+-])\s*([$€£])', r'\2\1', text)
    for word, digit in zip(('zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten'), range(11)):
        text = re.sub(r'\b' + word + r'\b', str(digit), text)
    pattern = r'(?P<currency>[$€£])?\s*(?P<value>[+-]?\d+(?:\.\d+)?)(?:\s*(?P<scale>thousand|million|billion|[kmb])\b)?\s*(?P<unit>%|percent(?:age)?(?:\s+points?)?|dollars?|usd|euros?|eur|pounds?|gbp|seconds?|minutes?|hours?|days?|weeks?|months?|years?)?'
    scales = {'': 1, 'k': 1000, 'thousand': 1000, 'm': 1000000, 'million': 1000000, 'b': 1000000000, 'billion': 1000000000}
    aliases = {'$': 'usd', 'dollar': 'usd', 'dollars': 'usd', '€': 'eur', 'euro': 'eur', 'euros': 'eur',
               '£': 'gbp', 'pound': 'gbp', 'pounds': 'gbp', '%': 'percent', 'percentage': 'percent'}
    result = set()
    for match in re.finditer(pattern, text):
        unit = match['unit'] or match['currency'] or ''
        if unit.startswith('percent') and 'point' in unit:
            unit = 'percentage_point'
        unit = aliases.get(unit, unit.rstrip('s'))
        result.add((float(match['value']) * scales[match['scale'] or ''], unit))
    return result


def _validate_headline_support(hook, source_text, basis_units):
    if not _numbers(hook) <= _numbers(source_text):
        raise ValueError('unsupported headline number')
    source_quantities = _headline_quantities(source_text)
    for value, unit in _headline_quantities(hook):
        if not any(value == source_value and (not unit or unit == source_unit)
                   for source_value, source_unit in source_quantities):
            raise ValueError('unsupported headline quantity or unit')
    # Dropping a negation is a known failure mode; reject for source-excerpt
    # fallback. This intentionally abstains on some valid paraphrases.
    negation = r"\b(?:not|never|without|no|cannot)\b|n['’]t\b"
    if any(re.search(negation, u.get('transcript', ''), re.I) for u in basis_units) and not re.search(negation, hook, re.I):
        raise ValueError('headline may omit source negation')


def apply_plans(selection, story_semantics, response, provenance, pool):
    """Validate model output against cached units, never accept model timestamps."""
    from .selection import duplicate_reason
    prior_portfolio = copy.deepcopy(selection.get('portfolio') or [])
    portfolio_attempts = []
    originals = {c["candidate_id"]: c for c in selection["candidates"]}
    pool_by_id = {c["candidate_id"]: c for c in pool}
    allowed = set(pool_by_id)
    units = {u["semantic_unit_id"]: u for u in story_semantics.get("semantic_units", [])}
    accepted, seen, rejected, rejection_details = [], set(), [], []
    for raw in response.get("plans", []):
        try:
            if not isinstance(raw, dict):
                raise ValueError('model plan must be an object')
            for field in ('candidate_id', 'variant', 'hook_source_basis', 'hook_text', 'titleability',
                          'hook_type', 'minimum_context_reason', 'payoff_reason', 'discussion_potential'):
                if not isinstance(raw.get(field), str):
                    raise ValueError(f'invalid model plan field: {field}')
            cid, variant = raw["candidate_id"], raw["variant"]
            if cid not in allowed or variant not in {"conservative", "retention_optimized"}:
                raise ValueError("unknown candidate/variant")
            original = originals[cid]
            key = (original["story_id"], variant)
            if key in seen:
                continue
            requested = raw["retained_unit_ids"]
            available = [u['id'] for u in pool_by_id[cid]['units']]
            if not requested or not set(requested) <= set(available):
                raise ValueError("unknown retained unit")
            chosen = sorted((units[u] for u in set(requested)), key=lambda u: u["start_ms"])
            antecedents = []
            ordered = sorted((units[u] for u in available), key=lambda u: u["start_ms"])
            first_index = ordered.index(chosen[0])
            for _ in range(3):
                opening = chosen[0].get("transcript", "").strip()
                if not (opening[:1].islower() or re.match(r"^(?:(?:and|so|but|well)[, ]+)?(?:he|she|they|it|this|that|these|those|his|her|their)\b", opening, re.I)):
                    break
                if first_index == 0:
                    break
                first_index -= 1
                chosen.insert(0, ordered[first_index])
                antecedents.append(ordered[first_index]["semantic_unit_id"])
            start, end = chosen[0]["start_ms"], chosen[-1]["end_ms"]
            inside = [units[u] for u in available if units[u]["start_ms"] >= start and units[u]["end_ms"] <= end]
            protected = set(original.get("setup_context_unit_ids", [])) | set(original.get("payoff_reveal_unit_ids", []))
            protected |= set(antecedents)
            protected |= {u['id'] for u in pool_by_id[cid]['units'] if u.get('protected')}
            if original.get("hook_unit_id"):
                protected.add(original["hook_unit_id"])
            inside_ids = {u["semantic_unit_id"] for u in inside}
            if not protected <= inside_ids:
                raise ValueError("required context/payoff trimmed")
            removals = []
            for omission in unmerged_removals(raw["optional_removal_candidates"], units):
                uid = omission["semantic_unit_id"]
                if uid not in inside_ids or uid in protected or uid in {chosen[0]["semantic_unit_id"], chosen[-1]["semantic_unit_id"]}:
                    raise ValueError("unsafe omission")
                confidence = _confidence(omission["confidence"])
                if confidence < .85:
                    continue
                removals.append({**omission, "confidence": confidence,
                                 "source_start": units[uid]["start_ms"] / 1000, "source_end": units[uid]["end_ms"] / 1000})
            if variant == "conservative" and removals:
                raise ValueError("conservative cut contains omissions")
            removed_ids = {r["semantic_unit_id"] for r in removals}
            kept = [u for u in inside if u["semantic_unit_id"] not in removed_ids]
            basis, hook = raw["hook_source_basis"].strip(), raw["hook_text"].strip()
            if basis in {u["semantic_unit_id"] for u in kept}:
                basis = units[basis].get("transcript", "")
            source_text = " ".join(u.get("transcript", "") for u in kept)
            if not basis or not any(basis.casefold() in u.get("transcript", "").casefold() for u in kept):
                raise ValueError("headline has no exact source basis")
            if not 3 <= len(hook.split()) <= 12 or len(hook) > 100:
                alternative = raw["titleability"].strip()
                if not 4 <= len(alternative.split()) <= 12 or len(alternative) > 100:
                    raise ValueError("headline length")
                hook = alternative
            headline_adjustments = []
            if re.search(r"\b(?:this|that|it)\??$", hook, re.I):
                for summary_unit in kept:
                    summary = re.sub(r"^Speaker (?:asks|explains|clarifies|mentions|describes|comments on|recalls|attributes)\s+", "",
                                     str(summary_unit.get("semantic_summary") or ""), flags=re.I).rstrip(".")
                    if 4 <= len(summary.split()) <= 9:
                        hook = summary[:1].upper() + summary[1:]
                        basis = summary_unit["transcript"]
                        headline_adjustments.append("Vague pronoun replaced with recorded semantic summary")
                        break
            timing = re.search(r"\s+(?:in|within|under)\s+(?:just\s+)?(minutes|seconds|hours|days)\b", hook, re.I)
            if timing and timing.group(1).casefold() not in source_text.casefold():
                hook = hook[:timing.start()] + hook[timing.end():]
                headline_adjustments.append("Unsupported timing qualifier omitted")
            basis_units = [u for u in kept if basis.casefold() in u.get('transcript', '').casefold()]
            _validate_headline_support(hook, source_text, basis_units)
            duration = end - start - sum(round((r["source_end"] - r["source_start"]) * 1000) for r in removals)
            contract = original.get("duration_contract") or {}
            if end - start > (contract.get("max_duration_ms") or 90000) or duration < (contract.get("min_duration_ms") or 10000):
                raise ValueError("duration contract")
            spans = []
            cursor = start
            for r in sorted(removals, key=lambda r: r["source_start"]):
                a, b = round(r["source_start"] * 1000), round(r["source_end"] * 1000)
                if cursor < a:
                    spans.append({"source_start": cursor / 1000, "source_end": a / 1000})
                cursor = max(cursor, b)
            if cursor < end:
                spans.append({"source_start": cursor / 1000, "source_end": end / 1000})
            plan = {k: raw[k] for k in ("hook_type", "minimum_context_reason", "payoff_reason", "titleability", "discussion_potential")}
            plan.update(schema_version=2, variant=variant, source_start=start / 1000, source_end=end / 1000,
                        headline_adjustments=headline_adjustments, source_candidate_id=cid, retained_spans=spans, optional_removal_candidates=removals, hook_text=hook,
                        hook_source_basis=basis, confidence=_confidence(raw["confidence"]), provenance=provenance,
                        planned_duration_s=sum(s["source_end"] - s["source_start"] for s in spans))
            if provenance.get('prompt_version') == PROMPT_VERSION:
                plan.update(schema_version=3, construction_authority='retention_edit_planner',
                            selection_scope='continuous_source_story_boundaries_and_textual_headline')
            thesis = validated_thesis(raw, inside) if thesis_enabled() else None
            c = copy.deepcopy(original)
            if thesis:
                c["editorial_thesis"] = thesis
            c.update(candidate_id=f"{cid}-{variant}", start_ms=start, end_ms=end, start=start / 1000, end=end / 1000,
                     semantic_unit_ids=[u["semantic_unit_id"] for u in inside], clip_plan=plan, headline=hook,
                     source_transcript=" ".join(u.get("transcript", "") for u in inside))
            c["setup_context_unit_ids"] = list(dict.fromkeys([*c.get("setup_context_unit_ids", []), *antecedents]))
            c["hook_basis_unit_ids"] = [u["semantic_unit_id"] for u in kept if basis.casefold() in u.get("transcript", "").casefold()]
            c["provenance"] = {**c.get("provenance", {}), **provenance, "source_candidate_id": cid}
            accepted.append(c)
            seen.add(key)
        except (KeyError, TypeError, ValueError) as exc:
            rejected.append(str(exc))
            rejection_details.append({'candidate_id':raw.get('candidate_id') if isinstance(raw, dict) else None,'reason':str(exc)})
    if accepted or prior_portfolio:
        target = selection.get('target_clip_count') or max(1,len(prior_portfolio))
        selected = []
        duplicate_count = 0
        # A rejected edit proposal does not invalidate the original safe source moment.
        # A valid refinement inherits its source score; approval alone must not
        # displace a stronger source moment. Stable ties prefer the refinement.
        choices = sorted([*accepted,*prior_portfolio],key=lambda c:-float(c['score']))
        for candidate in choices:
            attempt = {'candidate_id':candidate['candidate_id'],
                       'source_candidate_id':(candidate.get('clip_plan') or {}).get('source_candidate_id') or candidate['candidate_id']}
            portfolio_attempts.append(attempt)
            if len(selected) >= target:
                attempt['decision'] = 'portfolio_capacity'
                continue
            contract = candidate.get('duration_contract') or {}
            duration = (candidate.get('clip_plan') or {}).get('planned_duration_s',candidate['end']-candidate['start'])*1000
            if candidate.get('quality_bucket') == 'weak' or duration < (contract.get('min_duration_ms') or 10000) or duration > (contract.get('max_duration_ms') or 90000):
                attempt['decision'] = 'quality_or_duration_contract'
                continue
            if (candidate.get('completeness') or {}).get('context_present') is False:
                attempt['decision'] = 'missing_required_context'
                continue
            source_id = attempt['source_candidate_id']
            if any(((existing.get('clip_plan') or {}).get('source_candidate_id') or existing['candidate_id']) == source_id for existing in selected):
                duplicate_count += 1
                attempt['decision'] = 'same_source_moment'
                continue
            if any(duplicate_reason(existing,candidate) for existing in selected):
                duplicate_count += 1
                attempt['decision'] = 'duplicate_of_selected'
                continue
            selected.append(candidate)
            attempt['decision'] = 'selected'
        selection["portfolio"] = selected
        selection["final_count"] = len(selected)
        selection['count_outcome'] = {'target':target,'selected':len(selected),'duplicate_skips':duplicate_count,
            'fallback_count':sum(not c.get('clip_plan') for c in selected),
            'shortfall_reason':'Fewer distinct prequalified moments after edit validation/dedupe' if len(selected)<target else None}
    selection["clip_plan_validation"] = {"accepted": len(accepted), "rejected": rejected, 'rejection_details': rejection_details}
    selected_sources = {(c.get('clip_plan') or {}).get('source_candidate_id') or c['candidate_id'] for c in selection.get('portfolio', [])}
    model_sources = {c['candidate_id'] for c in pool}
    rejected_by_id = {c['candidate_id']:c['reason'] for c in rejection_details}
    selection['portfolio_trace'] = []
    for c in selection['candidates']:
        cid = c['candidate_id']
        attempts = [p for p in portfolio_attempts if p['source_candidate_id'] == cid]
        if cid in selected_sources:
            reason = 'selected'
        elif attempts:
            reason = attempts[-1]['decision']
        elif cid in rejected_by_id:
            reason = 'model_plan_rejected'
        elif cid not in model_sources:
            reason = 'story_model_pool_limit'
        else:
            reason = 'not_proposed_by_model_or_rule_portfolio'
        selection['portfolio_trace'].append({'candidate_id':cid,'source_s':[c['start'],c['end']],
                                           'sent_to_model':cid in model_sources,'decision':reason,
                                           'validation_error':rejected_by_id.get(cid),'portfolio_attempts':attempts})
    return selection


def _selection_request(pool, client):
    schema = copy.deepcopy(SCHEMA)
    props = schema["properties"]["plans"]["items"]["properties"]
    for key in ('story_unit_ids','titleability','discussion_potential'):
        props.pop(key,None)
    props["candidate_id"]["enum"] = [p["candidate_id"] for p in pool]
    unit_ids = list(dict.fromkeys(u["id"] for p in pool for u in p["units"]))
    props["hook_source_basis"]["enum"] = unit_ids
    props['boundary_option_id'] = {'type':'string','enum':[o['id'] for p in pool for o in p['boundary_options']]}
    props["hook_source_basis"]["description"] = "ID of retained semantic unit that supports the headline; resolved to source quote."
    props["hook_text"]["description"] = "Specific grounded 4–9 word on-screen headline. Natural casing. Never unsupported hype."
    props['hook_text'].update(maxLength=90,pattern=r'^\S+(?: +\S+){3,8}$')
    for key in ('minimum_context_reason','payoff_reason'): props[key]['maxLength']=90
    schema['properties']['plans']['items']['required'] = list(props)
    # The old argument remains callable, but editing references belong downstream.
    prompt = PROMPT + "\nCACHED CANDIDATES:\n" + json.dumps(pool, ensure_ascii=False)
    response = copy.deepcopy(client.generate_json(prompt, schema))
    if not isinstance(response, dict) or not isinstance(response.get('plans'), list):
        raise ValueError('model response must contain a plans array')
    invalid_entries = sum(not isinstance(p, dict) for p in response['plans'])
    response['plans'] = [p for p in response['plans'][:10] if isinstance(p, dict)]
    by_id = {p['candidate_id']:p for p in pool}
    for plan in response.get('plans',[]):
        options = by_id.get(plan.get('candidate_id'),{}).get('boundary_options',[])
        if 'boundary_option_id' in plan:
            option = next((o for o in options if o['id']==plan['boundary_option_id']),None)
            plan['story_unit_ids'] = option['unit_ids'] if option else ['_invalid_boundary_option_']
        plan.setdefault('titleability','not_assessed')
        plan.setdefault('discussion_potential','not_assessed')
    return response, {'candidate_ids':[p['candidate_id'] for p in pool],
                      'invalid_plan_entries':invalid_entries,
                      'prompt_characters':len(prompt),'schema_characters':len(json.dumps(schema))}


def evaluate_selection(selection, story_semantics, client, reference_edit_profiles=None):
    started = time.perf_counter()
    all_pool = candidate_pool(selection, story_semantics)
    pool = [p for p in all_pool if p['boundary_options']]
    if not pool:
        return selection
    batches = selection_batches(pool)
    plans, requests = [], []
    for batch in batches:
        try:
            response, detail = _selection_request(batch, client)
            allowed = {p['candidate_id'] for p in batch}
            # A response can refer only to candidates actually included in this request.
            plans.extend(p for p in response.get('plans', []) if p.get('candidate_id') in allowed)
            requests.append(detail)
        except Exception as error:
            requests.append({'candidate_ids':[p['candidate_id'] for p in batch], 'error':f'{type(error).__name__}: {error}'})
    orig_by_id = {c["candidate_id"]: c for c in selection.get("candidates", [])}
    enhanced_plans = []
    for p in plans:
        cid = p.get("candidate_id")
        orig = orig_by_id.get(cid, {})
        # Source selection cannot authorize internal deletions, including unsolicited model edits.
        enhanced_plans.append({
            **p,
            "variant": "conservative",
            "retained_unit_ids": p.get("story_unit_ids", p.get("retained_unit_ids", orig.get("semantic_unit_ids", []))),
            "optional_removal_candidates": [],
        })
    response = {"plans": enhanced_plans}
    provenance = {"source": "generated_from_clip_plan", "prompt_version": PROMPT_VERSION,
                  "model": client.model, "backend": client.backend, "llm_calls_added": len(requests),
                  "approved_reference_ids": []}
    judged = time.perf_counter()
    apply_plans(selection, story_semantics, response, provenance, pool)
    selection.setdefault('timing', {})['ranking_ms'] = round((judged-started)*1000,3)
    selection['timing']['edit_construction_ms'] = round((time.perf_counter()-judged)*1000,3)
    selection['ranking_diagnostics'] = {'candidates_before_ranking':len(selection['candidates']),
        'candidates_per_llm_call':max(map(len,batches)),'llm_calls':len(requests),
        'model_candidate_count':len(pool),'batches':requests,
        'no_valid_boundary_candidate_ids':[p['candidate_id'] for p in all_pool if not p['boundary_options']],
        'prompt_characters':sum(r.get('prompt_characters',0) for r in requests),
        'schema_characters':sum(r.get('schema_characters',0) for r in requests),
        'approximate_prompt_tokens':round(sum(r.get('prompt_characters',0) for r in requests)/4),
        'ranking_wall_ms':selection['timing']['ranking_ms'],'selected_candidate_count':len(selection.get('portfolio') or [])}
    selection["provenance"] = {**selection["provenance"], **provenance,
                                "generation": client.generation_metadata()}
    return selection


def unmerged_removals(removals, units):
    """Resolve interval/ID agreement before historical ID-based consumers run."""
    for row in removals:
        parts = row.get("components") or [row]
        for part in parts:
            uid = part["semantic_unit_id"]
            unit = units[uid]
            for key, expected in (("source_start", unit["start_ms"] / 1000),
                                  ("source_end", unit["end_ms"] / 1000)):
                if key in part and abs(float(part[key]) - expected) > .001:
                    raise ValueError("Removal interval disagrees with semantic unit")
            yield part


def merge_adjacent_removals(removals, max_gap_s=0.0):
    """Union overlapping/touching ranges, preserving every ID and original component.

    Positive gaps remain speech unless independently verified elsewhere; max_gap_s
    is retained for call compatibility and never authorizes removal of a gap.
    """
    merged = []
    for removal in sorted(removals, key=lambda r: float(r["source_start"])):
        row = copy.deepcopy(removal)
        a, b = float(row["source_start"]), float(row["source_end"])
        if not math.isfinite(a) or not math.isfinite(b) or b <= a:
            raise ValueError("Invalid removal interval")
        row["semantic_unit_ids"] = list(dict.fromkeys(row.get("semantic_unit_ids") or [row["semantic_unit_id"]]))
        row["components"] = row.get("components") or [copy.deepcopy(removal)]
        if merged and a <= float(merged[-1]["source_end"]):
            last = merged[-1]
            last["source_end"] = max(float(last["source_end"]), b)
            last["semantic_unit_ids"] = list(dict.fromkeys(last["semantic_unit_ids"] + row["semantic_unit_ids"]))
            last["components"].extend(row["components"])
            last["confidence"] = min(float(last.get("confidence", 0)), float(row.get("confidence", 0)))
        else:
            merged.append(row)
    return merged


def detect_smart_pruning(candidate, units_by_id):
    """Compatibility entry point: lexical matches cannot certify semantic deletions.

    Internal edits belong to the retention planner and its source/audio guards.
    """
    return []


def synthesize_hook_headline(transcript: str, context_text: str = "", casing: str = "preserve", with_emoji: bool = False) -> str:
    """Format a grounded source excerpt for an on-screen headline."""
    text = (transcript or "").strip()
    text = re.sub(r"^(?:S\d+|Speaker\s*\d+|Host|Guest)[:\s-]*", "", text, flags=re.I).strip()
    text = re.sub(r"^(?:you know|I mean|yeah yeah|look|listen|man|well|so|like|honestly)[,\s]+", "", text, flags=re.I).strip()
    all_text = f"{text} {context_text}".lower()

    # Select contextual emoji matching Dylan Page style
    emoji = ""
    if with_emoji:
        if any(w in all_text for w in ["fight", "boxer", "boxing", "ring", "punch", "knockout", "animal"]):
            emoji = "🥊"
        elif any(w in all_text for w in ["insane", "crazy", "shock", "impossible", "wild", "mistake"]):
            emoji = "🤯"
        elif any(w in all_text for w in ["truth", "secret", "nobody told you", "exposed", "question"]):
            emoji = "👀"
        elif any(w in all_text for w in ["money", "million", "dollar", "contract", "rich"]):
            emoji = "💰"
        elif any(w in all_text for w in ["fire", "war", "beef", "destroy"]):
            emoji = "🔥"
        elif "?" in text:
            emoji = "⁉️"
        else:
            emoji = "👀"

    # Use a complete source sentence verbatim. Truncation can drop a negation,
    # qualification or attribution; a longer truthful fallback is preferable.
    raw_hook = re.split(r"(?<=[.!?])\s+", text, maxsplit=1)[0]

    # Format casing
    if casing == "title":
        formatted = " ".join(w if (w.isupper() and len(w) <= 4) or any(c.isdigit() for c in w) else w.capitalize() for w in raw_hook.split())
    elif casing == "upper":
        formatted = raw_hook.upper()
    else:
        formatted = raw_hook

    if emoji:
        formatted = f"{formatted} {emoji}"
    return formatted


def ensure_headlines(selection, story_semantics):
    """Provider failures keep usable clips with honest source-excerpt headlines."""
    units = {u['semantic_unit_id']: u for u in story_semantics.get('semantic_units', [])}
    for candidate in selection['portfolio']:
        if (candidate.get('clip_plan') or {}).get('hook_text'):
            continue
        inside_ids = [uid for uid in candidate['semantic_unit_ids'] if uid in units
                      and candidate['start'] <= units[uid]['start_ms']/1000
                      and units[uid]['end_ms']/1000 <= candidate['end']]
        hook_id = candidate.get('hook_unit_id')
        ordered_ids = list(dict.fromkeys(([hook_id] if hook_id in inside_ids else []) + inside_ids))
        unit = next((units[uid] for uid in ordered_ids
                     if uid in units and len(units[uid].get('transcript', '').split()) >= 4), None)
        if not unit:
            continue
        basis = unit['transcript']
        context_text = " ".join(units[uid].get('transcript', '') for uid in candidate.get('semantic_unit_ids', []) if uid in units)
        hook = synthesize_hook_headline(basis, context_text)
        candidate['headline'] = hook
        candidate['hook_basis_unit_ids'] = [unit['semantic_unit_id']]

        # Fallback selection keeps the complete source interval; retention owns cuts.
        spans = [{"source_start": float(candidate['start']), "source_end": float(candidate['end'])}]
        planned_duration = spans[0]['source_end'] - spans[0]['source_start']

        candidate['clip_plan'] = dict(schema_version=2, variant='rules_fallback',
            source_candidate_id=candidate['candidate_id'], source_start=candidate['start'], source_end=candidate['end'],
            retained_spans=spans,
            optional_removal_candidates=[],hook_text=hook,hook_type='source_excerpt',hook_source_basis=basis,
            confidence=None,minimum_context_reason='Existing story-aware required context retained.',
            payoff_reason='Existing cached source story retained.',
            titleability=None,discussion_potential=None,planned_duration_s=planned_duration,
            provenance=dict(source='generated_from_clip_plan',method='source_excerpt_headline_v2',prompt_version=PROMPT_VERSION,model=None))
    return selection
