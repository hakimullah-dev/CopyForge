from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.core.llm_client import LLMClient
from app.db import repository as repo
from app.db.session import get_session
from app.schemas.output import CopyOutput
from app.schemas.request import CopyRequest
from app.schemas.voice import BrandVoice
from app.services.pipeline import run_pipeline

router = APIRouter(prefix="/api/v1", tags=["generate"])


def _get_llm(settings: Settings = Depends(get_settings)) -> LLMClient:
    return LLMClient(settings)


@router.post(
    "/generate",
    response_model=CopyOutput,
    status_code=status.HTTP_200_OK,
    summary="Generate copy from a raw user request",
    description=(
        "Runs the full CopyForge pipeline: brief extraction → strategy planning → "
        "draft writing → critique and revision. Returns the final copy along with "
        "the brief, blueprint, and all intermediate drafts.\n\n"
        "**Deprecated** — use POST /v1/copy/sync instead."
    ),
)
async def generate(
    request: CopyRequest,
    llm: LLMClient = Depends(_get_llm),
    session: AsyncSession = Depends(get_session),
) -> CopyOutput:
    brand_voice: BrandVoice | None = None
    if request.brand_voice_id and request.tenant_id:
        brand_voice = await repo.get_voice(
            session,
            tenant_id=request.tenant_id,
            voice_id=request.brand_voice_id,
        )
        if brand_voice is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Brand voice {request.brand_voice_id!r} not found.",
            )

    try:
        return await run_pipeline(request, llm, brand_voice=brand_voice)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Pipeline error: {exc}",
        ) from exc
