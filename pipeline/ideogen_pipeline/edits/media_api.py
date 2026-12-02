"""Serve clip overlay images from their current project or local intake."""

from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import FileResponse

from ..artifact_paths import overlay_artifact
from . import store

_IMAGE_TYPES = {
    '.avif': 'image/avif',
    '.gif': 'image/gif',
    '.jpeg': 'image/jpeg',
    '.jpg': 'image/jpeg',
    '.png': 'image/png',
    '.webp': 'image/webp',
}


def register_clip_overlay_route(app, get_job, media_root):
    @app.get('/api/jobs/{job_id}/clips/{clip_index}/overlay-image')
    def clip_overlay_image(job_id: str, clip_index: int, overlay_id: str,
                           draft_ref: str | None = None, imported: bool = False):
        job = get_job(job_id)
        if not job or not 0 <= clip_index <= store.MAX_CLIP_INDEX or not 0 < len(overlay_id) <= 200:
            raise HTTPException(404, 'Overlay image not found')

        job_dir = Path(job.dir)
        if draft_ref is None:
            try:
                edit = store.load(job_dir).get(str(clip_index))
            except store.EditStateError as exc:
                raise HTTPException(409, str(exc)) from exc
            overlay = next((item for item in edit.overlays if item.id == overlay_id), None) if edit else None
            if overlay is None:
                raise HTTPException(404, 'Overlay image not found')
            reference, imported = overlay.image_path, overlay.source == 'upload'
        else:
            reference = draft_ref

        asset = overlay_artifact(job_dir, reference, imported=imported, external_root=media_root())
        content_type = _IMAGE_TYPES.get(asset.suffix.lower()) if asset else None
        if content_type is None:
            raise HTTPException(404, 'Overlay image not found')
        return FileResponse(asset, media_type=content_type, headers={'Cache-Control': 'private, no-cache'})
