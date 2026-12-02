"""Resolve public file requests within an explicitly selected server root."""

from pathlib import Path, PurePosixPath
from urllib.parse import quote

MEDIA_TYPES = {
    ".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime", ".mkv": "video/x-matroska",
    ".wav": "audio/wav", ".mp3": "audio/mpeg", ".png": "image/png",
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".json": "application/json",
}


def is_relative_file_path(value: str) -> bool:
    return bool(value) and bool(PurePosixPath(value).parts) and not any(c in value for c in ("\\", "\x00")) and not (
        PurePosixPath(value).is_absolute() or ".." in PurePosixPath(value).parts
    )


def is_public_media_path(value: str) -> bool:
    """Home-level settings and credentials are never public media artifacts."""
    if not is_relative_file_path(value):
        return False
    path = PurePosixPath(value)
    media = set(MEDIA_TYPES) - {".json"}
    media.update({".gif", ".webp", ".avif", ".m4a", ".flac", ".ogg", ".aac"})
    return path.suffix.lower() in media or (
        path.parts[0] in {"jobs", "gold", "ideagen"}
        and path.suffix.lower() in {".json", ".ass", ".srt", ".vtt", ".txt", ".csv"}
    )


def file_within(root: Path, relative: str) -> Path | None:
    """Reject traversal and symlinks escaping the root; return existing files."""
    if not is_relative_file_path(relative):
        return None
    try:
        base = root.resolve()
        path = (base / relative).resolve()
        return path if path.is_relative_to(base) and path.is_file() else None
    except (OSError, RuntimeError, ValueError):
        return None


def public_media_url(root: Path, path: Path | None) -> str | None:
    """Build the URL using the same root and file rules as the media route."""
    if path is None:
        return None
    try:
        base = root.resolve()
        relative = path.resolve().relative_to(base).as_posix()
    except (OSError, RuntimeError, ValueError):
        return None
    if not is_public_media_path(relative) or file_within(base, relative) is None:
        return None
    return '/media/' + quote(relative, safe='/')
