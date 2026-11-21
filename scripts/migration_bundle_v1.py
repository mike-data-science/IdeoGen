"""Offline migration copy/verify/restore. Never deletes or overwrites source state."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import sqlite3
import subprocess
import tempfile


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(4 * 1024**2), b''):
            h.update(chunk)
    return h.hexdigest()


def safe(root, name):
    p = PurePosixPath(name)
    if not name or p.is_absolute() or '..' in p.parts or '\\' in name:
        raise ValueError('Unsafe relative path')
    target = Path(root).absolute() / p
    for parent in [target, *target.parents]:
        if parent.is_symlink():
            raise ValueError('Refusing destination symlink: ' + str(parent))
    return target


def write(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')


def copy_source(source, dest, sudo_read=False):
    try:
        shutil.copyfile(source, dest)
    except PermissionError:
        if not sudo_read:
            raise
        with dest.open('xb') as output:
            subprocess.run(['sudo', '-n', 'cat', '--', str(source)], stdout=output, check=True)


def capture(plan, bundle, resume=False, sudo_read=False):
    bundle = Path(bundle).absolute()
    if bundle.exists() and not resume:
        raise ValueError('Bundle must be a new directory; use explicit verified resume')
    if resume and (not bundle.is_dir() or (bundle/'MANIFEST.json').exists() or (bundle/'SHA256SUMS.txt').exists()):
        raise ValueError('Resume requires an incomplete, unsealed bundle directory')
    if bundle.is_relative_to(Path(plan['repository']).resolve()):
        raise ValueError('Bundle must be outside repository')
    destinations = set()
    for entry in plan['files']:
        dest = str(safe(bundle, entry['relative_path']))
        if dest in destinations:
            raise ValueError('Duplicate bundle destination')
        destinations.add(dest)
    bundle.mkdir(mode=0o700, exist_ok=resume)
    hashes, inodes, records, checked_destinations = {}, {}, [], {}
    for i, entry in enumerate(plan['files']):
        source = Path(entry['source_location'])
        if not source.is_file():
            raise ValueError('Missing source: ' + str(source))
        before = source.stat()
        if before.st_size != entry['size_bytes'] or before.st_mtime_ns != entry['mtime_ns']:
            raise ValueError('Source changed since inventory: ' + str(source))
        dest = safe(bundle, entry['relative_path'])
        dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        inode = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
        if dest.exists():
            if not resume or not dest.is_file() or dest.stat().st_size != entry['size_bytes']:
                raise ValueError('Invalid existing resume file: ' + str(dest))
            st = dest.stat(); key = (st.st_dev, st.st_ino)
            if key not in checked_destinations:
                checked_destinations[key] = sha(dest)
            digest = checked_destinations[key]
            expected = entry.get('sha256') or (inodes[inode][0] if inode in inodes else None)
            # Content-addressed object names independently validate existing copies.
            name = source.name.removeprefix('sha256-')
            if not expected and any(p in source.parts for p in ['objects', 'blobs']) and len(name) == 64 and digest == name:
                expected = name
            if not expected:
                if entry.get('sqlite_snapshot'):
                    raise ValueError('Resuming SQLite requires a pinned snapshot SHA-256')
                try:
                    expected = sha(source)
                except PermissionError:
                    if not sudo_read:
                        raise
                    with tempfile.TemporaryDirectory() as temp:
                        copied = Path(temp)/'source'
                        copy_source(source, copied, sudo_read=True)
                        expected = sha(copied)
            if digest != expected:
                raise ValueError('Resume content mismatch: ' + str(dest))
        elif entry.get('sqlite_snapshot'):
            with sqlite3.connect(source.resolve().as_uri() + '?mode=ro', uri=True) as src:
                with sqlite3.connect(dest) as target:
                    src.backup(target)
                    if target.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                        raise ValueError('SQLite snapshot integrity failed')
            digest = sha(dest)
        elif inode in inodes:
            digest, first = inodes[inode]
            os.link(first, dest)  # Deduplicate within the bundle, never link to live source.
        else:
            copy_source(source, dest, sudo_read)
            digest = sha(dest)
            after = source.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise ValueError('Source changed during copy: ' + str(source))
            if entry.get('sha256') and digest != entry['sha256']:
                raise ValueError('Pinned source hash mismatch: ' + str(source))
            key = (digest, dest.stat().st_size)
            if key in hashes:
                # Only a new redundant bundle copy is replaced, never source data.
                dest.unlink()
                os.link(hashes[key], dest)
            else:
                hashes[key] = dest
            inodes[inode] = (digest, dest)
        after = source.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError('Source changed during capture: ' + str(source))
        if entry.get('sha256') and digest != entry['sha256']:
            raise ValueError('Pinned source hash mismatch: ' + str(source))
        inodes[inode] = (digest, dest)
        hashes[(digest, dest.stat().st_size)] = dest
        if dest.stat().st_nlink == 1:
            shutil.copystat(source, dest)
            dest.chmod(0o600)
        records.append({**entry, 'sha256': digest, 'size_bytes': dest.stat().st_size,
                        'type': 'file', 'source_mode': before.st_mode & 0o777,
                        'capture_method': 'SQLITE_BACKUP' if entry.get('sqlite_snapshot') else 'COPY_OR_BUNDLE_INTERNAL_DEDUP'})
        if i % 1000 == 0:
            print(json.dumps({'copied': i + 1, 'total': len(plan['files'])}), flush=True)
    manifest = {'schema': 'ideogen_migration_bundle_v1', 'created_at': datetime.now(timezone.utc).isoformat(),
                'repository': plan['repository'], 'files': records, 'excluded': plan.get('excluded', []),
                'source_repository_copied': False, 'deduplication': 'Internal bundle hardlinks only; no live-source links'}
    write(bundle / 'MANIFEST.json', manifest)
    truth = [e for e in records if e['relative_path'].startswith('human_truth/') or e.get('human_truth_related')]
    write(bundle / 'human_truth/HUMAN_TRUTH_MANIFEST.json', {'schema': 'human_truth_inventory_v1', 'files': truth,
          'policy': 'Preserve raw answers, ordering, revisions and frozen truth without reinterpretation'})
    return {'status': 'CAPTURED', 'files': len(records), 'logical_bytes': sum(e['size_bytes'] for e in records)}


def verify(bundle, destination_root=None):
    root = Path(bundle).absolute()
    manifest = json.loads((root / 'MANIFEST.json').read_text())
    seen, checked, issues, private_pending = {}, set(), [], 0
    for e in manifest['files']:
        if destination_root and e.get('private'):
            private_pending += 1
            continue
        path = safe(destination_root, e['restore_location'].lstrip('/')) if destination_root else safe(root, e['relative_path'])
        if e['relative_path'] in checked:
            raise ValueError('Duplicate manifest entry')
        checked.add(e['relative_path'])
        if not path.is_file() or path.stat().st_size != e['size_bytes']:
            issues.append(e['relative_path'])
            continue
        st = path.stat(); key = (st.st_dev, st.st_ino)
        if key not in seen:
            seen[key] = sha(path)
        if seen[key] != e['sha256'] or (destination_root and st.st_mtime_ns != e['mtime_ns']):
            issues.append(e['relative_path'])
    return {'status': 'FAIL' if issues else 'PASS', 'files': len(checked), 'issues': issues,
            'scope':'RESTORED_NONPRIVATE_DATA' if destination_root else 'BUNDLE_PAYLOAD',
            'private_files_require_manual_restore':private_pending}


def seal(bundle):
    root = Path(bundle)
    if (root / 'SHA256SUMS.txt').exists():
        raise FileExistsError('Bundle already sealed')
    manifest = json.loads((root / 'MANIFEST.json').read_text())
    payload = {e['relative_path'] for e in manifest['files']}
    metadata = []
    for path in sorted(root.rglob('*')):
        relative = path.relative_to(root).as_posix()
        if path.is_file() and relative not in payload and relative != 'MANIFEST.json':
            metadata.append({'relative_path':relative,'type':'metadata','size_bytes':path.stat().st_size,
                             'sha256':sha(path),'source_location':'GENERATED_CAPTURE_RECORD',
                             'restore_location':None,'reason':'Restore instructions or capture inventory','reproducible':True})
    manifest['metadata_files'] = metadata
    (root / 'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
    lines, seen = [], {}
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise ValueError('No symlinks allowed inside sealed bundle')
        if path.is_file() and path.name != 'SHA256SUMS.txt':
            st = path.stat(); key = (st.st_dev, st.st_ino)
            if key not in seen:
                seen[key] = sha(path)
            lines.append(seen[key] + '  ' + path.relative_to(root).as_posix())
    path = root / 'SHA256SUMS.txt'
    with path.open('x') as stream:
        stream.write('\n'.join(lines) + '\n')
    return {'status': 'SEALED', 'checksums': len(lines)}


def restore(bundle, destination_root, apply=False):
    result = verify(bundle)
    if result['status'] != 'PASS':
        raise ValueError('Bundle verification failed')
    root = Path(destination_root).absolute()
    entries = json.loads((Path(bundle) / 'MANIFEST.json').read_text())['files']
    actions = []
    for e in entries:
        target = safe(root, e['restore_location'].lstrip('/'))
        if e.get('private'):
            actions.append({'action': 'PRIVATE_MANUAL_RESTORE', 'destination': str(target)})
            continue
        if target.exists() and (not target.is_file() or sha(target) != e['sha256']):
            raise ValueError('Refusing overwrite: ' + str(target))
        if e.get('sqlite_snapshot') and any(Path(str(target) + s).exists() for s in ['-wal', '-shm']):
            raise ValueError('Refusing restore beside SQLite journal')
        if target.exists():
            st = target.stat()
            action = 'IDENTICAL' if st.st_mtime_ns == e['mtime_ns'] and st.st_mode & 0o777 == e['source_mode'] else 'RESTORE_METADATA' if apply else 'WOULD_RESTORE_METADATA'
        else:
            action = 'COPY' if apply else 'WOULD_COPY'
        actions.append({'action': action, 'destination': str(target)})
    if apply:
        for e, action in zip(entries, actions):
            if action['action'] not in {'COPY', 'RESTORE_METADATA'}:
                continue
            path = Path(action['destination']); path.parent.mkdir(parents=True, exist_ok=True)
            if action['action'] == 'COPY':
                with safe(bundle, e['relative_path']).open('rb') as src, path.open('xb') as dest:
                    shutil.copyfileobj(src, dest, 4 * 1024**2)
            path.chmod(e['source_mode'])
            # Internal dedup links share metadata; restore each original locator's mtime.
            os.utime(path, ns=(path.stat().st_atime_ns, e['mtime_ns']))
    return {'mode': 'APPLY' if apply else 'DRY_RUN', 'actions': actions}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=['build', 'verify', 'seal', 'restore'])
    parser.add_argument('--bundle', required=True)
    parser.add_argument('--plan')
    parser.add_argument('--destination-root')
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--resume', action='store_true', help='Verify and continue an incomplete capture; never overwrite')
    parser.add_argument('--sudo-read', action='store_true', help='Allow sudo -n cat for unreadable source files only')
    args = parser.parse_args()
    if args.operation == 'build':
        plan = json.loads(Path(args.plan).read_text())
        result = capture(plan, args.bundle, args.resume, args.sudo_read) if args.apply else {'mode': 'DRY_RUN', 'files': len(plan['files']), 'bytes': sum(e['size_bytes'] for e in plan['files'])}
    elif args.operation == 'verify':
        result = verify(args.bundle, args.destination_root)
    elif args.operation == 'seal':
        result = seal(args.bundle)
    else:
        if not args.destination_root:
            parser.error('--destination-root required')
        result = restore(args.bundle, args.destination_root, args.apply)
    print(json.dumps(result, indent=2))
    return int(result.get('status') == 'FAIL')


if __name__ == '__main__':
    raise SystemExit(main())
