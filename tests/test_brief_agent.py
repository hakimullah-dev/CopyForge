"""
Tests for BriefAgent.

All LLM calls are mocked — no real API key required.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.agents.brief_agent import _CRITICAL_FIELDS, BriefAgent, _ClarifyingQs
from app.schemas.brief import CopyBrief
from app.schemas.enums import ContentType, Tone
from app.schemas.request import CopyRequest

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def complete_request() -> CopyRequest:
    return CopyRequest(
        raw_user_input=(
            "I need a landing page for Vaultly, a password manager built for solo founders. "
            "It syncs across all devices with zero setup — no IT department, no configuration. "
            "Our target audience is indie hackers and solo founders aged 25-40 who juggle "
            "10+ SaaS tools and hate anything that feels like enterprise software. "
            "The goal is to drive free trial sign-ups. Competitors: 1Password and LastPass. "
            "USP: unlike those, Vaultly requires zero setup and has no team billing."
        ),
        content_type=ContentType.LANDING_PAGE,
        tone=Tone.CONVERSATIONAL,
    )


@pytest.fixture
def sparse_request() -> CopyRequest:
    return CopyRequest(
        raw_user_input="write copy for my app",
        content_type=ContentType.LANDING_PAGE,
    )


@pytest.fixture
def complete_brief() -> CopyBrief:
    return CopyBrief(
        product_name="Vaultly",
        product_description="A password manager for solo founders that syncs across all devices with zero setup.",
        target_audience="Solo founders and indie hackers aged 25-40 who juggle many SaaS tools.",
        primary_goal="Drive free trial sign-ups",
        key_benefits=["Zero setup", "Cross-device sync", "No IT department required"],
        unique_selling_points=["Zero setup vs 1Password/LastPass", "No team billing — flat solo price"],
        competitors=["1Password", "LastPass"],
        content_type=ContentType.LANDING_PAGE,
        tone=Tone.CONVERSATIONAL,
        word_count_target=None,
        is_complete=True,
        missing_fields=[],
    )


@pytest.fixture
def sparse_brief() -> CopyBrief:
    return CopyBrief(
        product_name="my app",
        product_description="",
        target_audience="",
        primary_goal="",
        key_benefits=[],
        unique_selling_points=[],
        content_type=ContentType.LANDING_PAGE,
        tone=Tone.CONVERSATIONAL,
        is_complete=False,
        missing_fields=list(_CRITICAL_FIELDS),
    )


@pytest.fixture
def mock_llm() -> MagicMock:
    llm = MagicMock()
    llm.route = MagicMock(return_value="gpt-4o-mini")
    llm.complete_json = AsyncMock()
    return llm


# ---------------------------------------------------------------------------
# BriefAgent.run() — complete input
# ---------------------------------------------------------------------------


async def test_run_complete_input_returns_complete_brief(
    complete_request, complete_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=complete_brief)
    agent = BriefAgent(mock_llm)

    result = await agent.run(complete_request)

    assert result.is_complete is True


async def test_run_complete_input_missing_fields_empty(
    complete_request, complete_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=complete_brief)
    agent = BriefAgent(mock_llm)

    result = await agent.run(complete_request)

    assert result.missing_fields == []


async def test_run_complete_input_all_critical_fields_present(
    complete_request, complete_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=complete_brief)
    agent = BriefAgent(mock_llm)

    result = await agent.run(complete_request)

    assert result.target_audience != ""
    assert result.primary_goal != ""
    assert len(result.key_benefits) > 0
    assert len(result.unique_selling_points) > 0


async def test_run_returns_copy_brief_type(
    complete_request, complete_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=complete_brief)
    agent = BriefAgent(mock_llm)

    result = await agent.run(complete_request)

    assert isinstance(result, CopyBrief)


# ---------------------------------------------------------------------------
# BriefAgent.run() — sparse input
# ---------------------------------------------------------------------------


async def test_run_sparse_input_is_incomplete(
    sparse_request, sparse_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=sparse_brief)
    agent = BriefAgent(mock_llm)

    result = await agent.run(sparse_request)

    assert result.is_complete is False


async def test_run_sparse_input_missing_fields_populated(
    sparse_request, sparse_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=sparse_brief)
    agent = BriefAgent(mock_llm)

    result = await agent.run(sparse_request)

    assert len(result.missing_fields) > 0


async def test_run_sparse_input_missing_fields_are_critical(
    sparse_request, sparse_brief, mock_llm
) -> None:
    """Every field in missing_fields must be one of the known critical fields."""
    mock_llm.complete_json = AsyncMock(return_value=sparse_brief)
    agent = BriefAgent(mock_llm)

    result = await agent.run(sparse_request)

    for field in result.missing_fields:
        assert field in _CRITICAL_FIELDS, f"Unexpected field in missing_fields: {field!r}"


# ---------------------------------------------------------------------------
# BriefAgent.run() — LLM call mechanics
# ---------------------------------------------------------------------------


async def test_run_uses_parse_model_route(
    complete_request, complete_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=complete_brief)
    agent = BriefAgent(mock_llm)

    await agent.run(complete_request)

    mock_llm.route.assert_called_with("parse")


async def test_run_passes_copy_brief_schema(
    complete_request, complete_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=complete_brief)
    agent = BriefAgent(mock_llm)

    await agent.run(complete_request)

    schema_arg = mock_llm.complete_json.call_args.kwargs["schema"]
    assert schema_arg is CopyBrief


async def test_run_agent_label_is_brief_agent(
    complete_request, complete_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=complete_brief)
    agent = BriefAgent(mock_llm)

    await agent.run(complete_request)

    assert mock_llm.complete_json.call_args.kwargs["agent"] == "brief_agent"


async def test_run_prompt_contains_raw_input(
    complete_request, complete_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=complete_brief)
    agent = BriefAgent(mock_llm)

    await agent.run(complete_request)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    assert complete_request.raw_user_input in full_text


async def test_run_prompt_contains_content_type(
    complete_request, complete_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=complete_brief)
    agent = BriefAgent(mock_llm)

    await agent.run(complete_request)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    assert complete_request.content_type.value in full_text


async def test_run_prompt_contains_locked_tone_when_provided(
    complete_request, complete_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=complete_brief)
    agent = BriefAgent(mock_llm)

    await agent.run(complete_request)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    assert complete_request.tone.value in full_text


async def test_run_prompt_contains_critical_fields_description(
    complete_request, complete_brief, mock_llm
) -> None:
    """The prompt must mention critical fields so the model knows what to flag."""
    mock_llm.complete_json = AsyncMock(return_value=complete_brief)
    agent = BriefAgent(mock_llm)

    await agent.run(complete_request)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    # All four critical fields must be named in the rendered prompt
    for field in _CRITICAL_FIELDS:
        assert field in full_text, f"Critical field {field!r} missing from prompt"


async def test_run_prompt_contains_no_invent_instruction(
    complete_request, complete_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=complete_brief)
    agent = BriefAgent(mock_llm)

    await agent.run(complete_request)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    # Template must contain an explicit "never invent" / "do not invent" guard
    assert any(phrase in full_text.lower() for phrase in ("never invent", "do not invent", "don't invent"))


async def test_run_prompt_omits_tone_lock_when_tone_is_none(
    complete_brief, mock_llm
) -> None:
    request_no_tone = CopyRequest(
        raw_user_input="Write a landing page for Acme SaaS.",
        content_type=ContentType.LANDING_PAGE,
        tone=None,
    )
    mock_llm.complete_json = AsyncMock(return_value=complete_brief)
    agent = BriefAgent(mock_llm)

    await agent.run(request_no_tone)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    # When tone is None the prompt must offer the valid tones list instead
    assert "infer" in full_text.lower()


# ---------------------------------------------------------------------------
# BriefAgent.clarifying_questions()
# ---------------------------------------------------------------------------


async def test_clarifying_questions_complete_brief_returns_empty_list(
    complete_brief, mock_llm
) -> None:
    agent = BriefAgent(mock_llm)

    result = await agent.clarifying_questions(complete_brief)

    assert result == []


async def test_clarifying_questions_complete_brief_makes_no_llm_call(
    complete_brief, mock_llm
) -> None:
    agent = BriefAgent(mock_llm)

    await agent.clarifying_questions(complete_brief)

    mock_llm.complete_json.assert_not_called()


async def test_clarifying_questions_returns_list_of_strings(
    sparse_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=_ClarifyingQs(questions=[
        "Who is the primary user of your app — consumers or businesses?",
        "What is the single most important action you want visitors to take?",
        "What does your app do that alternatives cannot?",
    ]))
    agent = BriefAgent(mock_llm)

    result = await agent.clarifying_questions(sparse_brief)

    assert isinstance(result, list)
    assert all(isinstance(q, str) for q in result)


async def test_clarifying_questions_count_is_between_2_and_4(
    sparse_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=_ClarifyingQs(questions=[
        "Question one?",
        "Question two?",
        "Question three?",
    ]))
    agent = BriefAgent(mock_llm)

    result = await agent.clarifying_questions(sparse_brief)

    assert 2 <= len(result) <= 4


async def test_clarifying_questions_uses_parse_model_route(
    sparse_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=_ClarifyingQs(questions=["Q?"]))
    agent = BriefAgent(mock_llm)

    await agent.clarifying_questions(sparse_brief)

    mock_llm.route.assert_called_with("parse")


async def test_clarifying_questions_uses_clarify_agent_label(
    sparse_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=_ClarifyingQs(questions=["Q?"]))
    agent = BriefAgent(mock_llm)

    await agent.clarifying_questions(sparse_brief)

    assert mock_llm.complete_json.call_args.kwargs["agent"] == "brief_agent_clarify"


async def test_clarifying_questions_prompt_mentions_missing_fields(
    sparse_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=_ClarifyingQs(questions=["Q?"]))
    agent = BriefAgent(mock_llm)

    await agent.clarifying_questions(sparse_brief)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    for field in sparse_brief.missing_fields:
        assert field in full_text, f"Missing field {field!r} not mentioned in clarify prompt"


async def test_clarifying_questions_prompt_mentions_product_name(
    sparse_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=_ClarifyingQs(questions=["Q?"]))
    agent = BriefAgent(mock_llm)

    await agent.clarifying_questions(sparse_brief)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    assert sparse_brief.product_name in full_text


async def test_clarifying_questions_fallback_when_missing_fields_empty(
    mock_llm
) -> None:
    """If missing_fields is somehow empty but is_complete is False, use all critical fields."""
    brief_no_missing_list = CopyBrief(
        product_name="Acme",
        product_description="Does stuff.",
        target_audience="",
        primary_goal="",
        key_benefits=[],
        unique_selling_points=[],
        content_type=ContentType.AD_COPY,
        tone=Tone.BOLD,
        is_complete=False,
        missing_fields=[],   # edge case: marked incomplete but list is empty
    )
    mock_llm.complete_json = AsyncMock(return_value=_ClarifyingQs(questions=["Q?"]))
    agent = BriefAgent(mock_llm)

    await agent.clarifying_questions(brief_no_missing_list)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    # All four critical fields must be named as the fallback
    for field in _CRITICAL_FIELDS:
        assert field in full_text


async def test_clarifying_questions_schema_is_clarifying_qs(
    sparse_brief, mock_llm
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=_ClarifyingQs(questions=["Q?"]))
    agent = BriefAgent(mock_llm)

    await agent.clarifying_questions(sparse_brief)

    assert mock_llm.complete_json.call_args.kwargs["schema"] is _ClarifyingQs


# ---------------------------------------------------------------------------
# Prompt template smoke test (real render, no LLM)
# ---------------------------------------------------------------------------


def test_extract_prompt_renders_with_tone() -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "brief", "extract",
        raw_input="Write a landing page for Acme, a SaaS tool for developers.",
        content_type="landing_page",
        tone="professional",
        valid_tones=[t.value for t in Tone],
    )
    assert "landing_page" in rendered
    assert "Acme" in rendered
    assert "professional" in rendered
    assert "target_audience" in rendered
    assert "unique_selling_points" in rendered


def test_extract_prompt_renders_without_tone() -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "brief", "extract",
        raw_input="Write copy for my startup.",
        content_type="ad_copy",
        tone=None,
        valid_tones=[t.value for t in Tone],
    )
    assert "infer" in rendered.lower()
    # All valid tones should be listed
    assert "conversational" in rendered
    assert "professional" in rendered


def test_extract_prompt_mentions_all_critical_fields() -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "brief", "extract",
        raw_input="dummy",
        content_type="landing_page",
        tone=None,
        valid_tones=[t.value for t in Tone],
    )
    for field in _CRITICAL_FIELDS:
        assert field in rendered, f"Critical field {field!r} not found in rendered prompt"


def test_extract_prompt_contains_no_invent_rule() -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "brief", "extract",
        raw_input="dummy",
        content_type="email",
        tone=None,
        valid_tones=[t.value for t in Tone],
    )
    assert any(
        phrase in rendered.lower()
        for phrase in ("never invent", "do not invent", "don't invent")
    )


def test_extract_prompt_contains_is_complete_rule() -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "brief", "extract",
        raw_input="dummy",
        content_type="email",
        tone=None,
        valid_tones=[t.value for t in Tone],
    )
    assert "is_complete" in rendered
