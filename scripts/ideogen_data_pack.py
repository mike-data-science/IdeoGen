"""Standard-library Data Pack operations. No deletes, downloads, installs or workers."""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path, PurePosixPath
import shutil
import sqlite3
import subprocess

VERSION = 'ideogen_data_pack_v1'


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def regular(path):
    path = Path(path).absolute()
    if '..' in path.parts:
        raise ValueError('Parent traversal is not allowed')
    for parent in [path, *path.parents]:
        if parent.is_symlink():
            raise ValueError(f'symlink is not an allowed transfer path: {parent}')
    return path


def safe(root, relative):
    parts = PurePosixPath(relative)
    if not relative or parts.is_absolute() or '..' in parts.parts or '\\' in relative or str(parts) != relative:
        raise ValueError(f'Unsafe relative path: {relative}')
    return regular(Path(root).absolute() / relative)


def load(path):
    data = json.loads(Path(path).read_text())
    if not isinstance(data, dict):
        raise ValueError('Manifest must be an object')
    if data.get('schema_version') != VERSION or not isinstance(data.get('files'), list):
        raise ValueError('Unsupported Data Pack manifest')
    seen = {'destination': set(), 'restore_path': set()}
    for item in data['files']:
        if not isinstance(item, dict) or any(not isinstance(item.get(k), str) for k in ['source', 'destination', 'restore_path']):
            raise ValueError('Each entry needs source, destination and restore_path strings')
        if type(item.get('size_bytes')) is not int or item['size_bytes'] < 0:
            raise ValueError('size_bytes must be a nonnegative integer')
        digest = item.get('sha256')
        if digest is not None and (not isinstance(digest, str) or len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest)):
            raise ValueError('Invalid SHA256 digest')
        if any(type(item.get(k, False)) is not bool for k in ['private', 'optional']):
            raise ValueError('private and optional must be booleans')
        for field in seen:
            value = item[field]
            safe('/unused', value)
            if value in seen[field] or (field == 'destination' and value.split('/')[0] == 'manifests'):
                raise ValueError(f'Duplicate or reserved {field}: {value}')
            seen[field].add(value)
        if not Path(item['source']).is_absolute():
            raise ValueError('Source path must be absolute')
        if item.get('priority') not in {'P0', 'P1', 'P2', 'P3'}:
            raise ValueError('Unknown transfer priority')
    return data


def write_json(path, data):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(data, stream, indent=2, sort_keys=True)
        stream.write('\n')
    Path(path).chmod(0o600)


def check_guards(plan):
    for guard in plan.get('freshness_guards', []):
        path = regular(guard['source'])
        if path.exists() != guard['exists'] or (path.exists() and sha256(path) != guard['sha256']):
            raise ValueError(f'Live state changed since snapshot; refresh capture plan: {path}')


def build(manifest, staging, *, copy=False, include_private=False, include_optional=False):
    plan = load(manifest)
    check_guards(plan)
    staging = regular(staging)
    selected, omitted = [], []
    for item in plan['files']:
        if (item.get('optional') and not include_optional) or (item.get('private') and not include_private):
            omitted.append(item)
            continue
        source = regular(item['source'])
        if staging == source or staging.is_relative_to(source.parent) or source.is_relative_to(staging):
            raise ValueError('Staging and source paths overlap')
        if not source.is_file():
            raise ValueError(f'Missing source: {source}')
        if source.stat().st_size != item['size_bytes']:
            raise ValueError(f'Source size changed; refresh manifest: {source}')
        safe(staging, item['destination'])
        selected.append(item)
    result = {'mode': 'COPY' if copy else 'DRY_RUN', 'selected_count': len(selected),
              'selected_bytes': sum(i['size_bytes'] for i in selected),
              'skipped_private': sum(bool(i.get('private')) for i in omitted),
              'omitted_required': sum(not i.get('optional', False) for i in omitted),
              'staging': str(staging)}
    if not copy:
        return result
    staging.mkdir(parents=True, exist_ok=False, mode=0o700)
    records = []
    for item in selected:
        source = regular(item['source'])
        dest = safe(staging, item['destination'])
        dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        before = source.stat()
        with source.open('rb') as src, dest.open('xb') as out:
            shutil.copyfileobj(src, out, 1024 * 1024)
        shutil.copystat(source, dest)
        dest.chmod(0o600)
        actual = sha256(dest)
        after = source.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or dest.stat().st_size != item['size_bytes']:
            raise ValueError(f'Source changed during capture: {source}; incomplete staging retained')
        if item.get('sha256') and actual != item['sha256']:
            raise ValueError(f'Hash changed: {source}; incomplete staging retained')
        records.append(dict(item, sha256=actual))
    check_guards(plan)
    metadata = staging / 'manifests'
    metadata.mkdir(mode=0o700)
    # Copy the bytes whose digest is recorded, avoiding a second interpretation of the plan.
    shutil.copyfile(manifest, metadata / 'source_manifest.json')
    (metadata / 'source_manifest.json').chmod(0o600)
    write_json(metadata / 'pack_index.json', {'schema_version': VERSION, 'source_manifest_sha256': sha256(metadata / 'source_manifest.json'),
               'files': records, 'omitted_required': result['omitted_required']})
    return result


def verify(staging):
    staging = regular(staging)
    index_path = safe(staging, 'manifests/pack_index.json')
    plan_path = safe(staging, 'manifests/source_manifest.json')
    issues = []
    try:
        index = load(index_path)
        plan = load(plan_path)
        if sha256(plan_path) != index['source_manifest_sha256']:
            raise ValueError('Source manifest hash mismatch')
        original = {i['destination']: i for i in plan['files']}
        packed = {i['destination']: i for i in index['files']}
        for dest, item in packed.items():
            expected = original.get(dest)
            if not expected or any(item[k] != expected[k] for k in ['source', 'destination', 'restore_path', 'size_bytes', 'priority']):
                raise ValueError('Index disagrees with source plan')
            if expected.get('sha256') and item['sha256'] != expected['sha256']:
                raise ValueError('Index changed a pinned hash')
            path = safe(staging, dest)
            if not path.is_file() or path.stat().st_size != item['size_bytes'] or sha256(path) != item['sha256']:
                issues.append({'priority': item['priority'], 'path': dest, 'error': 'MISSING_OR_CORRUPT'})
        for dest, item in original.items():
            if not item.get('optional', False) and dest not in packed:
                issues.append({'priority': item['priority'], 'path': dest, 'error': 'REQUIRED_ITEM_OMITTED'})
    except (OSError, ValueError, KeyError, TypeError) as error:
        issues.append({'error': str(error)})
    return {'status': 'FAIL' if issues else 'PASS', 'issues': issues}


def restore(staging, destination_root, *, apply=False):
    check = verify(staging)
    if check['status'] != 'PASS':
        raise ValueError(f'Data Pack failed verification: {check["issues"][:5]}')
    root = regular(destination_root)
    index = load(Path(staging) / 'manifests/pack_index.json')
    actions = []
    # Preflight the whole pack before writing any destination file.
    for item in index['files']:
        path = safe(root, item['restore_path'])
        if path.suffix in {'.sqlite3', '.sqlite', '.db'} and any(Path(str(path) + suffix).exists() for suffix in ['-wal', '-shm']):
            raise ValueError(f'Refusing to restore beside existing SQLite journal state: {path}')
        if path.exists():
            if not path.is_file() or sha256(path) != item['sha256']:
                raise ValueError(f'Refusing to overwrite existing destination: {path}')
            action = 'IDENTICAL'
        else:
            action = 'COPY' if apply else 'WOULD_COPY'
        actions.append({'action': action, 'path': str(path), 'source': item['destination']})
    if apply:
        for action in actions:
            if action['action'] != 'COPY':
                continue
            path = regular(action['path'])
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            source = safe(staging, action['source'])
            with source.open('rb') as src, path.open('xb') as out:
                shutil.copyfileobj(src, out, 1024 * 1024)
            shutil.copystat(source, path)
            path.chmod(0o600)
    return {'mode': 'APPLY' if apply else 'DRY_RUN', 'actions': actions}


def verify_restore(root, staging=None, manifest=None, repo=None):
    root = regular(root)
    checks = []
    if staging:
        plan = load(Path(staging) / 'manifests/pack_index.json')
    elif manifest:
        plan = load(manifest)
    else:
        raise ValueError('Supply --pack or --manifest; never guess which state is required')
    for item in plan['files']:
        if item.get('optional'):
            continue
        path = safe(root, item['restore_path'])
        status, detail = 'PASS', 'Present'
        try:
            if not path.is_file():
                raise ValueError('Missing required data')
            if path.stat().st_size != item['size_bytes'] or (item.get('sha256') and sha256(path) != item['sha256']):
                raise ValueError('Size/hash differs from frozen snapshot; inspect before using')
            if path.suffix in {'.sqlite3', '.sqlite', '.db'}:
                if any(Path(str(path) + suffix).exists() for suffix in ['-wal', '-shm']):
                    raise ValueError('SQLite sidecars exist; verify an offline restored snapshot')
                with sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True) as con:
                    tables = [r[0] for r in con.execute("select name from sqlite_master where type='table'")]
                    if not tables or con.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                        raise ValueError('Database schema/integrity check failed')
                    detail = 'Read-only DB schema: ' + ', '.join(tables)
            elif path.suffix == '.jsonl':
                with path.open() as stream:
                    for line in stream:
                        if line.strip(): json.loads(line)
                detail = 'JSONL readable; empty is valid, not synthesized'
            elif path.suffix == '.json':
                json.loads(path.read_text())
            if not item.get('sha256'):
                status, detail = 'WARN', detail + '; no frozen digest available'
        except (OSError, ValueError, sqlite3.Error) as error:
            status, detail = 'FAIL', str(error)
        checks.append({'status': status, 'priority': item['priority'], 'path': str(path), 'detail': detail})
    if repo:
        repo = regular(repo)
        result = subprocess.run(['git', '-C', str(repo), 'rev-parse', 'HEAD'], capture_output=True, text=True)
        checks.append({'status': 'PASS' if result.returncode == 0 else 'FAIL', 'path': str(repo), 'detail': result.stdout.strip() or 'Not a Git checkout'})
        for name in ['backend/server.py', 'app/src/components/SystemLab.tsx', 'pipeline/ideogen_pipeline/regional_ground_truth/schema_v2.py']:
            checks.append({'status': 'PASS' if (repo / name).is_file() else 'FAIL', 'path': name, 'detail': 'Required code'})
        if not (repo / 'app/node_modules/typescript/package.json').is_file():
            checks.append({'status': 'FAIL', 'path': 'app/node_modules', 'detail': 'Run npm ci explicitly'})
        for package in ['fastapi', 'uvicorn', 'numpy', 'jsonschema', 'python-multipart']:
            try:
                checks.append({'status': 'PASS', 'path': 'python/' + package, 'detail': importlib.metadata.version(package)})
            except importlib.metadata.PackageNotFoundError:
                checks.append({'status': 'FAIL', 'path': 'python/' + package, 'detail': 'Missing in this Python interpreter'})
        model_dir = safe(root, 'data/ideogen/models')
        checks.append({'status': 'PASS' if model_dir.is_dir() else 'WARN', 'path': str(model_dir), 'detail': 'Model bytes not tested; download only after explicit authorization'})
        checks.append({'status': 'PASS' if shutil.which('nvidia-smi') else 'WARN', 'path': 'GPU', 'detail': 'Presence only; no device allocation or model execution'})
        snapshots = repo / 'app/public/system-lab-v2'
        if snapshots.is_dir():
            for snapshot in sorted(snapshots.glob('*.json')):
                try:
                    saved = json.loads(snapshot.read_text())
                    refs = saved.get('artifact_refs', {})
                    hashes = {v for v in refs.values() if isinstance(v, str) and len(v) == 64 and all(c in '0123456789abcdef' for c in v)}
                    missing = [h for h in hashes if not safe(root, 'data/IDEOGEN/data/dataset_registry/ideogen_dataset/objects/' + h[:2] + '/' + h).is_file()]
                    if hashes:
                        checks.append({'status': 'WARN' if missing else 'PASS', 'path': str(snapshot), 'detail': f'System Lab pinned CAS references: {len(hashes) - len(missing)}/{len(hashes)} present; unresolved refs need existing job-artifact fallback inspection'})
                except (OSError, ValueError, AttributeError):
                    checks.append({'status': 'FAIL', 'path': str(snapshot), 'detail': 'Unreadable System Lab snapshot'})
        else:
            checks.append({'status': 'WARN', 'path': str(snapshots), 'detail': 'No System Lab snapshots available for reference check'})
        for binary in ['python3', 'node', 'npm', 'ffmpeg']:
            checks.append({'status': 'PASS' if shutil.which(binary) else 'FAIL', 'path': binary, 'detail': shutil.which(binary)})
    status = 'FAIL' if any(c['status'] == 'FAIL' for c in checks) else 'WARN' if any(c['status'] == 'WARN' for c in checks) else 'PASS'
    return {'status': status, 'read_only': True, 'checks': checks,
            'limitations': ['No worker/model/startup execution', 'Cross-artifact absolute media locators still need application smoke checks', 'System Lab snapshot existence is checked through manifest, not every referenced media byte']}


def cli(operation):
    parser = argparse.ArgumentParser(description=__doc__)
    if operation == 'build':
        parser.add_argument('--manifest', required=True); parser.add_argument('--staging', required=True)
        parser.add_argument('--copy', action='store_true'); parser.add_argument('--include-private', action='store_true')
        parser.add_argument('--include-optional', action='store_true')
    elif operation in {'verify', 'restore'}:
        parser.add_argument('--pack', required=True)
        if operation == 'restore':
            parser.add_argument('--destination-root', required=True); parser.add_argument('--apply', action='store_true')
    else:
        parser.add_argument('--destination-root', required=True); parser.add_argument('--pack'); parser.add_argument('--manifest')
        parser.add_argument('--repo')
    args = parser.parse_args()
    try:
        if operation == 'build': result = build(args.manifest, args.staging, copy=args.copy, include_private=args.include_private, include_optional=args.include_optional)
        elif operation == 'verify': result = verify(args.pack)
        elif operation == 'restore': result = restore(args.pack, args.destination_root, apply=args.apply)
        else: result = verify_restore(args.destination_root, args.pack, args.manifest, args.repo)
        print(json.dumps(result, indent=2))
        return int(result.get('status') == 'FAIL')
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({'status': 'FAIL', 'error': str(error)}))
        return 1
