"""Durable resumable orchestration in the existing jobs SQLite database."""
from __future__ import annotations
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import json
import sqlite3
from uuid import uuid4
from .contracts import collection_config, PROFILE


def now():
    return datetime.now(timezone.utc).isoformat()

class CollectionStore:
    def __init__(self, db_path):
        self.path = Path(db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript('''
CREATE TABLE IF NOT EXISTS analysis_collections_v1(id TEXT PRIMARY KEY, document TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS analysis_collection_items_v1(collection_id TEXT NOT NULL,item_id TEXT NOT NULL,
 document TEXT NOT NULL,PRIMARY KEY(collection_id,item_id));
''')

    @contextmanager
    def connect(self):
        with sqlite3.connect(self.path, timeout=30) as db:
            yield db

    def create(self, config):
        value=collection_config(config)
        value.update(collection_id='analysis_collection_'+uuid4().hex[:16], created_at=now(), updated_at=now(),
                     status='DRAFT', profile=PROFILE, errors=[], discovery=[], provenance={'method':'automated_analyzer_v1'})
        with self.connect() as db:
            db.execute('INSERT INTO analysis_collections_v1 VALUES (?,?)',(value['collection_id'],json.dumps(value)))
        return value

    def get(self, collection_id):
        with self.connect() as db:
            row=db.execute('SELECT document FROM analysis_collections_v1 WHERE id=?',(collection_id,)).fetchone()
        if not row: raise KeyError(collection_id)
        return json.loads(row[0])

    def list(self):
        with self.connect() as db:
            rows=db.execute('SELECT document FROM analysis_collections_v1 ORDER BY id').fetchall()
        return sorted([json.loads(row[0]) for row in rows],key=lambda r:(r['created_at'],r['collection_id']),reverse=True)

    def update(self, collection_id, **changes):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT document FROM analysis_collections_v1 WHERE id=?',(collection_id,)).fetchone()
            if not row: raise KeyError(collection_id)
            value=json.loads(row[0]); value.update(changes,updated_at=now())
            db.execute('UPDATE analysis_collections_v1 SET document=? WHERE id=?',(json.dumps(value),collection_id))
        return value

    def items(self, collection_id):
        with self.connect() as db:
            rows=db.execute('SELECT document FROM analysis_collection_items_v1 WHERE collection_id=? ORDER BY item_id',(collection_id,)).fetchall()
        return [json.loads(r[0]) for r in rows]

    def pending_acquisitions(self, collection_id):
        # Item checkpoints are authoritative; a process can die before updating the collection hint.
        return [r['item_id'] for r in self.items(collection_id) if r.get('acquisition_analysis_pending') and r.get('media')]

    def save_item(self, collection_id, row):
        row={**row,'updated_at':now()}
        with self.connect() as db:
            db.execute('INSERT INTO analysis_collection_items_v1 VALUES (?,?,?) ON CONFLICT(collection_id,item_id) DO UPDATE SET document=excluded.document',
                       (collection_id,row['item_id'],json.dumps(row)))
        return row

    def command(self, collection_id, action):
        if action not in {'start','pause','resume','retry'}: raise ValueError('Unknown collection action')
        value=self.get(collection_id)
        if action=='retry':
            for row in self.items(collection_id):
                if row['state']=='FAILED':
                    row.update(state=row.get('last_successful_state','DISCOVERED'),error=None)
                    self.save_item(collection_id,row)
        return self.update(collection_id,status='PAUSED' if action=='pause' else 'QUEUED')

    def report(self, collection_id):
        value=self.get(collection_id); items=self.items(collection_id)
        statistics={name:sum(bool(row.get(key)) for row in items) for name,key in
                    [('downloaded','media'),('analyzed','analysis'),('reverse_engineered','reference_dna'),('matched','matched_source_id')]}
        statistics.update(discovered=len(items), failed=sum(r['state']=='FAILED' for r in items),
                          needs_review=sum(r['role']=='reference' for r in items),
                          complete=sum(r['state']=='COMPLETE' for r in items))
        return {**value,'statistics':statistics,'item_count':len(items)}
