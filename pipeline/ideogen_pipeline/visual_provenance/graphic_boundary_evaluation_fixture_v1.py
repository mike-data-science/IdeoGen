"""Explicit synthetic fixture for evaluator plumbing; never a benchmark or detector input."""
from pathlib import Path
import json
import cv2
import numpy as np

from .graphic_boundary_truth_v1 import Store, VERSION, digest, file_hash, freeze, immutable_json


def fixture(root, complete=True):
    from .graphic_boundary_evaluation_v1 import check_coverage, validate_snapshot
    root = Path(root);root.mkdir(parents=True, exist_ok=False)
    assets = {}
    shape = [512, 512, 3]
    graphic = np.zeros((512, 512), np.uint8);graphic[100:251, 100:251] = 255
    for name, image in [('current', graphic), ('eroded', cv2.erode(graphic, np.ones((3, 3), np.uint8))),
                        ('expanded', cv2.dilate(graphic, np.ones((3, 3), np.uint8)))]:
        path = root / (name + '.png');cv2.imwrite(str(path), image)
        assets[name] = {'path': str(path.resolve()), 'sha256': file_hash(path), 'kind': 'MACHINE_MASK'}
    frame = np.full((512, 512, 3), 24, np.uint8);frame[100:251,100:251] = [90,110,160]
    path = root / 'frame.png';cv2.imwrite(str(path), frame)
    assets['frame'] = {'path': str(path.resolve()), 'sha256': file_hash(path), 'kind': 'FRAME'}
    items = []
    for index in range(4):
        items.append({'candidate_id': 'synthetic_' + str(index), 'source_family': 'synthetic_family_' + str(index % 2),
                      'split': 'DEVELOPMENT_CONTROL' if index == 3 else 'HOLDOUT', 'frame_id': 'synthetic:' + str(index),
                      'timestamp_ms': 1000, 'bbox': [0, 0, 1, 1], 'title': 'SYNTHETIC TEST DATA ' + str(index),
                      'shape': shape, 'frames': [{'delta_ms': 0, 'timestamp_ms': 1000, 'image_id': 'frame'}],
                      'control_role': 'face' if index == 1 else None,
                      'machine': {'semantic': 'CONFIRMED_GRAPHIC_OVERLAY', 'masks': {p: {'asset_id': p} for p in ('current','eroded','expanded')},
                                  'orb': None, 'geometry': None}})
    seal = {'sealed_at': '2020-01-01T00:00:00+00:00', 'review_items_digest': digest(items),
            'hashes': {r['path']: r['sha256'] for r in assets.values()}}
    seal_path = root / 'prediction_seal.json';immutable_json(seal_path, seal)
    manifest = {'version': VERSION, 'prediction_sealed_at': seal['sealed_at'], 'items': items, 'assets': assets,
                'prediction_seal': {'path': str(seal_path.resolve()), 'sha256': file_hash(seal_path)}}
    path = root / 'review_manifest.json';immutable_json(path, manifest)
    store = Store(path, root / 'private')
    for index, item in enumerate(items[:4 if complete else 1]):
        semantic = ['GRAPHIC','PERSON','CANNOT_TELL','GRAPHIC'][index]
        store.submit(item['candidate_id'], 'Synthetic reviewer', 'SEMANTIC', 0, {'semantic_class': semantic})
        payload = {'mask_decision': 'MASK' if semantic == 'GRAPHIC' else 'DO_NOT_MASK' if semantic == 'PERSON' else 'UNKNOWN',
                   'boundary_type': 'exact_polygon' if index == 0 else 'approximate_polygon' if index == 3 else 'semantic_only',
                   'temporal_identity': 'UNKNOWN', 'screen_locked': 'UNKNOWN', 'confidence': 'HIGH'}
        if semantic == 'GRAPHIC':
            payload.update(polygon=[[100/511,100/511],[250/511,100/511],[250/511,250/511],[100/511,250/511]], outside_polygon='SCENE_CHECKED', boundary_action='REDRAW')
        store.submit(item['candidate_id'], 'Synthetic reviewer', 'COMPLETE', 1, payload)
    freeze(store, 'Synthetic reviewer', root / 'freeze', allow_partial=not complete)
    if not complete:return store,root/'freeze/truth.json'
    return validate_snapshot(root / 'freeze/truth.json', store.root)
