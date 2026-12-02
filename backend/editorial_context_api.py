"""Evidence-backed creator notes. No scraping, model calls or media processing."""
from __future__ import annotations

from typing import Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StrictBool
from ideogen_pipeline import config, editorial_context

router = APIRouter(prefix='/api/editorial-context', tags=['editorial-context'])


def database():
    return config.home_dir() / 'editorial_context.sqlite3'


class NoteInput(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    kind: Literal['fact', 'glossary', 'inside_joke', 'unverified']
    source_url: str = Field(min_length=1, max_length=2000)
    source_quote: str = Field(min_length=1, max_length=4000)
    observed_at: float = Field(ge=0, allow_inf_nan=False)
    expires_at: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    approved: StrictBool = False


class AssessmentInput(BaseModel):
    creator_id: str = Field(min_length=1, max_length=120)
    transcript: str = Field(max_length=40000)
    as_of: float = Field(ge=0, allow_inf_nan=False)


@router.get('/creators/{creator_id}/notes')
def notes(creator_id: str):
    try:
        return {'notes': editorial_context.list_notes(database(), creator_id)}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post('/creators/{creator_id}/notes')
def save_note(creator_id: str, body: NoteInput):
    try:
        return {'note': editorial_context.save_note(database(), creator_id=creator_id, **body.model_dump())}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post('/assess')
def assess(body: AssessmentInput):
    try:
        selected = editorial_context.retrieve_context(database(), creator_id=body.creator_id,
            transcript=body.transcript, as_of=body.as_of, limit=5)
        return {'assessment': editorial_context.assess_audience_context(body.transcript, selected,
                    creator_id=body.creator_id,as_of=body.as_of),
                'notes': selected, 'as_of': body.as_of,
                'provenance': {'scope': 'supplied_transcript_excerpt', 'source_verification': 'editor_asserted',
                               'automatic_factual_banner': False, 'model_calls': 0}}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post('/creators/{creator_id}/notes/{note_id}/revoke')
def revoke_note(creator_id: str, note_id: str):
    try:
        if not editorial_context.revoke_note(database(),creator_id=creator_id,note_id=note_id):
            raise HTTPException(404,'No matching creator note')
        return {'revoked':True}
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
