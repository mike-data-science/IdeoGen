"""Default, source-only retention editing AFTER selection; never rescores a story."""
import copy
import hashlib
import json
import logging
import math
import os
import time
from pathlib import Path
from .artifact_paths import project_artifact

from .jobs.queue import Stage, StageError
from .candidates.selection import candidate_signature
from .retention_planner.contracts import PlannerInput
from .retention_planner.orchestrator import _base_plan, _opening_proposal, _review
from .retention_planner import planner_safety_pass_v1 as safety, context_minimality_v1 as context, variant_decision_planner_v1 as variants
from .retention_planner.adapters import _subtract
from .micro_speech_cleanup import cleanup, MIN_CUT_MS
from .safe_edit_execution import build_execution_plan, preserve_duration_contract, ExecutionPolicy


def write(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')


def ranges(plan):return [p['source_s'] for p in plan['plans'][0]['retained_passages']]


def approved_hints():
    from .dataset_factory.reference_dna import project_reference_dna
    from .dataset_factory.registry import DatasetRegistry
    import os
    registry=Path(os.environ.get('IDEOGEN_DATASET_REGISTRY',str(Path(__file__).resolve().parents[2]/'data/dataset_registry/ideogen_dataset')))
    index=Path(os.environ.get('IDEOGEN_SOURCE_IDENTITY_INDEX',str(Path(__file__).resolve().parents[2]/'data/video_intelligence/source_identity_index_v1.json')))
    try:
        identities=json.loads(index.read_text()).get('source_identities',[]) if index.is_file() else []
        return [r for r in project_reference_dna(DatasetRegistry(registry),identities)
                if r['eligibility']['retention_reference']['eligible']] if registry.exists() else []
    except (ValueError,OSError,KeyError,TypeError):
        logging.getLogger(__name__).warning('Retention references unavailable; continuing without reference guidance')
        return []


def group_policy():
    if os.environ.get('IDEOGEN_GROUP_EDITING') != '1': return None
    from . import removal_groups as groups
    return {'version':groups.VERSION,'prompt':groups.PROMPT,'schema':groups.SCHEMA,
            'code_sha256':hashlib.sha256(Path(groups.__file__).read_bytes()).hexdigest()}


def apply_group_experiment(item, candidate, segments, semantics, settings, asr):
    from .removal_groups import review
    from .scoring.llm import make_client
    folder=Path(item['artifact_path']).parent
    doc=json.loads(Path(item['guard_plan_path']).read_text())
    target=folder/'group_execution_guard.json'
    def gate(spans):
        _,report=guarded_variant(doc,spans,asr,target)
        return {'approved':report['gate_decision']=='safe','report':report}
    client=make_client(settings.llm_mode,gemini_model=settings.gemini_model,
        ollama_model=settings.ollama_model,ollama_base_url=settings.ollama_base_url,
        ollama_num_predict=2048,ollama_num_ctx=8192)
    try: result=review(candidate,segments,semantics,client,execute_gate=gate)
    finally: client.unload()
    write(folder/'group_review.json',result);item['group_experiment']=result
    spans=result['retained_spans'];_,report=guarded_variant(doc,spans,asr,target)
    if report['gate_decision']!='safe':
        result['execution_abstention']='packaged_final_gate';write(folder/'group_review.json',result)
        return item
    item['guard_plan_path']=str(target);item['planned_guard_report']=report;item['safety_status']='safe'
    item['retained_spans']=[{'start_ms':round(a*1000),'end_ms':round(b*1000)} for a,b in spans]
    item['edited_candidate']=copy.deepcopy(candidate)
    item['edited_candidate'].setdefault('clip_plan',{})['retained_spans']=[{'source_start':a,'source_end':b} for a,b in spans]
    item['semantic_removals']=[{'type':'semantic','source_start_ms':round(r['source_s'][0]*1000),
        'source_end_ms':round(r['source_s'][1]*1000),'reason':r['reason'],'confidence':.9,
        'provenance':{'group_id':r['group_id'],'atomic':True,'confidence_basis':'fixed execution adapter value, not model probability','method':'structured_groups_v1'}}
        for r in result['audit'] if r['executed']]
    item['provenance']['group_model_calls']=result['calls']
    return item


def evidence_signature(ctx,hints):
    from .retention_semantic_decision import PROMPT, THESIS_RETENTION_PROMPT
    from .candidates.clip_plan import selection_policy
    from .edit_integrity import POLICY
    source=ctx.prior.get('source_analysis') or ctx.prior.get('clipping_evidence') or {}
    return candidate_signature({'asr':ctx.prior.get('diarize'),'semantics':source.get('story_semantics'),'approved_guidance':hints,'prompt':PROMPT,
                                'group_experiment':group_policy(), 'edit_policy':POLICY, 'proposal_contract':'explicit_positive_confidence_v2',
                                'selection_policy':selection_policy(), 'thesis_prompt':THESIS_RETENTION_PROMPT})


from .retention_semantic_decision import is_dialogic_reaction_turn

def score_retention_spec(spec_tuple, units):
    name, p = spec_tuple
    r_spans = ranges(json.loads(p.read_text()))
    dur = sum(b - a for a, b in r_spans)
    score = 0.0
    for u in units:
        u_start = float(u.get('start_ms', 0) if 'start_ms' in u else u.get('source_s', [0, 0])[0] * 1000) / 1000.0
        u_end = float(u.get('end_ms', 0) if 'end_ms' in u else u.get('source_s', [0, 0])[1] * 1000) / 1000.0
        is_retained = any(sa <= u_start + 0.08 and u_end - 0.08 <= sb for sa, sb in r_spans)
        u_text = u.get('text', '') or u.get('transcript', '')
        if is_dialogic_reaction_turn(u_text, u_end - u_start):
            score += 60.0 if is_retained else -50.0
    if units:
        last_u = units[-1]
        la = float(last_u.get('start_ms', 0) if 'start_ms' in last_u else last_u.get('source_s', [0, 0])[0] * 1000) / 1000.0
        lb = float(last_u.get('end_ms', 0) if 'end_ms' in last_u else last_u.get('source_s', [0, 0])[1] * 1000) / 1000.0
        if any(sa <= la + 0.08 and lb - 0.08 <= sb for sa, sb in r_spans):
            score += 30.0
    if 16.0 <= dur <= 45.0:
        score += 20.0
    elif dur < 14.0:
        score -= 25.0
    return score

def guarded_variant(doc,spans,asr,path):
    from .retention_planner.semantic_continuity_guard_v1 import assess_cut
    from .retention_planner.causal_setup_preservation_v1 import assess_causal_setup
    result=copy.deepcopy(doc);p=result['plans'][0]
    p['retained_passages']=[{'span_id':f'span_{i}','source_order':i+1,'source_s':span} for i,span in enumerate(spans)]
    p['estimated_final_duration_s']=round(sum(b-a for a,b in spans),3)
    segments=json.loads(Path(asr).read_text())['data']['segments']
    # Recompute the current opening; preserve the independent source-entry review.
    (p.get('opening_self_containment_v1') or {}).pop('opening_check',None)
    p.pop('semantic_continuity_guard',None)
    cuts=[]
    for a,b in _subtract([doc['source_story_window']['source_s']],spans):
        left=' '.join(safety.speech(segments,x,min(y,a)) for x,y in spans if x<a)
        right_span=next((s for s in spans if s[0]>=b),None)
        right=safety.speech(segments,*right_span) if right_span else ''
        removed=safety.speech(segments,a,b)
        guard=assess_cut(left,removed,right,safety.words_in(segments,a,b))
        status=guard['classification']
        if not left and removed:
            causal=assess_causal_setup([{'source_s':[a,b],'text':removed,'words':safety.words_in(segments,a,b)}],right)
            if not causal['automatic_removal_allowed']:status='requires_context' if causal['classification']=='required_causal_setup' else 'uncertain'
        cuts.append({'source_s':[a,b],'reason':'source_semantic_plan','cut_safety':status,'dependency_evidence':guard})
    p['removal_candidates']=cuts
    write(path,result);report=_review(safety,path,asr,path)
    return result,report


def _propose_candidate(candidate, *, segments, semantics, source_id, media, asr, directory, hints=(), semantic_decision=None):
    started=time.perf_counter();directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    raw=copy.deepcopy(candidate);start,end=float(raw['start']),float(raw['end'])
    if not math.isfinite(start) or not math.isfinite(end) or not 0<=start<end:raise StageError('Selected candidate has invalid source timestamps')
    cid=raw.get('candidate_id') or 'candidate_'+hashlib.sha256(f'{start}:{end}'.encode()).hexdigest()[:16]
    units=[u for u in semantics.get('semantic_units',[]) if start<=u['start_ms']/1000 and u['end_ms']/1000<=end]
    refs={k:raw.get(k) or [] for k in ('semantic_unit_ids','setup_context_unit_ids','payoff_reveal_unit_ids')};refs['hook_unit_id']=raw.get('hook_unit_id')
    inp=PlannerInput(schema_version=PlannerInput.VERSION,source_id=source_id,source_media_path=str(media),source_asr_path=str(asr),story_id=raw.get('story_id') or cid,story_source_range=[start,end],semantic_unit_refs=[u['semantic_unit_id'] for u in units],provenance={'candidate_id':cid,'candidate_role_refs':refs,'gold_artifacts_read':False})
    _,doc=_base_plan(inp,units);doc['plans'][0]['hook_candidate']=doc['plans'][0].get('hook_candidate') or {};_opening_proposal(doc,units,segments,safety)
    base_path=directory/'safe_full.json';guard_path=base_path;write(base_path,doc)
    try:report=_review(safety,base_path,Path(asr),base_path)
    except (ValueError,KeyError,TypeError,AttributeError) as e:
        report={'gate_decision':'uncertain','error':str(e),'current_opening_decision':{'decision':'uncertain'}}
    base=json.loads(base_path.read_text())
    baseline_report=copy.deepcopy(report)
    chosen=[[start,end]];specs=[('safe_full',base_path)];context_path=None;ctx={};abstentions=[]
    if report['gate_decision']=='safe':
        ctx=context.analyze(base_path);context_path=directory/'context_minimality.json';write(context_path,ctx)
        minimum=ctx['variants']['minimal_context']['retained_source_spans']
        if minimum!=chosen:
            _,r=guarded_variant(base,minimum,Path(asr),directory/'minimal_context.json')
            if r['gate_decision']=='safe':specs.append(('minimal_context',directory/'minimal_context.json'))
        # Reuse already-recorded source edit decisions; never copy reference speech/times.
        from .semantic_compression import build_plan
        planned=copy.deepcopy(raw);planned.setdefault('start_ms',round(start*1000));planned.setdefault('end_ms',round(end*1000));planned.setdefault('clip_plan',{})['variant']='retention_optimized'
        semantic=build_plan(candidates=[planned],segments=segments,story_semantics=semantics)['candidates'][0]
        removals=[[d['start_ms']/1000,d['end_ms']/1000] for d in semantic['decisions'] if d['action']=='remove' and d['reason'] in {'redundant_sentence','tangent'} and d['confidence']>=.85]
        proposed=minimum
        for removal in ctx.get('compression_candidates',[]):
            if removal['classification'] in {'redundant','useful_optional'} and removal['confidence']=='high' and not removal['depends_on']:
                proposed=_subtract(proposed,[removal['removable_source_s']])
        for removal in removals:proposed=_subtract(proposed,[removal])
        recorded=(raw.get('clip_plan') or {}).get('retained_spans') or []
        if recorded:proposed_from_source=[[p['source_start'],p['source_end']] for p in recorded]
        else:proposed_from_source=chosen
        for name,spans in [('source_semantic',proposed),('recorded_edit',proposed_from_source)]:
            if spans and spans!=chosen and all(start<=a<b<=end for a,b in spans) and all(a[1]<=b[0] for a,b in zip(spans,spans[1:])):
                _,r=guarded_variant(base,spans,Path(asr),directory/f'{name}.json')
                if r['gate_decision']=='safe' and not any(ranges(json.loads(p.read_text()))==spans for _,p in specs):specs.append((name,directory/f'{name}.json'))
        alternate=report.get('alternate_opening_decision') or {}
        if alternate.get('decision')=='safe':
            spans=alternate['retained_source_spans_if_selected'];removed=_subtract(chosen,spans)
            # The speech is optional; the pause before the verified entry carries no words.
            for c in ctx.get('compression_candidates',[]):
                removal=c.get('removable_source_s')
                if removal and removal[1]<spans[0][0] and not c['depends_on'] and not safety.words_in(segments,removal[1],spans[0][0]):
                    c['wordless_boundary_padding_s']=[removal[1],spans[0][0]];c['removable_source_s']=[removal[0],spans[0][0]]
            write(context_path,ctx)
            optional=variants.optional_ranges(ctx)
            uncovered=_subtract(removed,optional)
            if all(not safety.words_in(segments,a,b) for a,b in uncovered):
                _,r=guarded_variant(base,spans,Path(asr),directory/'alternate_opening.json')
                if r['gate_decision']=='safe':specs.append(('alternate_opening',directory/'alternate_opening.json'))
        # Collect the maximal vetted proposal; the v2 Critic chooses only AFTER all model cuts.
        required=variants.required_ranges(ctx,report)
        optional=variants.optional_ranges(ctx)
        eligible=[(name,path) for name,path in specs if not _subtract(required,ranges(json.loads(path.read_text())))
                  and all(not safety.words_in(segments,a,b) for a,b in _subtract(_subtract([[start,end]],ranges(json.loads(path.read_text()))),optional))]
        if eligible:
            _,guard_path=max(eligible,key=lambda spec:(score_retention_spec(spec,units),-sum(b-a for a,b in ranges(json.loads(spec[1].read_text())))))
            base=json.loads(guard_path.read_text());chosen=ranges(base);report=base['plans'][0]['planner_safety_pass_v1']
    else:abstentions.append('Baseline '+report['gate_decision']+'; no aggressive semantic edit permitted')
    recorded=(raw.get('clip_plan') or {}).get('retained_spans') or []
    if recorded and chosen==[[start,end]]:
        spans=[[p['source_start'],p['source_end']] for p in recorded]
        if spans!=chosen and spans and all(start<=a<b<=end for a,b in spans) and all(a[1]<=b[0] for a,b in zip(spans,spans[1:])):
            proposed_doc,r=guarded_variant(doc,spans,Path(asr),directory/'recorded_edit.json')
            protected=[u['source_s'] for u in doc['source_semantic_timeline']['role_anchor_units'] if u['role'] in {'proof','payoff','ending'}]
            if r['gate_decision']=='safe' and not _subtract(protected,spans):
                chosen=spans;report=r;base=proposed_doc;guard_path=directory/'recorded_edit.json'
    semantic_audit=[]
    if semantic_decision:
        from .retention_planner.semantic_continuity_guard_v1 import assess_cut
        from .retention_planner.semantic_continuity_guard_v1 import assess_duplicate_setup,tokens
        from .retention_planner.causal_setup_preservation_v1 import assess_causal_setup
        from .retention_planner.opening_self_containment_v1 import assess_opening
        proposed=copy.deepcopy(chosen);parent_spans=copy.deepcopy(chosen);accepted=[]
        known={u['unit_id']:u for u in semantic_decision['source_units']};decisions={d['unit_id']:d for d in semantic_decision['units']}
        protected={d['unit_id'] for d in semantic_decision['units'] if d['classification'] in {'required_core','required_context'} or d.get('depends_on')}
        protected.update(dep for d in semantic_decision['units'] for dep in d.get('depends_on',[]))
        protected.update(peer for d in semantic_decision['units'] for peer in d.get('surviving_unit_ids',[]))
        protected.add(semantic_decision['payoff_unit_id']);protected.add(semantic_decision['opening_unit_id'])
        required_source=[u for u in units if u['semantic_unit_id'] in set(refs['setup_context_unit_ids']+refs['payoff_reveal_unit_ids']) or u.get('primary_story_role') in {'proof','payoff','reveal','conclusion'}]
        protected.update(uid for uid,u in known.items() if any(u['source_s'][0]<s['end_ms']/1000 and s['start_ms']/1000<u['source_s'][1] for s in required_source))
        protected={uid for uid in protected if variants.covered(known[uid]['source_s'],parent_spans)}
        for uid,u in known.items():
            d=decisions.get(uid,{})
            if d.get('action')!='remove':continue
            audit={'unit_id':uid,'source_s':u['source_s'],'decision':'proposed','rejection_stage':None};semantic_audit.append(audit)
            if not variants.covered(u['source_s'],parent_spans):continue
            if uid in protected or d.get('classification') not in {'redundant','useful_optional'} or float(d.get('confidence',0))<.9 or d.get('depends_on') or not u['sentence_closed']:
                audit.update(decision='held',rejection_stage='proposal_eligibility');continue
            a,b=u['source_s'];left=safety.speech(segments,max(start,a-8),a);right=safety.speech(segments,b,min(end,b+8))
            evidence=u.get('source_story_evidence') or {}
            repetition=any(assess_duplicate_setup(u['text'],other['text'])['classification']=='redundant_setup' or (tokens(u['text'])==tokens(other['text']) and len(tokens(u['text']))>=4) for key,other in known.items() if key!=uid and decisions.get(key,{}).get('action')!='remove')
            from .retention_planner.causal_setup_preservation_v1 import EXPLICIT_CAUSE
            import re
            reaction=(evidence.get('role')=='reaction' and float(evidence.get('confidence') or 0)>=.9 and len(tokens(u['text']))<=8 and not re.search(r'\d|\b[A-Z][a-z]{2,}\b',u['text'][1:]) and not any(marker in u['text'].casefold() for marker in EXPLICIT_CAUSE))
            if d['classification']=='redundant' and not repetition and not reaction:
                audit.update(decision='held',rejection_stage='source_support_unverified');continue
            if evidence.get('role') in {'claim','proof','payoff','reveal','question'} and not repetition:
                audit.update(decision='held',rejection_stage='source_core_protected');continue
            guard=assess_cut(left,u['text'],right,safety.words_in(segments,a,b))
            causal=assess_causal_setup([{'source_s':[a,b],'text':u['text'],'words':safety.words_in(segments,a,b)}],right)
            is_causal=any(marker in u['text'].casefold() for marker in EXPLICIT_CAUSE)
            if guard['classification']!='safe' or is_causal or (a==start and not causal['automatic_removal_allowed']):
                audit.update(decision='rejected',rejection_stage='semantic_causal_safety',guard=guard,causal=causal);continue
            from .edit_integrity import assess_retained_support
            trial = _subtract(proposed, [[a,b]])
            integrity = assess_retained_support(raw, trial, segments, semantics)
            if not integrity['approved']:
                audit.update(decision='held', rejection_stage='source_support_check', source_support_check=integrity)
                continue
            audit.update(decision='source_guarded',guard=guard,causal=causal)
            proposed=trial;accepted.append({**d,'classification':'useful_optional' if reaction else d['classification'],'reason':'Cached reaction with no new entity, number or cause; continuity preserved' if reaction else d['reason'],'source_s':[a,b],'dependency_checks':{'antecedent':guard,'causal':causal,'source_story_evidence':evidence,'verified_repetition':repetition}})
        entry=known[semantic_decision['opening_unit_id']]['source_s'][0]
        # Dropping a lead-in also requires each removed unit to have been approved.
        leading=[u for u in known.values() if u['source_s'][1]<=entry and variants.covered(u['source_s'],parent_spans)]
        if entry>parent_spans[0][0] and leading and all(any(c['unit_id']==u['unit_id'] for c in accepted) for u in leading):
            proposed=_subtract(proposed,[[parent_spans[0][0],entry]])
        if proposed and proposed!=parent_spans:
            revised=copy.deepcopy(doc);p=revised['plans'][0]
            opening=next((u for u in known.values() if variants.covered(u['source_s'],[proposed[0]])),None)
            p['hook_candidate']={'source_s':opening['source_s'],'source_semantic_role':'source_hook'} if opening else {}
            revised['source_semantic_timeline']['role_anchor_units']=[{'source_s':known[uid]['source_s'],'role':'context' if decisions.get(uid,{}).get('classification')=='required_context' else 'proof'} for uid in sorted(protected)]
            p['context_passages']=[];p['proof_example_passages']=[];p['payoff_ending_passages']=[{'source_s':known[semantic_decision['payoff_unit_id']]['source_s'],'role':'payoff'}]
            try:
                proposed_doc,r=guarded_variant(revised,proposed,Path(asr),directory/'semantic_edit_decision.json')
                if r['gate_decision']=='safe' and all(any(a<=known[uid]['source_s'][0] and b>=known[uid]['source_s'][1] for a,b in proposed) for uid in protected):
                    chosen=proposed;report=r;base=proposed_doc;guard_path=directory/'semantic_edit_decision.json'
                else:abstentions.append('Semantic model proposal did not pass the packaged safety gate')
            except (ValueError,KeyError,TypeError) as e:abstentions.append(str(e))
        write(directory/'semantic_edit_decision.model.json',semantic_decision)
    removed=_subtract([[start,end]],chosen)
    removal_records=[]
    for a,b in removed:
        classification=next((c for c in ctx.get('compression_candidates',[]) if c.get('removable_source_s') and c['removable_source_s'][0]<=a+.05 and c['removable_source_s'][1]>=b-.05),{})
        modeled=[c for c in (accepted if semantic_decision else []) if a<=c['source_s'][0] and c['source_s'][1]<=b]
        removal_records.append({'type':'semantic','source_start_ms':round(a*1000),'source_end_ms':round(b*1000),'reason':'; '.join(c['reason'] for c in modeled) or classification.get('reason') or 'Existing source edit decision passed continuity/core-context validation','confidence':min((c['confidence'] for c in modeled),default=.9),'semantic_role':modeled[0]['classification'] if modeled else classification.get('classification','source_semantic'),'dependency_evidence':modeled or classification.get('depends_on',[]),'provenance':{'guards':'packaged_retention_planner_v1'}})
    retained=[{'start_ms':round(a*1000),'end_ms':round(b*1000)} for a,b in chosen]
    edited=copy.deepcopy(raw);edited.setdefault('clip_plan',{})['retained_spans']=[{'source_start':a,'source_end':b} for a,b in chosen]
    result={'schema_version':1,'candidate_id':cid,'raw_selected_candidate':raw,'edited_candidate':edited,'retained_spans':retained,'semantic_removals':removal_records,'micro_removals':[],'context_classifications':ctx.get('retained_units',[]),'safety_status':'safe' if report['gate_decision']=='safe' else 'baseline_'+report['gate_decision'],'abstentions':abstentions,'baseline_guard_report':baseline_report,'planned_guard_report':report,'guard_plan_path':str(guard_path),'approved_reference_guidance':list(hints),'provenance':{'method':'production_retention_edit_v1','source_only':True,'additional_llm_calls':1 if semantic_decision else 0,'reorder_execution':'not_supported_keep_source_order'},'planning_wall_ms':round((time.perf_counter()-started)*1000,3),'artifact_path':str(directory/'retention_edit_plan.json')}
    result['semantic_proposal_audit']=semantic_audit
    held = [a for a in semantic_audit if a.get('decision') in {'held','rejected'}]
    result['guard_summary'] = {'proposed':len(semantic_audit), 'held':len(held),
        'hold_rate':len(held)/len(semantic_audit) if semantic_audit else None,
        'source_support_held':sum(a.get('rejection_stage') == 'source_support_check' for a in held),
        'reasons':{k:sum(a.get('rejection_stage')==k for a in held) for k in sorted({a.get('rejection_stage') for a in held if a.get('rejection_stage')})}}
    write(result['artifact_path'],result);return result


def plan_candidate(candidate, **kwargs):
    from .editor_brain_v2 import plan_candidate as build_variants
    return build_variants(candidate, **kwargs)


class RetentionEditPlannerStage(Stage):
    name='retention_edit_planner';schema_version=4
    def artifacts_ok(self,ctx,data):return data.get('input_candidate_signature')==candidate_signature((ctx.prior.get('score') or {}).get('clips') or []) and data.get('input_evidence_signature')==evidence_signature(ctx,approved_hints())
    def run(self,ctx):
        prior=ctx.prior;clips=(prior.get('score') or {}).get('clips') or []
        if group_policy():
            clips=copy.deepcopy(clips)
            for clip in clips:clip.pop('editorial_thesis',None)
        hints=approved_hints()
        source=prior.get('source_analysis') or prior.get('clipping_evidence') or {}
        asr=ctx.job_dir/'diarize.json'
        if not asr.exists():asr=ctx.job_dir/'retention_source_asr.json';write(asr,{'stage':'diarize','data':prior['diarize']})
        semantic_decisions={};semantic_runtime=0;semantic_error=None;calls=[]
        settings=getattr(ctx,'settings',None)
        if settings and settings.llm_mode!='manual' and not group_policy():
            from .scoring.llm import make_client
            from .retention_semantic_decision import evaluate,reference_hints
            client=None;started=time.perf_counter()
            try:
                client=make_client(settings.llm_mode,gemini_model=settings.gemini_model,ollama_model=settings.ollama_model,ollama_base_url=settings.ollama_base_url,ollama_num_predict=2048,ollama_num_ctx=8192)
                for offset in range(0,len(clips),1):
                    ctx.emit(offset/max(1,len(clips)),'Planning source-only semantic cuts…')
                    call_started=time.perf_counter();cid=clips[offset].get('candidate_id')
                    guidance=reference_hints(hints,clips[offset],source_id=clips[offset].get('source_id'),job_id=ctx.job.id) if hints else []
                    call_error=None;attempts=[];validation={}
                    try:
                        response = evaluate(clips[offset:offset+1],prior['diarize']['segments'],client,guidance,source.get('story_semantics'),diagnostics=validation)
                        semantic_decisions.update(response)
                        attempts = validation.get('attempts', [])
                        call_error = validation.get('error')
                        if call_error: semantic_error = call_error
                    except Exception as e:
                        call_error=f'{type(e).__name__}: {e}';semantic_error=call_error;attempts=getattr(e,'attempts',[])
                    finally:calls.append({'candidate_id':cid,'decision_wall_ms':round((time.perf_counter()-call_started)*1000,3),'accepted_response':cid in semantic_decisions,'error':call_error,
                                          'attempts':attempts,'effective_generation':getattr(client, 'generation_metadata', lambda: {})()})
            except Exception as e:semantic_error=f'{type(e).__name__}: {e}'
            finally:
                semantic_runtime=time.perf_counter()-started
                if client is not None:client.unload()
        items=[]
        for i,clip in enumerate(clips):
            ctx.emit(i/max(1,len(clips)),f'Planning retained story {i+1}/{len(clips)}…')
            folder=ctx.job_dir/'retention_edits'/hashlib.sha256(str(clip.get('candidate_id') or i).encode()).hexdigest()[:16]
            from .retention_semantic_decision import reference_hints
            guidance=reference_hints(hints,clip,source_id=clip.get('source_id'),job_id=ctx.job.id) if hints else []
            item=plan_candidate(clip,segments=prior['diarize']['segments'],semantics=source.get('story_semantics') or {},source_id=ctx.job.id,media=prior['ingest']['media_path'],asr=asr,directory=folder,hints=guidance,semantic_decision=semantic_decisions.get(clip.get("candidate_id")))
            if group_policy() and settings and settings.llm_mode!='manual':
                try:
                    group_candidate=copy.deepcopy(clip);group_candidate.pop('editorial_thesis',None)
                    item=apply_group_experiment(item,group_candidate,prior['diarize']['segments'],source.get('story_semantics') or {},settings,asr)
                except Exception as exc:
                    item['group_experiment']={'error':f'{type(exc).__name__}: {exc}','abstained':True}
            call=next((c for c in calls if c['candidate_id']==clip.get('candidate_id')),None)
            item['timing']['semantic_analysis_ms']=call['decision_wall_ms'] if call else 0
            item['provenance'].update(semantic_model_calls=max(1,len(call.get('attempts',[]))) if call else 0,
                                      semantic_response_accepted=clip.get('candidate_id') in semantic_decisions)
            write(item['artifact_path'],item);items.append(item)
        result={'schema_version':2,'candidates':items,'input_candidate_signature':candidate_signature(clips),'input_evidence_signature':evidence_signature(ctx,hints),'approved_reference_guidance':hints,'semantic_planning_seconds':semantic_runtime,'semantic_planning_error':semantic_error,'semantic_decisions':calls}
        write(ctx.job_dir/'retention_semantic_decision_trace.json',{'seconds':semantic_runtime,'error':semantic_error,'accepted_candidate_ids':list(semantic_decisions),'decisions':calls,'provider':getattr(locals().get('client'),'backend',None)})
        write(ctx.job_dir/'retention_edit_plan.json',result);return result


class MicroSpeechCleanupStage(Stage):
    name='micro_speech_cleanup';schema_version=1
    def artifacts_ok(self,ctx,data):return data.get('input_candidate_signature')==candidate_signature((ctx.prior.get('retention_edit_planner') or {}).get('candidates') or []) and data.get('cleanup_enabled')==(((getattr(ctx,'generation_config',{}) or {}).get('user_overrides') or {}).get('remove_silences') is not False)
    def run(self,ctx):
        prior = ctx.prior
        items = copy.deepcopy(prior['retention_edit_planner']['candidates'])
        events = prior.get('events') or {}
        path = project_artifact(ctx.job_dir, events.get('curves_path'))
        curves = json.loads(path.read_bytes()) if path is not None else {}
        units=((prior.get('source_analysis') or prior.get('clipping_evidence') or {}).get('story_semantics') or {}).get('semantic_units') or []
        overrides = ((getattr(ctx, 'generation_config', {}) or {}).get('user_overrides') or {})
        enabled = overrides.get('remove_silences') is not False
        retention_mode = bool(overrides.get('retention_mode') or overrides.get('high_retention_pacing'))
        for i,item in enumerate(items):
            ctx.emit(i/max(1,len(items)),f'Checking word and pause joins {i+1}/{len(items)}…')
            result=cleanup(prior['diarize']['segments'],item['retained_spans'],rms=curves.get('rms') or [],grid_sec=curves.get('grid_sec') or .1,units=units,retention_pacing=retention_mode) if enabled else {'cuts':[],'kept_candidates':[],'policy':{'speech_cleanup':'disabled_by_existing_setting'}}
            item['micro_removals']=result['cuts'];item['micro_cleanup_audit']=result;write(item['artifact_path'],item)
        return {'candidates':items,'input_candidate_signature':candidate_signature(prior['retention_edit_planner']['candidates']),'cleanup_enabled':enabled}


class RetentionSafetyStage(Stage):
    name='safe_edit_execution';schema_version=4
    def artifacts_ok(self,ctx,data):return data.get('input_candidate_signature')==candidate_signature((ctx.prior.get('micro_speech_cleanup') or {}).get('candidates') or []) and data.get('clip_length_signature')==candidate_signature((ctx.generation_config or {}).get('clip_length'))
    def run(self,ctx):
        prior=ctx.prior;items=copy.deepcopy(prior['micro_speech_cleanup']['candidates']);outputs=[]
        for item in items:
            raw=item['raw_selected_candidate'];a,b=round(raw['start']*1000),round(raw['end']*1000)
            all_cuts=item['semantic_removals']+item['micro_removals'];decisions=[]
            for i,cut in enumerate(all_cuts):
                decisions.append({'decision_id':f"{item['candidate_id']}:cut{i}",'start_ms':cut['source_start_ms'],'end_ms':cut['source_end_ms'],'action':'remove','reason':'redundant_sentence' if cut['type']=='semantic' else 'repeated_phrase' if cut['reason'].startswith('repeated') else cut['reason'],'confidence':cut['confidence'],'cut_risk':'low','join_risk':{'audio_join_risk':'low','visual_jump_risk':'low'},'recommended_cut_window_ms':[cut['source_start_ms'],cut['source_end_ms']]})
            executable=build_execution_plan(semantic_compression={'semantic_compression_version':'semantic-compression-v1.1','candidates':[{'candidate_id':item['candidate_id'],'original_start_ms':a,'original_end_ms':b,'semantic_integrity_status':'preserved','decisions':decisions,'protected_ranges':[]}]},segments=prior['diarize']['segments'],policy=ExecutionPolicy(max_boundary_shift_ms=0,min_removal_ms=MIN_CUT_MS))
            final=executable['candidates'][0]
            valid=True;errors=[]
            kept=[[s['start_ms']/1000,s['end_ms']/1000] for s in final['final_retained_ranges']]
            from .edit_integrity import assess_retained_support
            semantics = (prior.get('source_analysis') or prior.get('clipping_evidence') or {}).get('story_semantics') or {}
            integrity = assess_retained_support(raw, kept, prior['diarize']['segments'], semantics)
            item['source_support_check'] = integrity
            if final['executed_removals'] and not integrity['approved']:
                valid = False
                errors.extend(issue['kind'] for issue in integrity['issues'])
            has_semantic_cuts = bool(item.get('semantic_removals'))
            if final['executed_removals'] and has_semantic_cuts:
                try:
                    base=json.loads(Path(item['guard_plan_path']).read_text());_,report=guarded_variant(base,kept,Path(base['generation_inputs']['source_asr']),Path(item['artifact_path']).parent/'final_safety.json')
                    valid=report['gate_decision']=='safe';item['final_guard_report']=report
                except (ValueError,KeyError,TypeError) as e:valid=False;errors.append(str(e))
            if item['safety_status']!='safe' and final['executed_removals'] and has_semantic_cuts:valid=False
            if final['executed_removals']:
                from .retention_planner.semantic_continuity_guard_v1 import tokens
                for left,right in zip(kept,kept[1:]):
                    l=tokens(safety.speech(prior['diarize']['segments'],*left));r=tokens(safety.speech(prior['diarize']['segments'],*right))
                    words=safety.words_in(prior['diarize']['segments'],*left)
                    sentence_end=bool(words and words[-1]['word'].endswith(('.','?','!')))
                    if l and r and l[-1]==r[0] and not sentence_end and not l[-1].isdigit():valid=False;errors.append('New join repeats a word; original story retained')
            if not valid:
                final.update(final_retained_ranges=[{'start_ms':a,'end_ms':b}],final_duration_ms=b-a,executed_removals=[],internal_cut_count=0,execution_status='safe_original_fallback',time_saved_ms=0)
                baseline=(item.get('baseline_guard_report') or {}).get('gate_decision')
                item['safety_status']='safe_original_fallback' if baseline=='safe' else 'original_fallback_baseline_'+str(baseline or 'unknown');item['abstentions'].extend(errors or ['Final guard did not approve edited joins; original story retained'])
            executed={r['decision_id']:r for r in final['executed_removals']}
            successful=[]
            for i,cut in enumerate(all_cuts):
                execution=executed.get(f"{item['candidate_id']}:cut{i}")
                if execution:
                    execution['audio_crossfade_ms']=20
                    execution['removal_type']=cut['type'];execution['removal_reason']=cut['reason'];successful.append(cut)
            minimum=(raw.get('duration_contract') or {}).get('min_duration_ms')
            clip_length=(ctx.generation_config or {}).get('clip_length') or ({'min_seconds':minimum/1000} if minimum is not None else None)
            checked=preserve_duration_contract({'candidates':[final]},clip_length)['candidates'][0]
            if not checked['executed_removals']:successful=[]
            item['retained_spans']=checked['final_retained_ranges']
            semantic=[c for c in successful if c['type']=='semantic'];micro=[c for c in successful if c['type']=='micro_speech_cleanup']
            item['executed_semantic_removals']=semantic;item['executed_micro_removals']=micro
            spans=[(s['start_ms']/1000,s['end_ms']/1000) for s in item['retained_spans']]
            item['edited_candidate']['clip_plan']['retained_spans']=[{'source_start':a,'source_end':b} for a,b in spans]
            item['audit']={'original_duration':(b-a)/1000,'final_duration':checked['final_duration_ms']/1000,'semantic_removed_duration':sum(c['source_end_ms']-c['source_start_ms'] for c in semantic)/1000,'micro_removed_duration':sum(c['source_end_ms']-c['source_start_ms'] for c in micro)/1000,'retained_span_count':len(spans),'semantic_cut_count':len(semantic),'micro_cut_count':len(micro),'safety_status':item['safety_status'],'execution_status':checked['execution_status']}
            # Use original bounds explicitly (span loop must not replace them).
            item['audit']['original_duration']=float(raw['end'])-float(raw['start'])
            item['transcripts']={'raw':safety.speech(prior['diarize']['segments'],raw['start'],raw['end']),'retained':' '.join(safety.speech(prior['diarize']['segments'],x,y) for x,y in spans),'removed':[{**c,'transcript':safety.speech(prior['diarize']['segments'],c['source_start_ms']/1000,c['source_end_ms']/1000)} for c in successful],'hook_before':safety.speech(prior['diarize']['segments'],raw['start'],min(raw['end'],raw['start']+4)),'hook_after':safety.speech(prior['diarize']['segments'],spans[0][0],min(spans[0][1],spans[0][0]+4))}
            write(item['artifact_path'],item);outputs.append(checked)
        result={'execution_version':'safe-edit-execution-v1','schema_version':2,'candidates':outputs,'candidate_count':len(outputs),'input_candidate_signature':candidate_signature(prior['micro_speech_cleanup']['candidates']),'clip_length_signature':candidate_signature((ctx.generation_config or {}).get('clip_length')),'retention_edit_plans':items,'provenance':{'method':'production_retention_edit_and_micro_safety_v1','llm_used':False}}
        write(ctx.job_dir/'retention_edit_plan.json',{**prior['retention_edit_planner'],'candidates':items});write(ctx.job_dir/'safe_edit_execution_v1.json',result);return result
