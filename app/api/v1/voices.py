"""
Brand-voice endpoints — all routes are tenant-scoped via X-API-Key auth.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import get_current_tenant
from app.config import Settings, get_settings
from app.core.llm_client import LLMClient
from app.db import repository as repo
from app.db.models import Tenant
from app.db.session import get_session
from app.knowledge.voice.analyzer import analyze_voice
from app.schemas.voice import BrandVoice

router = APIRouter(prefix="/v1/voices", tags=["voices"])


# ---------------------------------------------------------------------------
# Request / response schemas
# ---------------------------------------------------------------------------


class VoiceCreateRequest(BaseModel):
    name: str = Field(description="Human-readable label for this brand voice.")
    brand_name: str = Field(description="Brand name embedded in the voice profile.")
    sample_copy: str | None = Field(
        default=None,
        description=(
            "Raw brand copy (ads, emails, landing pages).  When provided, the "
            "analyzer reverse-engineers the voice.  Mutually exclusive with ``voice``."
        ),
    )
    voice: BrandVoice | None = Field(
        default=None,
        description=(
            "Fully specified BrandVoice.  Use either this or ``sample_copy``, not both."
        ),
    )


class VoiceSummary(BaseModel):
    id: str
    name: str
    created_at: str


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.post(
    "",
    response_model=VoiceSummary,
    status_code=status.HTTP_201_CREATED,
    summary="Create a brand voice",
    description=(
        "Stores a brand voice for the calling tenant.  Supply either "
        "``sample_copy`` (the analyzer will reverse-engineer the voice) or a "
        "fully specified ``voice`` object.  Exactly one is required."
    ),
)
async def create_voice(
    body: VoiceCreateRequest,
    tenant: Tenant = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> VoiceSummary:
    if body.sample_copy is None and body.voice is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide either 'sample_copy' or 'voice', not neither.",
        )
    if body.sample_copy is not None and body.voice is not None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide either 'sample_copy' or 'voice', not both.",
        )

    if body.sample_copy is not None:
        llm = LLMClient(settings)
        voice = await analyze_voice(body.sample_copy, body.brand_name, llm)
    else:
        voice = body.voice  # type: ignore[assignment]  # already validated above

    row = await repo.save_voice(session, tenant_id=tenant.id, name=body.name, voice=voice)
    return VoiceSummary(id=row.id, name=row.name, created_at=row.created_at.isoformat())


@router.get(
    "",
    response_model=list[VoiceSummary],
    summary="List brand voices",
    description="Returns all brand voices belonging to the calling tenant.",
)
async def list_voices(
    tenant: Tenant = Depends(get_current_tenant),
    session: AsyncSession = Depends(get_session),
) -> list[VoiceSummary]:
    rows = await repo.list_voices(session, tenant_id=tenant.id)
    return [VoiceSummary(**r) for r in rows]
