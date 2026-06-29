"""
Tests for ResearchAgent.

Uses FakeSearchProvider for all search calls and a mocked LLMClient —
no real API keys or network access required.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.agents.research_agent import (
    FakeSearchProvider,
    OpenAIWebSearchProvider,
    ResearchAgent,
    SearchProvider,
    SearchResult,
    _deduplicate,
    _extract_citations,
)
from app.schemas.brief import CopyBrief
from app.schemas.enums import ContentType, Tone
from app.schemas.research import ResearchPack

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

CANNED_SNIPPETS = [
    SearchResult(
        title="Vaultly Review 2025",
        url="https://reviews.example.com/vaultly",
        snippet=(
            "I was drowning in password resets before I found Vaultly. "
            "Now I never think about it. Setup took 30 seconds."
        ),
    ),
    SearchResult(
        title="1Password vs Vaultly Comparison",
        url="https://techblog.example.com/comparison",
        snippet=(
            "1Password is overkill and too expensive for solo founders. "
            "Vaultly's flat-rate pricing and zero-setup approach is a genuine relief. "
            "The main objection I hear: 'can I trust a smaller vendor with my passwords?'"
        ),
    ),
    SearchResult(
        title="Password Manager Problems Forum",
        url="https://forum.example.com/passwords",
        snippet=(
            "My biggest pain: I switch devices three times a day and I just want "
            "everything to sync without me thinking about it. Team billing is a nightmare "
            "when you're a solo operator."
        ),
    ),
]

CANNED_RESEARCH_PACK = ResearchPack(
    voice_of_customer=[
        "I was drowning in password resets before I found Vaultly.",
        "I just want everything to sync without me thinking about it.",
    ],
    pain_points=[
        "Frequent password resets breaking workflow.",
        "Team billing is a nightmare for solo operators.",
        "Switching devices three times a day with no seamless sync.",
    ],
    desires=[
        "Never having to think about passwords again.",
        "Setup that takes 30 seconds and stays out of the way.",
    ],
    competitor_angles=[
        "1Password positioned as enterprise-grade but seen as overkill by solo founders.",
    ],
    objections=[
        "Can I trust a smaller vendor with my passwords?",
        "1Password is the safe default — switching feels risky.",
    ],
    sources=[
        "https://reviews.example.com/vaultly",
        "https://techblog.example.com/comparison",
        "https://forum.example.com/passwords",
    ],
)


@pytest.fixture
def brief() -> CopyBrief:
    return CopyBrief(
        product_name="Vaultly",
        product_description="A password manager for solo founders that syncs everywhere with zero setup.",
        target_audience="Solo founders and indie hackers aged 25-40.",
        primary_goal="Drive free trial sign-ups.",
        key_benefits=["Zero setup", "Cross-device sync", "No team billing"],
        unique_selling_points=["Zero setup — no IT required", "Flat solo pricing"],
        competitors=["1Password", "LastPass"],
        content_type=ContentType.LANDING_PAGE,
        tone=Tone.CONVERSATIONAL,
        is_complete=True,
        missing_fields=[],
    )


@pytest.fixture
def brief_no_competitors() -> CopyBrief:
    return CopyBrief(
        product_name="Acme",
        product_description="Project management for freelancers.",
        target_audience="Freelancers and consultants.",
        primary_goal="Sign-ups.",
        key_benefits=["Simple"],
        unique_selling_points=["Built for solo operators"],
        content_type=ContentType.LANDING_PAGE,
        tone=Tone.PROFESSIONAL,
        is_complete=True,
        missing_fields=[],
    )


@pytest.fixture
def fake_search() -> FakeSearchProvider:
    return FakeSearchProvider(results=CANNED_SNIPPETS)


@pytest.fixture
def mock_llm() -> MagicMock:
    llm = MagicMock()
    llm.route = MagicMock(return_value="gpt-4o-mini")
    llm.complete_json = AsyncMock(return_value=CANNED_RESEARCH_PACK)
    return llm


@pytest.fixture
def agent(mock_llm, fake_search) -> ResearchAgent:
    return ResearchAgent(llm=mock_llm, search=fake_search)


# ---------------------------------------------------------------------------
# SearchProvider interface
# ---------------------------------------------------------------------------


def test_fake_search_provider_is_search_provider() -> None:
    assert isinstance(FakeSearchProvider(), SearchProvider)


def test_openai_web_search_provider_is_search_provider() -> None:
    # Check the class hierarchy without instantiating (avoids SDK call).
    assert issubclass(OpenAIWebSearchProvider, SearchProvider)


async def test_fake_search_returns_canned_results(fake_search: FakeSearchProvider) -> None:
    results = await fake_search.search("anything")
    assert results == CANNED_SNIPPETS


async def test_fake_search_records_queries(fake_search: FakeSearchProvider) -> None:
    await fake_search.search("query one")
    await fake_search.search("query two")
    assert fake_search.queries_received == ["query one", "query two"]


async def test_fake_search_empty_by_default() -> None:
    provider = FakeSearchProvider()
    assert await provider.search("anything") == []


# ---------------------------------------------------------------------------
# _deduplicate helper
# ---------------------------------------------------------------------------


def test_deduplicate_removes_duplicate_urls() -> None:
    r1 = SearchResult(title="A", url="https://same.com", snippet="First.")
    r2 = SearchResult(title="B", url="https://same.com", snippet="Second.")
    r3 = SearchResult(title="C", url="https://other.com", snippet="Third.")

    result = _deduplicate([r1, r2, r3])

    assert len(result) == 2
    assert result[0].url == "https://same.com"
    assert result[1].url == "https://other.com"


def test_deduplicate_preserves_first_occurrence() -> None:
    r1 = SearchResult(title="First", url="https://x.com", snippet="From r1.")
    r2 = SearchResult(title="Second", url="https://x.com", snippet="From r2.")

    result = _deduplicate([r1, r2])

    assert result[0].snippet == "From r1."


def test_deduplicate_empty_list() -> None:
    assert _deduplicate([]) == []


def test_deduplicate_all_unique() -> None:
    results = [
        SearchResult(title="A", url="https://a.com", snippet="a"),
        SearchResult(title="B", url="https://b.com", snippet="b"),
    ]
    assert len(_deduplicate(results)) == 2


# ---------------------------------------------------------------------------
# _extract_citations helper
# ---------------------------------------------------------------------------


def _make_fake_responses_output(citations: list[dict]) -> list:
    """Build a minimal fake Responses API output structure for _extract_citations."""

    class FakeAnn:
        def __init__(self, c: dict) -> None:
            self.type = "url_citation"
            self.url = c["url"]
            self.title = c.get("title", c["url"])
            self.end_index = c.get("end_index", 50)

    class FakeBlock:
        def __init__(self, text: str, anns: list) -> None:
            self.text = text
            self.annotations = [FakeAnn(a) for a in anns]

    class FakeMessage:
        type = "message"

        def __init__(self, text: str, anns: list) -> None:
            self.content = [FakeBlock(text, anns)]

    return [FakeMessage("Some synthesized text here and more text.", citations)]


def test_extract_citations_returns_search_results() -> None:
    output = _make_fake_responses_output([
        {"url": "https://a.com", "title": "Page A", "end_index": 30},
    ])
    results = _extract_citations(output)
    assert len(results) == 1
    assert isinstance(results[0], SearchResult)
    assert results[0].url == "https://a.com"
    assert results[0].title == "Page A"


def test_extract_citations_deduplicates_urls() -> None:
    output = _make_fake_responses_output([
        {"url": "https://dup.com", "title": "Dup", "end_index": 20},
        {"url": "https://dup.com", "title": "Dup again", "end_index": 40},
    ])
    results = _extract_citations(output)
    assert len(results) == 1


def test_extract_citations_ignores_non_message_items() -> None:
    class FakeToolCall:
        type = "web_search_call"

    results = _extract_citations([FakeToolCall()])
    assert results == []


def test_extract_citations_uses_url_as_title_fallback() -> None:
    output = _make_fake_responses_output([
        {"url": "https://notitle.com", "end_index": 10},
    ])
    results = _extract_citations(output)
    assert results[0].title == "https://notitle.com"


# ---------------------------------------------------------------------------
# ResearchAgent._build_queries
# ---------------------------------------------------------------------------


def test_build_queries_includes_product_name(agent: ResearchAgent, brief: CopyBrief) -> None:
    queries = agent._build_queries(brief)
    for q in queries:
        assert "Vaultly" in q or "1Password" in q


def test_build_queries_includes_review_query(agent: ResearchAgent, brief: CopyBrief) -> None:
    queries = agent._build_queries(brief)
    assert any("review" in q.lower() for q in queries)


def test_build_queries_includes_complaints_query(agent: ResearchAgent, brief: CopyBrief) -> None:
    queries = agent._build_queries(brief)
    assert any("complaint" in q.lower() or "problem" in q.lower() for q in queries)


def test_build_queries_includes_competitor_when_present(
    agent: ResearchAgent, brief: CopyBrief
) -> None:
    queries = agent._build_queries(brief)
    # At least one query should reference the first competitor
    assert any("1Password" in q for q in queries)


def test_build_queries_no_competitor_query_when_none(
    agent: ResearchAgent, brief_no_competitors: CopyBrief
) -> None:
    queries = agent._build_queries(brief_no_competitors)
    # Without competitors the third query slot is skipped
    assert len(queries) == 2


def test_build_queries_max_three(agent: ResearchAgent, brief: CopyBrief) -> None:
    queries = agent._build_queries(brief)
    assert len(queries) <= 3


def test_build_queries_at_least_two(agent: ResearchAgent, brief: CopyBrief) -> None:
    queries = agent._build_queries(brief)
    assert len(queries) >= 2


# ---------------------------------------------------------------------------
# ResearchAgent.run() — core output
# ---------------------------------------------------------------------------


async def test_run_returns_research_pack(agent: ResearchAgent, brief: CopyBrief) -> None:
    result = await agent.run(brief)
    assert isinstance(result, ResearchPack)


async def test_run_voice_of_customer_populated(agent: ResearchAgent, brief: CopyBrief) -> None:
    result = await agent.run(brief)
    assert len(result.voice_of_customer) > 0


async def test_run_sources_populated(agent: ResearchAgent, brief: CopyBrief) -> None:
    result = await agent.run(brief)
    assert len(result.sources) > 0


async def test_run_sources_are_urls(agent: ResearchAgent, brief: CopyBrief) -> None:
    result = await agent.run(brief)
    for source in result.sources:
        assert source.startswith("http"), f"Expected URL, got: {source!r}"


async def test_run_pain_points_populated(agent: ResearchAgent, brief: CopyBrief) -> None:
    result = await agent.run(brief)
    assert len(result.pain_points) > 0


async def test_run_objections_populated(agent: ResearchAgent, brief: CopyBrief) -> None:
    result = await agent.run(brief)
    assert len(result.objections) > 0


# ---------------------------------------------------------------------------
# ResearchAgent.run() — search mechanics
# ---------------------------------------------------------------------------


async def test_run_calls_search_multiple_times(
    fake_search: FakeSearchProvider, mock_llm: MagicMock, brief: CopyBrief
) -> None:
    agent = ResearchAgent(llm=mock_llm, search=fake_search)
    await agent.run(brief)
    assert len(fake_search.queries_received) >= 2


async def test_run_sends_all_queries_concurrently(
    fake_search: FakeSearchProvider, mock_llm: MagicMock, brief: CopyBrief
) -> None:
    agent = ResearchAgent(llm=mock_llm, search=fake_search)
    await agent.run(brief)
    # All queries must have been issued
    assert len(fake_search.queries_received) == len(agent._build_queries(brief))


async def test_run_deduplicates_snippets_before_synthesis(
    mock_llm: MagicMock, brief: CopyBrief
) -> None:
    """When every query returns the same URL, the prompt must only contain it once."""
    dup_snippet = SearchResult(
        title="Dup", url="https://dup.example.com", snippet="Same content every time."
    )
    fake = FakeSearchProvider(results=[dup_snippet])
    agent = ResearchAgent(llm=mock_llm, search=fake)

    await agent.run(brief)

    prompt_text = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    assert prompt_text.count("https://dup.example.com") == 1


async def test_run_with_empty_search_results_still_calls_llm(
    mock_llm: MagicMock, brief: CopyBrief
) -> None:
    empty_search = FakeSearchProvider(results=[])
    agent = ResearchAgent(llm=mock_llm, search=empty_search)

    result = await agent.run(brief)

    mock_llm.complete_json.assert_called_once()
    assert isinstance(result, ResearchPack)


# ---------------------------------------------------------------------------
# ResearchAgent.run() — synthesis prompt content
# ---------------------------------------------------------------------------


async def test_run_prompt_contains_snippet_text(
    agent: ResearchAgent, brief: CopyBrief, mock_llm: MagicMock
) -> None:
    await agent.run(brief)

    prompt_text = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    for snippet in CANNED_SNIPPETS:
        assert snippet.snippet in prompt_text


async def test_run_prompt_contains_snippet_urls(
    agent: ResearchAgent, brief: CopyBrief, mock_llm: MagicMock
) -> None:
    await agent.run(brief)

    prompt_text = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    for snippet in CANNED_SNIPPETS:
        assert snippet.url in prompt_text


async def test_run_prompt_contains_product_name(
    agent: ResearchAgent, brief: CopyBrief, mock_llm: MagicMock
) -> None:
    await agent.run(brief)

    prompt_text = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    assert brief.product_name in prompt_text


async def test_run_prompt_contains_no_fabrication_instruction(
    agent: ResearchAgent, brief: CopyBrief, mock_llm: MagicMock
) -> None:
    await agent.run(brief)

    prompt_text = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    assert any(
        phrase in prompt_text.lower()
        for phrase in ("do not fabricate", "no fabrication", "do not invent")
    )


async def test_run_prompt_contains_sources_instruction(
    agent: ResearchAgent, brief: CopyBrief, mock_llm: MagicMock
) -> None:
    await agent.run(brief)

    prompt_text = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    assert "sources" in prompt_text.lower()


# ---------------------------------------------------------------------------
# ResearchAgent.run() — LLM call mechanics
# ---------------------------------------------------------------------------


async def test_run_calls_llm_once_for_synthesis(
    agent: ResearchAgent, brief: CopyBrief, mock_llm: MagicMock
) -> None:
    await agent.run(brief)
    mock_llm.complete_json.assert_called_once()


async def test_run_uses_parse_model_route(
    agent: ResearchAgent, brief: CopyBrief, mock_llm: MagicMock
) -> None:
    await agent.run(brief)
    mock_llm.route.assert_called_with("parse")


async def test_run_passes_research_pack_schema(
    agent: ResearchAgent, brief: CopyBrief, mock_llm: MagicMock
) -> None:
    await agent.run(brief)
    assert mock_llm.complete_json.call_args.kwargs["schema"] is ResearchPack


async def test_run_agent_label(
    agent: ResearchAgent, brief: CopyBrief, mock_llm: MagicMock
) -> None:
    await agent.run(brief)
    assert mock_llm.complete_json.call_args.kwargs["agent"] == "research_agent"


# ---------------------------------------------------------------------------
# SearchProvider swappability
# ---------------------------------------------------------------------------


async def test_different_providers_produce_different_prompts(
    mock_llm: MagicMock, brief: CopyBrief
) -> None:
    """Swapping the search backend changes what the LLM sees."""
    snippets_a = [SearchResult(title="A", url="https://a.com", snippet="Content A.")]
    snippets_b = [SearchResult(title="B", url="https://b.com", snippet="Content B.")]

    agent_a = ResearchAgent(llm=mock_llm, search=FakeSearchProvider(snippets_a))
    agent_b = ResearchAgent(llm=mock_llm, search=FakeSearchProvider(snippets_b))

    await agent_a.run(brief)
    prompt_a = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]

    mock_llm.complete_json.reset_mock()

    await agent_b.run(brief)
    prompt_b = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]

    assert "Content A." in prompt_a
    assert "Content A." not in prompt_b
    assert "Content B." in prompt_b


# ---------------------------------------------------------------------------
# Prompt template smoke tests (real render, no LLM)
# ---------------------------------------------------------------------------


def test_synthesize_prompt_renders(brief: CopyBrief) -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "research", "synthesize",
        brief=brief,
        snippets=CANNED_SNIPPETS,
    )

    assert brief.product_name in rendered
    assert CANNED_SNIPPETS[0].url in rendered
    assert CANNED_SNIPPETS[0].snippet in rendered
    assert len(rendered) > 300


def test_synthesize_prompt_contains_no_fabrication_rule(brief: CopyBrief) -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "research", "synthesize",
        brief=brief,
        snippets=CANNED_SNIPPETS,
    )

    assert any(
        phrase in rendered.lower()
        for phrase in ("no fabrication", "do not fabricate", "do not invent")
    )


def test_synthesize_prompt_lists_all_snippets(brief: CopyBrief) -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "research", "synthesize",
        brief=brief,
        snippets=CANNED_SNIPPETS,
    )

    for s in CANNED_SNIPPETS:
        assert s.url in rendered
        assert s.snippet in rendered


def test_synthesize_prompt_renders_with_empty_snippets(brief: CopyBrief) -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "research", "synthesize",
        brief=brief,
        snippets=[],
    )
    assert brief.product_name in rendered


def test_synthesize_prompt_renders_with_no_competitors(brief_no_competitors: CopyBrief) -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "research", "synthesize",
        brief=brief_no_competitors,
        snippets=CANNED_SNIPPETS[:1],
    )
    assert "none listed" in rendered
