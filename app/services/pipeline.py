from __future__ import annotations

from app.agents.brief import extract_brief
from app.agents.critic import critique_draft
from app.agents.strategy import plan_strategy
from app.agents.writer import parse_sections, write_draft
from app.core.llm_client import LLMClient
from app.core.prompt_manager import PromptManager
from app.knowledge.rag.store import SwipeStore
from app.schemas.output import CopyDraft, CopyOutput
from app.schemas.request import CopyRequest
from app.schemas.voice import BrandVoice


async def run_pipeline(
    request: CopyRequest,
    llm: LLMClient,
    swipe_store: SwipeStore | None = None,
    pm: PromptManager | None = None,
    brand_voice: BrandVoice | None = None,
) -> CopyOutput:
    """
    Orchestrate the full copy-generation pipeline:

        1. Use caller-supplied BrandVoice (resolved from DB by the endpoint)
        2. Extract a structured CopyBrief from the raw user input
        3. Build a CopyBlueprint (framework + section plan)
        4. Retrieve swipe-file examples from the RAG store (optional)
        5. Write draft v1
        6. Critique draft v1 and produce a revised draft v2
        7. Return CopyOutput with both drafts and final content

    Parameters
    ----------
    request:
        The incoming CopyRequest — provides raw input, content type, and optional
        brand_voice_id / tenant_id.
    llm:
        LLMClient shared across all agents.
    swipe_store:
        Optional SwipeStore; when supplied, the three most relevant swipe examples
        are fetched and injected into the writer prompt.
    pm:
        Optional PromptManager override (useful in tests to control template
        resolution without touching the filesystem).
    brand_voice:
        Resolved BrandVoice; the caller (endpoint) is responsible for loading it
        from the DB using ``request.brand_voice_id``.
    """
    # ── 1. Brand Voice ────────────────────────────────────────────────────────
    # brand_voice is resolved by the caller (endpoint) from the DB.

    # ── 2. Brief extraction ──────────────────────────────────────────────────
    brief = await extract_brief(request, llm, pm)

    # ── 3. Strategy ──────────────────────────────────────────────────────────
    blueprint = await plan_strategy(brief, llm, pm)

    # ── 4. Swipe-file retrieval ──────────────────────────────────────────────
    swipe_examples: list[str] | None = None
    if swipe_store is not None:
        hits = await swipe_store.search(
            query=blueprint.big_idea,
            content_type=brief.content_type.value,
            top_k=3,
        )
        if hits:
            swipe_examples = [h["text"] for h in hits]

    # ── 5. Write v1 ──────────────────────────────────────────────────────────
    draft_v1 = await write_draft(
        brief,
        blueprint,
        llm,
        brand_voice=brand_voice,
        swipe_examples=swipe_examples,
        pm=pm,
        version=1,
    )

    # ── 6. Critique + revision ────────────────────────────────────────────────
    critique = await critique_draft(draft_v1, brief, llm, brand_voice=brand_voice, pm=pm)

    draft_v2 = CopyDraft(
        content=critique.revised_content,
        framework_used=blueprint.chosen_framework,
        section_breakdown=parse_sections(critique.revised_content),
        version=2,
    )

    # ── 7. Assemble output ────────────────────────────────────────────────────
    return CopyOutput(
        final_content=draft_v2.content,
        brief=brief,
        blueprint=blueprint,
        versions=[draft_v1, draft_v2],
    )
