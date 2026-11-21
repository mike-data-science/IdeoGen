#!/usr/bin/env python3
"""Join frozen truth only after both independently sealed ORB prediction files exist."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pipeline'))
from ideogen_pipeline.visual_provenance.orb_source_retrieval_evaluation_v1 import evaluate
if __name__=='__main__':
 from ideogen_pipeline.visual_provenance.orb_source_retrieval_v1 import OUT,ROOT,verify_seal,read,sha
 policy=verify_seal(read(OUT/'evaluation_protocol.json'))
 if policy['evaluator_sha256']!=sha(ROOT/'pipeline/ideogen_pipeline/visual_provenance/orb_source_retrieval_evaluation_v1.py'):raise ValueError('Preregistered evaluator changed')
 print(json.dumps(evaluate(),indent=2))
