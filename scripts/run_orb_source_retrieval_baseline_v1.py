#!/usr/bin/env python3
"""Prepare/run the isolated ORB benchmark. No truth joins in this process."""
import argparse,json,sys,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pipeline'))
from ideogen_pipeline.visual_provenance.orb_source_retrieval_v1 import prepare,run,OUT,ROOT,sha
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare',action='store_true');p.add_argument('--run',action='store_true');args=p.parse_args()
if not args.prepare and not args.run:p.error('Choose --prepare and/or --run')
try:
 subprocess.run([sys.executable,str(ROOT/'scripts/freeze_visual_retrieval_truth_v1.py'),'--verify'],check=True,stdout=subprocess.DEVNULL)
 if args.prepare:print(json.dumps(prepare(OUT,sha(ROOT/'artifacts/visual_retrieval_truth_v1/truth_manifest.json')),indent=2))
 if args.run:print(json.dumps(run(),indent=2))
except (ValueError,OSError,subprocess.CalledProcessError) as e:p.exit(1,'ABORT: '+str(e)+'\n')
