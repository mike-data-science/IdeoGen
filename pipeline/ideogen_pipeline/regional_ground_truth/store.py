"""Append-only experimental ledger, with server-enforced blind-before-reveal."""
import copy
from datetime import datetime, timezone
from ideogen_pipeline.file_locks import acquire_file_lock
import json
import os
from pathlib import Path
from ..run_evidence_manifest import digest
from .schema import VERSION, SOURCE_CLASSES, decision, reviewer_id, interval, timestamp
from .schema_v2 import VERSION as V2, decision_v2, target_for, review_decision


class ReviewStore:
    def __init__(self, root):
        self.root = Path(root)
        self.manifest = json.loads((self.root / 'ground_truth_manifest.json').read_text())
        self.items = {item['item_id']: item for item in self.manifest['items']}

    def rows(self):
        path = self.root / 'reviews.jsonl'
        return self._decode(path.read_text()) if path.exists() else []

    def _decode(self, text):
        rows = [json.loads(line) for line in text.splitlines() if line.strip()]
        previous = None
        for row in rows:
            if row['provenance']['benchmark_version'] != self.manifest['benchmark_version']:
                raise ValueError('Review belongs to a different frozen benchmark version')
            if row['ledger_previous_sha256'] != previous or row['review_id'] != 'truth_' + digest({k: v for k, v in row.items() if k != 'review_id'}):
                raise ValueError('Review ledger integrity check failed')
            previous = row['review_id']
        return rows

    def latest(self, item_id, reviewer, rows=None):
        reviewer = reviewer_id(reviewer)
        return next((copy.deepcopy(r) for r in reversed(self.rows() if rows is None else rows) if r['item_id'] == item_id and r['reviewer']['id'] == reviewer), None)

    def public_item(self, item_id, reviewer):
        item = self.items[item_id]
        result = {k: copy.deepcopy(item[k]) for k in ['item_id', 'title', 'edited_media_id', 'edited_timestamp_ms', 'edited_duration_ms', 'region', 'edited_media_hash', 'source_media_hash', 'query_image_hash', 'preview_frames'] if k in item}
        result['review'] = self.latest(item_id, reviewer)
        result['target'] = target_for(item['region'])
        result.pop('source_media_hash', None)
        if result['review']:
            result['review_view'] = {key: review_decision(result['review'], key) for key in ['blind_review', 'assisted_review']}
        if result['review'] and result['review']['machine_evidence_revealed']:
            result['machine'] = copy.deepcopy(item['machine'])
            result['source_media_hash'] = item.get('source_media_hash')
        return result

    def submit(self, item_id, reviewer, action, expected_revision, payload):
        reviewer = reviewer_id(reviewer)
        item = self.items[item_id]
        # No production ledger path can be supplied by an HTTP caller.
        with (self.root / 'reviews.jsonl').open('a+', encoding='utf-8') as stream:
            acquire_file_lock(stream)
            stream.seek(0)
            rows = self._decode(stream.read())
            prior = self.latest(item_id, reviewer, rows)
            revision = prior['provenance']['review_revision'] if prior else 0
            v2 = prior['schema_version'] == V2 if prior else payload.get('contract_version') == V2
            if expected_revision != revision:
                raise ValueError('Review changed in another tab; reload before saving')
            if action == 'BLIND':
                if prior:
                    raise ValueError('The initial blind decision is immutable')
                row = {'schema_version': V2 if v2 else VERSION, 'item_id': item_id, 'edited_media_id': item['edited_media_id'], 'edited_timestamp_ms': item['edited_timestamp_ms'], 'region': item['region'],
                       'blind_review': decision_v2(payload.get('blind_review'), item) if v2 else decision(payload.get('blind_review')), 'machine_evidence_revealed': False, 'assisted_review': None,
                       'source_timestamp': {'candidate_ms': None, 'correct': None, 'corrected_ms': None}, 'interval': interval(payload.get('interval'),item), 'blind_interval': interval(payload.get('interval'),item), 'interval_review_state': 'BLIND', 'completed': False,
                       'provenance': {'benchmark_version': self.manifest['benchmark_version'], 'source_media_hash': item['source_media_hash'], 'edited_media_hash': item['edited_media_hash'], 'query_image_hash': item['query_image_hash'], 'review_revision': 1}}
            else:
                if not prior:
                    raise ValueError('Save a blind decision before revealing or completing')
                row = copy.deepcopy(prior)
                if action == 'REVEAL':
                    if row['machine_evidence_revealed']:
                        raise ValueError('Machine evidence was already revealed')
                    row['machine_evidence_revealed'] = True
                    row['completed'] = False
                    row['source_timestamp']['candidate_ms'] = item['machine']['candidate_ms']
                elif action == 'COMPLETE':
                    if row['machine_evidence_revealed']:
                        row['assisted_review'] = decision_v2(payload.get('assisted_review'), item, revealed=True) if v2 else decision(payload.get('assisted_review'))
                        source = payload.get('source_timestamp') or {}
                        correct = {'CORRECT': 'YES', 'INCORRECT': 'NO', 'UNKNOWN': 'CANT_TELL'}[row['assisted_review']['candidate_source_time_result']] if v2 else source.get('correct')
                        if correct not in {'YES', 'NO', 'CANT_TELL'}:
                            raise ValueError('Confirm the candidate source time, or choose Can’t tell')
                        corrected = timestamp(source['corrected_ms']) if correct == 'NO' and source.get('corrected_ms') is not None else None
                        if correct == 'YES' and item['machine']['candidate_ms'] is None:
                            raise ValueError('There is no candidate source timestamp to confirm')
                        if correct == 'NO' and corrected == item['machine']['candidate_ms']:
                            raise ValueError('A corrected time must differ from the rejected candidate')
                        if corrected is not None and not any(a <= corrected <= b for a, b in item['machine']['windows']):
                            raise ValueError('Corrected time is outside the frozen source search windows')
                        row['source_timestamp'] = {'candidate_ms': item['machine']['candidate_ms'], 'correct': correct, 'corrected_ms': corrected}
                    else:
                        if payload.get('assisted_review'):
                            raise ValueError('An assisted decision requires an explicit machine reveal')
                        if v2 and row['blind_review']['pixel_provenance'] != 'UNKNOWN':
                            raise ValueError('A final provenance claim needs source comparison; otherwise choose UNKNOWN')
                        row['source_timestamp']['correct'] = 'CANT_TELL'
                    row['interval'] = interval(payload.get('interval'), item)
                    row['interval_review_state'] = 'MACHINE_ASSISTED' if row['machine_evidence_revealed'] else 'BLIND'
                    row['completed'] = True
                else:
                    raise ValueError('Unknown review action')
                row['provenance']['review_revision'] = revision + 1
            fields = ['pixel_provenance', 'provenance_confidence', 'composition'] if v2 else ['classification', 'regional_provenance', 'confidence']
            row['decision_changed'] = bool(row['assisted_review'] and any(row['assisted_review'][k] != row['blind_review'][k] for k in fields))
            row['reviewer'] = {'id': reviewer, 'reviewed_at': datetime.now(timezone.utc).isoformat()}
            row['ledger_previous_sha256'] = rows[-1]['review_id'] if rows else None
            row.pop('review_id', None)
            row['review_id'] = 'truth_' + digest(row)
            stream.seek(0, 2)
            stream.write(json.dumps(row, sort_keys=True, ensure_ascii=False, allow_nan=False) + '\n')
            stream.flush()
            os.fsync(stream.fileno())
        return row
