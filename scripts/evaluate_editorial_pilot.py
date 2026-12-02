"""Offline comparison of equal-budget selections against human-marked moments.

Input: {reference_moments:[{start_ms,end_ms}], variants:{name:[{start_ms,end_ms}]}}.
This measures temporal recovery, never virality, audience understanding or revenue.
Run: python scripts/evaluate_editorial_pilot.py pilot.json --budget 3
"""
from __future__ import annotations
import argparse
import json
import math
from pathlib import Path


def interval(row):
    a, b = row.get('start_ms'), row.get('end_ms')
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in (a,b)) or a < 0 or b <= a:
        raise ValueError('Intervals require finite 0 <= start_ms < end_ms')
    return float(a), float(b)


def overlap(left, right):
    a,b=interval(left); c,d=interval(right)
    intersection=max(0,min(b,d)-max(a,c))
    return intersection / (max(b,d)-min(a,c))


def evaluate(data, budget=3, minimum_iou=.3):
    if isinstance(budget,bool) or not isinstance(budget,int) or not 1<=budget<=100:
        raise ValueError('budget must be an integer from 1 to 100')
    if isinstance(minimum_iou,bool) or not isinstance(minimum_iou,(int,float)) or not math.isfinite(minimum_iou) or not 0<minimum_iou<=1:
        raise ValueError('minimum_iou must be in (0,1]')
    references=data.get('reference_moments',[])
    variants=data.get('variants',{})
    if not isinstance(references,list) or not isinstance(variants,dict):
        raise ValueError('reference_moments must be a list and variants an object')
    if len(references)>10000 or len(variants)>20: raise ValueError('Pilot input exceeds limits')
    for row in references: interval(row)
    result={}
    for name, candidates in variants.items():
        if not isinstance(candidates,list): raise ValueError('Variant must be a list in ranked order')
        for row in candidates: interval(row)
        chosen=candidates[:budget]
        matches=[i for i,ref in enumerate(references) if any(overlap(ref,c)>=minimum_iou for c in chosen)]
        result[name]={'proposals_evaluated':len(chosen),'reference_moments_recovered':len(matches),
            'reference_recall':len(matches)/len(references) if references else None,
            'matched_reference_indices':matches,'shortfall':max(0,budget-len(chosen))}
    return {'schema_version':1,'budget':budget,'minimum_temporal_iou':minimum_iou,
        'reference_moments':len(references),'variants':result,
        'limits':['Temporal recovery only; references must be marked before inspecting variants.',
                  'Human comprehension, interest, edit time and factual accuracy require separate observations.',
                  'A small pilot is not commercial validation.']}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path); parser.add_argument('--budget',type=int,default=3)
    args=parser.parse_args()
    print(json.dumps(evaluate(json.loads(args.input.read_text(encoding='utf-8')),args.budget),indent=2))
