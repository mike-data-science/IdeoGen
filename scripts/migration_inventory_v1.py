"""Read-only preservation inventory. Never reads secret values into a report."""
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/migration_readiness_v1'
SOURCE={'.txt','.py','.ts','.tsx','.js','.mjs','.css','.json','.yaml','.yml','.toml','.md','.sh','.service','.sql','.html','.lock','.ps1'}
MEDIA={'.mp4','.mov','.mkv','.webm','.mp3','.wav','.flac','.m4a','.avi'}
WEIGHTS={'.pth','.pt','.onnx','.safetensors','.ckpt','.bin'}
SECRET_NAME=re.compile(r'(^|/)(cookies[^/]*|\.env(?:\..*)?|[^/]*(?:credential|pairing|private.key|id_rsa|id_ed25519)[^/]*)(/|$)|\.(?:pem|p12|pfx|key)$',re.I)
SECRET_PATTERNS={
 'private_key':re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
 'github_token':re.compile(rb'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{45,})\b'),
 'huggingface_token':re.compile(rb'\bhf_[A-Za-z0-9]{30,}\b'),
 'openai_key':re.compile(rb'\bsk-(?:proj-)?[A-Za-z0-9_-]{30,}\b'),
 'aws_key':re.compile(rb'\bAKIA[0-9A-Z]{16}\b'),
 'credential_assignment':re.compile(rb'''(?i)["']?(?:api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|password)["']?\s*[:=]\s*["']([^"'\r\n]{10,})["']''')}


def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT)


def sensitive(path):
    p=str(path)
    return bool(SECRET_NAME.search(p)) and not p.endswith(('.example','.sample'))


def scan(path):
    p=Path(path)
    if not p.is_file() or p.stat().st_size>8*1024**2:return []
    data=p.read_bytes()
    if b'\0' in data[:4096]:return []
    findings=[]
    for name,pattern in SECRET_PATTERNS.items():
        hits=list(pattern.finditer(data))
        if hits:findings.append({'type':name,'occurrences':len(hits),'lines':sorted({data[:m.start()].count(b'\n')+1 for m in hits})})
    return findings


def group(path):
    p=Path(path);parts=p.parts
    if parts[:2]==('pipeline','ideogen_pipeline'):
        return 'pipeline/'+(parts[2] if len(parts)>3 else 'shared')
    if len(parts)>=2 and parts[0] in {'artifacts','gold','graphify-out','data'}:return '/'.join(parts[:2])
    if len(parts)>=3 and parts[0]=='app':return '/'.join(parts[:3]) if parts[1]!='src' else 'app/src'
    return parts[0] if len(parts)>1 else 'root'


def classify(path,ignored=False):
    p=Path(path);s=str(p);parts=p.parts
    if sensitive(s):return 'SECRET_OR_SENSITIVE','Credential-like filename; private backup, never stage','PRIVATE_SCP'
    if any(x in parts for x in ['node_modules','.venv','venv','__pycache__','.pytest_cache','cache','.cache']) or p.suffix in {'.pyc','.tsbuildinfo'}:return 'CACHE','Installed/build cache; reconstruct from manifests','REGENERATE'
    if p.suffix in WEIGHTS or 'wav2vec2_checkpoints' in parts:return 'MODEL_WEIGHT','Model asset; identify checkpoint before deciding downloadability','MODEL_MANIFEST'
    if p.suffix in MEDIA:return 'LARGE_MEDIA','Unique or expensive media; never newly stage','SCP'
    if s.startswith(('graphify-out/','pipeline/graphify-out/')):return 'REGENERABLE','AST graph is regenerable; retain optional curated labels separately','REGENERATE'
    if s.startswith(('data/','.ideogen/')):return 'SCP_BACKUP','Live dataset, review truth, locators or application state; no silent reinterpretation','SCP_P0'
    if 'screenshots' in parts or p.suffix in {'.log','.tmp'} or s.startswith('matplotlib-'):return 'TEMPORARY','Diagnostic screenshot/log/temp; preserve optional scientific examples via artifact archive','SCP_P2_OPTIONAL'
    if s.startswith('artifacts/'):
        if p.suffix in {'.json','.md','.jsonl','.txt','.csv'} and p.is_file() and p.stat().st_size<1024**2 and not re.search(r'(^|/)(?:reviews|git_status|runtime|validation|files_changed|browser_validation|candidate|isolated_|build|.*_tests)',s):
            return 'SMALL_REPRODUCIBILITY_ARTIFACT','Compact experiment evidence; selection requires reference/privacy check','REVIEW_FOR_GIT_OR_SCP'
        return 'SCP_BACKUP','Experiment history, frozen scientific evidence or diagnostics; preserve without bulk staging','SCP_P0_OR_P1'
    if s.startswith('gold/'):
        return 'SCP_BACKUP','Gold truth/manual edits/results; preserve existing bytes','SCP_P0'
    if s=='system lab check':return 'SCP_BACKUP','Historical terminal/diff transcript, not runtime or architecture truth','SCP_P2_PRIVATE_REVIEW'
    if s in {'claude.txt','claudev2.md','gemini.txt','gemini_deep.txt','geminiv2.md','perplexity.md','perplexity2.md'}:return 'SHOULD_COMMIT','Saved research; commit only after content scan','SANITIZED_RESEARCH_GIT_OR_PRIVATE_SCP'
    if p.suffix in SOURCE and parts[0] in {'app','backend','pipeline','scripts','docs','examples','templates','.agents','.codex','.github'}:
        return ('SHOULD_COMMIT' if p.suffix=='.md' else 'MUST_COMMIT'),'Implementation/tests/schema/config or valuable documented experiment; do not discard','GIT_AFTER_SCAN'
    if p.suffix in {'.jpg','.png','.svg','.ttf','.woff','.woff2'} and s.startswith(('app/src/assets/','app/public/')):return 'SHOULD_COMMIT','Bundled frontend asset, needed for clean build','GIT_AFTER_SCAN'
    if p.suffix in SOURCE or s=='.gitignore':return 'SHOULD_COMMIT','Source or tooling configuration; preserve after review','GIT_AFTER_SCAN'
    if ignored:return 'CACHE','Ignored material not selected as unique data; inspect directory summary','REVIEW_OR_REGENERATE'
    return 'UNKNOWN_NEEDS_REVIEW','Ownership/use uncertain; retain on disk and include private preservation fallback','SCP_P0_UNTIL_RESOLVED'


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    status=git('status','--porcelain=v1','-uall','-z').split(b'\0');rows=[];i=0
    while i<len(status):
        raw=status[i];i+=1
        if not raw:continue
        code=os.fsdecode(raw[:2]);path=os.fsdecode(raw[3:])
        if 'R' in code or 'C' in code:i+=1
        if path.startswith('artifacts/migration_readiness_v1/'):continue
        p=ROOT/path;cat,reason,dest=classify(path)
        rows.append({'path':path,'git_state':code,'size_bytes':p.stat().st_size if p.exists() else 0,'classification':cat,'reason':reason,'recommended_destination':dest,'exists':p.exists(),'symlink':p.is_symlink()})
    ignored=[os.fsdecode(v) for v in git('ls-files','--others','--ignored','--exclude-standard','-z').split(b'\0') if v]
    aggregates=collections.defaultdict(lambda:{'count':0,'size_bytes':0,'classifications':collections.Counter()})
    ignored_secret=[]
    for name in ignored:
        p=ROOT/name;key=group(name);cat,_,_=classify(name,True);g=aggregates[key];g['count']+=1
        try:g['size_bytes']+=p.stat().st_size
        except OSError:pass
        g['classifications'][cat]+=1
        if sensitive(name):ignored_secret.append(name)
    groups=collections.defaultdict(lambda:{'count':0,'size_bytes':0,'classifications':collections.Counter()})
    for r in rows:
        g=groups[group(r['path'])];g['count']+=1;g['size_bytes']+=r['size_bytes'];g['classifications'][r['classification']]+=1
    result={'schema_version':'migration_file_inventory_v1','root':str(ROOT),'dirty_paths':rows,'dirty_groups':dict(groups),'ignored_groups':dict(aggregates),'git_internal_storage':'Excluded from filesystem inventory; preserve refs/history via Git bundle plan, including sensitive historical blobs.'}
    (OUT/'file_inventory.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=['# Migration working-tree inventory','',f'{len(rows)} modified/untracked paths; ignored files grouped separately. No file was deleted.','','| Group | Files | MiB | Classifications |','|---|---:|---:|---|']
    for name,g in sorted(groups.items()):lines.append(f"| {name} | {g['count']} | {g['size_bytes']/2**20:.2f} | {dict(g['classifications'])} |")
    lines+=['','## Ignored material','']
    for name,g in sorted(aggregates.items(),key=lambda kv:kv[1]['size_bytes'],reverse=True):lines.append(f"- `{name}`: {g['count']} files, {g['size_bytes']/2**20:.1f} MiB; {dict(g['classifications'])}")
    (OUT/'file_inventory.md').write_text('\n'.join(lines)+'\n')
    source=[r for r in rows if Path(r['path']).suffix in SOURCE and r['classification'] in {'MUST_COMMIT','SHOULD_COMMIT','UNKNOWN_NEEDS_REVIEW'}]
    (OUT/'source_only_on_vm.json').write_text(json.dumps({'scope':'Pre-checkpoint dirty source; final Git disposition is recorded separately','files':source},indent=2)+'\n')
    tracked={os.fsdecode(p) for p in git('ls-files','-z').split(b'\0') if p}
    sensitive_paths={r['path'] for r in rows if sensitive(r['path'])}|set(ignored_secret)|{p for p in tracked if sensitive(p)}
    findings=[]
    for path in sorted(sensitive_paths):findings.append({'path':path,'type':'SENSITIVE_FILENAME','git_state':'TRACKED' if path in tracked else 'IGNORED' if path in ignored else 'UNTRACKED','handling':'PRIVATE backup; remove current tracking when applicable. Historical Git blobs may remain.'})
    scan_results=[]
    for r in rows:
        p=ROOT/r['path']
        if r['classification'] in {'MUST_COMMIT','SHOULD_COMMIT','SMALL_REPRODUCIBILITY_ARTIFACT'}:
            hits=scan(p)
            if hits:scan_results.append({'path':r['path'],'findings':hits,'handling':'REVIEW; no contents or values logged'})
    (OUT/'sensitive_files.json').write_text(json.dumps({'filenames':findings,'content_scan_findings':scan_results,'scan_limits':'Heuristic token/assignment scan, not a guarantee against all secrets; review every staged list and high-confidence match.'},indent=2)+'\n')
    print(json.dumps({'dirty_paths':len(rows),'source_candidates':len(source),'ignored_files':len(ignored),'sensitive_names':len(findings),'content_findings':len(scan_results)}))

if __name__=='__main__':main()
