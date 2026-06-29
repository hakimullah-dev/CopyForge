"""
Tests for the CopyForge agent pipeline.

All LLM calls are mocked — no real API keys required.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.schemas.brief import CopyBrief
from app.schemas.enums import ContentType, Framework, Tone
from app.schemas.output import CopyDraft, CopyOutput, CritiqueResult
from app.schemas.request import CopyRequest
from app.schemas.strategy import CopyBlueprint
from app.schemas.voice import BrandVoice

# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def copy_request() -> CopyRequest:
    return CopyRequest(
        raw_user_input=(
            "I need a landing page for Vaultly, a password manager for solo founders. "
            "The key benefit is that it syncs across all devices with zero setup. "
            "Competitors are 1Password and LastPass. Goal: free trial sign-ups."
        ),
        content_type=ContentType.LANDING_PAGE,
        tone=Tone.CONVERSATIONAL,
    )


@pytest.fixture
def sample_brief() -> CopyBrief:
    return CopyBrief(
        product_name="Vaultly",
        product_description="A password manager built for solo founders — syncs across devices with zero setup.",
        target_audience="Solo founders, 28-45, who juggle many SaaS tools and hate IT overhead.",
        primary_goal="Drive free trial sign-ups",
        key_benefits=["Zero setup", "Cross-device sync", "Built for one-person operations"],
        unique_selling_points=["No IT department required", "Flat-file storage — no cloud dependency"],
        competitors=["1Password", "LastPass"],
        content_type=ContentType.LANDING_PAGE,
        tone=Tone.CONVERSATIONAL,
        word_count_target=300,
        is_complete=True,
        missing_fields=[],
    )


@pytest.fixture
def sample_blueprint(sample_brief: CopyBrief) -> CopyBlueprint:
    return CopyBlueprint(
        chosen_framework=Framework.PAS,
        rationale="PAS suits a pain-aware audience who know the problem but haven't committed to a fix.",
        big_idea="You lose 47 minutes a week to password resets. Vaultly gives them back.",
        emotional_angle="Quiet relief of a problem that was nagging you finally gone.",
        target_objection_to_crush="I'll just use my browser's built-in password manager.",
        section_plan=[
            {"section": "Problem", "intent": "Make the reader feel the pain", "key_message": "Password chaos costs time every day."},
            {"section": "Agitate", "intent": "Expand the real cost", "key_message": "Every reset is a context switch that kills flow."},
            {"section": "Solution", "intent": "Position Vaultly as the exit", "key_message": "Vaultly syncs in 30 seconds, remembers everything."},
        ],
        cta_strategy="'Start free — no card, no IT' reduces every barrier in two words.",
    )


@pytest.fixture
def sample_draft(sample_blueprint: CopyBlueprint) -> CopyDraft:
    return CopyDraft(
        content=(
            "[Problem]\nYou reset your Notion password three times last week. "
            "[Agitate]\nEvery reset pulls you out of the zone. "
            "[Solution]\nVaultly syncs across all your devices in 30 seconds."
        ),
        framework_used=Framework.PAS,
        section_breakdown={
            "Problem": "You reset your Notion password three times last week.",
            "Agitate": "Every reset pulls you out of the zone.",
            "Solution": "Vaultly syncs across all your devices in 30 seconds.",
        },
        version=1,
    )


@pytest.fixture
def sample_critique() -> CritiqueResult:
    return CritiqueResult(
        issues_found=["Opening sentence is too passive — reader is not immediately seen."],
        banned_words_removed=[],
        revised_content=(
            "[Problem]\nThree Notion password resets in a week — that's not a you problem, that's a system problem. "
            "[Agitate]\nEvery reset is a context switch that costs 23 minutes of focus. "
            "[Solution]\nVaultly sets up in 30 seconds and never asks you to reset again."
        ),
        critique_notes="Sharpened the opening with specificity and removed the passive frame.",
    )


@pytest.fixture
def sample_voice() -> BrandVoice:
    return BrandVoice(
        brand_name="Vaultly",
        personality_traits=["direct", "calm", "founder-friendly"],
        vocabulary_do=["ship it", "zero setup", "one click"],
        vocabulary_dont=["synergy", "leverage", "seamless"],
        reading_level="Grade 8",
        sample_sentences=["You build things. We remember your passwords."],
        tagline="Passwords sorted.",
    )


@pytest.fixture
def mock_llm(sample_brief, sample_blueprint, sample_draft, sample_critique) -> MagicMock:
    llm = MagicMock()
    llm.route = MagicMock(return_value="gpt-4o-mini")
    llm.complete_json = AsyncMock(side_effect=[sample_brief, sample_blueprint, sample_critique])
    llm.complete = AsyncMock(return_value=MagicMock(text=sample_draft.content))
    return llm


# ---------------------------------------------------------------------------
# parse_sections utility
# ---------------------------------------------------------------------------


def test_parse_sections_splits_on_labels() -> None:
    from app.agents.writer import parse_sections

    text = "[Hero]\nFirst line.\n\n[Body]\nSecond line."
    result = parse_sections(text)

    assert "Hero" in result
    assert "Body" in result
    assert result["Hero"] == "First line."
    assert result["Body"] == "Second line."


def test_parse_sections_returns_empty_when_no_labels() -> None:
    from app.agents.writer import parse_sections

    assert parse_sections("No labels here.") == {}


def test_parse_sections_strips_whitespace_around_content() -> None:
    from app.agents.writer import parse_sections

    text = "[CTA]\n\n  Click now.  \n\n[Footer]\nSmall print."
    result = parse_sections(text)

    assert result["CTA"] == "Click now."


# ---------------------------------------------------------------------------
# Brief agent
# ---------------------------------------------------------------------------


async def test_extract_brief_returns_copy_brief(copy_request, mock_llm) -> None:
    from app.agents.brief import extract_brief

    mock_llm.complete_json = AsyncMock(return_value=CopyBrief(
        product_name="Vaultly",
        product_description="desc",
        target_audience="founders",
        primary_goal="sign-ups",
        key_benefits=["sync"],
        unique_selling_points=["zero setup"],
        content_type=ContentType.LANDING_PAGE,
        tone=Tone.CONVERSATIONAL,
        is_complete=True,
        missing_fields=[],
    ))

    result = await extract_brief(copy_request, mock_llm)

    assert isinstance(result, CopyBrief)


async def test_extract_brief_uses_parse_model_route(copy_request, mock_llm) -> None:
    from app.agents.brief import extract_brief

    mock_llm.complete_json = AsyncMock(return_value=MagicMock(spec=CopyBrief))
    await extract_brief(copy_request, mock_llm)

    mock_llm.route.assert_called_with("parse")


async def test_extract_brief_prompt_contains_raw_input(copy_request, mock_llm) -> None:
    from app.agents.brief import extract_brief

    mock_llm.complete_json = AsyncMock(return_value=MagicMock(spec=CopyBrief))
    await extract_brief(copy_request, mock_llm)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    assert copy_request.raw_user_input in full_text


async def test_extract_brief_prompt_contains_content_type(copy_request, mock_llm) -> None:
    from app.agents.brief import extract_brief

    mock_llm.complete_json = AsyncMock(return_value=MagicMock(spec=CopyBrief))
    await extract_brief(copy_request, mock_llm)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    assert copy_request.content_type.value in full_text


async def test_extract_brief_prompt_contains_locked_tone_when_set(copy_request, mock_llm) -> None:
    from app.agents.brief import extract_brief

    mock_llm.complete_json = AsyncMock(return_value=MagicMock(spec=CopyBrief))
    await extract_brief(copy_request, mock_llm)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    assert copy_request.tone.value in full_text


async def test_extract_brief_agent_label(copy_request, mock_llm) -> None:
    from app.agents.brief import extract_brief

    mock_llm.complete_json = AsyncMock(return_value=MagicMock(spec=CopyBrief))
    await extract_brief(copy_request, mock_llm)

    assert mock_llm.complete_json.call_args.kwargs["agent"] == "brief_extractor"


# ---------------------------------------------------------------------------
# Strategy agent
# ---------------------------------------------------------------------------


async def test_plan_strategy_returns_blueprint(sample_brief, mock_llm) -> None:
    from app.agents.strategy import plan_strategy

    mock_llm.complete_json = AsyncMock(return_value=MagicMock(spec=CopyBlueprint))
    result = await plan_strategy(sample_brief, mock_llm)

    assert result is not None
    mock_llm.complete_json.assert_called_once()


async def test_plan_strategy_uses_creative_model_route(sample_brief, mock_llm) -> None:
    from app.agents.strategy import plan_strategy

    mock_llm.complete_json = AsyncMock(return_value=MagicMock(spec=CopyBlueprint))
    await plan_strategy(sample_brief, mock_llm)

    mock_llm.route.assert_called_with("creative")


async def test_plan_strategy_prompt_contains_product_name(sample_brief, mock_llm) -> None:
    from app.agents.strategy import plan_strategy

    mock_llm.complete_json = AsyncMock(return_value=MagicMock(spec=CopyBlueprint))
    await plan_strategy(sample_brief, mock_llm)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    assert sample_brief.product_name in full_text


async def test_plan_strategy_prompt_contains_frameworks_reference(sample_brief, mock_llm) -> None:
    from app.agents.strategy import plan_strategy

    mock_llm.complete_json = AsyncMock(return_value=MagicMock(spec=CopyBlueprint))
    await plan_strategy(sample_brief, mock_llm)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    # The frameworks_summary_for_strategist header is always present
    assert "COPYWRITING FRAMEWORKS REFERENCE" in full_text


async def test_plan_strategy_agent_label(sample_brief, mock_llm) -> None:
    from app.agents.strategy import plan_strategy

    mock_llm.complete_json = AsyncMock(return_value=MagicMock(spec=CopyBlueprint))
    await plan_strategy(sample_brief, mock_llm)

    assert mock_llm.complete_json.call_args.kwargs["agent"] == "strategist"


# ---------------------------------------------------------------------------
# Writer agent
# ---------------------------------------------------------------------------


async def test_write_draft_returns_copy_draft(sample_brief, sample_blueprint, mock_llm) -> None:
    from app.agents.writer import write_draft

    mock_llm.complete = AsyncMock(return_value=MagicMock(text="[Hero]\nGreat copy."))
    result = await write_draft(sample_brief, sample_blueprint, mock_llm)

    assert isinstance(result, CopyDraft)


async def test_write_draft_version_propagates(sample_brief, sample_blueprint, mock_llm) -> None:
    from app.agents.writer import write_draft

    mock_llm.complete = AsyncMock(return_value=MagicMock(text="copy"))
    result = await write_draft(sample_brief, sample_blueprint, mock_llm, version=3)

    assert result.version == 3


async def test_write_draft_framework_set_from_blueprint(
    sample_brief, sample_blueprint, mock_llm
) -> None:
    from app.agents.writer import write_draft

    mock_llm.complete = AsyncMock(return_value=MagicMock(text="copy"))
    result = await write_draft(sample_brief, sample_blueprint, mock_llm)

    assert result.framework_used == sample_blueprint.chosen_framework


async def test_write_draft_section_breakdown_parsed(
    sample_brief, sample_blueprint, mock_llm
) -> None:
    from app.agents.writer import write_draft

    mock_llm.complete = AsyncMock(
        return_value=MagicMock(text="[Problem]\nPain here.\n[Solution]\nFix here.")
    )
    result = await write_draft(sample_brief, sample_blueprint, mock_llm)

    assert "Problem" in result.section_breakdown
    assert "Solution" in result.section_breakdown


async def test_write_draft_uses_creative_model_route(
    sample_brief, sample_blueprint, mock_llm
) -> None:
    from app.agents.writer import write_draft

    mock_llm.complete = AsyncMock(return_value=MagicMock(text="copy"))
    await write_draft(sample_brief, sample_blueprint, mock_llm)

    mock_llm.route.assert_called_with("creative")


async def test_write_draft_prompt_contains_product_name(
    sample_brief, sample_blueprint, mock_llm
) -> None:
    from app.agents.writer import write_draft

    mock_llm.complete = AsyncMock(return_value=MagicMock(text="copy"))
    await write_draft(sample_brief, sample_blueprint, mock_llm)

    messages = mock_llm.complete.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    assert sample_brief.product_name in full_text


async def test_write_draft_brand_voice_injected_in_prompt(
    sample_brief, sample_blueprint, mock_llm, sample_voice
) -> None:
    from app.agents.writer import write_draft

    mock_llm.complete = AsyncMock(return_value=MagicMock(text="copy"))
    await write_draft(sample_brief, sample_blueprint, mock_llm, brand_voice=sample_voice)

    messages = mock_llm.complete.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    assert sample_voice.brand_name in full_text


async def test_write_draft_brand_voice_none_omitted_from_prompt(
    sample_brief, sample_blueprint, mock_llm
) -> None:
    from app.agents.writer import write_draft

    mock_llm.complete = AsyncMock(return_value=MagicMock(text="copy"))
    await write_draft(sample_brief, sample_blueprint, mock_llm, brand_voice=None)

    messages = mock_llm.complete.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    assert "BRAND VOICE" not in full_text


async def test_write_draft_swipe_examples_injected(
    sample_brief, sample_blueprint, mock_llm
) -> None:
    from app.agents.writer import write_draft

    swipes = ["Ship faster.", "No meetings. Just code."]
    mock_llm.complete = AsyncMock(return_value=MagicMock(text="copy"))
    await write_draft(sample_brief, sample_blueprint, mock_llm, swipe_examples=swipes)

    messages = mock_llm.complete.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    assert swipes[0] in full_text
    assert swipes[1] in full_text


async def test_write_draft_agent_label(sample_brief, sample_blueprint, mock_llm) -> None:
    from app.agents.writer import write_draft

    mock_llm.complete = AsyncMock(return_value=MagicMock(text="copy"))
    await write_draft(sample_brief, sample_blueprint, mock_llm)

    assert mock_llm.complete.call_args.kwargs["agent"] == "writer"


# ---------------------------------------------------------------------------
# Critic agent
# ---------------------------------------------------------------------------


async def test_critique_draft_returns_critique_result(
    sample_draft, sample_brief, mock_llm, sample_critique
) -> None:
    from app.agents.critic import critique_draft

    mock_llm.complete_json = AsyncMock(return_value=sample_critique)
    result = await critique_draft(sample_draft, sample_brief, mock_llm)

    assert isinstance(result, CritiqueResult)


async def test_critique_draft_uses_critique_model_route(
    sample_draft, sample_brief, mock_llm, sample_critique
) -> None:
    from app.agents.critic import critique_draft

    mock_llm.complete_json = AsyncMock(return_value=sample_critique)
    await critique_draft(sample_draft, sample_brief, mock_llm)

    mock_llm.route.assert_called_with("critique")


async def test_critique_draft_prompt_contains_draft_content(
    sample_draft, sample_brief, mock_llm, sample_critique
) -> None:
    from app.agents.critic import critique_draft

    mock_llm.complete_json = AsyncMock(return_value=sample_critique)
    await critique_draft(sample_draft, sample_brief, mock_llm)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    assert sample_draft.content in full_text


async def test_critique_draft_prompt_contains_brief_goal(
    sample_draft, sample_brief, mock_llm, sample_critique
) -> None:
    from app.agents.critic import critique_draft

    mock_llm.complete_json = AsyncMock(return_value=sample_critique)
    await critique_draft(sample_draft, sample_brief, mock_llm)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    assert sample_brief.primary_goal in full_text


async def test_critique_draft_voice_dont_words_in_prompt_when_voice_set(
    sample_draft, sample_brief, mock_llm, sample_critique, sample_voice
) -> None:
    from app.agents.critic import critique_draft

    mock_llm.complete_json = AsyncMock(return_value=sample_critique)
    await critique_draft(sample_draft, sample_brief, mock_llm, brand_voice=sample_voice)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    for word in sample_voice.vocabulary_dont:
        assert word in full_text


async def test_critique_draft_agent_label(
    sample_draft, sample_brief, mock_llm, sample_critique
) -> None:
    from app.agents.critic import critique_draft

    mock_llm.complete_json = AsyncMock(return_value=sample_critique)
    await critique_draft(sample_draft, sample_brief, mock_llm)

    assert mock_llm.complete_json.call_args.kwargs["agent"] == "critic"


# ---------------------------------------------------------------------------
# Pipeline (end-to-end with mocked agents)
# ---------------------------------------------------------------------------


async def test_pipeline_returns_copy_output(
    copy_request, sample_brief, sample_blueprint, sample_draft, sample_critique, mock_llm
) -> None:
    from app.services.pipeline import run_pipeline

    # sequence: brief → blueprint → critique (write uses .complete)
    mock_llm.complete_json = AsyncMock(
        side_effect=[sample_brief, sample_blueprint, sample_critique]
    )
    mock_llm.complete = AsyncMock(return_value=MagicMock(text=sample_draft.content))

    result = await run_pipeline(copy_request, mock_llm)

    assert isinstance(result, CopyOutput)


async def test_pipeline_output_has_two_versions(
    copy_request, sample_brief, sample_blueprint, sample_draft, sample_critique, mock_llm
) -> None:
    from app.services.pipeline import run_pipeline

    mock_llm.complete_json = AsyncMock(
        side_effect=[sample_brief, sample_blueprint, sample_critique]
    )
    mock_llm.complete = AsyncMock(return_value=MagicMock(text=sample_draft.content))

    result = await run_pipeline(copy_request, mock_llm)

    assert len(result.versions) == 2
    assert result.versions[0].version == 1
    assert result.versions[1].version == 2


async def test_pipeline_final_content_comes_from_critique(
    copy_request, sample_brief, sample_blueprint, sample_draft, sample_critique, mock_llm
) -> None:
    from app.services.pipeline import run_pipeline

    mock_llm.complete_json = AsyncMock(
        side_effect=[sample_brief, sample_blueprint, sample_critique]
    )
    mock_llm.complete = AsyncMock(return_value=MagicMock(text=sample_draft.content))

    result = await run_pipeline(copy_request, mock_llm)

    assert result.final_content == sample_critique.revised_content


async def test_pipeline_brief_and_blueprint_in_output(
    copy_request, sample_brief, sample_blueprint, sample_draft, sample_critique, mock_llm
) -> None:
    from app.services.pipeline import run_pipeline

    mock_llm.complete_json = AsyncMock(
        side_effect=[sample_brief, sample_blueprint, sample_critique]
    )
    mock_llm.complete = AsyncMock(return_value=MagicMock(text=sample_draft.content))

    result = await run_pipeline(copy_request, mock_llm)

    assert result.brief.product_name == sample_brief.product_name
    assert result.blueprint.chosen_framework == sample_blueprint.chosen_framework


async def test_pipeline_no_voice_when_no_voice_id(
    copy_request, sample_brief, sample_blueprint, sample_draft, sample_critique, mock_llm
) -> None:
    from app.services.pipeline import run_pipeline

    assert copy_request.brand_voice_id is None

    mock_llm.complete_json = AsyncMock(
        side_effect=[sample_brief, sample_blueprint, sample_critique]
    )
    mock_llm.complete = AsyncMock(return_value=MagicMock(text=sample_draft.content))

    await run_pipeline(copy_request, mock_llm)

    # When no voice id, writer prompt must not have BRAND VOICE section
    writer_messages = mock_llm.complete.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in writer_messages)
    assert "BRAND VOICE" not in full_text


async def test_pipeline_uses_brand_voice_when_supplied(
    sample_brief, sample_blueprint, sample_draft, sample_critique, mock_llm, sample_voice
) -> None:
    from app.services.pipeline import run_pipeline

    request_with_voice = CopyRequest(
        raw_user_input="Write a landing page for Vaultly, a password manager.",
        content_type=ContentType.LANDING_PAGE,
    )

    mock_llm.complete_json = AsyncMock(
        side_effect=[sample_brief, sample_blueprint, sample_critique]
    )
    mock_llm.complete = AsyncMock(return_value=MagicMock(text=sample_draft.content))

    await run_pipeline(request_with_voice, mock_llm, brand_voice=sample_voice)

    # Writer prompt must contain the brand voice section
    writer_messages = mock_llm.complete.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in writer_messages)
    assert sample_voice.brand_name in full_text


async def test_pipeline_skips_swipe_store_when_none(
    copy_request, sample_brief, sample_blueprint, sample_draft, sample_critique, mock_llm
) -> None:
    from app.services.pipeline import run_pipeline

    mock_llm.complete_json = AsyncMock(
        side_effect=[sample_brief, sample_blueprint, sample_critique]
    )
    mock_llm.complete = AsyncMock(return_value=MagicMock(text=sample_draft.content))

    await run_pipeline(copy_request, mock_llm, swipe_store=None)

    # Writer prompt must not have SWIPE FILE section
    writer_messages = mock_llm.complete.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in writer_messages)
    assert "SWIPE FILE" not in full_text


async def test_pipeline_injects_swipe_examples_when_store_returns_hits(
    copy_request, sample_brief, sample_blueprint, sample_draft, sample_critique, mock_llm
) -> None:
    from app.knowledge.rag.store import SwipeStore
    from app.services.pipeline import run_pipeline

    swipe_store = MagicMock(spec=SwipeStore)
    swipe_store.search = AsyncMock(return_value=[
        {"text": "Ship faster than your competitors.", "score": 0.91},
    ])

    mock_llm.complete_json = AsyncMock(
        side_effect=[sample_brief, sample_blueprint, sample_critique]
    )
    mock_llm.complete = AsyncMock(return_value=MagicMock(text=sample_draft.content))

    await run_pipeline(copy_request, mock_llm, swipe_store=swipe_store)

    writer_messages = mock_llm.complete.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in writer_messages)
    assert "Ship faster than your competitors." in full_text


# ---------------------------------------------------------------------------
# Prompt template smoke tests (real render, no LLM)
# ---------------------------------------------------------------------------


def test_brief_extract_prompt_renders() -> None:
    from app.core.prompt_manager import PromptManager
    from app.schemas.enums import Tone

    pm = PromptManager()
    rendered = pm.render(
        "brief", "extract",
        raw_input="Build a landing page for Acme SaaS.",
        content_type="landing_page",
        tone="conversational",
        valid_tones=[t.value for t in Tone],
    )
    assert "landing_page" in rendered
    assert "Acme SaaS" in rendered


def test_strategy_plan_prompt_renders(sample_brief) -> None:
    from app.core.prompt_manager import PromptManager
    from app.knowledge.frameworks.library import frameworks_summary_for_strategist
    from app.schemas.enums import Framework

    pm = PromptManager()
    rendered = pm.render(
        "strategy", "plan",
        brief=sample_brief,
        frameworks_reference=frameworks_summary_for_strategist(),
        valid_frameworks=[f.value for f in Framework],
    )
    assert sample_brief.product_name in rendered
    assert "PAS" in rendered  # framework reference always lists PAS


def test_critic_review_prompt_renders(sample_draft, sample_brief) -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "critic", "review",
        draft_content=sample_draft.content,
        brief=sample_brief,
        brand_voice=None,
    )
    assert sample_draft.content in rendered
    assert sample_brief.primary_goal in rendered


def test_critic_review_prompt_includes_voice_dont_words(
    sample_draft, sample_brief, sample_voice
) -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "critic", "review",
        draft_content=sample_draft.content,
        brief=sample_brief,
        brand_voice=sample_voice,
    )
    for word in sample_voice.vocabulary_dont:
        assert word in rendered


# ===========================================================================
# CopyPipeline orchestrator — class-based pipeline with injected agents
# ===========================================================================


@pytest.fixture
def sample_research():
    from app.schemas.research import ResearchPack

    return ResearchPack(
        voice_of_customer=["I forget passwords constantly"],
        pain_points=["Password resets break flow"],
        desires=["Just remember everything forever"],
        competitor_angles=["1Password: family plans", "LastPass: had a breach"],
        objections=["I don't need another app"],
        sources=["https://example.com/research"],
    )


@pytest.fixture
def polished_draft(sample_draft: CopyDraft) -> CopyDraft:
    return CopyDraft(
        content=(
            "[Problem]\nThree Notion password resets in a week — that's a system problem. "
            "[Agitate]\nEvery reset costs 23 minutes of focus. "
            "[Solution]\nVaultly sets up in 30 seconds and never asks you to reset again."
        ),
        framework_used=sample_draft.framework_used,
        section_breakdown={
            "Problem": "Three Notion password resets in a week.",
            "Agitate": "Every reset costs 23 minutes of focus.",
            "Solution": "Vaultly sets up in 30 seconds.",
        },
        version=2,
    )


@pytest.fixture
def mock_brief_agent(sample_brief: CopyBrief) -> MagicMock:
    from app.agents.brief_agent import BriefAgent

    agent = MagicMock(spec=BriefAgent)
    agent.run = AsyncMock(return_value=sample_brief)
    agent.clarifying_questions = AsyncMock(return_value=[])
    return agent


@pytest.fixture
def mock_research_agent(sample_research) -> MagicMock:
    from app.agents.research_agent import ResearchAgent

    agent = MagicMock(spec=ResearchAgent)
    agent.run = AsyncMock(return_value=sample_research)
    return agent


@pytest.fixture
def mock_strategist_agent(sample_blueprint: CopyBlueprint) -> MagicMock:
    from app.agents.strategist_agent import StrategistAgent

    agent = MagicMock(spec=StrategistAgent)
    agent.run = AsyncMock(return_value=sample_blueprint)
    return agent


@pytest.fixture
def mock_writer_agent(sample_draft: CopyDraft) -> MagicMock:
    from app.agents.writer_agent import WriterAgent

    agent = MagicMock(spec=WriterAgent)
    agent.run = AsyncMock(return_value=sample_draft)
    return agent


@pytest.fixture
def mock_editor_agent(polished_draft: CopyDraft) -> MagicMock:
    from app.agents.editor_agent import EditorAgent

    agent = MagicMock(spec=EditorAgent)
    agent.polish_loop = AsyncMock(return_value=polished_draft)
    return agent


@pytest.fixture
def pipeline(
    mock_brief_agent: MagicMock,
    mock_research_agent: MagicMock,
    mock_strategist_agent: MagicMock,
    mock_writer_agent: MagicMock,
    mock_editor_agent: MagicMock,
) -> CopyPipeline:  # noqa: F821
    from app.orchestrator.pipeline import CopyPipeline

    return CopyPipeline(
        brief_agent=mock_brief_agent,
        research_agent=mock_research_agent,
        strategist_agent=mock_strategist_agent,
        writer_agent=mock_writer_agent,
        editor_agent=mock_editor_agent,
    )


# ---------------------------------------------------------------------------
# Happy-path output shape
# ---------------------------------------------------------------------------


async def test_orchestrator_returns_copy_output(
    pipeline, copy_request: CopyRequest
) -> None:
    result = await pipeline.run(copy_request)
    assert isinstance(result, CopyOutput)


async def test_orchestrator_final_content_is_polished_draft(
    pipeline, copy_request: CopyRequest, polished_draft: CopyDraft
) -> None:
    result = await pipeline.run(copy_request)
    assert result.final_content == polished_draft.content


async def test_orchestrator_brief_in_output(
    pipeline, copy_request: CopyRequest, sample_brief: CopyBrief
) -> None:
    result = await pipeline.run(copy_request)
    assert result.brief.product_name == sample_brief.product_name


async def test_orchestrator_blueprint_in_output(
    pipeline, copy_request: CopyRequest, sample_blueprint: CopyBlueprint
) -> None:
    result = await pipeline.run(copy_request)
    assert result.blueprint.chosen_framework == sample_blueprint.chosen_framework


async def test_orchestrator_versions_contains_two_drafts(
    pipeline, copy_request: CopyRequest
) -> None:
    result = await pipeline.run(copy_request)
    assert len(result.versions) == 2


async def test_orchestrator_versions_first_is_writer_draft(
    pipeline, copy_request: CopyRequest, sample_draft: CopyDraft
) -> None:
    result = await pipeline.run(copy_request)
    assert result.versions[0].version == sample_draft.version


async def test_orchestrator_versions_second_is_polished(
    pipeline, copy_request: CopyRequest, polished_draft: CopyDraft
) -> None:
    result = await pipeline.run(copy_request)
    assert result.versions[1].version == polished_draft.version
    assert result.versions[1].content == polished_draft.content


# ---------------------------------------------------------------------------
# Agent call order and argument passing
# ---------------------------------------------------------------------------


async def test_orchestrator_brief_agent_receives_request(
    pipeline, copy_request: CopyRequest, mock_brief_agent: MagicMock
) -> None:
    await pipeline.run(copy_request)
    mock_brief_agent.run.assert_called_once_with(copy_request)


async def test_orchestrator_research_agent_receives_brief(
    pipeline, copy_request: CopyRequest,
    mock_research_agent: MagicMock, sample_brief: CopyBrief
) -> None:
    await pipeline.run(copy_request)
    mock_research_agent.run.assert_called_once_with(sample_brief)


async def test_orchestrator_strategist_receives_brief_and_research(
    pipeline, copy_request: CopyRequest,
    mock_strategist_agent: MagicMock,
    sample_brief: CopyBrief, sample_research,
) -> None:
    await pipeline.run(copy_request)
    mock_strategist_agent.run.assert_called_once_with(sample_brief, sample_research)


async def test_orchestrator_writer_receives_brief_blueprint_voice(
    pipeline, copy_request: CopyRequest,
    mock_writer_agent: MagicMock,
    sample_brief: CopyBrief, sample_blueprint: CopyBlueprint,
    sample_voice: BrandVoice,
) -> None:
    await pipeline.run(copy_request, brand_voice=sample_voice)
    mock_writer_agent.run.assert_called_once_with(sample_brief, sample_blueprint, sample_voice)


async def test_orchestrator_writer_receives_none_voice_when_not_set(
    pipeline, copy_request: CopyRequest, mock_writer_agent: MagicMock
) -> None:
    await pipeline.run(copy_request)
    _, _, voice_arg = mock_writer_agent.run.call_args.args
    assert voice_arg is None


async def test_orchestrator_editor_receives_draft_voice_rounds(
    pipeline, copy_request: CopyRequest,
    mock_editor_agent: MagicMock,
    sample_draft: CopyDraft, sample_voice: BrandVoice,
) -> None:
    await pipeline.run(copy_request, brand_voice=sample_voice, polish_rounds=3)
    mock_editor_agent.polish_loop.assert_called_once_with(sample_draft, sample_voice, 3)


async def test_orchestrator_default_polish_rounds_is_two(
    pipeline, copy_request: CopyRequest, mock_editor_agent: MagicMock,
    sample_draft: CopyDraft,
) -> None:
    await pipeline.run(copy_request)
    _, _, rounds_arg = mock_editor_agent.polish_loop.call_args.args
    assert rounds_arg == 2


# ---------------------------------------------------------------------------
# Incomplete brief — early exit with clarifying questions
# ---------------------------------------------------------------------------


async def test_orchestrator_raises_incomplete_brief_error_when_not_complete(
    copy_request: CopyRequest,
    mock_research_agent: MagicMock,
    mock_strategist_agent: MagicMock,
    mock_writer_agent: MagicMock,
    mock_editor_agent: MagicMock,
) -> None:
    from app.agents.brief_agent import BriefAgent
    from app.orchestrator.pipeline import CopyPipeline, IncompleteBriefError

    incomplete_brief = CopyBrief(
        product_name="Vaultly",
        product_description="",
        target_audience="",
        primary_goal="",
        key_benefits=[],
        unique_selling_points=[],
        content_type=copy_request.content_type,
        tone=copy_request.tone or "conversational",
        is_complete=False,
        missing_fields=["target_audience", "primary_goal"],
    )
    clarifying_qs = ["Who is this for?", "What is the primary goal?"]

    brief_agent = MagicMock(spec=BriefAgent)
    brief_agent.run = AsyncMock(return_value=incomplete_brief)
    brief_agent.clarifying_questions = AsyncMock(return_value=clarifying_qs)

    p = CopyPipeline(
        brief_agent=brief_agent,
        research_agent=mock_research_agent,
        strategist_agent=mock_strategist_agent,
        writer_agent=mock_writer_agent,
        editor_agent=mock_editor_agent,
    )

    with pytest.raises(IncompleteBriefError) as exc_info:
        await p.run(copy_request)

    err = exc_info.value
    assert err.questions == clarifying_qs
    assert err.brief is incomplete_brief


async def test_orchestrator_incomplete_brief_skips_research_and_beyond(
    copy_request: CopyRequest,
    mock_research_agent: MagicMock,
    mock_strategist_agent: MagicMock,
    mock_writer_agent: MagicMock,
    mock_editor_agent: MagicMock,
) -> None:
    from app.agents.brief_agent import BriefAgent
    from app.orchestrator.pipeline import CopyPipeline, IncompleteBriefError

    incomplete_brief = CopyBrief(
        product_name="?",
        product_description="",
        target_audience="",
        primary_goal="",
        key_benefits=[],
        unique_selling_points=[],
        content_type=copy_request.content_type,
        tone=copy_request.tone or "conversational",
        is_complete=False,
        missing_fields=["target_audience"],
    )

    brief_agent = MagicMock(spec=BriefAgent)
    brief_agent.run = AsyncMock(return_value=incomplete_brief)
    brief_agent.clarifying_questions = AsyncMock(return_value=["Who is this for?"])

    p = CopyPipeline(
        brief_agent=brief_agent,
        research_agent=mock_research_agent,
        strategist_agent=mock_strategist_agent,
        writer_agent=mock_writer_agent,
        editor_agent=mock_editor_agent,
    )

    with pytest.raises(IncompleteBriefError):
        await p.run(copy_request)

    mock_research_agent.run.assert_not_called()
    mock_strategist_agent.run.assert_not_called()
    mock_writer_agent.run.assert_not_called()
    mock_editor_agent.polish_loop.assert_not_called()


async def test_orchestrator_incomplete_brief_carries_partial_brief(
    copy_request: CopyRequest,
    mock_research_agent: MagicMock,
    mock_strategist_agent: MagicMock,
    mock_writer_agent: MagicMock,
    mock_editor_agent: MagicMock,
) -> None:
    from app.agents.brief_agent import BriefAgent
    from app.orchestrator.pipeline import CopyPipeline, IncompleteBriefError

    incomplete = CopyBrief(
        product_name="Vaultly",
        product_description="partial",
        target_audience="",
        primary_goal="",
        key_benefits=[],
        unique_selling_points=[],
        content_type=copy_request.content_type,
        tone=copy_request.tone or "conversational",
        is_complete=False,
        missing_fields=["target_audience"],
    )
    brief_agent = MagicMock(spec=BriefAgent)
    brief_agent.run = AsyncMock(return_value=incomplete)
    brief_agent.clarifying_questions = AsyncMock(return_value=["Who is this for?"])

    p = CopyPipeline(
        brief_agent=brief_agent,
        research_agent=mock_research_agent,
        strategist_agent=mock_strategist_agent,
        writer_agent=mock_writer_agent,
        editor_agent=mock_editor_agent,
    )

    with pytest.raises(IncompleteBriefError) as exc_info:
        await p.run(copy_request)

    assert exc_info.value.brief.product_name == "Vaultly"


# ---------------------------------------------------------------------------
# skip_research flag
# ---------------------------------------------------------------------------


async def test_orchestrator_skip_research_bypasses_research_agent(
    pipeline, copy_request: CopyRequest, mock_research_agent: MagicMock
) -> None:
    await pipeline.run(copy_request, skip_research=True)
    mock_research_agent.run.assert_not_called()


async def test_orchestrator_skip_research_still_produces_output(
    pipeline, copy_request: CopyRequest
) -> None:
    result = await pipeline.run(copy_request, skip_research=True)
    assert isinstance(result, CopyOutput)


async def test_orchestrator_skip_research_strategist_receives_empty_research(
    pipeline, copy_request: CopyRequest,
    mock_strategist_agent: MagicMock, sample_brief: CopyBrief,
) -> None:
    from app.schemas.research import ResearchPack

    await pipeline.run(copy_request, skip_research=True)
    _, research_arg = mock_strategist_agent.run.call_args.args
    assert isinstance(research_arg, ResearchPack)
    assert research_arg.voice_of_customer == []
    assert research_arg.pain_points == []
    assert research_arg.sources == []


async def test_orchestrator_skip_research_all_other_stages_still_run(
    pipeline, copy_request: CopyRequest,
    mock_brief_agent: MagicMock,
    mock_strategist_agent: MagicMock,
    mock_writer_agent: MagicMock,
    mock_editor_agent: MagicMock,
) -> None:
    await pipeline.run(copy_request, skip_research=True)
    mock_brief_agent.run.assert_called_once()
    mock_strategist_agent.run.assert_called_once()
    mock_writer_agent.run.assert_called_once()
    mock_editor_agent.polish_loop.assert_called_once()


# ---------------------------------------------------------------------------
# Per-stage error tracing
# ---------------------------------------------------------------------------


async def test_orchestrator_research_error_raises_pipeline_stage_error(
    pipeline, copy_request: CopyRequest, mock_research_agent: MagicMock
) -> None:
    from app.orchestrator.pipeline import PipelineStageError

    mock_research_agent.run = AsyncMock(side_effect=RuntimeError("API timeout"))

    with pytest.raises(PipelineStageError) as exc_info:
        await pipeline.run(copy_request)

    assert exc_info.value.stage == "research"


async def test_orchestrator_stage_error_wraps_original(
    pipeline, copy_request: CopyRequest, mock_research_agent: MagicMock
) -> None:
    from app.orchestrator.pipeline import PipelineStageError

    original = ValueError("Search provider unavailable")
    mock_research_agent.run = AsyncMock(side_effect=original)

    with pytest.raises(PipelineStageError) as exc_info:
        await pipeline.run(copy_request)

    assert exc_info.value.original is original
    assert exc_info.value.__cause__ is original


async def test_orchestrator_strategy_error_names_stage(
    pipeline, copy_request: CopyRequest, mock_strategist_agent: MagicMock
) -> None:
    from app.orchestrator.pipeline import PipelineStageError

    mock_strategist_agent.run = AsyncMock(side_effect=RuntimeError("LLM refused"))

    with pytest.raises(PipelineStageError) as exc_info:
        await pipeline.run(copy_request)

    assert exc_info.value.stage == "strategy"


async def test_orchestrator_write_error_names_stage(
    pipeline, copy_request: CopyRequest, mock_writer_agent: MagicMock
) -> None:
    from app.orchestrator.pipeline import PipelineStageError

    mock_writer_agent.run = AsyncMock(side_effect=RuntimeError("Token limit exceeded"))

    with pytest.raises(PipelineStageError) as exc_info:
        await pipeline.run(copy_request)

    assert exc_info.value.stage == "write"


async def test_orchestrator_edit_error_names_stage(
    pipeline, copy_request: CopyRequest, mock_editor_agent: MagicMock
) -> None:
    from app.orchestrator.pipeline import PipelineStageError

    mock_editor_agent.polish_loop = AsyncMock(side_effect=RuntimeError("Editor crash"))

    with pytest.raises(PipelineStageError) as exc_info:
        await pipeline.run(copy_request)

    assert exc_info.value.stage == "edit"


async def test_orchestrator_stage_failure_stops_subsequent_stages(
    pipeline, copy_request: CopyRequest,
    mock_strategist_agent: MagicMock,
    mock_writer_agent: MagicMock,
    mock_editor_agent: MagicMock,
) -> None:
    from app.orchestrator.pipeline import PipelineStageError

    mock_strategist_agent.run = AsyncMock(side_effect=RuntimeError("Strategy failed"))

    with pytest.raises(PipelineStageError):
        await pipeline.run(copy_request)

    mock_writer_agent.run.assert_not_called()
    mock_editor_agent.polish_loop.assert_not_called()


async def test_orchestrator_brief_error_names_stage(
    copy_request: CopyRequest,
    mock_research_agent: MagicMock,
    mock_strategist_agent: MagicMock,
    mock_writer_agent: MagicMock,
    mock_editor_agent: MagicMock,
) -> None:
    from app.agents.brief_agent import BriefAgent
    from app.orchestrator.pipeline import CopyPipeline, PipelineStageError

    brief_agent = MagicMock(spec=BriefAgent)
    brief_agent.run = AsyncMock(side_effect=RuntimeError("LLM parse failed"))

    p = CopyPipeline(
        brief_agent=brief_agent,
        research_agent=mock_research_agent,
        strategist_agent=mock_strategist_agent,
        writer_agent=mock_writer_agent,
        editor_agent=mock_editor_agent,
    )

    with pytest.raises(PipelineStageError) as exc_info:
        await p.run(copy_request)

    assert exc_info.value.stage == "brief"


# ---------------------------------------------------------------------------
# brand_voice threading
# ---------------------------------------------------------------------------


async def test_orchestrator_brand_voice_threaded_to_writer(
    pipeline, copy_request: CopyRequest,
    mock_writer_agent: MagicMock, sample_voice: BrandVoice
) -> None:
    await pipeline.run(copy_request, brand_voice=sample_voice)
    _, _, voice_arg = mock_writer_agent.run.call_args.args
    assert voice_arg is sample_voice


async def test_orchestrator_brand_voice_threaded_to_editor(
    pipeline, copy_request: CopyRequest,
    mock_editor_agent: MagicMock, sample_voice: BrandVoice
) -> None:
    await pipeline.run(copy_request, brand_voice=sample_voice)
    _, voice_arg, _ = mock_editor_agent.polish_loop.call_args.args
    assert voice_arg is sample_voice


async def test_orchestrator_none_voice_threaded_to_both_agents(
    pipeline, copy_request: CopyRequest,
    mock_writer_agent: MagicMock, mock_editor_agent: MagicMock
) -> None:
    await pipeline.run(copy_request, brand_voice=None)
    assert mock_writer_agent.run.call_args.args[2] is None
    assert mock_editor_agent.polish_loop.call_args.args[1] is None


# ---------------------------------------------------------------------------
# Exception type contracts
# ---------------------------------------------------------------------------


def test_incomplete_brief_error_is_exception() -> None:
    from app.orchestrator.pipeline import IncompleteBriefError

    brief = CopyBrief(
        product_name="X",
        product_description="d",
        target_audience="a",
        primary_goal="g",
        key_benefits=[],
        unique_selling_points=[],
        content_type=ContentType.LANDING_PAGE,
        tone=Tone.CONVERSATIONAL,
        is_complete=False,
        missing_fields=["target_audience"],
    )
    err = IncompleteBriefError(brief=brief, questions=["Who is this for?"])
    assert isinstance(err, Exception)
    assert err.brief is brief
    assert err.questions == ["Who is this for?"]


def test_pipeline_stage_error_is_exception() -> None:
    from app.orchestrator.pipeline import PipelineStageError

    original = ValueError("boom")
    err = PipelineStageError("research", original)
    assert isinstance(err, Exception)
    assert err.stage == "research"
    assert err.original is original
