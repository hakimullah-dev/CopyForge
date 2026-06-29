from __future__ import annotations

from app.core.llm_client import LLMClient
from app.core.prompt_manager import PromptManager
from app.knowledge.frameworks.library import frameworks_summary_for_strategist
from app.schemas.brief import CopyBrief
from app.schemas.enums import Framework
from app.schemas.strategy import CopyBlueprint


async def plan_strategy(
    brief: CopyBrief,
    llm: LLMClient,
    pm: PromptManager | None = None,
) -> CopyBlueprint:
    """
    Select a copywriting framework and produce a CopyBlueprint from a completed CopyBrief.

    The full frameworks reference is injected into the prompt so the model can make
    an informed selection rather than guessing. Uses the creative-model route since
    strategy quality compounds directly into copy quality.
    """
    if pm is None:
        pm = PromptManager()

    frameworks_ref = frameworks_summary_for_strategist()

    prompt = pm.render(
        "strategy",
        "plan",
        brief=brief,
        frameworks_reference=frameworks_ref,
        valid_frameworks=[f.value for f in Framework],
    )

    return await llm.complete_json(
        messages=[{"role": "user", "content": prompt}],
        schema=CopyBlueprint,
        agent="strategist",
        model=llm.route("creative"),
    )
