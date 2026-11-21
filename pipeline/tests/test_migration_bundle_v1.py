import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import pytest

spec = importlib.util.spec_from_file_location('migration_bundle', Path(__file__).resolve().parents[2] / 'scripts/migration_bundle_v1.py')
bundle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bundle)
plan_spec = importlib.util.spec_from_file_location('migration_plan', Path(__file__).resolve().parents[2] / 'scripts/prepare_pre_migration_checkpoint_v1.py')
planner = importlib.util.module_from_spec(plan_spec)
plan_spec.loader.exec_module(planner)


def entry(path, relative='human_truth/reviews.jsonl', **extra):
    st = path.stat()
    return dict(source_location=str(path), relative_path=relative, restore_location='/data/app/' + path.name,
                size_bytes=st.st_size, mtime_ns=st.st_mtime_ns, reproducible=False, reason='test', **extra)


def test_capture_dedup_is_independent_and_restore_is_safe(tmp_path):
    source = tmp_path / 'source'; source.mkdir()
    a = source / 'a'; b = source / 'b'; a.write_text('unique human evidence'); b.write_text(a.read_text())
    os.utime(a,ns=(1_000_000_123,1_000_000_123))
    os.utime(b,ns=(2_000_000_456,2_000_000_456))
    pack = tmp_path / 'pack'
    bundle.capture({'repository':str(source), 'files':[entry(a),entry(b,'datasets/b')]}, pack)
    assert a.stat().st_ino != (pack/'human_truth/reviews.jsonl').stat().st_ino
    assert (pack/'human_truth/reviews.jsonl').stat().st_ino == (pack/'datasets/b').stat().st_ino
    assert bundle.verify(pack)['status'] == 'PASS'
    dest = tmp_path/'restore'
    assert bundle.restore(pack,dest)['actions'][0]['action']=='WOULD_COPY'
    assert not dest.exists()
    bundle.restore(pack,dest,True)
    assert (dest/'data/app/a').read_text()==a.read_text()
    assert (dest/'data/app/a').stat().st_mtime_ns==a.stat().st_mtime_ns
    assert (dest/'data/app/b').stat().st_mtime_ns==b.stat().st_mtime_ns
    assert bundle.verify(pack,dest)['status']=='PASS'
    os.utime(dest/'data/app/b',ns=(9,9))
    assert bundle.verify(pack,dest)['status']=='FAIL'
    assert bundle.restore(pack,dest)['actions'][1]['action']=='WOULD_RESTORE_METADATA'
    bundle.restore(pack,dest,True)
    assert bundle.verify(pack,dest)['status']=='PASS'
    (dest/'data/app/a').write_text('new state')
    assert bundle.verify(pack,dest)['status']=='FAIL'
    with pytest.raises(ValueError,match='overwrite'):bundle.restore(pack,dest,True)
    assert a.read_text()=='unique human evidence'


def test_traversal_changed_sources_and_existing_pack_refused(tmp_path):
    with pytest.raises(ValueError):bundle.safe(tmp_path,'../outside')
    a=tmp_path/'a';a.write_text('before');e=entry(a);a.write_text('different')
    with pytest.raises(ValueError,match='changed'):bundle.capture({'repository':str(tmp_path/'repo'),'files':[e]},tmp_path/'pack')
    with pytest.raises(ValueError,match='new directory'):bundle.capture({'repository':str(tmp_path/'repo'),'files':[]},tmp_path/'pack')


def test_online_sqlite_backup_and_private_restore(tmp_path):
    db=tmp_path/'live.sqlite3'
    with sqlite3.connect(db) as con:
        con.execute('PRAGMA journal_mode=WAL');con.execute('CREATE TABLE truth(id INTEGER)');con.execute('INSERT INTO truth VALUES (80)');con.commit()
        pack=tmp_path/'pack'
        bundle.capture({'repository':str(tmp_path/'repo'),'files':[entry(db,sqlite_snapshot=True)]},pack)
    copied=pack/'human_truth/reviews.jsonl'
    with sqlite3.connect(copied) as con:assert con.execute('SELECT id FROM truth').fetchone()==(80,)
    assert bundle.verify(pack)['status']=='PASS'
    manifest=json.loads((pack/'MANIFEST.json').read_text());manifest['files'][0]['private']=True
    (pack/'MANIFEST.json').write_text(json.dumps(manifest))
    assert bundle.restore(pack,tmp_path/'restore',True)['actions'][0]['action']=='PRIVATE_MANUAL_RESTORE'
    bundle.seal(pack)
    with pytest.raises(FileExistsError):bundle.seal(pack)


def test_tampering_and_symlink_destination_rejected(tmp_path):
    source=tmp_path/'a';source.write_text('truth');pack=tmp_path/'pack'
    bundle.capture({'repository':str(tmp_path/'repo'),'files':[entry(source)]},pack)
    (pack/'human_truth/reviews.jsonl').write_text('wrong')
    assert bundle.verify(pack)['status']=='FAIL'
    with pytest.raises(ValueError,match='verification'):bundle.restore(pack,tmp_path/'restore',True)
    (tmp_path/'alias').symlink_to(pack,target_is_directory=True)
    with pytest.raises(ValueError,match='symlink'):bundle.safe(tmp_path,'alias/anything')


@pytest.mark.parametrize('name,expected',[
    ('pipeline/ideogen_pipeline/visual_provenance/new.py','A_MUST_COMMIT'),
    ('app/src/components/systemLab/New.tsx','A_MUST_COMMIT'),
    ('data/human_reviews/graphic_boundary_truth_v1/reviews.jsonl','C_BUNDLE_ONLY'),
    ('cookies.txt','C_BUNDLE_ONLY'),
    ('artifacts/sscd_source_retrieval_baseline_v1/embedding_manifest.json','C_BUNDLE_ONLY'),
])
def test_source_and_private_ownership(name,expected):
    assert planner.category(name,'??')[0]==expected


def test_truth_and_model_restore_identity():
    p=planner.ROOT/'data/experiments/visual_retrieval_truth_v1/truth_snapshot.json'
    assert planner.destination(p).startswith('human_truth/')
    p=planner.ROOT/'data/experiments/sscd_source_retrieval_baseline_v1/models/model.pt'
    assert planner.destination(p)=='models/sscd/model.pt'


def test_verified_resume_preserves_partial_copy_and_refuses_corruption(tmp_path):
    a=tmp_path/'a'; a.write_text('evidence')
    b=tmp_path/'b'; b.write_text('later')
    plan={'repository':str(tmp_path/'repo'),'files':[entry(a),entry(b,'datasets/b')]}
    pack=tmp_path/'pack'; (pack/'human_truth').mkdir(parents=True)
    copied=pack/'human_truth/reviews.jsonl'; copied.write_text(a.read_text())
    copied.write_text('tampered')
    with pytest.raises(ValueError,match='mismatch'): bundle.capture(plan,pack,resume=True)
    copied.write_text(a.read_text())
    assert bundle.capture(plan,pack,resume=True)['files']==2
    assert bundle.verify(pack)['status']=='PASS'
    assert a.read_text()=='evidence'
    with pytest.raises(ValueError,match='unsealed'):bundle.capture(plan,pack,resume=True)


def test_restricted_read_is_explicit_and_never_changes_source(tmp_path,monkeypatch):
    source=tmp_path/'restricted'; source.write_text('private metadata')
    def denied(*args): raise PermissionError('restricted source')
    monkeypatch.setattr(bundle.shutil,'copyfile',denied)
    with pytest.raises(PermissionError):bundle.copy_source(source,tmp_path/'dest')
    calls=[]
    def elevated(command,stdout,check):
        calls.append(command); stdout.write(source.read_bytes())
    monkeypatch.setattr(bundle.subprocess,'run',elevated)
    bundle.copy_source(source,tmp_path/'dest',sudo_read=True)
    assert calls==[['sudo','-n','cat','--',str(source)]]
    assert (tmp_path/'dest').read_bytes()==source.read_bytes()
