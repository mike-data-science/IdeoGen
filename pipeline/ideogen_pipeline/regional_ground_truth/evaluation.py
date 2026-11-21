"""Score saved E2 predictions only; no inference and no automatic human labels."""
from collections import defaultdict
from .schema_v2 import review_decision

SOURCE_CLASSES = {'EXACT_SOURCE', 'TRANSFORMED_SOURCE'}


def consensus(rows, channel='final'):
    latest = {}
    for row in rows:
        latest[(row['item_id'], row['reviewer']['id'])] = row
    grouped = defaultdict(list)
    for row in latest.values():
        if row['completed']:
            grouped[row['item_id']].append(row)
    accepted, conflicts = {}, []
    for key, reviews in grouped.items():
        usable = [(r, review_decision(r, channel)) for r in reviews]
        usable = [(r, d) for r, d in usable if d and d['provenance_confidence'] != 'LOW' and d.get('legacy_review_confidence') != 'LOW']
        if not usable:
            continue
        decisions = {d['pixel_provenance'] for _, d in usable}
        if len(decisions) > 1:
            conflicts.append(key)
        else:
            accepted[key] = {'decision': usable[0][1], 'reviews': [r for r, _ in usable]}
            compositions = {tuple(d['composition'][k] for k in ['value', 'source_native']) for _, d in usable}
            if len(compositions) > 1:
                accepted[key]['decision']['composition'] = {'scope': 'FULL_FRAME', 'value': 'UNKNOWN', 'source_native': 'UNKNOWN'}
    return accepted, conflicts


def ratio(n, d):
    return {'numerator': n, 'denominator': d, 'value': n/d if d else None}


def composition_consensus(rows, channel='final'):
    """Provenance confidence must never filter an independent composition answer."""
    latest = {(r['item_id'], r['reviewer']['id']): r for r in rows}
    grouped = defaultdict(list)
    for row in latest.values():
        d = review_decision(row, channel) if row['completed'] else None
        if d and d['composition']['value'] != 'UNKNOWN':
            grouped[row['item_id']].append(d['composition'])
    result = {}
    for key, values in grouped.items():
        layouts = {v['value'] for v in values}
        native = {v['source_native'] for v in values if v['source_native'] != 'UNKNOWN'}
        if len(layouts) == 1:
            result[key] = {'scope': 'FULL_FRAME', 'value': next(iter(layouts)), 'source_native': next(iter(native)) if len(native) == 1 else 'UNKNOWN'}
    return result


def evaluate(manifest, rows, methods, channel='final'):
    truth, conflicts = consensus(rows, channel)
    composition_truth = composition_consensus(rows, channel)
    methods_out = {}
    for method, predictions in methods.items():
        predicted = {p['item_id']: p for p in predictions}
        pairs = [(manifest_item, truth[manifest_item['item_id']], predicted[manifest_item['item_id']]) for manifest_item in manifest['items'] if manifest_item['item_id'] in truth and manifest_item['item_id'] in predicted]
        known = [(i, h, p) for i, h, p in pairs if h['decision']['pixel_provenance'] in SOURCE_CLASSES | {'INSERTED'}]
        positives = [(i,h,p) for i,h,p in known if h['decision']['pixel_provenance'] in SOURCE_CLASSES]
        negatives = [(i,h,p) for i,h,p in known if h['decision']['pixel_provenance'] == 'INSERTED']
        source_pred = lambda p: p['classification'] in SOURCE_CLASSES | {'PROBABLE_SOURCE'}
        inserted_pred = lambda p: p['classification'] in {'INSERTED_VISUAL', 'INSERTED'}
        tp = sum(source_pred(p) for _,_,p in positives)
        fp = sum(source_pred(p) for _,_,p in negatives)
        inserted = [(i,h,p) for i,h,p in known if inserted_pred(p)]
        correct_region = lambda h,p: source_pred(p) and h['decision']['pixel_provenance']in SOURCE_CLASSES or inserted_pred(p) and h['decision']['pixel_provenance']=='INSERTED'
        panels = [(i,h,p) for i,h,p in known if i['region']['name'] != 'canvas']
        time_errors, start_errors, end_errors = [], [], []
        for _, human, pred in positives:
            times = set()
            for review in human['reviews']:
                t = review['source_timestamp']
                if t['correct']=='YES' and t['candidate_ms'] is not None:times.add(t['candidate_ms'])
                if t['correct']=='NO' and t['corrected_ms'] is not None:times.add(t['corrected_ms'])
            if len(times)==1 and source_pred(pred) and pred.get('source_timestamp_ms') is not None:
                time_errors.append(abs(pred['source_timestamp_ms']-next(iter(times))))
        for _, human, pred in pairs:
            if not correct_region(human,pred):continue
            ranges={(r.get('blind_interval',r['interval'])['start_ms'],r.get('blind_interval',r['interval'])['end_ms']) if channel=='blind_review' else (r['interval']['start_ms'],r['interval']['end_ms']) for r in human['reviews']}
            if len(ranges)==1:
                a,b=next(iter(ranges))
                if a is not None and pred.get('start_ms') is not None and pred.get('end_ms') is not None:
                    start_errors.append(abs(pred['start_ms']-a));end_errors.append(abs(pred['end_ms']-b))
        mixed=[(i,h,p) for i,h,p in pairs if h['decision']['pixel_provenance']=='MIXED_SOURCE_AND_INSERT']
        compositions=[(composition_truth[i['item_id']],predicted[i['item_id']]) for i in manifest['items'] if i['region']['name']=='canvas' and i['item_id'] in composition_truth and i['item_id'] in predicted and predicted[i['item_id']].get('composition')]
        methods_out[method] = {'scored_items':len(pairs),'precision':ratio(tp,tp+fp),'recall':ratio(tp,len(positives)),
            'false_source_attribution':ratio(fp,len(negatives)),'inserted_precision':ratio(sum(h['decision']['pixel_provenance']=='INSERTED' for _,h,_ in inserted),len(inserted)),
            'abstention':ratio(sum(p['classification']=='UNKNOWN' for _,_,p in pairs),len(pairs)),
            'region_accuracy':ratio(sum(correct_region(h,p) for _,h,p in known),len(known)),
            'panel_accuracy':ratio(sum(correct_region(h,p) for _,h,p in panels),len(panels)),
            'mixed_region_accuracy':ratio(sum(p['classification']=='MIXED_SOURCE_AND_INSERT' for _,h,p in mixed),len(mixed)),
            'mixed_source_overclaim_rate':ratio(sum(source_pred(p) for _,h,p in mixed),len(mixed)),
            'composition_accuracy':ratio(sum(p['composition']==c for c,p in compositions),len(compositions)),
            'composition_note':'Only explicitly comparable full-frame composition predictions; legacy frame summaries are not region truth.',
            'start_boundary_mae_ms':sum(start_errors)/len(start_errors) if start_errors else None,'end_boundary_mae_ms':sum(end_errors)/len(end_errors) if end_errors else None,'boundary_labeled_count':len(start_errors),
            'source_timestamp_mae_ms':sum(time_errors)/len(time_errors) if time_errors else None,'timestamp_review_state':'HUMAN_VALIDATED_AFTER_MACHINE_REVEAL','source_timestamp_labeled_count':len(time_errors),
            'no_saved_prediction_count':len(truth)-len(pairs),'scope':'Binary precision/recall cover pure source/insert targets only; UNKNOWN and mixed are excluded. Mixed overclaim and composition are separate. Provenance LOW confidence/disagreement excluded; composition has no provenance-confidence filter. Not dataset-wide recall.'}
    return {'evaluation_version':'regional_provenance_evaluation_v2','channel':channel,'reviewed_items':len(truth),'disagreement_item_ids':conflicts,'methods':methods_out,'inference_executed':False}


def coverage(manifest, rows):
    truth, conflicts = consensus(rows, 'final')
    values = list(truth.values())
    source = sum(v['decision']['pixel_provenance']in SOURCE_CLASSES for v in values)
    inserted = sum(v['decision']['pixel_provenance']=='INSERTED' for v in values)
    mixed = sum(v['decision']['pixel_provenance']=='MIXED_SOURCE_AND_INSERT' for v in values)
    panels = sum(i['item_id'] in truth and i['region']['name']!='canvas' and truth[i['item_id']]['decision']['pixel_provenance']!='UNKNOWN' for i in manifest['items'])
    timing = sum(any(r['source_timestamp']['correct']=='YES' and r['source_timestamp']['candidate_ms'] is not None or r['source_timestamp']['correct']=='NO' and r['source_timestamp']['corrected_ms'] is not None for r in v['reviews']) for v in values)
    boundaries = sum(any(r['interval']['start_ms'] is not None for r in v['reviews']) for v in values)
    requirements = {'source_attribution_precision':(min(source,inserted),10,'Needs at least 10 source and 10 inserted regional labels'),
      'source_attribution_recall':(source,10,'Benchmark-only recall needs at least 10 verifiable source labels'),
      'false_source_attribution':(inserted,10,'Needs at least 10 inserted hard-negative regional labels'),
      'inserted_visual_precision':(min(source,inserted),10,'Needs inserted positives and source-native negatives'),
      'mixed_region_accuracy':(mixed,3,'Needs independently confirmed mixed target regions'),
      'region_attribution_accuracy':(panels,10,'Needs verifiable panel/region labels'),
      'source_timestamp_error':(timing,5,'Needs human-verified/corrected visual source timestamps'),
      'interval_boundary_error':(boundaries,5,'Needs human provenance interval boundaries')}
    metrics = {name:{'state':'READY' if n>=minimum else 'PARTIAL' if n else 'NOT_READY','available':n,'minimum':minimum,'reason':why} for name,(n,minimum,why) in requirements.items()}
    latest={}
    for r in rows:latest[(r['item_id'],r['reviewer']['id'])]=r
    complete=[r for r in latest.values() if r['completed']]
    return {'candidate_items':len(manifest['items']),'completed_review_count':len(complete),'completed_unique_items':len({r['item_id'] for r in complete}),
      'accepted_final_items':len(truth),'unknown_truth_count':sum(v['decision']['pixel_provenance']=='UNKNOWN' for v in values),
      'revision_count':len(rows),'reviewer_count':len({r['reviewer']['id'] for r in complete}),'disagreement_item_ids':conflicts,'metrics':metrics,
      'coverage_minima_met':len(truth)>=50 and all(v['state']=='READY' for v in metrics.values()),'ready_to_freeze':False,
      'gate_note':'Coverage minima alone do not prove statistical safety; explicit final provenance, source-group and composition coverage must also be inspected. UNKNOWN is retained but excluded from binary denominators.'}
