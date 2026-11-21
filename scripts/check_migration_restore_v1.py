"""Read-only restore checks; never installs, starts workers, downloads or mutates data."""
import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def inspect(root,home):
    root=Path(root).resolve();home=Path(home).expanduser();checks=[]
    def add(area,status,detail):checks.append({'area':area,'status':status,'detail':detail})
    required=['pipeline/ideogen_pipeline/system_lab_sandbox/runner.py','pipeline/ideogen_pipeline/regional_ground_truth/schema_v2.py','pipeline/ideogen_pipeline/run_evidence_manifest.py','app/src/components/SystemLab.tsx','backend/server.py']
    for p in required:add('code/'+p,'PASS' if (root/p).is_file() else 'MISSING',p)
    add('python_version','PASS' if sys.version_info>=(3,11) else 'MISSING',sys.version.split()[0])
    for name in ['fastapi','uvicorn','pytest','numpy','opencv-python-headless','jsonschema','python-multipart']:
        try:add('python/'+name,'PASS',importlib.metadata.version(name))
        except importlib.metadata.PackageNotFoundError:add('python/'+name,'MISSING','Not installed in this interpreter')
    for name in ['node','npm','ffmpeg','git']:
        add('binary/'+name,'PASS' if shutil.which(name) else 'MISSING',shutil.which(name) or 'Not found')
    add('node_dependencies','PASS' if (root/'app/node_modules/typescript/package.json').is_file() else 'MISSING','Run npm ci explicitly; no installation attempted')
    gpu=shutil.which('nvidia-smi')
    if gpu:
        p=subprocess.run([gpu,'--query-gpu=name,driver_version,memory.total','--format=csv,noheader'],capture_output=True,text=True,timeout=10)
        add('gpu','PASS' if p.returncode==0 else 'UNKNOWN',p.stdout.strip() if p.returncode==0 else 'GPU query failed')
    else:add('gpu','OPTIONAL','No nvidia-smi; metadata/replay paths can run CPU-only')
    for area,path in [('gold',root/'gold'),('dataset_registry',root/'data/dataset_registry/ideogen_dataset'),('regional_review_ledger',root/'data/experiments/regional_visual_ground_truth_v1/reviews.jsonl'),('legacy_review_ledger',root/'data/dataset_registry/ideogen_dataset/multimodal_observation_reviews_v1.jsonl'),('job_home',home/'jobs'),('database',home/'db.sqlite3'),('model_assets',home/'models'),('experiment_outputs',root/'artifacts/regional_visual_provenance_v1/results.json')]:
        add(area,'PASS' if path.exists() else 'MISSING',str(path))
    add('empty_review_ledger','UNKNOWN','An empty existing ledger may be legitimate after reset; never synthesize or restore labels from machine predictions.')
    add('absolute_paths','UNKNOWN','Legacy job/CAS locators may refer to /data/IDEOGEN and /data/ideogen. Restore matching mount paths or use the existing portable registry relink tooling after checksum verification.')
    add('secrets','OPTIONAL','Credentials deliberately excluded from Git; restore private configuration separately. No secret values inspected.')
    add('sandbox_isolation','UNKNOWN','Replay requires Linux Landlock ABI >=3 and libseccomp; runner fails closed if unavailable. No probe worker executed.')
    return checks


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',default=str(Path(__file__).resolve().parents[1]));p.add_argument('--home',default=os.environ.get('IDEOGEN_HOME','/data/ideogen'));p.add_argument('--json',action='store_true');p.add_argument('--strict',action='store_true');args=p.parse_args(argv)
    checks=inspect(args.root,args.home)
    if args.json:print(json.dumps({'schema_version':'migration_restore_check_v1','read_only':True,'checks':checks},indent=2))
    else:
        for r in checks:print(f"{r['status']:8} {r['area']}: {r['detail']}")
    return int(args.strict and any(r['status']=='MISSING' for r in checks))

if __name__=='__main__':raise SystemExit(main())
