import importlib.util
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('migration_restore',ROOT/'scripts/check_migration_restore_v1.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


def test_restore_checker_is_read_only_and_honest_about_missing_assets(tmp_path):
    before=list(tmp_path.iterdir())
    with patch.object(module.shutil,'which',return_value=None):rows=module.inspect(tmp_path,tmp_path/'home')
    assert list(tmp_path.iterdir())==before
    assert all(r['status'] in {'PASS','MISSING','OPTIONAL','UNKNOWN'} for r in rows)
    assert next(r for r in rows if r['area']=='regional_review_ledger')['status']=='MISSING'
    assert next(r for r in rows if r['area']=='gpu')['status']=='OPTIONAL'
    assert next(r for r in rows if r['area']=='empty_review_ledger')['status']=='UNKNOWN'


def test_checker_accepts_real_empty_ledger_without_inventing_labels(tmp_path):
    ledger=tmp_path/'data/experiments/regional_visual_ground_truth_v1/reviews.jsonl';ledger.parent.mkdir(parents=True);ledger.touch()
    with patch.object(module.shutil,'which',return_value=None):rows=module.inspect(tmp_path,tmp_path/'home')
    assert ledger.read_bytes()==b''
    assert next(r for r in rows if r['area']=='regional_review_ledger')['status']=='PASS'
