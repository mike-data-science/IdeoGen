import importlib.util
from pathlib import Path
import pytest

spec=importlib.util.spec_from_file_location('editorial_pilot',Path(__file__).parents[2]/'scripts/evaluate_editorial_pilot.py')
pilot=importlib.util.module_from_spec(spec); spec.loader.exec_module(pilot)


def test_equal_budget_and_duplicate_proposals_do_not_inflate_recall():
    a={'start_ms':0,'end_ms':10000}; b={'start_ms':20000,'end_ms':30000}
    result=pilot.evaluate({'reference_moments':[a,b],'variants':{'baseline':[a,a,b],'new':[a,b]}},2)
    assert result['variants']['baseline']['reference_recall']==.5
    assert result['variants']['new']['reference_recall']==1


def test_missing_references_are_unknown_and_shortfall_explicit():
    result=pilot.evaluate({'variants':{'empty':[]}},3)['variants']['empty']
    assert result['reference_recall'] is None
    assert result['shortfall']==3


@pytest.mark.parametrize('row',[{'start_ms':-1,'end_ms':10},{'start_ms':0,'end_ms':float('nan')},{'start_ms':True,'end_ms':2}])
def test_invalid_intervals_rejected(row):
    with pytest.raises(ValueError): pilot.evaluate({'reference_moments':[row]})
