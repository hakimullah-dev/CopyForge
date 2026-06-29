from __future__ import annotations

from collections.abc import Callable

from app.content_types.specs import get_spec
from app.core.llm_client import LLMClient
from app.core.prompt_manager import PromptManager
from app.knowledge.frameworks.library import frameworks_summary_for_strategist
from app.schemas.brief import CopyBrief
from app.schemas.enums import Framework
from app.schemas.research import ResearchPack
from app.schemas.strategy import CopyBlueprint

# Temperature that balances strategic creativity with output consistency.
# Lower than the writer (0.8) because framework selection benefits from
# deliberate reasoning; higher than parsing tasks (where 0.0-0.2 is typical).
_STRATEGY_TEMPERATURE: float = 0.5


class StrategistAgent:
    """
    Produces a CopyBlueprint from a CopyBrief and a ResearchPack.

    Responsibilities:
      - Choose the single best copywriting framework for this situation.
      - Anchor every strategic decision in the customer research evidence.
      - Produce a section-by-section plan the writer can execute immediately.

    The framework library is injectable so that tests can supply a shorter
    summary without rendering the full 2 000-token frameworks reference.
    """

    def __init__(
        self,
        llm: LLMClient,
        pm: PromptManager | None = None,
        frameworks_fn: Callable[[], str] | None = None,
    ) -> None:
        self._llm = llm
        self._pm = pm or PromptManager()
        # Allow callers to swap the framework reference (e.g. a stub in tests).
        self._frameworks_fn = frameworks_fn or frameworks_summary_for_strategist

    async def run(
        self,
        brief: CopyBrief,
        research: ResearchPack,
    ) -> CopyBlueprint:
        """
        Build a CopyBlueprint from *brief* and *research*.

        Uses the default (strongest) model at temperature 0.5 — strategy is
        reasoning-heavy and the quality of the blueprint compounds directly into
        copy quality. A weak blueprint produces weak copy regardless of writer skill.
        """
        frameworks_ref = self._frameworks_fn()
        content_spec = get_spec(brief.content_type)

        prompt = self._pm.render(
            "strategy",
            "blueprint",
            brief=brief,
            research=research,
            frameworks_reference=frameworks_ref,
            valid_frameworks=[f.value for f in Framework],
            content_spec=content_spec,
        )

        return await self._llm.complete_json(
            messages=[{"role": "user", "content": prompt}],
            schema=CopyBlueprint,
            agent="strategist_agent",
            model=self._llm.route("creative"),
            temperature=_STRATEGY_TEMPERATURE,
        )
