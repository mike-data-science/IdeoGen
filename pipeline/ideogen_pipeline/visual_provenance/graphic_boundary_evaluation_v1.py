"""Strict post-review scoring of pinned evidence. No extraction, fitting or detector calls."""
from collections import Counter
from datetime import datetime
import json
from pathlib import Path

import cv2
import numpy as np

from .graphic_boundary_truth_v1 import (
    ROOT, LEDGER, Store, SEMANTICS, MASK_DECISIONS, digest, file_hash,
    immutable_json, pixel_scores, polygon_mask, validate_boundary, verify_predictions,
)
from .graphic_boundary_validation_v1 import rectangle
from .pre_extraction_mask_v1 import canvas_mask
from .descriptor_footprint_v1 import footprints

OUTPUT = ROOT / 'artifacts/graphic_boundary_evaluation_v1'
POLICIES = ('unmasked', 'current', 'eroded', 'expanded')
PHYSICAL = {'PHYSICAL_OBJECT', 'SCENE_TEXT', 'PERSON', 'BACKGROUND'}
GATE = {
    'version': 'graphic_boundary_decision_gate_v1', 'holdout_coverage': 1.0,
    'min_positive_items': 5, 'min_negative_items': 10, 'min_source_families': 2,
    'min_polygon_items': 5, 'min_temporal_items': 5,
    'min_geometry_source_items': 10, 'min_geometry_inserted_items': 10,
    'min_pixel_precision': .99, 'max_scene_false_mask_rate': 0,
    'max_scene_descriptor_loss_fraction': .01, 'min_temporal_correctness': .95,
    'max_false_source_claims': 0,
    'rule': 'Independent holdout only. Unsupported requirements block promotion. Expanded is stress-test only.',
}
FAILURES = (
    'DETECTION_MISS', 'BOUNDARY_TOO_SMALL', 'BOUNDARY_TOO_LARGE', 'SCENE_PIXEL_DAMAGE',
    'DESCRIPTOR_FOOTPRINT_LEAK', 'TEMPORAL_IDENTITY_FAILURE', 'GRAPHIC_MOVES_WITH_SCENE',
    'SCENE_TEXT_CONFUSION', 'PERSON_OR_CLOTHING_FALSE_MASK', 'ORB_NO_FEATURES',
    'ORB_BAD_MATCH', 'RANSAC_REJECTED', 'UNKNOWN_TRUTH',
)


def ratio(a, b):
    return a / b if b else None


def binary_scores(pairs):
    pairs = list(pairs)
    valid = [(t, p) for t, p in pairs if t is not None]
    tp = sum(t is True and p is True for t, p in valid)
    fp = sum(t is False and p is True for t, p in valid)
    fn = sum(t is True and p is not True for t, p in valid)
    precision = ratio(tp, tp + fp)
    recall = ratio(tp, tp + fn)
    return {'TP': tp, 'FP': fp, 'FN': fn, 'precision': precision, 'recall': recall,
            'f1': 2 * precision * recall / (precision + recall) if precision is not None and recall is not None and precision + recall else (0.0 if precision == 0 and recall is not None else None),
            'labeled': len(valid), 'truth_unknown': len(pairs) - len(valid),
            'positive_truth': sum(t is True for t, _ in valid),
            'negative_truth': sum(t is False for t, _ in valid),
            'abstentions': sum(p is None for _, p in valid),
            'abstention_rate': ratio(sum(p is None for _, p in valid), len(valid)),
            'coverage': ratio(sum(p is not None for _, p in valid), len(valid)),
            'truth_unknown_rate': ratio(len(pairs) - len(valid), len(pairs)),
            'denominator': 'Human MIXED/UNKNOWN excluded explicitly; abstention misses count in positive recall, never as false claims.'}


def check_coverage(items, reviews):
    ids = [r['candidate_id'] for r in reviews]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate frozen review IDs')
    known = {i['candidate_id'] for i in items}
    if set(ids) - known:
        raise ValueError('Frozen review references an unknown candidate')
    complete = {r['candidate_id'] for r in reviews if r['state'] == 'COMPLETE'}
    required = {i['candidate_id'] for i in items if i['split'] == 'HOLDOUT'}
    if not required or not required <= complete:
        raise ValueError(f'Complete 100% of holdout first: {len(required & complete)}/{len(required)} complete')
    controls = known - required
    return {'holdout_required': len(required), 'holdout_complete': len(required & complete),
            'controls_expected': len(controls), 'controls_complete': len(controls & complete),
            'controls_not_scored': sorted(controls - complete)}


def validate_snapshot(snapshot, ledger_root):
    """Prediction checks happen before opening answers; changed live ledgers require a new freeze."""
    snapshot = Path(snapshot)
    protocol = json.loads((OUTPUT / 'decision_protocol.json').read_text())
    if protocol['gate_sha256'] != digest(GATE) or protocol['gate'] != GATE:
        raise ValueError('Preregistered decision protocol changed')
    metadata_path = snapshot.parent / 'manifest.json'
    if not snapshot.is_file() or not metadata_path.is_file():
        raise ValueError('Truth must be explicitly frozen first (truth.json + manifest.json)')
    metadata = json.loads(metadata_path.read_text())
    manifest_path = Path(metadata['review_manifest_path'])
    if file_hash(manifest_path) != metadata['manifest_sha256']:
        raise ValueError('Frozen review manifest hash mismatch')
    manifest = json.loads(manifest_path.read_text())
    seal = manifest.get('prediction_seal')
    if not seal:
        raise ValueError('Prediction seal is required')
    verify_predictions(manifest)
    prediction = json.loads(Path(seal['path']).read_text())
    if prediction.get('review_items_digest') != digest(manifest['items']):
        raise ValueError('Prediction seal does not pin these review items')
    if prediction.get('sealed_at') != manifest['prediction_sealed_at']:
        raise ValueError('Prediction seal timestamp mismatch')
    # Assets/raw features must be pinned, not merely named in the review manifest.
    pinned = prediction['hashes']
    for record in manifest.get('assets', {}).values():
        if pinned.get(record['path']) != record['sha256']:
            raise ValueError('Unpinned frame/mask artifact')
    for item in manifest['items']:
        orb = item['machine'].get('orb')
        if orb and orb.get('raw_path') and pinned.get(orb['raw_path']) != orb.get('raw_sha256'):
            raise ValueError('Unpinned descriptor artifact')
    if file_hash(snapshot) != metadata['truth_sha256']:
        raise ValueError('Frozen human snapshot hash mismatch')
    frozen = json.loads(snapshot.read_text())
    if not frozen.get('frozen_at') or frozen.get('schema') != manifest['version']:
        raise ValueError('Truth is not an explicit supported freeze')
    if frozen['manifest_sha256'] != metadata['manifest_sha256'] or Path(frozen['manifest_path']) != manifest_path:
        raise ValueError('Truth references a different review manifest')
    ledger = Path(ledger_root) / 'reviews.jsonl'
    if not ledger.is_file() or file_hash(ledger) != frozen['ledger_sha256']:
        raise ValueError('Human ledger changed after freeze; make a new explicit freeze')
    coverage = check_coverage(manifest['items'], frozen['reviews'])
    store = Store(manifest_path, ledger_root)
    ledger_rows = store.rows()
    if file_hash(ledger) != frozen['ledger_sha256']:
        raise ValueError('Human ledger changed after freeze')
    if frozen.get('completed') != len(frozen['reviews']) or metadata.get('completed') != len(frozen['reviews']):
        raise ValueError('Frozen review counts do not agree')
    items = {i['candidate_id']: i for i in manifest['items']}
    sealed = datetime.fromisoformat(manifest['prediction_sealed_at'])
    frozen_at = datetime.fromisoformat(frozen['frozen_at'])
    for row in frozen['reviews']:
        item = items[row['candidate_id']]
        if row != store.latest(row['candidate_id'], frozen['reviewer'], ledger_rows):
            raise ValueError('Frozen answer does not equal the sealed ledger revision')
        if row['state'] != 'COMPLETE' or row['reviewer'] != frozen['reviewer']:
            raise ValueError('Only completed reviews from the frozen reviewer are valid')
        if row['review_id'] != 'gbt_' + digest({k: v for k, v in row.items() if k != 'review_id'}):
            raise ValueError('Frozen review integrity mismatch')
        if row['manifest_sha256'] != metadata['manifest_sha256'] or row['target_bbox'] != item['bbox'] or row['frame_id'] != item['frame_id']:
            raise ValueError('Frozen target identity mismatch')
        blind = row['blind_phase']
        if blind.get('machine_visible') is not False or blind['semantic_class'] != row['semantic_class']:
            raise ValueError('Blind review provenance is invalid')
        if not sealed < datetime.fromisoformat(blind['sealed_at']) <= datetime.fromisoformat(row['updated_at']) <= frozen_at:
            raise ValueError('Prediction seal must predate truth access and final review must predate freeze')
        if row['semantic_class'] not in SEMANTICS or row['mask_decision'] not in MASK_DECISIONS:
            raise ValueError('Unsupported human answer')
        validate_boundary(row['boundary'], item['bbox'])
    return manifest, frozen, coverage


def pixel_summary(values):
    result = {}
    for quality in ('exact_polygon', 'approximate_polygon'):
        valid = [v for v in values if v.get('truth_quality') == quality and v.get('iou') is not None]
        tp = sum(v['graphic_pixels_masked'] for v in valid)
        fp = sum(v['overreach_pixels'] for v in valid)
        fn = sum(v['underreach_pixels'] for v in valid)
        result[quality] = {'compatible_items': len(valid), 'compatible_families': len({v['source_family'] for v in valid if v.get('source_family')}), 'precision': ratio(tp, tp + fp),
                           'recall': ratio(tp, tp + fn), 'iou': ratio(tp, tp + fp + fn),
                           'over_mask_area': fp if valid else None, 'under_mask_area': fn if valid else None,
                           'scene_pixel_loss': fp if valid else None, 'graphic_pixel_leakage': fn if valid else None}
    return result


def footprint_analysis(groups, graphic, domain, scene_checked):
    """Frozen descriptors only. Nominal enclosing disks, not exact BRIEF dependencies."""
    scope = cv2.distanceTransform(np.pad(domain.astype(np.uint8), 1), cv2.DIST_L2, cv2.DIST_MASK_PRECISE)[1:-1, 1:-1]
    result, keys, scene_keys = {}, {}, {}
    for policy in POLICIES:
        group = groups[policy]
        pts, sizes = group['points'], group['size']
        centers, overlaps = footprints(pts, sizes, graphic)
        xy = np.clip(np.rint(pts).astype(int), 0, 511)
        contained = np.array([scope[y, x] >= size / np.sqrt(2) for (x, y), size in zip(xy, sizes)], bool)
        identities = [(tuple(p), float(s), float(a), int(o), d.tobytes()) for p, s, a, o, d in
                      zip(pts, sizes, group['angle'], group['octave'], group['descriptors'])]
        keys[policy] = set(identities)
        scene_keys[policy] = {k for k, clear in zip(identities, contained & ~overlaps) if clear}
        result[policy] = {
            'center_inside_graphic': int((centers & contained).sum()),
            'center_outside_but_footprint_overlaps_graphic': int((~centers & overlaps & contained).sum()),
            'fully_outside_graphic': int((~overlaps & contained).sum()) if scene_checked else None,
            'outside_confirmed_outline_undetermined': int((~overlaps & contained).sum()) if not scene_checked else 0,
            'graphic_descriptor_remaining': int((overlaps & contained).sum()),
            'outside_reviewed_domain': int((~contained).sum()),
        }
    for policy in POLICIES:
        result[policy]['descriptor_removed_by_mask'] = len(keys['unmasked'] - keys[policy])
        result[policy]['scene_descriptor_removed'] = len(scene_keys['unmasked'] - keys[policy]) if scene_checked else None
        result[policy]['baseline_scene_descriptors'] = len(scene_keys['unmasked']) if scene_checked else None
    return result


def recorded_descriptors(item, review):
    orb = item['machine'].get('orb')
    boundary = review['boundary']
    if not orb or not orb.get('raw_path') or boundary['boundary_type'] not in {'exact_polygon', 'approximate_polygon'} or review['semantic_class'] not in {'GRAPHIC', 'MIXED'} or review['mask_decision'] not in {'MASK', 'PARTIAL'}:
        return {'policies': None, 'reason': 'No compatible frozen descriptor and polygon truth'}
    graphic = canvas_mask(polygon_mask(item['shape'], boundary['polygon']), item['shape'])
    domain = canvas_mask(rectangle(item['shape'], item['bbox']), item['shape'])
    graphic &= domain
    with np.load(orb['raw_path'], allow_pickle=False) as data:
        fields = ('points', 'size', 'angle', 'octave', 'descriptors')
        if any(p + '_' + f not in data for p in POLICIES for f in fields):
            return {'policies': None, 'reason': 'Recorded nominal footprint metadata incomplete'}
        groups = {p: {f: data[p + '_' + f] for f in fields} for p in POLICIES}
        values = footprint_analysis(groups, graphic, domain, boundary.get('outside_polygon') == 'SCENE_CHECKED')
    return {'policies': values, 'truth_quality': boundary['boundary_type'],
            'reason': 'Target-contained nominal patch disks only; identity removal is not causal feature usefulness.'}


def item_result(item, review, manifest):
    boundary = review['boundary']
    semantic = review['semantic_class']
    compatible = semantic in {'GRAPHIC', 'MIXED'} and review['mask_decision'] in {'MASK', 'PARTIAL'}
    policies = {}
    for policy in POLICIES:
        if policy == 'unmasked':
            mask = np.zeros(item['shape'][:2], bool)
        else:
            record = manifest['assets'][item['machine']['masks'][policy]['asset_id']]
            image = cv2.imread(record['path'], cv2.IMREAD_GRAYSCALE)
            if image is None or image.shape != tuple(item['shape'][:2]):
                raise ValueError('Recorded mask shape/image invalid')
            mask = image > 0
        contact = bool((mask & rectangle(mask.shape, item['bbox'])).any())
        pixels = pixel_scores(mask, boundary, item['bbox']) if compatible else {
            'precision': None, 'recall': None, 'iou': None, 'truth_quality': boundary['boundary_type']}
        pixels['source_family'] = item['source_family']
        machine = item['machine']
        prediction = None if policy == 'unmasked' else {'CONFIRMED_GRAPHIC_OVERLAY': True, 'CONFIRMED_SCENE_CONTENT': False}.get(machine['semantic'])
        truth = True if semantic == 'GRAPHIC' else False if semantic in PHYSICAL else None
        mask_truth = True if review['mask_decision'] == 'MASK' else False if review['mask_decision'] == 'DO_NOT_MASK' else None
        temporal = machine.get('temporal_identity')
        screen = machine.get('screen_locked')
        flags = []
        if truth is True and prediction is not True: flags.append('DETECTION_MISS')
        if pixels.get('underreach_pixels', 0): flags.append('BOUNDARY_TOO_SMALL')
        if pixels.get('overreach_pixels', 0): flags.extend(['BOUNDARY_TOO_LARGE', 'SCENE_PIXEL_DAMAGE'])
        if contact and semantic in PHYSICAL and mask_truth is False:
            flags.append('SCENE_PIXEL_DAMAGE')
            if semantic == 'PERSON': flags.append('PERSON_OR_CLOTHING_FALSE_MASK')
            if semantic == 'SCENE_TEXT': flags.append('SCENE_TEXT_CONFUSION')
        if contact and review['screen_locked'] == 'NO': flags.append('GRAPHIC_MOVES_WITH_SCENE')
        temporal_correct = temporal == review['temporal_identity'] if temporal in {'SAME', 'DIFFERENT', 'PARTIAL'} and review['temporal_identity'] != 'UNKNOWN' else None
        if temporal_correct is False: flags.append('TEMPORAL_IDENTITY_FAILURE')
        if semantic == 'CANNOT_TELL' or review['mask_decision'] == 'UNKNOWN' or boundary['boundary_type'] == 'unknown': flags.append('UNKNOWN_TRUTH')
        geometry = machine.get('geometry')
        # Only explicit presealed fields are consumed; no guesses from masks/keypoints.
        geometry = geometry.get(policy) if isinstance(geometry, dict) else None
        policies[policy] = {
            'semantic_truth': truth, 'semantic_prediction': prediction,
            'mask_truth': mask_truth, 'mask_prediction': contact if contact or policy == 'unmasked' else None,
            'false_mask_physical': contact if semantic in PHYSICAL and mask_truth is False else None,
            'pixel': pixels, 'temporal_identity_correct': temporal_correct,
            'screen_fixed_correct': screen == review['screen_locked'] if screen in {'YES', 'NO'} and review['screen_locked'] in {'YES', 'NO'} else None,
            'boundary_drift': None, 'centroid_drift': None, 'area_drift': None,
            'appearance_disappearance_correct': None,
            'temporal_reason': 'No time-indexed human boundaries or appearance predictions; stationary masks are not identity truth.',
            'geometry': geometry, 'failures': sorted(set(flags)),
        }
    descriptors = recorded_descriptors(item, review)
    for policy in POLICIES:
        d = (descriptors['policies'] or {}).get(policy)
        if d and d['center_outside_but_footprint_overlaps_graphic']:
            policies[policy]['failures'].append('DESCRIPTOR_FOOTPRINT_LEAK')
        g = policies[policy]['geometry']
        if g:
            reason = g.get('rejection_reason', '')
            if reason == 'no_features': policies[policy]['failures'].append('ORB_NO_FEATURES')
            if reason == 'insufficient_matches': policies[policy]['failures'].append('ORB_BAD_MATCH')
            if reason == 'ransac_rejected': policies[policy]['failures'].append('RANSAC_REJECTED')
    return {'candidate_id': item['candidate_id'], 'source_family': item['source_family'], 'split': item['split'],
            'semantic_class': semantic, 'truth_quality': boundary['boundary_type'], 'control_role': item.get('control_role'),
            'review_hash': review['review_id'], 'policies': policies, 'descriptors': descriptors}


def average(values):
    valid = [v for v in values if v is not None]
    return {'value': sum(valid) / len(valid) if valid else None, 'known_items': len(valid)}


def aggregate(rows, policy):
    values = [r['policies'][policy] for r in rows]
    descriptors = [r['descriptors']['policies'][policy] for r in rows if r['descriptors']['policies']]
    categories = {}
    for name in ('face/person', 'microphone', 'clothing', 'plant', 'chair', 'background', 'scene text'):
        semantic = {'face/person': 'PERSON', 'background': 'BACKGROUND', 'scene text': 'SCENE_TEXT'}.get(name)
        aliases = {'face/person': ('face','person'), 'clothing': ('garment','clothing')}.get(name, (name,))
        members = [r for r in rows if (semantic and r['semantic_class'] == semantic) or
                   any(alias in (r['control_role'] or '') for alias in aliases)]
        false = [r['policies'][policy]['false_mask_physical'] for r in members if r['policies'][policy]['false_mask_physical'] is not None]
        categories[name] = {'eligible_items': len(false), 'false_mask_rate': ratio(sum(false), len(false)),
                            'scope': 'Reviewed physical Do-not-mask region contact, not pixel segmentation'}
    false = [v['false_mask_physical'] for v in values if v['false_mask_physical'] is not None]
    temporal = [v['temporal_identity_correct'] for v in values]
    geometry = [v['geometry'] for v in values if v['geometry'] is not None]
    def total(field): return sum(d[field] for d in descriptors if d.get(field) is not None) if any(d.get(field) is not None for d in descriptors) else None
    scene_removed, scene_total = total('scene_descriptor_removed'), total('baseline_scene_descriptors')
    return {
        'items': len(rows), 'families': len({r['source_family'] for r in rows}),
        'positive_families': len({r['source_family'] for r in rows if r['policies'][policy]['mask_truth'] is True}),
        'negative_families': len({r['source_family'] for r in rows if r['policies'][policy]['false_mask_physical'] is not None}),
        'semantic': binary_scores((v['semantic_truth'], v['semantic_prediction']) for v in values),
        'mask_decision': binary_scores((v['mask_truth'], v['mask_prediction']) for v in values),
        'pixels': pixel_summary([v['pixel'] for v in values]),
        'physical_scene': {'eligible_items': len(false), 'false_mask_rate': ratio(sum(false), len(false)), 'categories': categories},
        'descriptors': {f: total(f) for f in ('center_inside_graphic', 'center_outside_but_footprint_overlaps_graphic', 'fully_outside_graphic', 'descriptor_removed_by_mask', 'scene_descriptor_removed', 'graphic_descriptor_remaining')},
        'scene_descriptor_loss_fraction': ratio(scene_removed, scene_total) if scene_removed is not None else None,
        'temporal_identity': average(temporal), 'screen_fixed': average([v['screen_fixed_correct'] for v in values]),
        'temporal_drift': {'boundary': None, 'centroid': None, 'area': None, 'appearance_disappearance': None,
                           'reason': 'No frozen time-indexed human boundary truth'},
        'geometry': {
            'aligned_items': len(geometry), 'source_recovered': sum(g['source_recovered'] is True for g in geometry if g.get('truth_group') == 'SOURCE') if any(g.get('truth_group') == 'SOURCE' and isinstance(g.get('source_recovered'), bool) for g in geometry) else None,
            'source_items': sum(g.get('truth_group') == 'SOURCE' for g in geometry) if any(g.get('truth_group') in {'SOURCE','INSERTED','MIXED'} for g in geometry) else None,
            'inserted_items': sum(g.get('truth_group') == 'INSERTED' for g in geometry) if any(g.get('truth_group') in {'SOURCE','INSERTED','MIXED'} for g in geometry) else None,
            'false_source_claims': sum(g['false_source_claim'] is True for g in geometry if g.get('truth_group') == 'INSERTED') if any(g.get('truth_group') == 'INSERTED' and isinstance(g.get('false_source_claim'), bool) for g in geometry) else None,
            'mixed': [g for g in geometry if g.get('truth_group') == 'MIXED'],
            'abstentions': sum(g['abstained'] is True for g in geometry if isinstance(g.get('abstained'), bool)) if any(isinstance(g.get('abstained'), bool) for g in geometry) else None,
            'ransac_inliers': average([g.get('inliers') for g in geometry]),
            'ransac_inlier_ratio': average([g.get('inlier_ratio') for g in geometry]),
            'usable_correspondences': average([g.get('usable_correspondences') for g in geometry]),
            'reason': 'Only pair-aligned frozen outcomes with independent source truth count. Historical75 cohort is separate.'},
        'failures': dict(sorted(Counter(f for v in values for f in v['failures']).items())),
    }


def policy_decision(groups, rows):
    holdout = groups.get('HOLDOUT', {})
    reasons, safe = [], []
    for policy in ('current', 'eroded'):
        p = holdout.get(policy)
        if not p:
            reasons.append(policy + ': no independent holdout support')
            continue
        polygons = [q for q in p['pixels'].values() if q['compatible_items'] >= GATE['min_polygon_items'] and q['compatible_families'] >= GATE['min_source_families']]
        supported = (p['positive_families'] >= GATE['min_source_families'] and
                     p['negative_families'] >= GATE['min_source_families'] and
                     p['mask_decision']['positive_truth'] >= GATE['min_positive_items'] and
                     p['physical_scene']['eligible_items'] >= GATE['min_negative_items'] and polygons and
                     p['temporal_identity']['known_items'] >= GATE['min_temporal_items'] and
                     p['geometry']['source_items'] is not None and p['geometry']['source_items'] >= GATE['min_geometry_source_items'] and
                     p['geometry']['inserted_items'] is not None and p['geometry']['inserted_items'] >= GATE['min_geometry_inserted_items'])
        if not supported:
            reasons.append(policy + ': missing independent positive/negative, polygon, temporal or aligned geometry support')
            continue
        passed = (all(q['precision'] is not None and q['precision'] >= GATE['min_pixel_precision'] for q in polygons) and
                  p['physical_scene']['false_mask_rate'] == 0 and
                  p['scene_descriptor_loss_fraction'] is not None and p['scene_descriptor_loss_fraction'] <= GATE['max_scene_descriptor_loss_fraction'] and
                  p['temporal_identity']['value'] is not None and p['temporal_identity']['value'] >= GATE['min_temporal_correctness'] and
                  p['geometry']['false_source_claims'] == 0)
        if passed: safe.append(policy)
        else: reasons.append(policy + ': observed safety requirement failed')
    decision = 'INSUFFICIENT_EVIDENCE'
    if safe and 'current' not in safe:
        reasons.append('Only eroded passed; current comparator is not independently safe. No automatic switch or retrieval recommendation.')
    elif safe:
        current, eroded = holdout['current'], holdout['eroded']
        better = ('eroded' in safe and 'current' in safe and
                  eroded['scene_descriptor_loss_fraction'] < current['scene_descriptor_loss_fraction'] and
                  eroded['geometry']['source_recovered'] >= current['geometry']['source_recovered'] and
                  all(eroded['pixels'][q]['recall'] is not None and current['pixels'][q]['recall'] is not None and
                      eroded['pixels'][q]['recall'] >= current['pixels'][q]['recall'] for q in eroded['pixels'] if eroded['pixels'][q]['compatible_items']))
        decision = 'PROMOTE_ERODED' if better else 'RUN_RETRIEVAL_BENCHMARK_NEXT' if any(holdout[p]['geometry']['source_recovered'] < holdout[p]['geometry']['source_items'] for p in safe) else 'KEEP_CURRENT_EXPERIMENTAL'
    elif sum('observed safety' in r for r in reasons) == 2:
        decision = 'REJECT_MASKING_APPROACH'
    return {'decision': decision, 'reasons': reasons or ['Independent safety requirements passed; no automatic production replacement.'],
            'gate': GATE, 'gate_sha256': digest(GATE), 'production_change_authorized': False,
            'retrieval_next': {'permitted': 'current' in safe, 'recommendation': 'Separate instance-retrieval comparison: SSCD vs DINOv2 vs CLIP; FAISS indexing only after representations are frozen.' if 'current' in safe else 'Improve graphic localization / segmentation truth and missing independent evidence first.'},
            'caution': 'Observed zero errors is not a population safety guarantee. Source families include correlated shows/speakers.'}


def score(manifest, frozen, coverage):
    cv2.setNumThreads(2)
    items = {i['candidate_id']: i for i in manifest['items']}
    rows = [item_result(items[r['candidate_id']], r, manifest) for r in frozen['reviews']]
    groups = {split: {p: aggregate([r for r in rows if r['split'] == split], p) for p in POLICIES}
              for split in ('HOLDOUT', 'DEVELOPMENT_CONTROL')}
    families = {split: {family: {p: aggregate([r for r in rows if r['split'] == split and r['source_family'] == family], p) for p in POLICIES}
                       for family in sorted({r['source_family'] for r in rows if r['split'] == split})} for split in groups}
    strata = {split: {dimension: {value: {p: aggregate([r for r in rows if r['split'] == split and r[dimension] == value], p) for p in POLICIES}
                                for value in sorted({r[dimension] for r in rows if r['split'] == split})}
                     for dimension in ('semantic_class', 'truth_quality')} for split in groups}
    comparison = []
    for p in POLICIES:
        h = groups['HOLDOUT'][p]
        comparison.append({'policy': p, 'holdout_semantic_precision': h['semantic']['precision'], 'holdout_semantic_recall': h['semantic']['recall'],
                           'pixel_quality_groups': h['pixels'], 'scene_false_mask_rate': h['physical_scene']['false_mask_rate'],
                           'descriptor_contamination': h['descriptors']['graphic_descriptor_remaining'],
                           'source_recovery': h['geometry']['source_recovered'], 'false_source_claims': h['geometry']['false_source_claims'],
                           'abstention': h['mask_decision']['abstention_rate'], 'temporal_stability': h['temporal_identity']['value']})
    return {'schema': 'graphic_boundary_evaluation_v1', 'status': 'EVALUATED', 'data_kind': 'FROZEN HUMAN EVALUATION',
            'coverage': coverage, 'groups': groups, 'family_breakdown': families, 'strata': strata,
            'policy_comparison': comparison, 'decision': policy_decision(groups, rows),
            'failure_cases': [{'candidate_id': r['candidate_id'], 'split': r['split'], 'source_family': r['source_family'],
                               'policies': {p: r['policies'][p]['failures'] for p in POLICIES}} for r in rows],
            'descriptor_analysis': [{'candidate_id': r['candidate_id'], **r['descriptors']} for r in rows],
            'private_rows': rows, 'models_or_ORB_executed': False,
            'source_geometry': 'UNKNOWN for current49 targets; frozen historical75 results are a separate development reference, never holdout support.'}


def write_results(result, output, snapshot=None, ledger_root=None):
    output = Path(output).resolve()
    synthetic = result['data_kind'] == 'SYNTHETIC TEST DATA'
    if synthetic and (output.is_relative_to(OUTPUT.resolve()) or output.is_relative_to(LEDGER.resolve())):
        raise ValueError('Dry-run cannot write the real evaluation directory')
    names = ('evaluation', 'policy_comparison', 'failure_cases', 'descriptor_analysis', 'family_breakdown', 'decision')
    if any((output / (name + '.json')).exists() for name in (*names, 'result_seal')):
        raise ValueError('Evaluation outputs are immutable; select an unused result directory')
    private_path = Path(snapshot).parent / 'workbench_private.json' if snapshot else None
    if private_path and private_path.exists():
        raise ValueError('Private evaluation already exists; select a new freeze')
    output.mkdir(parents=True, exist_ok=True)
    public = {k: v for k, v in result.items() if k != 'private_rows'}
    envelope = {'data_kind': result['data_kind'], 'status': result['status']}
    for name in names:
        value = public if name == 'evaluation' else {**envelope, 'data': result[name]}
        immutable_json(output / (name + '.json'), value)
    if snapshot:
        # Human answers/polygons stay in the private freeze, not in Git artifacts.
        immutable_json(private_path, {'rows': result['private_rows']})
    immutable_json(output / 'result_seal.json', {
        **envelope, 'hashes': {name + '.json': file_hash(output / (name + '.json')) for name in names},
        'snapshot_path': str(Path(snapshot).resolve()) if snapshot else None,
        'snapshot_sha256': file_hash(snapshot) if snapshot else None,
        'ledger_root': str(Path(ledger_root).resolve()) if ledger_root else None,
        'private_evaluation_sha256': file_hash(private_path) if private_path else None,
        'gate_sha256': digest(GATE),
    })


def evaluate(snapshot, ledger_root, output=OUTPUT):
    manifest, frozen, coverage = validate_snapshot(snapshot, ledger_root)
    if Path(output).resolve().is_relative_to(Path(ledger_root).resolve()):
        raise ValueError('Public results must not overwrite the private human ledger')
    result = score(manifest, frozen, coverage)
    # Detect a concurrent human write before publishing anything.
    if file_hash(Path(ledger_root) / 'reviews.jsonl') != frozen['ledger_sha256']:
        raise ValueError('Human ledger changed while evaluating; freeze again')
    historical_path = ROOT / 'artifacts/graphic_mask_holdout_v1/source_geometry_metrics.json'
    if historical_path.is_file():
        result['historical_development_geometry'] = {**json.loads(historical_path.read_text()), 'sha256': file_hash(historical_path), 'used_for_promotion': False}
    result['snapshot_sha256'] = file_hash(snapshot)
    result['prediction_seal_sha256'] = manifest['prediction_seal']['sha256']
    write_results(result, output, snapshot, ledger_root)
    return result


def dry_run(output):
    if Path(output).resolve().is_relative_to(OUTPUT.resolve()) or Path(output).resolve().is_relative_to(LEDGER.resolve()):
        raise ValueError('Dry-run cannot write the real evaluation directory')
    from .graphic_boundary_evaluation_fixture_v1 import fixture
    manifest, frozen, coverage = fixture(Path(output).parent / (Path(output).name + '-inputs'))
    result = score(manifest, frozen, coverage)
    result.update(data_kind='SYNTHETIC TEST DATA', status='NOT REAL BENCHMARK RESULTS')
    write_results(result, output)
    return result
