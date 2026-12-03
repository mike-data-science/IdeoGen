"""Frozen predictions + append-only human reviews; never executes Analyzer or CREATE."""
from collections import Counter,defaultdict
from copy import deepcopy
from datetime import datetime,timezone
import hashlib
import json
from statistics import median
from uuid import uuid4
from ..dataset_factory.calibration_contracts import MODALITIES,CAUSES,CalibrationBaseline,MultimodalObservationReviewV1,EditingProfileRecord


def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def asset(registry,ref):
    from ..dataset_factory.registry import sha256_file
    path=registry.root/'objects'/ref['sha256'][:2]/ref['sha256']
    if sha256_file(path)!=ref['sha256']:raise ValueError('Frozen artifact hash mismatch')
    return json.loads(path.read_bytes())


def predictions(result):
    groups={'Motion':result['motion']['observations']+result['timeline']['tracks'].get('scene',[]),
            'B-roll':result['broll']['observations'],'Caption/Text':result['text']['observations']+result['graphics']['observations'],
            'Music':result['audio']['music_regions'],'SFX':result['audio']['sfx_events'],
            'Layout':result['timeline']['tracks'].get('layout',[]),
            'Source/Edit operations':[r for r in result['operations']['operations'] if r['type'] in {'KEEP_SOURCE','REMOVE_SOURCE','MOVE_SOURCE'}]}
    output={}
    for modality,rows in groups.items():
        for row in rows:
            key=modality+':'+str(row.get('event_id') or row.get('id') or digest(row)[:20])
            output[key]={'observation_id':key,'modality':modality,'prediction':deepcopy(row),'prediction_sha256':digest(row),
                         'prediction_confidence':row.get('confidence'),'label':str(row.get('role') or row.get('type') or row.get('layout') or row.get('mode') or modality)}
    return sorted(output.values(),key=lambda r:(MODALITIES.index(r['modality']),r['prediction']['start_ms'],r['observation_id']))


def baseline_result(registry,baseline):
    result=asset(registry,baseline['artifacts']['result'])
    # Do not trust a mutable locator/index: check all frozen output hashes on every review open/write.
    for key in ('dna','timeline','operations'):
        if asset(registry,baseline['artifacts'][key])!=result[key]:raise ValueError('Frozen output disagrees with baseline result')
    return result


def latest_reviews(rows):
    result={}
    for row in rows:result[(row['baseline_id'],row['observation_id'])]=row
    return result


def fused_predictions(result,registry=None,version="v2"):
    if version in {'canonical','canonical_1_1'}:
        from ..reverse_edit.canonical_editing_timeline_v1 import reference_timeline,canonical_timeline,review_predictions
        if registry is not None:return review_predictions(reference_timeline(registry,result,calibrated=version=='canonical_1_1'))
        from ..reverse_edit.temporal_coherence_v2 import fuse
        return review_predictions(canonical_timeline(fuse(result),result=result))
    transforms=[]
    sha=result.get('provenance',{}).get('input_refs',{}).get('visual_grammar')
    if registry is not None and sha:
        transforms=asset(registry,{'sha256':sha}).get('transform_pairs',[])
    if version=='v1':
        from ..reverse_edit.temporal_fusion import review_predictions
        return review_predictions(result,transform_pairs=transforms)
    from ..reverse_edit.temporal_coherence_v2 import review_predictions
    from ..reverse_edit.visual_identity_v2 import load_context
    context=load_context(registry.root,result) if registry is not None else {}
    rows=review_predictions(result,transform_pairs=transforms,context=context)
    if version=='motion_sound' and registry is not None:
        from ..reverse_edit.motion_sound_v1 import load_stage,review_projection
        stage=load_stage(registry,result,visual_context_stage_key=context.get('stage_key'))
        if stage:return review_projection(rows,stage)
    return rows


def reviewable_predictions(result,registry=None):
    rows=predictions(result)+fused_predictions(result,registry,version="v1")+fused_predictions(result,registry)+fused_predictions(result,registry,version="motion_sound")+fused_predictions(result,registry,version="canonical")+fused_predictions(result,registry,version="canonical_1_1")
    unique={}
    for row in rows:
        previous=unique.get(row['observation_id'])
        if previous and previous['prediction_sha256']!=row['prediction_sha256']:raise ValueError('Observation identity changed')
        unique[row['observation_id']]=row
    return list(unique.values())


def validate_review(registry,row):
    baseline=next((r for r in registry.read('calibration_baselines') if r['baseline_id']==row['baseline_id']),None)
    if not baseline or row['reference_id']!=baseline['reference_id']:raise ValueError('Unknown frozen reference')
    observation=next((r for r in reviewable_predictions(baseline_result(registry,baseline),registry) if r['observation_id']==row['observation_id']),None)
    if observation is None or any(row[k]!=observation[k] for k in ('prediction','prediction_sha256','modality','prediction_confidence')):raise ValueError('Prediction changed or does not belong to frozen baseline')
    a,b=row.get('corrected_start_ms'),row.get('corrected_end_ms')
    if (a is None)!=(b is None):raise ValueError('Both corrected boundaries required')
    if a is not None and (type(a) is not int or type(b) is not int or not 0<=a<=b<=baseline['duration_ms']):raise ValueError('Corrected interval outside video')


def submit_review(registry,baseline,observation_id,*,human_verdict,reviewer,corrected_label=None,corrected_start_ms=None,corrected_end_ms=None,notes='',false_positive_cause=None):
    observation=next((r for r in reviewable_predictions(baseline_result(registry,baseline),registry) if r['observation_id']==observation_id),None)
    if observation is None:raise ValueError('Unknown frozen observation')
    row=MultimodalObservationReviewV1(review_id='observation_review_'+uuid4().hex,baseline_id=baseline['baseline_id'],reference_id=baseline['reference_id'],
        **{k:observation[k] for k in ('observation_id','modality','prediction','prediction_sha256','prediction_confidence')},human_verdict=human_verdict,
        reviewer=reviewer.strip(),reviewed_at=datetime.now(timezone.utc).isoformat(),corrected_label=corrected_label,
        corrected_start_ms=corrected_start_ms,corrected_end_ms=corrected_end_ms,notes=notes,false_positive_cause=false_positive_cause)
    registry.append('observation_reviews',row)
    return row.to_dict()


def validated_view(baseline,result,reviews,registry=None):
    latest=latest_reviews(reviews);confirmed=[];held=[];facts=[]
    observations=predictions(result)
    observations += [o for o in reviewable_predictions(result,registry) if o['observation_id'].startswith(('canonical_v1:','canonical_v1_1:','fused_v1:','fused_v2:','motion_event_v1:','sound_design_event_v1:','editorial_beat_v1:')) and (baseline['baseline_id'],o['observation_id']) in latest]
    disputed_source={(r.get('prediction',{}).get('type'),r.get('prediction',{}).get('start_ms'),r.get('prediction',{}).get('end_ms'),digest(r.get('prediction',{}).get('source_span'))) for r in latest.values()
        if r.get('baseline_id')==baseline['baseline_id'] and r.get('modality')=='Source/Edit operations' and r.get('human_verdict')!='CORRECT'}
    for observation in observations:
        review=latest.get((baseline['baseline_id'],observation['observation_id']))
        if review and review['prediction_sha256']!=observation['prediction_sha256']:raise ValueError('Review does not match immutable prediction')
        if review and review['human_verdict']=='CORRECT':confirmed.append({**observation,'review_id':review['review_id'],'basis':'HUMAN_CONFIRMED'})
        else:held.append({**observation,'review':review,'state':review['human_verdict'] if review else 'UNREVIEWED'})
        p=observation['prediction']
        # A rejected/disputed observation cannot return through the alignment-fact path.
        if (result['operations'].get('source_pair_verified') and observation['modality']=='Source/Edit operations'
            and p.get('verification_state')=='VERIFIED' and p.get('source_span') and (not review or review['human_verdict']=='CORRECT')
            and (p.get('type'),p.get('start_ms'),p.get('end_ms'),digest(p.get('source_span'))) not in disputed_source):
            facts.append({**observation,'basis':'HIGH_TRUST_BOUND_SOURCE_FACT'})
    return {'schema_version':'validated_reference_dna_view_v1','reference_id':baseline['reference_id'],'population':baseline['population'],
            'confirmed_observations':confirmed,'high_trust_source_facts':facts,'held_observations':held,
            'trust':deepcopy(result['dna'].get('trust',{})),'eligibility':deepcopy(result['dna'].get('eligibility',{})),
            'warning':'Observation confirmation is not whole-reference approval or professional provenance'}


def precision_report(reviews):
    rows=list(latest_reviews(reviews).values());output={};causes=Counter()
    def measure(group):
        counts=Counter(r['human_verdict'] for r in group);verifiable=sum(counts[k] for k in ('CORRECT','PARTIAL','INCORRECT'))
        return {'reviewed_predictions':len(group),'correct':counts['CORRECT'],'partial':counts['PARTIAL'],'wrong':counts['INCORRECT'],
                'unverifiable':counts['UNVERIFIABLE'],'verifiable':verifiable,'precision':counts['CORRECT']/verifiable if verifiable else None}
    for modality in MODALITIES:
        group=[r for r in rows if r['modality']==modality];buckets={}
        for name in ('HIGH','MEDIUM','LOW','UNKNOWN'):
            subset=[r for r in group if confidence_bucket(r['prediction_confidence'])==name];buckets[name]=measure(subset)
        output[modality]={**measure(group),'confidence_buckets':buckets,
            'recommendation':'INSUFFICIENT_EVIDENCE' if sum(b['verifiable'] for b in buckets.values())<20 else 'REVIEW_CALIBRATION; no automatic threshold change'}
    for row in rows:
        if row['human_verdict']=='INCORRECT':causes[row.get('false_positive_cause') or 'other']+=1
    return {'schema_version':'multimodal_precision_report_v1','modalities':output,'history_record_count':len(reviews),'latest_judgment_count':len(rows),
            'precision_definition':'CORRECT / (CORRECT + PARTIAL + INCORRECT); UNVERIFIABLE excluded',
            'recall_available':False,'recall_reason':'No exhaustive negative/event ground truth'}, {'schema_version':'multimodal_false_positive_analysis_v1','causes':dict(causes),
            'wrong_predictions':[{'reference_id':r['reference_id'],'observation_id':r['observation_id'],'cause':r.get('false_positive_cause') or 'other','notes':r['notes']} for r in rows if r['human_verdict']=='INCORRECT']}


def confidence_bucket(value):return 'UNKNOWN' if value is None else 'HIGH' if value>=.85 else 'MEDIUM' if value>=.6 else 'LOW'


def pattern_status(sample,support,contradictions):
    if sample<3:return 'STORY_SPECIFIC' if sample==1 and support else 'INSUFFICIENT_EVIDENCE'
    if support>=2 and contradictions>=2:return 'CONTRADICTED'
    if sample>=5 and support/sample>=.9 and not contradictions:return 'CONSISTENT_PATTERN'
    if support>=3 and support/sample>=.6:return 'COMMON_PATTERN'
    return 'CONTEXTUAL_PATTERN' if support>=2 else 'INSUFFICIENT_EVIDENCE'


def profile(population,baselines,results,reviews,registry=None):
    selected=[b for b in baselines if b['population']==population];views=[validated_view(b,results[b['baseline_id']],reviews,registry) for b in selected]
    fields=defaultdict(lambda:defaultdict(set));observations=0;reviewed=set();confirmed_refs=set()
    for baseline,view in zip(selected,views):
        ref=baseline['reference_id'];observations+=len(view['confirmed_observations'])
        if any(r['review'] for r in view['held_observations']) or view['confirmed_observations']:reviewed.add(ref)
        if view['confirmed_observations']:confirmed_refs.add(ref)
        for observation in view['confirmed_observations']:
            p=observation['prediction'];mod=observation['modality']
            if mod=='Caption/Text':
                if p.get('role') in {'CAPTIONS','CAPTION'}:
                    for key in ('zone','line_count','behavior','active_word_highlighting'):
                        if p.get(key) is not None and str(p[key]).upper() not in {'UNKNOWN','NONE'}:fields['CAPTIONS.'+key][ref].add(str(p[key]))
                elif p.get('role')=='HEADLINE':fields['HOOK.headline_presence'][ref].add('present')
            elif mod=='Layout':
                if p.get('layout')!='unknown':fields['LAYOUT.family'][ref].add(p['layout'])
            elif mod in {'Motion','B-roll','SFX'}:
                key={'Motion':'MOTION.event','B-roll':'BROLL.mode','SFX':'AUDIO.sfx_type'}[mod];value=p.get('mode') if mod=='B-roll' else p.get('type')
                if value and value!='UNKNOWN':fields[key][ref].add(value)
            elif mod=='Music':fields['AUDIO.music_presence'][ref].add('observed')
        facts={r['observation_id']:r for r in view['high_trust_source_facts']+view['confirmed_observations'] if r['modality']=='Source/Edit operations'}
        for observation in facts.values():fields['SOURCE_EDIT.operation'][ref].add(observation['prediction']['type'])
    rules=[]
    for field,values in sorted(fields.items()):
        for value in sorted({v for group in values.values() for v in group}):
            support=sorted(ref for ref,group in values.items() if value in group);contradictions=sorted(ref for ref,group in values.items() if value not in group)
            n=len(values);status=pattern_status(n,len(support),len(contradictions))
            rules.append({'field':field,'value':value,'classification':status,'sample_count':n,'support_count':len(support),'contradiction_count':len(contradictions),
                'confidence':'HIGH' if status=='CONSISTENT_PATTERN' else 'MEDIUM' if status=='COMMON_PATTERN' else 'LOW',
                'reference_ids':support,'contradiction_reference_ids':contradictions,'basis':'Confirmed observations / explicitly verified source facts; no inference from missing labels'})
    sections={section:[r for r in rules if r['field'].startswith(section+'.')] for section in ('HOOK','PACING','CAPTIONS','MOTION','BROLL','LAYOUT','AUDIO','SOURCE_EDIT')}
    latest=latest_reviews(reviews)
    # Cadence/rates require a fully verified modality inventory, not a few clicked positive events.
    metrics=[]
    for mod,field in [('Motion','motion_events_per_10s'),('B-roll','broll_time_ratio'),('Caption/Text','caption_changes_per_10s'),('SFX','sfx_events_per_10s')]:
        qualified=[]
        for b in selected:
            obs=[o for o in predictions(results[b['baseline_id']]) if o['modality']==mod]
            if obs and all((latest.get((b['baseline_id'],o['observation_id'])) or {}).get('human_verdict')=='CORRECT' for o in obs):
                value=results[b['baseline_id']]['attention'].get(field)
                if value is not None:qualified.append((b['reference_id'],value))
        metrics.append({'field':field,'value':median(v for _,v in qualified) if len(qualified)>=3 else None,'sample_count':len(qualified),
            'classification':'COMMON_PATTERN' if len(qualified)>=3 else 'INSUFFICIENT_EVIDENCE','reference_ids':[ref for ref,_ in qualified],
            'warning':'Full positive prediction inventory reviewed; missed events/recall remain unmeasured'})
    durations=[b['duration_ms']/1000 for b in selected if b['reference_id'] in confirmed_refs]
    return {'schema_version':'doublecoverage_editing_profile_v1' if population=='DoubleCoverage' else 'editing_profile_v1','population':population,
            'status':'VALIDATED_PATTERNS' if any(r['classification'] in {'COMMON_PATTERN','CONSISTENT_PATTERN'} for r in rules) else 'INSUFFICIENT_EVIDENCE',
            'reference_count':len(selected),'references_reviewed':len(reviewed),'validated_observations':observations,
            'rules':rules,'sections':sections,'qualified_metrics':metrics,'median_reviewed_clip_duration_s':median(durations) if durations else None,
            'unknown_fields':['opening type/duration','payoff preservation','verified absence of effects','unreviewed emphasis','source-relative music additions'],
            'scope':'This frozen sample only; no universal creator rule or CREATE activation'}


def instructions(prof):
    items=[]
    for rule in prof['rules']:
        supported=rule['classification'] in {'CONSISTENT_PATTERN','COMMON_PATTERN'}
        items.append({'field':rule['field'],'value':rule['value'] if supported else None,
            'kind':'PREFERENCE' if supported and not rule['field'].startswith('SOURCE_EDIT') else 'UNKNOWN',
            'confidence':rule['confidence'] if supported else 'UNKNOWN','reference_ids':rule['reference_ids'],
            'sample_count':rule['sample_count'],'classification':rule['classification']})
    return {'schema_version':'editing_profile_instruction_v1','population':prof['population'],'instructions':items,
            'allowed_kinds':['HARD_FACT','PREFERENCE','OPTIONAL_STYLE','UNKNOWN'],'execution_enabled':False,
            'warning':'No renderer commands. Descriptive source facts do not imply KEEP/REMOVE policy.'}


def reconstruction(baseline,result,reviews,registry=None):
    view=validated_view(baseline,result,reviews,registry);confirmed=view['confirmed_observations'];facts=view['high_trust_source_facts'];operations=result['operations']['operations']
    def status(modality,available=False):
        if any(r['modality']==modality for r in confirmed):return 'PARTIAL' # appearance does not prove source-relative addition
        if any(r['modality']==modality and r['state']=='INCORRECT' for r in view['held_observations']):return 'INCORRECT'
        return 'PARTIAL' if available else 'UNKNOWN'
    def source_status(kind,confirmed_state):
        wrong=any(r['modality']=='Source/Edit operations' and r['state']=='INCORRECT' and r['prediction']['type']==kind for r in view['held_observations'])
        if wrong:return 'PARTIAL' if confirmed_state else 'INCORRECT'
        if confirmed_state:return 'EXPLAINED'
        return 'PARTIAL' if any(r['type']==kind for r in operations) else 'UNKNOWN'
    return {'reference_id':baseline['reference_id'],'population':baseline['population'],'source_pair_verified':result['operations'].get('source_pair_verified',False),
        'dimensions':{'source_selection':source_status('KEEP_SOURCE',any(r['prediction']['type']=='KEEP_SOURCE' for r in confirmed)),
        'removed_source_spans':source_status('REMOVE_SOURCE',any(r['prediction']['type']=='REMOVE_SOURCE' for r in facts+confirmed)),
        'opening':'PARTIAL' if result['dna'].get('source_alignment',{}).get('opening_source_position_ms') is not None else 'UNKNOWN',
        'caption_additions':status('Caption/Text'),'motion':status('Motion'),'broll':status('B-roll'),'music':status('Music'),'sfx':status('SFX'),'layout':status('Layout')},
        'basis':'Verified cached source facts separated from human validation; unreviewed detector output is not an explanation'}


def report(registry):
    baselines=registry.read('calibration_baselines');reviews=registry.read('observation_reviews');results={b['baseline_id']:baseline_result(registry,b) for b in baselines}
    populations=sorted({b['population'] for b in baselines});profiles=[profile(p,baselines,results,reviews,registry) for p in populations]
    precision,falsepositives=precision_report(reviews)
    cross=[]
    fields=defaultdict(list)
    for prof in profiles:
        for rule in prof['rules']:fields[(rule['field'],rule['value'])].append((prof['population'],rule))
    for (field,value),rows in sorted(fields.items()):
        supported=[(p,r) for p,r in rows if r['classification'] in {'COMMON_PATTERN','CONSISTENT_PATTERN'}]
        cross.append({'field':field,'value':value,'classification':'SUPPORTED_ACROSS_DATASETS' if len(supported)>=2 else 'STORY_SPECIFIC' if len(rows)==1 else 'UNKNOWN',
                      'populations':[p for p,_ in rows],'reference_ids':sorted({ref for _,r in rows for ref in r['reference_ids']}),'universal_rule':False})
    return {'schema_version':'analyzer_human_calibration_report_v1','precision':precision,'false_positive_analysis':falsepositives,'profiles':profiles,
        'review_snapshot_ids':sorted(r['review_id'] for r in latest_reviews(reviews).values()),
        'cross_reference_patterns':{'schema_version':'cross_reference_patterns_v1','patterns':cross,'population_separation':True},
        'instructions':[instructions(p) for p in profiles],
        'professional_reconstruction_scorecard':{'cases':[reconstruction(b,results[b['baseline_id']],reviews,registry) for b in baselines if results[b['baseline_id']]['operations'].get('source_pair_verified')]},
        'queue':[{'baseline_id':b['baseline_id'],'reference_id':b['reference_id'],'population':b['population'],'title':b['title'],'duration_ms':b['duration_ms'],
                  'collection_id':b['collection_id'],'item_id':b['item_id'],'prediction_counts':dict(Counter(r['modality'] for r in predictions(results[b['baseline_id']])))} for b in baselines]}


def persist_profiles(registry,profiles,review_ids=None):
    from ..video_intelligence.automated.assets import Assets
    reviews=registry.read('observation_reviews');baselines=registry.read('calibration_baselines');existing={r['profile_id'] for r in registry.read('editing_profiles')}
    if review_ids is not None:reviews=[r for r in reviews if r['review_id'] in set(review_ids)]
    for prof in profiles:
        ids=[b['baseline_id'] for b in baselines if b['population']==prof['population']]
        review_ids=sorted(r['review_id'] for r in latest_reviews(reviews).values() if r['baseline_id'] in ids)
        key='editing_profile_'+digest({'profile':prof,'review_ids':review_ids,'baseline_ids':ids})[:24]
        if key in existing:continue
        ref=Assets(registry).json(prof,'editing_profile_v1')
        row=EditingProfileRecord(key,prof['population'],ref,review_ids,ids)
        try:registry.append('editing_profiles',row)
        except ValueError:
            if key not in {r['profile_id'] for r in registry.read('editing_profiles')}:raise
