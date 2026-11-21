"""Read-only evaluation of frozen human truth against PRE-REVIEW saved predictions.

No detector/media/model imports. Machine reconstruction cannot receive review rows.
"""
import argparse
import copy
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import statistics

PRIMARY = 'C_prior_orb_ransac'
SOURCE = {'EXACT_SOURCE', 'TRANSFORMED_SOURCE'}
MACHINE_SOURCE = SOURCE | {'PROBABLE_SOURCE'}
INSERTED = {'INSERTED', 'INSERTED_VISUAL'}
UNKNOWN = 'UNKNOWN'
ROOT = Path(__file__).resolve().parents[3]
DEFAULT = ROOT / 'artifacts/regional_visual_provenance_v2'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def unique_by(rows, key):
    result = {}
    for row in rows:
        if row[key] in result:
            raise ValueError(f'Duplicate {key}: {row[key]}')
        result[row[key]] = row
    return result


def save(path, value):
    raw = (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f'Frozen output differs; use a new output namespace: {path}')
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream: stream.write(raw)
        path.chmod(0o444)


def verify_snapshot(output):
    output = Path(output)
    manifest = json.loads((output / 'human_ground_truth_manifest.json').read_text())
    if sha(output / 'human_ground_truth_v1.json') != manifest['snapshot_sha256']:
        raise ValueError('Human snapshot hash mismatch')
    for source in manifest['source_files']:
        path = (output / source['snapshot']).resolve()
        if not path.is_relative_to(output.resolve()) or sha(path) != source['sha256']:
            raise ValueError('Frozen source hash mismatch')
    truth = json.loads((output / 'human_ground_truth_v1.json').read_text())
    by_id = unique_by(truth['records'], 'item_id')
    candidates = json.loads((output / 'frozen_sources/ground_truth_manifest.json').read_text())
    if len(by_id) != manifest['item_count'] or set(by_id) != {i['item_id'] for i in candidates['items']}:
        raise ValueError('Human snapshot has missing or unexpected items')
    from .store import ReviewStore
    ledger = ReviewStore(output / 'frozen_sources').rows()
    latest = {(r['item_id'],r['reviewer']['id']):r for r in ledger}
    for record in truth['records']:
        raw = record['raw_final_review']
        if latest.get((record['item_id'],raw['reviewer']['id'])) != raw or not raw['completed']:
            raise ValueError('Snapshot row is not the completed latest raw decision')
        final = raw['assisted_review'] if raw['machine_evidence_revealed'] else raw['blind_review']
        fields = {'provenance':'pixel_provenance','provenance_confidence':'provenance_confidence'}
        normalized = record['normalized']
        if (any(normalized[target] != final[source] for target,source in fields.items())
            or normalized['composition'] != final['composition']['value']
            or normalized['composition_already_in_original'] != final['composition']['source_native']
            or normalized['source_time_result'] != final['candidate_source_time_result']
            or normalized['notes'] != final['notes'] or normalized['target'] != final['target']):
            raise ValueError('Normalized view changed raw labels')
    return truth


def machine_contexts(items, output):
    """Pin only pre-review E1 hashes, never latest mutable Analyzer state."""
    cached = output / 'frozen_sources/machine_contexts.json'
    metadata = output / 'machine_context_manifest.json'
    if cached.exists() and metadata.exists():
        if sha(cached) != json.loads(metadata.read_text())['context_sha256']:
            raise ValueError('Frozen machine context hash mismatch')
        return json.loads(cached.read_text())
    contexts, refs = {}, {}
    for item in items:
        asset = item['edited_media_id']
        if asset in contexts: continue
        ref = item['input_manifest']; path = Path(ref['path'])
        if sha(path) != ref['sha256']:
            raise ValueError('Pinned E1 manifest hash changed')
        manifest = json.loads(path.read_text())
        refs[str(path)] = {'path': str(path), 'sha256': ref['sha256']}
        if manifest['run_identity']['asset_id'] != asset:
            contexts[asset] = {'uncertainty': ['Borrowed media input manifest is not this edited asset; no canonical/alignment projection.']}
            continue
        context = {}
        for artifact in manifest['artifact_records']:
            kind = artifact['artifact_type']
            if kind not in {'canonical_editing_timeline_v1', 'frozen_source_match', 'frozen_reverse_alignment'} or not artifact.get('path'):
                continue
            p = Path(artifact['path'])
            if not p.is_file() or not artifact.get('sha256'):
                continue
            if sha(p) != artifact['sha256']:
                raise ValueError('Pinned machine context hash changed: ' + str(p))
            data = json.loads(p.read_text())
            context[kind] = data
            refs[str(p)] = {'path': str(p), 'sha256': artifact['sha256'], 'artifact_type': kind}
        contexts[asset] = context
    save(output / 'frozen_sources/machine_contexts.json', contexts)
    save(output / 'machine_context_manifest.json', {'source_files': list(refs.values()), 'context_sha256': sha(output / 'frozen_sources/machine_contexts.json'),
         'policy': 'Only E1 artifact hashes pinned before current human labels; canonical v1.1 context may reflect earlier human calibration.'})
    return contexts


def reconstruct_machine(items, results, contexts):
    """Pure saved-data projection: no label arguments, filesystem access or inference."""
    if any({'human', 'ground_truth', 'labels', 'blind_review', 'assisted_review', 'raw_final_review', 'normalized'} & set(i) for i in items):
        raise ValueError('Human label fields forbidden in machine reconstruction')
    methods = {}
    for method, events in results['events'].items():
        index = unique_by(events, 'query_id'); methods[method] = {}
        for item in items:
            event = index.get(item.get('e2_query_id'))
            if event and (event['edited_media_id'] != item['edited_media_id'] or event['edited_timestamp_ms'] != item['edited_timestamp_ms'] or event['region'] != item['region']):
                raise ValueError('Saved prediction target mismatch')
            t = item['edited_timestamp_ms']; context = contexts.get(item['edited_media_id'], {})
            layout = [s for s in context.get('canonical_editing_timeline_v1', {}).get('layout_track', []) if s['start_ms'] <= t < s['end_ms']]
            labels = {s['layout_state'] for s in layout}
            raw_layout = next(iter(labels)) if len(labels) == 1 else None
            composition = {'FULL_FRAME':'FULL_FRAME', 'TOP_BOTTOM_SPLIT':'SPLIT_SCREEN', 'LEFT_RIGHT_SPLIT':'SPLIT_SCREEN', 'PICTURE_IN_PICTURE':'PICTURE_IN_PICTURE', 'UNKNOWN_LAYOUT':'UNKNOWN'}.get(raw_layout)
            alignment = [a for a in context.get('frozen_reverse_alignment', {}).get('alignment', []) if a['final_start_ms'] <= t < a['final_end_ms']]
            classification = event['provenance']['classification'] if event else None
            match = context.get('frozen_source_match', {})
            summaries = [s for s in results.get('frame_summaries', {}).get(method, []) if s['reference_id'] == item['edited_media_id'] and s['timestamp_ms'] == t]
            methods[method][item['item_id']] = {
                'state': 'RECORDED' if event else 'NOT_RECORDED', 'method':method,
                'provenance_prediction': classification,
                'provenance_confidence': event['provenance'].get('confidence') if event else None,
                'abstained': classification == UNKNOWN if event else None,
                'composition_prediction': composition, 'composition_raw_layout':raw_layout,
                'composition_state':'DERIVED_PRE_E3_CONTEXT' if layout else 'NOT_RECORDED',
                'composition_caveat':'Canonical v1.1 may include older human constraints; not fresh independent layout inference.',
                'composition_source_native_prediction':None,
                'source_candidate': event['candidate_source'] if event else None,
                'source_timestamp': event['candidate_source']['source_timestamp_ms'] if event else None,
                'source_identity_hash': item.get('source_media_hash'),
                'source_match_context': {'status':match.get('status'), 'identity_state':match.get('identity_state'), 'confidence':match.get('confidence'), 'confidence_basis':match.get('confidence_basis')},
                'source_alignment_confidence':[a.get('confidence') for a in alignment],
                'audio_or_asr_evidence':alignment,
                'source_prior_ms':item.get('machine', {}).get('prior_ms'),
                'review_candidate_ms':item.get('machine', {}).get('candidate_ms'),
                'visual_match_evidence':event.get('verification') if event else None,
                'retrieval_diagnostics':event.get('diagnostics') if event else None,
                'legacy_frame_summary':summaries,
                'legacy_summary_warning':'SOURCE_NATIVE_LAYOUT inferred from matched panels is not valid proof that composition existed in source.',
                'runtime':event.get('runtime') if event else None,
                'temporal_context':event.get('temporal_context') if event else None,
                'evidence_refs':event.get('evidence_refs', []) if event else [],
                'uncertainty':event.get('uncertainty', []) if event else ['No saved E2 prediction for this target; not a classifier abstention.']}
    return methods


def ratio(numerator, denominator):
    return {'numerator':numerator, 'denominator':denominator, 'value':numerator / denominator if denominator else None}


def metric(rows, dimension):
    field = {'provenance':'provenance_prediction','composition':'composition_prediction','composition_already_in_original':'composition_source_native_prediction'}[dimension]
    def available(r): return r['machine'].get(field) is not None and (dimension != 'provenance' or r['machine']['state'] == 'RECORDED')
    pairs = [(r['human'][dimension], r['machine'][field], r) for r in rows if available(r)]
    known = [(h,p,r) for h,p,r in pairs if h != UNKNOWN]
    labels = sorted({h for h,_,_ in pairs} | {p for _,p,_ in pairs})
    confusion = {h:{p:sum(a==h and b==p for a,b,_ in pairs) for p in labels} for h in labels}
    classes = {}
    for label in sorted({h for h,_,_ in known} | {p for _,p,_ in known} - {UNKNOWN}):
        tp = sum(h==p==label for h,p,_ in known)
        predicted = sum(p==label for _,p,_ in known); support = sum(h==label for h,_,_ in known)
        precision, recall = ratio(tp,predicted), ratio(tp,support)
        classes[label] = {'support':support,'precision':precision,'recall':recall,
                         'f1':2*tp/(predicted+support) if predicted+support else None}
    output = {'total_items':len(rows),'available_predictions':len(pairs),'missing_predictions':len(rows)-len(pairs),
              'prediction_coverage':ratio(len(pairs),len(rows)),
              'strict_agreement_including_unknown':ratio(sum(h==p for h,p,_ in pairs),len(pairs)),
              'known_truth_agreement':ratio(sum(h==p for h,p,_ in known),len(known)),
              'abstention_rate':ratio(sum(p==UNKNOWN for _,p,_ in pairs),len(pairs)),
              'confusion_matrix':confusion,'per_class':classes,'human_unknown_count':sum(r['human'][dimension]==UNKNOWN for r in rows),
              'macro_f1':None,'macro_note':'Not reported: rare classes, repeated frames/panels and few source families; descriptive counts are not independent accuracy trials.'}
    if dimension == 'provenance':
        binary = [(h,p,r) for h,p,r in known if h in SOURCE | {'INSERTED'}]
        tp = sum(h in SOURCE and p in MACHINE_SOURCE for h,p,_ in binary)
        fp = sum(h=='INSERTED' and p in MACHINE_SOURCE for h,p,_ in binary)
        positives = sum(h in SOURCE for h,_,_ in binary); negatives = sum(h=='INSERTED' for h,_,_ in binary)
        output['source_correspondence'] = {'precision':ratio(tp,tp+fp),'recall':ratio(tp,positives),'false_source_attribution_rate':ratio(fp,negatives),
            'inserted_precision':ratio(sum(h=='INSERTED' and p in INSERTED for h,p,_ in binary),sum(p in INSERTED for _,p,_ in binary)),
            'source_claims':tp+fp,'note':'Diagnostic coarse source-vs-insert counts; PROBABLE_SOURCE is tentative, not geometric proof. Mixed/UNKNOWN human truth excluded.'}
        confident = [(h,p,r) for h,p,r in known if isinstance(r['machine'].get('provenance_confidence'),(float,int)) and r['machine']['provenance_confidence']>=.8 and p!=UNKNOWN]
        output['safety'] = {
            'false_source_attribution':fp,
            'source_overclaim_on_mixed_target':sum(h=='MIXED_SOURCE_AND_INSERT' and p in MACHINE_SOURCE for h,p,_ in known),
            'safe_abstention':sum(p==UNKNOWN and h in {'UNKNOWN','INSERTED','MIXED_SOURCE_AND_INSERT'} for h,p,_ in pairs),
            'safe_abstention_note':'Avoided unsupported source claim; does not count as a correct inserted/mixed classification.',
            'source_label_abstention':sum(h in SOURCE and p==UNKNOWN for h,p,_ in known),
            'unnecessary_abstention_proxy_high_confidence_source':sum(h in SOURCE and p==UNKNOWN and r['human']['confidence']=='HIGH' for h,p,r in known),
            'proxy_note':'Resolvable according to human truth; does not prove current sampled evidence is sufficient.',
            'unverifiable_prediction':sum(h==UNKNOWN and p!=UNKNOWN for h,p,_ in pairs),
            'human_low_confidence_count':sum(r['human']['confidence']=='LOW' for r in rows),
            'correct_confident_prediction':sum(h==p for h,p,_ in confident),'wrong_confident_prediction':sum(h!=p for h,p,_ in confident),
            'confidence_note':'Missing confidence is not low confidence; wrong/correct non-UNKNOWN decisions are also visible in confusion matrix.'}
    return output


def all_metrics(rows):
    return {dim:metric(rows,dim) for dim in ['provenance','composition','composition_already_in_original']}


def group_metrics(rows, key):
    grouped = defaultdict(list)
    for row in rows: grouped[str(key(row))].append(row)
    return {name:all_metrics(values) for name,values in sorted(grouped.items())}


def calibration(rows):
    available = [r for r in rows if r['machine']['state']=='RECORDED']
    values = [(r,r['machine'].get('provenance_confidence')) for r in available]
    numeric = [(r,float(v)) for r,v in values if type(v) in (float,int) and 0<=v<=1]
    buckets = []
    for low,high in [(0,.5),(.5,.6),(.6,.7),(.7,.8),(.8,.9),(.9,1.0)]:
        selected = [r for r,v in numeric if low<=v and (v<high or high==1 and v==1)]
        known = [r for r in selected if r['human']['provenance']!=UNKNOWN]
        buckets.append({'low':low,'high':high,'count':len(selected),
            'agreement':ratio(sum(r['human']['provenance']==r['machine']['provenance_prediction'] for r in known),len(known)),
            'abstentions':sum(r['machine']['provenance_prediction']==UNKNOWN for r in selected),
            'false_source_attributions':sum(r['human']['provenance']=='INSERTED' and r['machine']['provenance_prediction'] in MACHINE_SOURCE for r in selected)})
    return {'calibration_status':'DESCRIPTIVE_ONLY' if numeric else 'NOT_MEASURABLE','buckets':buckets,'missing_probability_count':len(available)-len(numeric),
            'note':'Retrieval scores, inlier ratios and source-alignment coverage are not provenance probabilities; never substitute them.'}


def timing(rows):
    comparable = []; topk = []; verified = []
    for r in rows:
        h,m = r['human'],r['machine'];t = h['source_timestamp']
        target = t.get('candidate_ms') if t.get('correct')=='YES' else t.get('corrected_ms') if t.get('correct')=='NO' else None
        if target is None or m['state']!='RECORDED': continue
        if m.get('source_timestamp') is not None:
            error = abs(m['source_timestamp']-target); comparable.append(error)
            if m['provenance_prediction'] in SOURCE: verified.append(error)
        candidates = (m.get('retrieval_diagnostics') or {}).get('retrieval_top_k',[])
        if candidates: topk.append(min(abs(c['source_timestamp_ms']-target) for c in candidates))
    return {'human_time_results':dict(Counter(r['human']['source_time_correct'] for r in rows)),
            'recorded_top1_count':len(comparable),'top1_mae_ms':statistics.mean(comparable) if comparable else None,
            'top1_within_500ms':ratio(sum(e<=500 for e in comparable),len(comparable)),
            'recorded_topk_count':len(topk),'topk_within_500ms':ratio(sum(e<=500 for e in topk),len(topk)),
            'accepted_source_count':len(verified),'accepted_source_mae_ms':statistics.mean(verified) if verified else None,
            'independence':'Human-verified machine candidate time, not blind independent source localization. 500ms is evaluation tolerance only.',
            'interval_boundary_error':None,'boundary_note':'No reviewed interval boundaries; sparse samples cannot measure temporal boundary accuracy.'}


def frame_audit(rows):
    grouped = defaultdict(list)
    for row in rows: grouped[(row['asset'],row['timestamp_ms'])].append(row)
    conflicts = []; frames = []
    for (asset,t),values in grouped.items():
        if len({r['human']['composition'] for r in values})>1 or len({r['human']['composition_already_in_original'] for r in values})>1:
            conflicts.append({'asset':asset,'timestamp_ms':t,'item_ids':[r['item_id'] for r in values],
                'answers':[{'item_id':r['item_id'],'composition':r['human']['composition'],'source_native':r['human']['composition_already_in_original']} for r in values]})
        if len({r['human']['composition'] for r in values})==1: frames.append(values[0])
    return {'unique_edited_moments':len(grouped),'composition_or_native_conflicts':conflicts,'deduplicated_composition_metrics':metric(frames,'composition'),
            'note':'Composition has full-frame scope, even on a top/bottom target. Conflicts are flagged, never silently adjudicated.'}


def system_lab_projection(rows):
    return {'schema_version':'regional_provenance_benchmark_lab_v1','read_only':True,'inference_allowed':False,
            'evidence_chain':['saved retrieval','saved regional/geometric verification','independent canonical composition context','saved provenance decision'],
            'items':rows,'frame_policy':'Pinned query/neighbor hashes only. Source candidate image is UNKNOWN unless already frozen; no on-demand decoding.'}



def failure_analysis(rows):
    clusters = []
    def add(key, selected, cause, improvement, risk, method=PRIMARY):
        clusters.append({'id':key,'count':len(selected),'item_ids':[r['item_id'] for r in selected],
            'examples':[{'item_id':r['item_id'],'human':r['human'],'machine':r['machine_methods'].get(method,r['machine'])} for r in selected[:3]],
            'method':method,'root_cause':cause,'lowest_cost_improvement':improvement,'false_positive_risk':risk})
    saved = [r for r in rows if r['machine']['state']=='RECORDED']
    missed = [r for r in saved if r['human']['provenance'] in SOURCE and r['machine']['abstained']]
    add('no_saved_prediction', [r for r in rows if r['machine']['state']!='RECORDED'],
        'E3 added targets beyond the 40 E2 queries; no prediction exists.', 'Later execute a frozen candidate-blind baseline on the additional targets.', 'Keep missing separate from UNKNOWN; never synthesize predictions.')
    add('source_abstention_empty_candidate_set',[r for r in missed if not (r['machine']['retrieval_diagnostics'] or {}).get('candidate_count')],
        'Prior-only candidate selection returns [] when the source-time prior is missing, even if the source index exists.',
        'Benchmark bounded no-prior fallback using existing candidates, with unchanged verification.', 'Tentative no-prior ORB already creates false source claims; never accept fallback retrieval alone.')
    add('source_abstention_features_or_geometry',[r for r in missed if (r['machine']['visual_match_evidence'] or {}).get('reason')=='insufficient_features_or_geometry'],
        'The shared ORB matcher returns None for several feature-count, fit or spatial-spread failures; saved evidence does not identify which internal check failed.',
        'Separate rejection reasons; benchmark crop-normalized regional source features at fixed candidate times.', 'Do not relax acceptance just because a human source label exists.')
    add('strong_inliers_below_frozen_gate',[r for r in missed if (r['machine']['visual_match_evidence'] or {}).get('reason')=='frozen_spatial_or_inlier_gate'],
        'Bobby canvas: 42 inliers/75 tentative matches = 0.56, below frozen 0.60 fraction; coverage and count alone do not imply acceptance.',
        'Inspect correspondence support and normalization in a fixed-candidate verifier ablation.', 'Do not add a case-specific 42-inlier exception or lower the global fraction.')
    add('source_time_confirmed_but_geometry_abstains',[r for r in missed if r['human']['source_time_correct']=='CORRECT'],
        'Candidate timestamp was explicitly confirmed after reveal; current geometry still abstains. Retrieval replacement alone is not demonstrated as the remedy.',
        'Prioritize fixed-candidate regional verification diagnostics.', 'Candidate-time confirmation is machine-assisted, not independent full-source search truth.')
    add('exact_vs_transformed_contract_mismatch',[r for r in saved if r['human']['provenance']=='EXACT_SOURCE' and r['machine']['provenance_prediction']=='TRANSFORMED_SOURCE'],
        'E2 emits TRANSFORMED_SOURCE after accepted affine geometry; v2 allows ordinary crop/resize/reframe within EXACT_SOURCE. Geometry does not establish material alteration.',
        'Keep correspondence and editorial transformation claims separate in future projection; preserve both raw labels now.', 'A renamed class is not a model accuracy improvement.')
    add('tentative_orb_claim_on_insert',[r for r in saved if r['human']['provenance']=='INSERTED' and r['machine_methods']['B_no_prior_orb']['provenance_prediction'] in MACHINE_SOURCE],
        'ORB count threshold without geometric proof produces tentative source claims on labeled inserts.',
        'Retain local/geometric verification and spatial support checks.', 'Do not promote PROBABLE_SOURCE to pixel proof.', 'B_no_prior_orb')
    add('tentative_orb_overclaims_mixed_region',[r for r in saved if r['human']['provenance']=='MIXED_SOURCE_AND_INSERT' and r['machine_methods']['B_no_prior_orb']['provenance_prediction'] in MACHINE_SOURCE],
        'Partial source matches can occur inside a mixed target and cannot explain all selected content.',
        'Publish matched support separately from whole-target provenance.', 'A source match in one part must not cover the entire target.', 'B_no_prior_orb')
    add('speech_alignment_with_inserted_picture',[r for r in saved if r['human']['provenance']=='INSERTED' and any(a.get('decision') in {'KEEP','MOVE'} and a.get('source_start_ms') is not None for a in r['machine']['audio_or_asr_evidence'])],
        'Saved ASR/audio source alignment coexists with human-labeled inserted visuals.',
        'Use timing as a search prior only; retain visual UNKNOWN when no proof exists.', 'Audio continuity must not become source-pixel identity.')
    add('insert_abstention',[r for r in saved if r['human']['provenance']=='INSERTED' and r['machine']['abstained']],
        'No independent insertion proof is recorded; failure to match a bounded source index is not sufficient negative evidence.',
        'Keep UNKNOWN; benchmark source search coverage before designing a separate insertion gate.', 'Automatically treating nonmatch as INSERTED creates unsafe negatives.')
    add('human_unknown_and_machine_abstains',[r for r in saved if r['human']['provenance']=='UNKNOWN' and r['machine']['abstained']],
        'Human source evidence remains insufficient, and the classifier abstains.', 'Retain UNKNOWN.', 'Do not force an answer for coverage.')
    return {'clusters':clusters,'overlap_note':'Clusters overlap; do not add their counts as independent errors.',
            'composition_conflicts':frame_audit(rows)['composition_or_native_conflicts'],
            'not_established':['Face-dominated vs static-background false matches','Heavy color grading as a causal failure','Texture count vs fit failure inside the None-returning matcher','Pixel-level spatial correctness without source frames/masks','Temporal interval boundary failure: no boundary truth'],
            'visual_inspection':'Four already-frozen edited canvas images inspected. No new source decoding or model execution; presence of logos/text/blur does not establish its causal contribution.'}


def run(output=DEFAULT):
    output = Path(output); truth = verify_snapshot(output)
    frozen = output/'frozen_sources';manifest = json.loads((frozen/'ground_truth_manifest.json').read_text());results = json.loads((frozen/'e2_results.json').read_text());split = json.loads((frozen/'holdout_split.json').read_text())
    if sha(frozen/'e2_benchmark_manifest.json') != manifest['e2_manifest_sha256'] or any(i['machine']['e2_results_sha256']!=sha(frozen/'e2_results.json') for i in manifest['items']):
        raise ValueError('Pre-review E2 identity mismatch')
    contexts = machine_contexts(manifest['items'],output)
    machines = reconstruct_machine(manifest['items'],results,contexts)
    save(output/'machine_predictions.json',machines)
    humans = unique_by(truth['records'],'item_id'); rows=[]
    for item in manifest['items']:
        record=humans[item['item_id']];raw=record['raw_final_review'];h=record['normalized']
        rows.append({'item_id':item['item_id'],'asset':item['edited_media_id'],'title':item['title'],'timestamp_ms':item['edited_timestamp_ms'],'target_region':item['region'],
             'query_image_hash':item['query_image_hash'],'preview_frames':item['preview_frames'],'source_media_hash':item['source_media_hash'],'edited_media_hash':item['edited_media_hash'],
             'split':split['items'][item['item_id']],
             'human':{'provenance':h['provenance'],'composition':h['composition'],'composition_already_in_original':h['composition_already_in_original'],'confidence':h['provenance_confidence'],
                 'source_time_correct':h['source_time_result'],'source_timestamp':raw['source_timestamp'],'notes':h['notes'],'interval':raw['interval'],'review_id':raw['review_id'],'reviewer':raw['reviewer']},
             'machine':machines[PRIMARY][item['item_id']], 'machine_methods':{name:values[item['item_id']] for name,values in machines.items()},'disagreement_strata':item['disagreement_strata']})
    save(output/'per_item_results.json',rows)
    by_method={}
    for name,values in machines.items():
        selected=[{**r,'machine':values[r['item_id']]} for r in rows]
        by_method[name]={'overall':all_metrics(selected),'by_split':group_metrics(selected,lambda r:r['split']['subset']),
                         'calibration':calibration(selected),'source_timing':timing(selected)}
    summary={'schema_version':'regional_provenance_human_benchmark_v2','human_count':len(rows),'human_provenance':dict(Counter(r['human']['provenance'] for r in rows)),
        'human_composition':dict(Counter(r['human']['composition'] for r in rows)),'human_composition_native':dict(Counter(r['human']['composition_already_in_original'] for r in rows)),
        'human_confidence':dict(Counter(r['human']['confidence'] for r in rows)),'target_regions':dict(Counter(r['target_region']['name'] for r in rows)),
        'primary_method':PRIMARY,'methods':by_method,'by_region':group_metrics(rows,lambda r:r['target_region']['name']),
        'by_asset':group_metrics(rows,lambda r:r['asset']),'by_human_confidence':group_metrics(rows,lambda r:r['human']['confidence']),
        'by_human_composition':group_metrics(rows,lambda r:r['human']['composition']), 'frame_audit':frame_audit(rows),
        'split_counts':dict(Counter(r['split']['subset'] for r in rows)),'source_groups':len({r['split']['source_group'] for r in rows}),
        'inference_executed':False,'production_modified':False,'benchmark_limitations':['All final labels were machine-assisted after a blind decision.','Only 40/80 items have frozen E2 provenance predictions.','E2 transform taxonomy differs from v2: normal crop/resize is EXACT_SOURCE in human contract.','No independent timing negatives/corrections or interval boundaries; probabilities absent.','Rows share frames/source families; no independent fresh holdout claim.']}
    save(output/'benchmark_summary.json',summary)
    save(output/'confusion_matrices.json',{name:{dimension:data['confusion_matrix'] for dimension,data in m['overall'].items()} for name,m in by_method.items()})
    save(output/'system_lab_projection.json',system_lab_projection(rows))
    save(output/'failure_clusters.json',failure_analysis(rows))
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,default=DEFAULT);args=parser.parse_args()
    summary=run(args.output)
    print(json.dumps({'human_count':summary['human_count'],'methods':list(summary['methods']),'inference_executed':False},indent=2))

if __name__=='__main__':main()
