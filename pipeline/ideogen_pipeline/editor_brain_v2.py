"""Deterministic same-story variants and an evidence-based, non-model Critic."""
import copy
import json
import time
from pathlib import Path

from .retention_semantic_decision import VERSION, NATIVE_VERSIONS, normalize_analysis, legacy_decision, source_units, uncertain
from .retention_planner.adapters import _subtract
from .retention_planner.variant_decision_planner_v1 import covered
from .retention_planner.opening_self_containment_v1 import assess_opening
from .retention_planner import planner_safety_pass_v1 as safety
from .retention_planner.semantic_continuity_guard_v1 import tokens

ORDER = ('safe','tight','aggressive')
OPEN_CLAUSE_ENDINGS = {'of','to','with','because','and','but','a','an','the'}


def protected_units(analysis):
    protected={analysis['payoff_unit_id']} if analysis['payoff_unit_id'] else set()
    for d in analysis['units']:
        if d['editorial_value'] in {'required','uncertain'} or d['semantic_role'] in {'proof','payoff','required_context','uncertain'} or d['dependency']!='none':
            protected.add(d['unit_id'])
        protected.update(d['depends_on'])
        protected.update(d.get('surviving_unit_ids',[]))
    return protected


def build_variants(candidate, analysis, verified_removals, segments=()):
    """The model classifies; only existing source-validated removals become cuts."""
    known={u['unit_id']:u for u in analysis['source_units']}
    decisions={d['unit_id']:d for d in analysis['units']};protected=protected_units(analysis)
    # Adjacent removals are coalesced by _subtract; evaluate their source units separately.
    atomic=[]
    for cut in verified_removals:
        a,b=cut['source_start_ms']/1000,cut['source_end_ms']/1000
        boundaries=sorted({a,b,*[u['source_s'][0] for u in known.values() if a<u['source_s'][0]<b]})
        for left,right in zip(boundaries,boundaries[1:]):
            atomic.append({**copy.deepcopy(cut),'source_start_ms':round(left*1000),'source_end_ms':round(right*1000),
                'verified_parent_removal_ms':[cut['source_start_ms'],cut['source_end_ms']]})
    base=[[candidate['start'],candidate['end']]];result=[]
    for name in ORDER:
        spans=copy.deepcopy(base);cuts=[];audit=[]
        for cut in atomic if name!='safe' else []:
            a,b=cut['source_start_ms']/1000,cut['source_end_ms']/1000
            affected=[uid for uid,u in known.items() if max(a,u['source_s'][0])<min(b,u['source_s'][1])]
            reasons=[]
            if not affected: reasons.append('no_source_unit_coverage')
            if any(uid in protected or decisions[uid]['editorial_value'] not in {'optional','removable'}
                   or decisions[uid]['removal_confidence']<.9 or decisions[uid]['information_gain']!='low'
                   or not known[uid]['sentence_closed'] for uid in affected): reasons.append('protected_uncertain_useful_or_unconfirmed_unit')
            if name=='tight' and any(decisions[uid]['semantic_role'] not in {'redundancy','reaction','transition'} for uid in affected):reasons.append('setup_is_aggressive_only')
            if segments:
                left=next((s for s in spans if s[0]<a<=s[1]),None)
                words=safety.words_in(segments,left[0],a) if left else []
                tail=tokens(words[-1]['word']) if words else []
                if tail and not words[-1]['word'].endswith(('.','!','?')) and tail[-1] in OPEN_CLAUSE_ENDINGS:
                    reasons.append('unfinished_left_clause')
            audit.append({'source_s':[a,b],'affected_unit_ids':affected,'decision':'keep' if reasons else 'remove','reasons':reasons})
            if reasons:continue
            spans=_subtract(spans,[[a,b]]);cuts.append(copy.deepcopy(cut))
        # A wordless sliver between two accepted cuts is not a retained story unit.
        merged=[]
        for cut in sorted(cuts,key=lambda c:c['source_start_ms']):
            if merged:
                left,right=merged[-1]['source_end_ms']/1000,cut['source_start_ms']/1000
                wordless=segments and not any(w['start']<right and left<w['end'] for s in segments for w in s.get('words',[]))
                if 0<=right-left<=.12 and wordless:
                    merged[-1]['source_end_ms']=cut['source_end_ms']
                    merged[-1]['confidence']=min(merged[-1]['confidence'],cut['confidence'])
                    merged[-1].setdefault('wordless_padding_ms',[]).append([round(left*1000),round(right*1000)])
                    spans=_subtract(spans,[[left,right]])
                    continue
            merged.append(cut)
        cuts=merged
        result.append({'variant':name,'spans':spans,'duration_s':round(sum(b-a for a,b in spans),3),
            'removals':cuts,'cut_decisions':audit,'eligible':False,'safety_status':'not_validated'})
    return result


def critic(variants):
    """Same-story dominance, with hard safety/context vetoes and conservative ties."""
    by_name={v['variant']:v for v in variants};winner=by_name['safe'];reasons=[]
    for name in ('tight','aggressive'):
        v=by_name[name];d=v['dimensions'];prior=winner['dimensions']
        if not v['eligible']:continue
        if d['required_information_lost'] or not d['payoff_preservation'] or not d['context_sufficiency']:continue
        if d['uncertain_information_removed'] or d['join_risk']!='low':continue
        if d['opening_strength']=='unsafe' or (prior['opening_strength']=='self_contained' and d['opening_strength']!='self_contained'):continue
        if prior.get('opening_value')=='strong' and d.get('opening_value') in {'weak','unsafe'}:continue
        if not winner['eligible'] or (v['duration_s']<winner['duration_s']-.02
                and d['redundancy_remaining']<=prior['redundancy_remaining']):
            winner=v;reasons.append(name+' removes only verified low-information optional speech without losing required context/proof/payoff')
    if not reasons:reasons=['No eligible variant strictly dominates Safe; original story retained']
    return {'schema_version':'edit_critic_v1','selected_variant':winner['variant'],'fallback_variant':'safe',
        'reasons':reasons,'warnings':[] if winner['eligible'] else ['Baseline guard abstained; no aggressive edit is authorized'],
        'uncertainty':'unknown' if not winner['eligible'] else 'medium' if winner['dimensions'].get('retained_uncertain_units') else 'low',
        'per_dimension_evidence':{name:by_name[name]['dimensions'] for name in ORDER},
        'provenance':{'llm_calls':0,'comparison_scope':'same_selected_story','tie_break':list(ORDER)}}


def plan_candidate(candidate, *, segments, semantics, source_id, media, asr, directory, hints=(), semantic_decision=None):
    from .retention_edit_production import _propose_candidate, guarded_variant, write
    started=time.perf_counter();directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    # v1 decisions remain readable. No historical files are rewritten or trusted for new source timings.
    native=semantic_decision is not None and semantic_decision.get('schema_version') in NATIVE_VERSIONS
    analysis=normalize_analysis(semantic_decision) if semantic_decision else None
    if analysis:
        if analysis.get('candidate_id') not in {None,candidate.get('candidate_id')}:
            raise ValueError('Semantic analysis belongs to another candidate')
        actual={u['unit_id']:u for u in source_units(candidate,segments)}
        if set(actual)!={u['unit_id'] for u in analysis['source_units']} or any(
            actual[u['unit_id']]['source_s']!=u['source_s'] or actual[u['unit_id']]['text']!=u['text'] for u in analysis['source_units']):
            raise ValueError('Semantic analysis does not belong to this source story')
        # A semantic optional reaction still needs independently recorded source support.
        if analysis['provenance'].get('response_contract')=='comparative_categories_v2_1':
            for d,u in zip(analysis['units'],analysis['source_units']):
                sources=[s for s in semantics.get('semantic_units',[]) if s['start_ms']/1000<=u['source_s'][0]+.01 and u['source_s'][1]<=s['end_ms']/1000+.01]
                reaction=next((s for s in sources if s.get('primary_story_role')=='reaction' and float(s.get('confidence') or 0)>=.9),None)
                if reaction and d.get('semantic_category')=='reaction' and d['editorial_value']=='optional' and d['dependency']=='none' and not d['depends_on']:
                    u['source_story_evidence']={'role':'reaction','confidence':reaction['confidence'],'evidence':reaction.get('evidence')}
                    d.update(editorial_value='removable',information_gain='low',removal_confidence=reaction['confidence'],
                        reason='Comparative optional reaction supported by cached source reaction evidence')
    proposal=_propose_candidate(candidate,segments=segments,semantics=semantics,source_id=source_id,
        media=media,asr=asr,directory=directory/'proposals',hints=hints,
        semantic_decision=legacy_decision(analysis) if analysis else None)
    if not analysis:
        units=source_units(candidate,segments)
        if units:
            non_removed_units=[
                u for u in units
                if not any(c['source_start_ms']/1000<=u['source_s'][0]+.02 and u['source_s'][1]<=c['source_end_ms']/1000+.02 for c in proposal['semantic_removals'])
            ]
            payoff_uid=(non_removed_units[-1] if non_removed_units else units[-1])['unit_id']
            analysis={'schema_version':VERSION,'candidate_id':candidate.get('candidate_id'),
                'source_units':units,'units':[uncertain(u['unit_id']) for u in units],
                'opening_unit_id':units[0]['unit_id'],'payoff_unit_id':payoff_uid,
                'provenance':{'source':'existing_source_only_guards','model_calls':0,'compatibility':'no_model_fallback'}}
        else:
            # No word timestamps means no validated internal edit can be executed.
            analysis={'schema_version':VERSION,'candidate_id':candidate.get('candidate_id'),
                'source_units':[],'units':[],'opening_unit_id':None,'payoff_unit_id':None,
                'provenance':{'model_calls':0,'compatibility':'no_source_units_keep_original'}}
    omitted=set(analysis['provenance'].get('omitted_unit_ids') or [])
    calibrated=analysis['provenance'].get('response_contract')=='comparative_categories_v2_1'
    if not native or omitted or calibrated:
        # Resolve omissions only with independently source-guarded evidence, never lexical gain alone.
        explicit={d['unit_id'] for d in (semantic_decision or {}).get('units',[])}-omitted
        for d,u in zip(analysis['units'],analysis['source_units']):
            supported=next((c for c in proposal['semantic_removals'] if c['source_start_ms']/1000<=u['source_s'][0]+.02
                and u['source_s'][1]<=c['source_end_ms']/1000+.02),None)
            optional=calibrated and d['editorial_value']=='optional' and d['dependency']=='none' and not d['depends_on']
            if supported and supported['confidence']>=.9 and (d['unit_id'] not in explicit or optional) and d['unit_id']!=analysis['payoff_unit_id']:
                d.update(semantic_role='redundancy' if supported['semantic_role']=='redundant' else 'reaction',
                    editorial_value='removable',information_gain='low',dependency='none',
                    removal_confidence=supported['confidence'],reason=supported['reason'],
                    removal_safety='source_guarded',safety_evidence_ref=proposal['guard_plan_path'])
    for d,u in zip(analysis['units'],analysis['source_units']):
        if any(c['source_start_ms']/1000<=u['source_s'][0]+.02 and u['source_s'][1]<=c['source_end_ms']/1000+.02
               for c in proposal['semantic_removals']):
            d['removal_safety']='source_guarded';d['safety_evidence_ref']=proposal['guard_plan_path']
    write(directory/'semantic_edit_analysis_v2.json',analysis)
    build_started=time.perf_counter();items=build_variants(candidate,analysis,proposal['semantic_removals'],segments)
    build_ms=(time.perf_counter()-build_started)*1000
    safety_started=time.perf_counter();guard_document=json.loads(Path(proposal['guard_plan_path']).read_text())
    required=protected_units(analysis);known={u['unit_id']:u for u in analysis['source_units']}
    decisions={d['unit_id']:d for d in analysis['units']}
    for item in items:
        path=directory/(item['variant']+'.json')
        if item['variant']=='safe':
            document=json.loads((directory/'proposals'/'safe_full.json').read_text())
            write(path,document);report=proposal['baseline_guard_report']
        else:
            try:
                _,report=guarded_variant(guard_document,item['spans'],asr,path)
            except (ValueError,KeyError,TypeError,AttributeError) as e:
                report={'gate_decision':'uncertain','error':str(e)}
        minimum=(candidate.get('duration_contract') or {}).get('min_duration_ms',0) or 0
        maximum=(candidate.get('duration_contract') or {}).get('max_duration_ms')
        valid=bool(item['spans']) and all(candidate['start']<=a<b<=candidate['end'] for a,b in item['spans'])
        valid=valid and all(a[1]<=b[0] for a,b in zip(item['spans'],item['spans'][1:]))
        missing=[uid for uid in required if uid in known and not covered(known[uid]['source_s'],item['spans'])]
        payoff=analysis['payoff_unit_id']
        payoff_kept=payoff is None or covered(known[payoff]['source_s'],item['spans'])
        uncertain_removed=[d['unit_id'] for d in analysis['units'] if d['editorial_value']=='uncertain'
            and not covered(known[d['unit_id']]['source_s'],item['spans'])]
        opening=safety.speech(segments,item['spans'][0][0],min(item['spans'][0][1],item['spans'][0][0]+8)) if item['spans'] else ''
        opening_check=assess_opening(opening)
        opening_unit=next((u for u in analysis['source_units'] if covered(u['source_s'],item['spans'][:1])),None)
        join='low' if report.get('gate_decision')=='safe' else 'unknown'
        duration_ok=item['duration_s']*1000>=minimum and (maximum is None or item['duration_s']*1000<=maximum)
        from .edit_integrity import assess_retained_support
        integrity = assess_retained_support(candidate, item['spans'], segments, semantics)
        item.update(safety_status=report.get('gate_decision','uncertain'),safety_report=report,
            source_support_check=integrity,
            eligible=valid and duration_ok and report.get('gate_decision')=='safe' and not missing and payoff_kept and integrity['approved'],
            guard_plan_path=str(path),dimensions={
                'opening_strength':opening_check['classification'], 'self_containment':opening_check,
                'opening_value':decisions[opening_unit['unit_id']]['opening_value'] if opening_unit else 'unsafe',
                'required_information_lost':missing,'context_sufficiency':not missing,
                'payoff_preservation':payoff_kept,'uncertain_information_removed':uncertain_removed,
                'redundancy_remaining':sum(d['semantic_role']=='redundancy' and covered(known[d['unit_id']]['source_s'],item['spans']) for d in analysis['units']),
                'information_density':{'retained_required_units':len(required)-len(missing),'duration_s':item['duration_s'],'basis':'unit coverage, not quality score'},
                'duration_efficiency':{'saved_s':round(candidate['end']-candidate['start']-item['duration_s'],3),'contract_satisfied':duration_ok},
                'join_risk':join,'join_risk_basis':'existing semantic/word-boundary guards; acoustic cleanup follows Critic',
                'uncertainty':len(uncertain_removed),
                'retained_uncertain_units':[d['unit_id'] for d in analysis['units'] if d['editorial_value']=='uncertain' and covered(known[d['unit_id']]['source_s'],item['spans'])],
                'safety_status':report.get('gate_decision')})
    safety_ms=(time.perf_counter()-safety_started)*1000
    critic_started=time.perf_counter();decision=critic(items);critic_ms=(time.perf_counter()-critic_started)*1000
    winner=next(v for v in items if v['variant']==decision['selected_variant'])
    write(directory/'edit_variants_v2.json',{'schema_version':'edit_variants_v2','candidate_id':candidate.get('candidate_id'),
        'semantic_analysis_ref':str(directory/'semantic_edit_analysis_v2.json'),'variants':items})
    write(directory/'edit_critic_v1.json',decision)
    result=copy.deepcopy(proposal);spans=winner['spans']
    result.update(schema_version=2,raw_selected_candidate=copy.deepcopy(candidate),
        retained_spans=[{'start_ms':round(a*1000),'end_ms':round(b*1000)} for a,b in spans],
        semantic_removals=winner['removals'],planned_guard_report=winner['safety_report'],
        safety_status='safe' if winner['eligible'] else 'baseline_'+winner['safety_status'],
        guard_plan_path=winner['guard_plan_path'],artifact_path=str(directory/'retention_edit_plan.json'),
        selected_variant=winner['variant'],critic=decision,
        editor_brain_artifacts={key:str(directory/(key+'.json')) for key in ('semantic_edit_analysis_v2','edit_variants_v2','edit_critic_v1')},
        semantic_analysis_metrics=analysis.get('timing',{}),
        timing={'semantic_analysis_ms':0,'variant_build_ms':round(build_ms,3),'safety_ms':round(safety_ms+(build_started-started)*1000,3),
            'final_variant_safety_ms':round(safety_ms,3),
            'critic_ms':round(critic_ms,3),'proposal_validation_ms':round((build_started-started)*1000,3)},
        provenance={**proposal['provenance'],'method':'editor_brain_v2_1','additional_llm_calls':0,
            'semantic_model_calls':analysis['provenance'].get('model_calls',0)})
    result['edited_candidate']=copy.deepcopy(candidate)
    result['edited_candidate'].setdefault('clip_plan',{})['retained_spans']=[{'source_start':a,'source_end':b} for a,b in spans]
    result['planning_wall_ms']=round((time.perf_counter()-started)*1000,3)
    write(result['artifact_path'],result)
    return result
