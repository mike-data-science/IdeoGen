"""Append-only repair requests and explicit successor edges; no media or plan mutation."""
from dataclasses import replace
from datetime import datetime, timezone
from uuid import uuid4

from .contracts import RepairRequest, RepairChange

INTENT_FIELDS = ('source_identity', 'source_id', 'parent_short_id', 'triggering_review_id',
                 'requested_changes', 'reason_tags', 'note', 'evidence_refs', 'provenance')


def review_reference(entry):
    return entry.get('label_id') or f"embedded:{entry['example_id']}:human_labels:{entry['position']}"


def resolve_trigger(registry, parent_id, reference):
    matches = [{'label_id': row['label_id'], 'storage': 'standalone', 'label': row['label']}
               for row in registry.read('human_labels') if row['short_id'] == parent_id and row['label_id'] == reference]
    parent = next((row for row in registry.read('shorts') if row['short_id'] == parent_id), None)
    for example in registry.read('examples'):
        if not parent or example['short_id'] != parent_id or example['source_id'] != parent['source_id']:
            continue
        for position, label in enumerate(example['human_labels']):
            entry = {'label_id': None, 'example_id': example['example_id'], 'position': position,
                     'storage': 'embedded', 'label': label}
            if review_reference(entry) == reference:
                matches.append(entry)
    if len(matches) != 1 or matches[0]['label']['status'] != 'needs_fix':
        raise ValueError('triggering review must be an unambiguous Needs Fix judgment on the parent short')
    return matches[0]


def current_requests(records):
    current = {}
    for row in records:
        RepairRequest.from_dict(row)
        previous = current.get(row['repair_request_id'])
        if previous:
            if row['previous_record_id'] != previous['repair_record_id'] or row['revision'] != previous['revision'] + 1:
                raise ValueError('repair revision does not follow current record')
            if previous['status'] != 'requested' or row['status'] not in {'fulfilled', 'cancelled'}:
                raise ValueError('repair status transition is not permitted')
            if any(row[key] != previous[key] for key in INTENT_FIELDS):
                raise ValueError('repair intent is immutable; create a separate request')
        elif row['revision'] != 0:
            raise ValueError('repair revision has no initial request')
        current[row['repair_request_id']] = row
    return current


def _edges(current):
    edges = {}
    for row in current.values():
        if row['status'] != 'fulfilled':
            continue
        if row['successor_short_id'] in edges:
            raise ValueError('successor already has a direct parent')
        edges[row['successor_short_id']] = row
    return edges


def ancestry(short_id, edges):
    visited = set()
    depth = 0
    while True:
        if short_id in visited:
            raise ValueError('repair lineage cycle detected')
        visited.add(short_id)
        if short_id not in edges:
            return short_id, depth, visited
        short_id = edges[short_id]['parent_short_id']
        depth += 1


def validate_repair_append(registry, row, existing):
    current = current_requests(existing)
    shorts = {short['short_id']: short for short in registry.read('shorts')}
    parent = shorts.get(row['parent_short_id'])
    if not parent:
        raise ValueError('parent short must exist')
    if parent['source_id'] != row['source_id'] or not row['source_id']:
        raise ValueError('repair source must match the parent Dataset source')
    resolve_trigger(registry, parent['short_id'], row['triggering_review_id'])
    if row['revision'] == 0 and row['repair_request_id'] in current:
        raise ValueError('repair request already exists')
    current_requests([*existing, row])
    if row['status'] != 'fulfilled':
        return
    successor = shorts.get(row['successor_short_id'])
    if not successor or successor['short_id'] == parent['short_id']:
        raise ValueError('different registered successor short required')
    if successor['source_id'] != parent['source_id']:
        raise ValueError('successor must share the parent Dataset source')
    if successor['media']['sha256'] == parent['media']['sha256']:
        raise ValueError('identical media is not a corrected successor')
    edges = _edges(current)
    root, depth, ancestors = ancestry(parent['short_id'], edges)
    if successor['short_id'] in ancestors:
        raise ValueError('repair lineage cycle detected')
    if successor['short_id'] in edges:
        raise ValueError('successor already has a direct parent')
    if any(request['parent_short_id'] == successor['short_id'] for request in current.values()):
        raise ValueError('cannot reparent a short with existing repair history')
    if row['lineage_root_short_id'] != root or row['lineage_depth'] != depth + 1 or depth + 1 >= len(shorts):
        raise ValueError('lineage root/depth does not match recorded ancestry')
    if row.get('edit_log_id'):
        if not any(log['edit_log_id'] == row['edit_log_id'] and log['short_id'] in {parent['short_id'], successor['short_id']}
                   for log in registry.read('human_edits')):
            raise ValueError('edit log must belong to the parent or successor')


def create_repair_request(registry, *, source_identity, source_ids, parent_short_id, triggering_review_id,
                          requested_changes, reason_tags=None, note=None, evidence_refs=None,
                          repair_request_id=None, provenance=None):
    parent = next((row for row in registry.read('shorts') if row['short_id'] == parent_short_id), None)
    if not parent or parent['source_id'] not in source_ids:
        raise ValueError('parent short must exist in the verified native source context')
    resolve_trigger(registry, parent_short_id, triggering_review_id)
    request_id = repair_request_id or f'repair_{uuid4().hex}'
    record = RepairRequest('repair_request_v1', f'{request_id}:revision:0', request_id, 0, None,
                           source_identity, parent['source_id'], parent_short_id, triggering_review_id,
                           datetime.now(timezone.utc).isoformat(), 'requested', requested_changes,
                           reason_tags or [], note, evidence_refs or [], provenance or {'source': 'repair_library'})
    def existing_request():
        existing = current_requests(registry.read('repair_requests')).get(request_id)
        if existing and any(existing[key] != record.to_dict()[key] for key in INTENT_FIELDS):
            raise ValueError('repair request ID already identifies different intent')
        return RepairRequest.from_dict(existing) if existing else None
    previous = existing_request()
    if previous:
        return previous
    try:
        registry.append('repair_requests', record)
    except ValueError:
        previous = existing_request()
        if previous:
            return previous
        raise
    return record


def register_successor(registry, repair_request_id, successor_short_id, *, source_identity, edit_log_id=None):
    current = current_requests(registry.read('repair_requests'))
    row = current.get(repair_request_id)
    if not row:
        raise ValueError('repair request must exist')
    if row['source_identity'] != source_identity:
        raise ValueError('successor source identity does not match request; probable identities remain separate')
    if row['status'] == 'fulfilled' and row['successor_short_id'] == successor_short_id and row.get('edit_log_id') == edit_log_id:
        return RepairRequest.from_dict(row)
    if row['status'] != 'requested':
        raise ValueError('only requested repairs can register a successor')
    root, depth, _ = ancestry(row['parent_short_id'], _edges(current))
    record = replace(RepairRequest.from_dict(row), repair_record_id=f"{repair_request_id}:revision:{row['revision'] + 1}",
                     revision=row['revision'] + 1, previous_record_id=row['repair_record_id'],
                     created_at=datetime.now(timezone.utc).isoformat(), status='fulfilled',
                     successor_short_id=successor_short_id, lineage_root_short_id=root, lineage_depth=depth + 1,
                     edit_log_id=edit_log_id)
    registry.append('repair_requests', record)
    return record


def cancel_request(registry, repair_request_id):
    row = current_requests(registry.read('repair_requests')).get(repair_request_id)
    if not row:
        raise ValueError('repair request must exist')
    if row['status'] == 'cancelled':
        return RepairRequest.from_dict(row)
    if row['status'] != 'requested':
        raise ValueError('only requested repairs can be cancelled')
    record = replace(RepairRequest.from_dict(row), repair_record_id=f"{repair_request_id}:revision:{row['revision'] + 1}",
                     revision=row['revision'] + 1, previous_record_id=row['repair_record_id'],
                     created_at=datetime.now(timezone.utc).isoformat(), status='cancelled')
    registry.append('repair_requests', record)
    return record


def project_lineage(registry, short_id):
    shorts = {row['short_id']: row for row in registry.read('shorts')}
    if short_id not in shorts:
        raise ValueError('registered short not found')
    records = registry.read('repair_requests')
    current = current_requests(records)
    edges = _edges(current)
    for child_id, edge in edges.items():
        root, depth, _ = ancestry(child_id, edges)
        if edge['lineage_root_short_id'] != root or edge['lineage_depth'] != depth:
            raise ValueError('recorded lineage root/depth is inconsistent')
    incoming = edges.get(short_id)
    outgoing = [row for row in current.values() if row['parent_short_id'] == short_id]
    children = [row for row in outgoing if row['status'] == 'fulfilled']
    root, depth, _ = ancestry(short_id, edges)
    def relation(sid):
        row = shorts[sid]
        return {'short_id': sid, 'display_title': row.get('provenance', {}).get('display_title') or row.get('provenance', {}).get('title')}
    def request_info(row):
        return {'current': row, 'history': [entry for entry in records if entry['repair_request_id'] == row['repair_request_id']],
                'triggering_review': resolve_trigger(registry, row['parent_short_id'], row['triggering_review_id'])}
    return {'schema_version': 'repair_lineage_projection_v1', 'short_id': short_id,
            'lineage': {'current': relation(short_id), 'parent': relation(incoming['parent_short_id']) if incoming else None,
                        'root': relation(root), 'depth': depth, 'repair_request_id': incoming['repair_request_id'] if incoming else None,
                        'status': incoming['status'] if incoming else 'original',
                        'children': [{'short': relation(row['successor_short_id']), 'repair_request_id': row['repair_request_id'],
                                      'depth': row['lineage_depth']} for row in children]} if incoming or outgoing else None,
            'incoming_request': request_info(incoming) if incoming else None,
            'requests': [request_info(row) for row in outgoing]}
