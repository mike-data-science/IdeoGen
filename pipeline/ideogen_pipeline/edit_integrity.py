"""Source-support checks applied to retained speech before executing deletions."""
import re

from .retention_planner.planner_safety_pass_v1 import speech, words_in
from .retention_planner.variant_decision_planner_v1 import covered

POLICY = 'source_support_quantity_and_referents_v3'
QUALIFICATION = re.compile(r"\b(?:if|unless|only|never|not|cannot|can't|won't|without|in order)\b", re.I)
CONNECTIVE = re.compile(r"^(?:(?:well|and|but)[, ]+)?(?:because|therefore|which means|that's why|so|which|then)\b", re.I)
OPENING_FILLER = re.compile(r"^(?:(?:let's just say|you know|i mean|well|yeah|man|and|but)[,\s.!]+)+", re.I)
REFERENT = re.compile(r"^(?:it|its|this|that|these|those|they|them|their|he|him|his|she|her)\b", re.I)
NUMBER = re.compile(r"^(?:[$€£]?\d[\d,.%]*[kmb]?|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion|trillion|half|quarter|percent|percentage|dollars|euros|pounds)$", re.I)
NUMBER_BRIDGES = {'and','point','yeah','uh','um'}


def quantity_groups(segments):
    """Compound spoken quantities, including short ASR interjections inside them."""
    words = [w for s in segments for w in s.get('words', [])]
    token = lambda w: w['word'].strip(' .,!?;:\"()').casefold()
    current, pending = [], []
    for word in words:
        t = token(word)
        if all(NUMBER.fullmatch(part) for part in t.split('-')):
            if current and (word['start'] - current[-1]['end'] > 1.5 or len(pending) > 2):
                if len(current) > 1: yield current
                current = []
            current.append(word)
            pending = []
            if t in {'percent','percentage','dollars','euros','pounds'} or t.endswith('%'):
                if len(current) > 1: yield current
                current = []
        elif current and t in NUMBER_BRIDGES:
            pending.append(word)
        else:
            if len(current) > 1: yield current
            current, pending = [], []
    if len(current) > 1: yield current


def assess_retained_support(candidate, spans, segments, semantics):
    required = set()
    for field in ('hook_basis_unit_ids', 'setup_context_unit_ids', 'required_context_unit_ids', 'payoff_reveal_unit_ids'):
        required.update(candidate.get(field) or [])
    thesis = candidate.get('editorial_thesis') or {}
    required.update(thesis.get('spine_unit_ids') or [])
    if thesis.get('basis_unit_id'):
        required.add(thesis['basis_unit_id'])
    units = {u['semantic_unit_id']: u for u in (semantics or {}).get('semantic_units', [])}
    protection_basis = 'explicit_source_ids'
    if not required:
        inside = sorted((u for u in units.values() if candidate.get('start', float('-inf')) <= u['start_ms']/1000
                         and u['end_ms']/1000 <= candidate.get('end', float('inf'))), key=lambda u:u['start_ms'])
        if inside:
            required.update([inside[0]['semantic_unit_id'], inside[-1]['semantic_unit_id']])
        protection_basis = 'candidate_endpoint_units' if inside else 'no_semantic_anchors_available'
    issues = []
    legacy_basis = (candidate.get('clip_plan') or {}).get('hook_source_basis')
    if legacy_basis and not candidate.get('hook_basis_unit_ids'):
        matches = [u for uid, u in units.items()
                   if candidate['start'] <= u['start_ms']/1000 and u['end_ms']/1000 <= candidate['end']
                   and (uid == legacy_basis or str(legacy_basis).casefold() in u.get('transcript', '').casefold())]
        if not matches or not any(covered([u['start_ms']/1000, u['end_ms']/1000], spans) for u in matches):
            issues.append({'kind': 'headline_basis_not_retained', 'basis': legacy_basis})
    for uid in sorted(required):
        unit = units.get(uid)
        if unit is None:
            issues.append({'kind': 'unresolved_protected_source_id', 'unit_id': uid})
        elif not covered([unit['start_ms'] / 1000, unit['end_ms'] / 1000], spans):
            issues.append({'kind': 'protected_source_support_removed', 'unit_id': uid})
    for group in quantity_groups(segments):
        a, b = group[0]['start'], group[-1]['end']
        # Only groups intersecting this candidate matter. Whole-quantity deletions
        # are assessed by the other guards; partial quantities must never survive.
        if b <= candidate.get('start', float('-inf')) or a >= candidate.get('end', float('inf')):
            continue
        kept = [any(x <= (w['start']+w['end'])/2 <= y for x,y in spans) for w in group]
        if any(kept) and not all(kept):
            issues.append({'kind':'compound_quantity_fragmented', 'source_s':[a,b],
                           'quantity_text':' '.join(w['word'] for w in group)})
    canonical = lambda text: ' '.join(re.findall(r"[a-z0-9']+", text.casefold()))
    retained_text = ' ' + canonical(' '.join(speech(segments,a,b) for a,b in spans)) + ' '
    for left, right in zip(spans, spans[1:]):
        removed = speech(segments, left[1], right[0])
        following = speech(segments, right[0], min(right[1], right[0] + 5))
        repeated = ' ' + canonical(removed) + ' ' in retained_text
        # ASR may normalize several spoken words into one token (e.g. a value
        # with commas). Its token boundaries do not certify the spoken quantity.
        if any(re.search(r'\d',w['word']) for w in words_in(segments,left[1],right[0])) and not repeated:
            issues.append({'kind':'normalized_numeric_deletion_requires_alignment_review',
                           'source_s':[left[1],right[0]],'removed_excerpt':removed})
        if removed.strip() and CONNECTIVE.search(following.strip()):
            issues.append({'kind': 'new_join_requires_causal_review', 'source_s': [left[1], right[0]],
                           'right_excerpt': following})
        opening = OPENING_FILLER.sub('', following.strip())
        if len(re.findall(r"\w+", removed)) >= 3 and REFERENT.search(opening):
            issues.append({'kind':'new_join_requires_antecedent_review', 'source_s':[left[1],right[0]],
                           'right_excerpt':following})
        if QUALIFICATION.search(removed):
            # A matching copy can justify repetition removal. Topic similarity cannot.
            if not repeated:
                issues.append({'kind': 'qualification_or_condition_removed', 'source_s': [left[1], right[0]],
                               'removed_excerpt': removed})
    return {'policy': POLICY, 'scope': 'protected_units_quantities_and_join_dependencies',
            'approved': not issues, 'issues': issues,
            'protection_basis':protection_basis,
            'protected_source_unit_ids': sorted(required)}
