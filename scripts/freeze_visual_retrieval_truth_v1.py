#!/usr/bin/env python3
"""Explicit evaluator-only freeze. Default audits; never modifies reviews or candidates."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pipeline'))
from ideogen_pipeline.visual_provenance.retrieval_truth_bridge_v1 import audit,freeze,load

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--freeze',action='store_true',help='Create an exclusive immutable snapshot after prerequisite checks')
    mode.add_argument('--verify',action='store_true',help='Verify an existing frozen snapshot and every pinned input')
    args=parser.parse_args()
    try:result=freeze() if args.freeze else load()['summary'] if args.verify else audit()['summary']
    except (ValueError,OSError,KeyError) as e:parser.exit(1,'ABORT: '+str(e)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
