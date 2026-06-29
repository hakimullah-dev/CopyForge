from __future__ import annotations

from collections.abc import Callable

from app.agents.writer import parse_sections
from app.content_types.specs import get_spec
from app.core.llm_client import LLMClient
from app.core.prompt_manager import PromptManager
from app.knowledge.frameworks.library import FrameworkEntry, get_framework
from app.knowledge.rag.store import SwipeStore
from app.schemas.brief import CopyBrief
from app.schemas.enums import Framework
from app.schemas.output import CopyDraft
from app.schemas.strategy import CopyBlueprint
from app.schemas.voice import BrandVoice

_WRITER_TEMPERATURE: float = 0.8
_SWIPE_TOP_K: int = 3


def _default_get_fw(fw: Framework) -> FrameworkEntry | None:
    """Wrap the library lookup so Framework.NONE and missing keys return None cleanly."""
    try:
        return get_framework(fw)
    except (ValueError, KeyError):
        return None


class WriterAgent:
    """
    Produces a first-draft CopyDraft by:

      1. Fetching semantically-matched swipe examples from the SwipeStore.
      2. Looking up the chosen framework's step descriptions from the library.
      3. Rendering the writer/draft template with brief, blueprint, brand voice,
         swipe examples, and framework guide.
      4. Calling the LLM (default model, temperature 0.8) to write the copy.
      5. Parsing [Section Label] markers from the response into section_breakdown.

    The framework library and SwipeStore are both injectable so they can be
    stubbed out in tests without touching the filesystem or network.
    """

    def __init__(
        self,
        llm: LLMClient,
        pm: PromptManager | None = None,
        swipe_store: SwipeStore | None = None,
        get_fw: Callable[[Framework], FrameworkEntry | None] | None = None,
    ) -> None:
        self._llm = llm
        self._pm = pm or PromptManager()
        self._swipe_store = swipe_store
        self._get_fw = get_fw or _default_get_fw

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run(
        self,
        brief: CopyBrief,
        blueprint: CopyBlueprint,
        brand_voice: BrandVoice | None = None,
    ) -> CopyDraft:
        """
        Write a first draft of copy from *brief* and *blueprint*.

        Parameters
        ----------
        brief:
            Completed CopyBrief that drove the strategy.
        blueprint:
            CopyBlueprint produced by the StrategistAgent.
        brand_voice:
            Optional BrandVoice profile; injected into the BRAND VOICE section
            of the prompt when supplied.
        """
        swipe_examples = await self._fetch_swipes(brief, blueprint)
        framework_entry = self._get_fw(blueprint.chosen_framework)
        content_spec = get_spec(brief.content_type)

        prompt = self._pm.render(
            "writer",
            "draft",
            brief=brief,
            blueprint=blueprint,
            brand_voice=brand_voice,
            swipe_examples=swipe_examples,
            framework_entry=framework_entry,
            content_spec=content_spec,
        )

        response = await self._llm.complete(
            messages=[{"role": "user", "content": prompt}],
            model=self._llm.route("creative"),
            temperature=_WRITER_TEMPERATURE,
            max_tokens=3000,
            agent="writer_agent",
        )

        section_breakdown = parse_sections(response.text)
        variants = [
            section_breakdown[vk].strip()
            for vk in content_spec.variant_sections
            if vk in section_breakdown
        ]

        return CopyDraft(
            content=response.text,
            framework_used=blueprint.chosen_framework,
            section_breakdown=section_breakdown,
            version=1,
            variants=variants,
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    async def _fetch_swipes(
        self,
        brief: CopyBrief,
        blueprint: CopyBlueprint,
    ) -> list[str] | None:
        """
        Query the SwipeStore for examples that match the big idea and content type.

        Returns None when no swipe store is configured, or when the store returns
        no hits — both cases cause the SWIPE FILE block to be omitted from the prompt.
        """
        if self._swipe_store is None:
            return None

        query = self._build_swipe_query(blueprint, brief)
        hits = await self._swipe_store.search(
            query=query,
            content_type=brief.content_type.value,
            top_k=_SWIPE_TOP_K,
        )
        if not hits:
            return None

        return [h["text"] for h in hits]

    @staticmethod
    def _build_swipe_query(blueprint: CopyBlueprint, brief: CopyBrief) -> str:
        """
        Build the semantic search query from the blueprint's big idea and the
        content type. The big idea provides topical relevance; the content type
        anchors the format so we retrieve landing pages for landing pages, etc.
        """
        return f"{blueprint.big_idea} {brief.content_type.value}"
