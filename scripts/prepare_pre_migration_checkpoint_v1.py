"""Inventory only: explicit Git ownership and non-Git migration copy plan."""
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/pre_migration_checkpoint'
SOURCE_ROOTS = {'app', 'backend', 'pipeline', 'scripts', 'docs', '.agents', '.codex', '.github', 'examples', 'templates'}
SOURCE_SUFFIXES = {'.py', '.ts', '.tsx', '.js', '.mjs', '.css', '.json', '.md', '.txt', '.sh', '.toml', '.yaml', '.yml', '.html', '.sql', '.svg'}
RESEARCH = ['docs/research/source-notes/claude.txt', 'docs/research/source-notes/claudev2.md', 'docs/research/source-notes/gemini.txt', 'docs/research/source-notes/gemini_deep.txt', 'docs/research/source-notes/geminiv2.md', 'docs/research/source-notes/perplexity.md', 'docs/research/source-notes/perplexity2.md', 'system lab check']
PRIVATE = re.compile(r'(^|/)(cookies[^/]*|\.env(?:\..*)?|instagram\.json|laptop-worker-pairing\.txt)$', re.I)
JUNK = {'__pycache__', '.pytest_cache', 'node_modules', '.venv', 'venv', '.git'}


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def category(name, state):
    p = Path(name)
    if state.strip() == 'D':
        return 'E_TEMP_DELETE_CANDIDATE', 'Already deleted before task; historical Git bytes retained'
    if name.startswith('artifacts/pre_migration_checkpoint/'):
        return 'B_SHOULD_COMMIT', 'Small migration contract and classification'
    if PRIVATE.search(name) or name.startswith(('data/', '.ideogen/')) or name == 'system lab check':
        return 'C_BUNDLE_ONLY', 'Persistent/private state; copied without reinterpretation'
    if name.startswith('artifacts/'):
        return 'C_BUNDLE_ONLY', 'Full frozen experiment tree; compact protocols separately selected for Git'
    if p.parts[0] in SOURCE_ROOTS and p.suffix in SOURCE_SUFFIXES:
        return 'A_MUST_COMMIT', 'Implementation, tests, schema, configuration or documentation'
    if name == '.gitignore':
        return 'A_MUST_COMMIT', 'Source/runtime ownership exclusions'
    return 'C_BUNDLE_ONLY', 'Preserve uncertain unique local work rather than discard'


def destination(path):
    if path.is_relative_to(ROOT):
        r = path.relative_to(ROOT).as_posix()
        if PRIVATE.search(r):return 'local_config/PRIVATE_LOCAL/repository/' + r
        if r.startswith('gold/'):return r
        if r.startswith('data/human_reviews/') or r.startswith('data/experiments/regional_visual_ground_truth_v1/') or r.startswith('data/experiments/visual_retrieval_truth_v1/'):
            return 'human_truth/repository/' + r
        if r.startswith('data/experiments/sscd_source_retrieval_baseline_v1/models/'):
            return 'models/sscd/' + path.name
        if r.startswith('data/experiments/sscd_source_retrieval_baseline_v1/'):
            return 'caches/sscd/' + path.relative_to(ROOT/'data/experiments/sscd_source_retrieval_baseline_v1').as_posix()
        if r.startswith('data/experiments/bounded_temporal_localization_v1/'):
            return 'caches/temporal/' + path.relative_to(ROOT/'data/experiments/bounded_temporal_localization_v1').as_posix()
        if r.startswith('data/'):
            if re.search(r'(review|calibrat|truth|gold|registry|manifest)',path.name,re.I):return 'human_truth/registry_metadata/' + r
            return 'datasets/repository/' + r
        if r.startswith('artifacts/'):return 'artifacts_large/repository/' + r
        if r.startswith(('models/')):return 'models/repository/' + r
        if r in RESEARCH:return 'research_source_files/' + r
        if r.startswith('graphify-out/'):return 'experiment_data/architecture_snapshot/' + r
        return 'experiment_data/repository_local/' + r
    if path.is_relative_to(Path('/data/ideogen')):
        r=path.relative_to('/data/ideogen').as_posix()
        if PRIVATE.search(r):return 'local_config/PRIVATE_LOCAL/application/' + r
        if r.startswith('models/'):return 'models/application/' + r
        if path.suffix.lower() in {'.mp4','.mov','.mkv','.webm','.mp3','.wav','.flac','.m4a'}:return 'media/application/' + r
        return 'experiment_data/application/' + r
    if path.is_relative_to(Path('/data/cache')) or path.is_relative_to(Path('/data/ollama')):
        return 'models/external/' + path.relative_to('/data').as_posix()
    if str(path).startswith('/tmp/'):
        return 'artifacts_large/browser_inspection/' + path.relative_to('/tmp').as_posix()
    return 'experiment_data/historical/' + path.relative_to('/data').as_posix()


def prepare():
    OUT.mkdir(parents=True,exist_ok=True)
    records=[]
    for raw in git('status','--porcelain=v1','--untracked-files=all','-z').split(b'\0'):
        if not raw:continue
        state=os.fsdecode(raw[:2]);name=os.fsdecode(raw[3:]);p=ROOT/name;c,why=category(name,state)
        records.append({'path':name,'git_state':state,'classification':c,'reason':why,'size_bytes':p.stat().st_size if p.exists() else 0})
    (OUT/'git_classification.json').write_text(json.dumps({'HEAD':git('rev-parse','HEAD').decode().strip(),'records':records},indent=2)+'\n')
    groups=Counter()
    for e in records:groups[(e['path'].split('/')[0],e['classification'])]+=1
    (OUT/'git_classification.md').write_text('# Pre-migration Git ownership\n\nEvery modified/deleted/untracked path is listed in git_classification.json. Full experiment state is bundled; the curated Git selection is in git_selected_paths.json. No source or user data is deleted.\n\n| Area | Class | Paths |\n|---|---|---:|\n'+'\n'.join(f'| {g} | {c} | {n} |' for (g,c),n in sorted(groups.items()))+'\n')
    roots=[ROOT/n for n in ['gold','data','artifacts','.ideogen','models','media','graphify-out']]
    roots += [Path(n) for n in ['/data/ideogen','/data/cache','/data/ollama','/data/ideogen-portability','/data/manual-checkpoints','/data/migration_backups']]
    roots += [ROOT/n for n in RESEARCH+['.local/cookies.txt','app/.env.backup','app/.env']]
    roots += list(Path('/tmp').glob('ideogen-*screenshots'))
    files=[];excluded=[];seen=set();skip_db=Path('/data/ideogen/db.sqlite3')
    allowed=[ROOT,Path('/data'),Path('/tmp')]
    for root in roots:
        if not root.exists():continue
        if root.is_file():paths=[root]
        else:
            paths=[]
            for parent,dirs,names in os.walk(root,followlinks=False):
                dirs[:]=[d for d in dirs if d not in JUNK and not (Path(parent)/d).is_symlink()]
                for n in names:paths.append(Path(parent)/n)
        for p in sorted(paths):
            if p in seen:continue
            seen.add(p)
            if p.is_relative_to(OUT) or p.name.endswith(('.pyc','.tsbuildinfo')) or p in [Path(str(skip_db)+'-wal'),Path(str(skip_db)+'-shm')] or p.suffix=='.bundle':
                excluded.append({'path':str(p),'reason':'Audit self-capture, reproducible compiler state, live SQLite journal (online backup used), or historical Git capsule (Git source A)'});continue
            if not p.is_file():continue
            resolved=p.resolve()
            if not any(resolved.is_relative_to(a) for a in allowed):raise ValueError('Unexpected external symlink target: '+str(p))
            st=p.stat();relative=destination(p)
            human_related=bool(re.search(r'(human_reviews|ground_truth|human_ground_truth|truth_snapshot|reviews\.jsonl|calibrat)',str(p),re.I))
            files.append({'relative_path':relative,'source_location':str(p),'restore_location':str(p),'size_bytes':st.st_size,'mtime_ns':st.st_mtime_ns,
                          'type':'file','reproducible':relative.startswith(('caches/','models/')),'private':relative.startswith('local_config/PRIVATE_LOCAL/'),
                          'human_truth_related':human_related,'priority':'P0' if human_related or p==skip_db else 'P1',
                          'reason':'Operational private config; manual restoration only' if relative.startswith('local_config/PRIVATE_LOCAL/') else 'Preserve persistent scientific/application data and exact assets; do not recompute or reinterpret',
                          'sqlite_snapshot':p==skip_db,'source_was_symlink':p.is_symlink()})
    exclusions=[{'path':str(p),'reason':why} for p,why in [(ROOT/'.git','Git source A; never nested into Data Pack'),(ROOT/'.venv','Reinstall captured Python environment'),(ROOT/'app/node_modules','npm ci from lockfile'),(ROOT/'app/dist','Frontend build'),(Path('/data/migration_validation'),'Prior clean-checkout/restore probes; no unique production state'),(Path('/home/azureuser/.cache/pip'),'Download cache'),(Path('/home/azureuser/.cache/ms-playwright'),'Reinstall browser test runtime'),(Path('/home/azureuser/.ssh'),'SSH private/host authorization keys deliberately excluded'),(Path('/home/azureuser/.codex/auth.json'),'Agent authentication deliberately excluded; reauthorize')]]
    plan={'schema':'ideogen_migration_capture_plan_v1','repository':str(ROOT),'generated_at':datetime.now(timezone.utc).isoformat(),'files':files,'excluded':excluded+exclusions}
    (OUT/'bundle_plan.json').write_text(json.dumps(plan,indent=2)+'\n')
    sizes=Counter()
    for e in files:sizes[e['relative_path'].split('/')[0]]+=e['size_bytes']
    (OUT/'bundle_summary.json').write_text(json.dumps({'files':len(files),'logical_bytes':sum(sizes.values()),'category_bytes':dict(sizes),'excluded_families':exclusions},indent=2)+'\n')
    # Record locator classes without copying private values or changing scientific code.
    paths=[]
    for name in git('ls-files','-z').decode().split('\0'):
        p=ROOT/name
        if not name or not p.is_file() or p.suffix not in {'.py','.ts','.tsx','.sh','.toml','.json'} or p.stat().st_size>2**20:continue
        if not name.startswith(('pipeline/','backend/','app/src/','scripts/')):continue
        for i,line in enumerate(p.read_text(errors='replace').splitlines(),1):
            for value in re.findall(r'/(?:data/(?:IDEOGEN|ideogen)|home/azureuser|mnt|tmp)(?:/[^\s\"\'`<>)]*)?',line):
                paths.append({'path':name,'line':i,'prefix':value.split('/')[1:3],'classification':'SAFE_RUNTIME_DEFAULT' if '/tmp' in value else 'SHOULD_PARAMETERIZE','restore':'Preserve current /data and home roots first; no scientific locator mutation'})
    (OUT/'portability_audit.json').write_text(json.dumps({'locators':paths,'blockers_fixed':[],'required_roots':['/data/IDEOGEN','/data/ideogen'],'policy':'No broad path refactor. Browser test harness /tmp dependency must be reinstalled.'},indent=2)+'\n')
    print(json.dumps({'dirty_paths':len(records),'bundle_files':len(files),'logical_GiB':sum(sizes.values())/2**30,'category_GiB':{k:round(v/2**30,2) for k,v in sizes.items()}}))


if __name__=='__main__':prepare()
