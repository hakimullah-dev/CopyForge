from __future__ import annotations

from app.core.llm_client import LLMClient
from app.core.prompt_manager import PromptManager
from app.schemas.brief import CopyBrief
from app.schemas.output import CopyDraft, CritiqueResult
from app.schemas.voice import BrandVoice


async def critique_draft(
    draft: CopyDraft,
    brief: CopyBrief,
    llm: LLMClient,
    brand_voice: BrandVoice | None = None,
    pm: PromptManager | None = None,
) -> CritiqueResult:
    """
    Review *draft* against the brief (and optional brand voice) and return a
    CritiqueResult that includes a fully revised copy string.

    Uses the cheap model at low temperature — this is an editing task that rewards
    precision over creativity.
    """
    if pm is None:
        pm = PromptManager()

    prompt = pm.render(
        "critic",
        "review",
        draft_content=draft.content,
        brief=brief,
        brand_voice=brand_voice,
    )

    return await llm.complete_json(
        messages=[{"role": "user", "content": prompt}],
        schema=CritiqueResult,
        agent="critic",
        model=llm.route("critique"),
        temperature=0.3,
    )
