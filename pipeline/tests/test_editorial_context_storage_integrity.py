from concurrent.futures import ThreadPoolExecutor
import sqlite3
from ideogen_pipeline import editorial_context as context


def save(path,index=0):
    return context.save_note(path,creator_id='alice',text=f'Alice chess tournament round {index}',kind='fact',
        source_url='manual:editor',source_quote='Alice chess tournament',observed_at=100+index,approved=True)


def test_concurrent_first_use_keeps_all_approved_notes(tmp_path):
    path=tmp_path/'nested'/'context.sqlite3'
    with ThreadPoolExecutor(max_workers=4) as pool:
        notes=list(pool.map(lambda index:save(path,index),range(8)))
    assert len({note['id'] for note in notes})==8
    assert len(context.list_notes(path,'alice'))==8
    assert context.list_notes(path,'bob')==[]


def test_corrupt_stored_types_are_excluded_and_remain_safe_to_list(tmp_path):
    path=tmp_path/'context.sqlite3'
    one,two=save(path),save(path,1)
    with sqlite3.connect(path) as db:
        db.execute('UPDATE editorial_notes SET observed_at=? WHERE id=?',('not-a-timestamp',one['id']))
        db.execute('UPDATE editorial_notes SET source_quote=? WHERE id=?',(b'\xff\xfe',two['id']))
    assert context.retrieve_context(path,creator_id='alice',transcript='Alice chess tournament',as_of=500)==[]
    assert len(context.list_notes(path,'alice'))==2


def test_retrieval_scan_limit_is_reported_without_claiming_full_history(tmp_path,monkeypatch):
    path=tmp_path/'context.sqlite3'
    for index in range(3): save(path,index)
    monkeypatch.setattr(context,'MAX_RETRIEVAL_SCAN',2)
    notes=context.retrieve_context(path,creator_id='alice',transcript='Alice chess tournament',as_of=500)
    assert len(notes)==2
    assert all(note['scan_truncated'] and note['scanned_note_count']==2 for note in notes)
    assert sum(len(note['excerpt']) for note in notes)<=context.MAX_TOTAL_EXCERPT_BUDGET
