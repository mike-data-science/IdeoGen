"""Resolve saved project artifacts after relocation without probing old hosts.

This module only checks local file metadata; it does not decode media or mutate
checkpoints. External source inputs are intentionally outside its contract.
"""
from pathlib import Path, PurePosixPath, PureWindowsPath


def project_artifact(job_dir, saved, *, preferred_directory=None):
    """Find a file inside this project, preserving explicit subdirectories.

    Absolute paths from another machine are metadata, never locations to probe.
    Exact project-relative paths win over basename fallbacks. Symlinks cannot
    escape the current project. Missing/invalid references return None.
    """
    if not isinstance(saved, str) or not saved or len(saved)>4096 or '\x00' in saved:
        return None
    normalized=saved.replace('\\','/')
    if '://' in normalized:
        return None
    parts=PurePosixPath(normalized).parts
    if not parts or '..' in parts:
        return None
    base=Path(job_dir).resolve()
    candidates=[]
    explicit=False
    path=Path(normalized)
    windows=PureWindowsPath(normalized)
    # Do not resolve/stat an external absolute or UNC path, even if it exists.
    if path.is_absolute() or normalized.startswith('/'):
        if path.is_relative_to(base):
            candidates.append(path)
            explicit=True
    elif not windows.drive:
        candidates.append(base/path)
        explicit=len(parts)>1
    # Retain nested layout when the original checkpoint names this job.
    positions=[i for i,part in enumerate(parts[:-1]) if part==base.name]
    if positions:
        suffix=parts[positions[-1]+1:]
        candidates.append(base.joinpath(*suffix))
        explicit=explicit or len(suffix)>1
    name=PurePosixPath(normalized).name
    if name in ('', '.', '..') or ':' in name:
        return None
    if preferred_directory and not explicit:
        preferred=PurePosixPath(preferred_directory)
        if preferred.is_absolute() or '..' in preferred.parts:
            raise ValueError('Preferred artifact directory must be project-relative')
        directory = preferred.parts
        anchors = [
            i for i in range(len(parts) - len(directory))
            if directory and parts[i:i + len(directory)] == directory
        ]
        if len(anchors) == 1:
            candidates.append(base.joinpath(*parts[anchors[0]:]))
            explicit = True
        elif not anchors:
            candidates.append(base.joinpath(*directory, name))
        else:
            # A foreign path with several possible roots has no reliable suffix.
            explicit = True
    if not explicit:
        candidates.append(base/name)
    for candidate in candidates:
        try:
            if not candidate.is_relative_to(base):
                continue
            resolved=candidate.resolve()
            if resolved.is_relative_to(base) and resolved.is_file():
                return resolved
        except (OSError,RuntimeError,ValueError):
            continue
    return None


def _local_import(saved: object, external_root: Path | None) -> Path | None:
    if not isinstance(saved, str) or len(saved) > 4096 or '\x00' in saved:
        return None
    normalized = saved.replace('\\', '/')
    path = Path(normalized)
    if path.is_absolute() and not normalized.startswith('//') and '://' not in normalized and '..' not in path.parts:
        try:
            root = external_root.resolve() if external_root is not None else None
            if root is None or path.is_relative_to(root):
                resolved = path.resolve()
                if (root is None or resolved.is_relative_to(root)) and resolved.is_file():
                    return resolved
        except (OSError, RuntimeError, ValueError):
            pass
    return None


def source_artifact(job_dir: Path, saved: object, *, external_root: Path | None = None) -> Path | None:
    """Resolve ingest paths relative to the job, with support for local file imports."""
    return _local_import(saved, external_root) or project_artifact(job_dir, saved)


def overlay_artifact(job_dir: Path, saved: object, *, imported: bool = False,
                     external_root: Path | None = None) -> Path | None:
    """Resolve project-owned visuals first, then explicit local imports."""
    path = project_artifact(job_dir, saved, preferred_directory='overlays')
    if path is not None or not imported:
        return path
    return _local_import(saved, external_root)


def creative_asset(job_dir: Path, saved: object) -> Path | None:
    """Use the project copy first, with support for deliberate local imports."""
    path = project_artifact(job_dir, saved, preferred_directory='creative_assets')
    if path is not None:
        return path
    if isinstance(saved, str) and saved.startswith(('~/', '~\\')):
        saved = str(Path(saved.replace('\\', '/')).expanduser())
    return _local_import(saved, None)


def require_creative_asset(job_dir: Path, saved: object, label: str) -> Path:
    path = creative_asset(job_dir, saved)
    if path is None:
        raise ValueError(f'{label} is missing. Restore the file or choose another one.')
    return path


def local_broll_artifacts(job_dir: Path, assets: list[dict]) -> list[dict]:
    available = []
    for asset in assets:
        path = creative_asset(job_dir, asset.get('asset'))
        if path is not None:
            available.append({**asset, 'asset': str(path)})
    return available


def relocate_render_outputs(job_dir, data):
    """Return a private render projection; never rewrite its source manifest."""
    if not isinstance(data,dict) or not isinstance(data.get('outputs'),list):
        return data
    result=dict(data)
    result['outputs']=[]
    for output in data['outputs']:
        if not isinstance(output,dict):
            result['outputs'].append(output)
            continue
        projected=dict(output)
        for field in ('path','ass','edit_timeline','thumbnail_path'):
            resolved=project_artifact(job_dir,output.get(field),preferred_directory='clips')
            if resolved is not None:
                projected[field]=str(resolved)
        result['outputs'].append(projected)
    return result
