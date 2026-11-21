#!/usr/bin/env python3
"""Explicitly freeze append-only reviews; no evaluation or model execution."""
import argparse
from pathlib import Path
from ideogen_pipeline.visual_provenance.graphic_boundary_truth_v1 import Store,MANIFEST,LEDGER,freeze

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reviewer',required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--manifest',type=Path,default=MANIFEST);parser.add_argument('--ledger-root',type=Path,default=LEDGER)
    parser.add_argument('--allow-partial',action='store_true')
    args=parser.parse_args();result=freeze(Store(args.manifest,args.ledger_root),args.reviewer,args.output,args.allow_partial)
    print('Frozen',result['completed'],'/',result['items_expected'],'reviews under',args.output)
