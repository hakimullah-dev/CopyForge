"""
Researcher Agent — web search + LLM synthesis -> ResearchPack.

Search backend is fully swappable via the SearchProvider interface.
The only concrete provider that hits the network is OpenAIWebSearchProvider;
FakeSearchProvider is provided for tests and offline development.

OpenAIWebSearchProvider requires openai>=2.0.0 (Responses API).
"""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod

from pydantic import BaseModel, Field

from app.core.llm_client import LLMClient
from app.core.prompt_manager import PromptManager
from app.schemas.brief import CopyBrief
from app.schemas.research import ResearchPack

# ---------------------------------------------------------------------------
# Data model for a single search hit
# ---------------------------------------------------------------------------


class SearchResult(BaseModel):
    title: str = Field(description="Page or article title.")
    url: str = Field(description="Source URL.")
    snippet: str = Field(description="Relevant excerpt from the page.")


# ---------------------------------------------------------------------------
# SearchProvider interface + implementations
# ---------------------------------------------------------------------------


class SearchProvider(ABC):
    """Pluggable search backend. Swap the implementation without changing the agent."""

    @abstractmethod
    async def search(self, query: str) -> list[SearchResult]:
        """Run *query* and return a ranked list of search hits."""


class FakeSearchProvider(SearchProvider):
    """
    Returns a fixed list of SearchResults for every query.

    Designed for tests and offline development. Records every query it receives
    in ``queries_received`` so tests can assert on query construction.
    """

    def __init__(self, results: list[SearchResult] | None = None) -> None:
        self._results: list[SearchResult] = results or []
        self.queries_received: list[str] = []

    async def search(self, query: str) -> list[SearchResult]:
        self.queries_received.append(query)
        return self._results


class OpenAIWebSearchProvider(SearchProvider):
    """
    Runs queries via the OpenAI Responses API with the web_search_preview tool.

    The provider extracts url_citation annotations from the model's response and
    converts them into SearchResult objects. The snippet is the portion of the
    model's synthesised answer that immediately precedes each citation.
    """

    def __init__(self, api_key: str, model: str = "gpt-4o-mini") -> None:
        from openai import AsyncOpenAI  # noqa: PLC0415

        self._client = AsyncOpenAI(api_key=api_key)
        self._model = model

    async def search(self, query: str) -> list[SearchResult]:
        response = await self._client.responses.create(
            model=self._model,
            tools=[{"type": "web_search_preview"}],
            input=query,
        )
        return _extract_citations(response.output)


def _extract_citations(output: list) -> list[SearchResult]:
    """
    Pull url_citation annotations out of a Responses API output list.

    Each url_citation annotation marks a range in the model's answer text.
    The snippet is the 200-character window ending at the citation boundary,
    which typically contains the claim that prompted the citation.
    """
    results: list[SearchResult] = []
    seen_urls: set[str] = set()

    for item in output:
        if getattr(item, "type", None) != "message":
            continue
        for block in getattr(item, "content", []):
            text: str = getattr(block, "text", "") or ""
            for ann in getattr(block, "annotations", []):
                if getattr(ann, "type", None) != "url_citation":
                    continue
                url: str = getattr(ann, "url", "")
                if url in seen_urls:
                    continue
                seen_urls.add(url)
                end = getattr(ann, "end_index", len(text))
                start = max(0, end - 200)
                results.append(SearchResult(
                    title=getattr(ann, "title", None) or url,
                    url=url,
                    snippet=text[start:end].strip(),
                ))

    return results


# ---------------------------------------------------------------------------
# ResearchAgent
# ---------------------------------------------------------------------------


class ResearchAgent:
    """
    Builds a ResearchPack from a CopyBrief by:

      1. Constructing 2-3 targeted search queries (product + audience/complaints/competitors).
      2. Running all queries concurrently through the SearchProvider.
      3. Deduplicating results by URL.
      4. Synthesising the snippets into a structured ResearchPack via the LLM.
    """

    def __init__(
        self,
        llm: LLMClient,
        search: SearchProvider,
        pm: PromptManager | None = None,
    ) -> None:
        self._llm = llm
        self._search = search
        self._pm = pm or PromptManager()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run(self, brief: CopyBrief) -> ResearchPack:
        """Run searches for *brief* and synthesise the snippets into a ResearchPack."""
        queries = self._build_queries(brief)

        # Fan out all searches concurrently; one slow or empty result won't block others.
        per_query: list[list[SearchResult]] = await asyncio.gather(
            *[self._search.search(q) for q in queries]
        )

        snippets = _deduplicate([r for batch in per_query for r in batch])

        prompt = self._pm.render(
            "research",
            "synthesize",
            brief=brief,
            snippets=snippets,
        )

        return await self._llm.complete_json(
            messages=[{"role": "user", "content": prompt}],
            schema=ResearchPack,
            agent="research_agent",
            model=self._llm.route("parse"),
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _build_queries(self, brief: CopyBrief) -> list[str]:
        """
        Build 2-3 search queries targeted at finding:
          • Real customer reviews and experiences with the product.
          • Complaints, problems, and reasons people look for alternatives.
          • Head-to-head comparisons with the primary competitor (when listed).
        """
        product = brief.product_name
        queries: list[str] = [
            f'"{product}" reviews experience',
            f'"{product}" problems complaints alternatives',
        ]
        if brief.competitors:
            comp = brief.competitors[0]
            queries.append(f'"{comp}" vs "{product}"')
        return queries[:3]


def _deduplicate(results: list[SearchResult]) -> list[SearchResult]:
    seen: set[str] = set()
    unique: list[SearchResult] = []
    for r in results:
        if r.url not in seen:
            seen.add(r.url)
            unique.append(r)
    return unique
