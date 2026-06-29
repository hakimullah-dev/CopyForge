"""
Tests for StrategistAgent.

All LLM calls are mocked. The frameworks_fn is replaced with a short stub
in tests that verify prompt content, so the full 2 000-token reference
doesn't bloat the assertions.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.agents.strategist_agent import _STRATEGY_TEMPERATURE, StrategistAgent
from app.schemas.brief import CopyBrief
from app.schemas.enums import ContentType, Framework, Tone
from app.schemas.research import ResearchPack
from app.schemas.strategy import CopyBlueprint

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

STUB_FRAMEWORKS = "FRAMEWORKS STUB: pas, aida, bab, fab, four_ps, pastor, none"


@pytest.fixture
def brief() -> CopyBrief:
    return CopyBrief(
        product_name="Vaultly",
        product_description="A password manager for solo founders — syncs everywhere, zero setup.",
        target_audience="Solo founders and indie hackers aged 25-40 who juggle 10+ SaaS tools.",
        primary_goal="Drive free trial sign-ups.",
        key_benefits=["Zero setup", "Cross-device sync", "No team billing"],
        unique_selling_points=["No IT required", "Flat solo pricing"],
        competitors=["1Password", "LastPass"],
        content_type=ContentType.LANDING_PAGE,
        tone=Tone.CONVERSATIONAL,
        is_complete=True,
        missing_fields=[],
    )


@pytest.fixture
def research() -> ResearchPack:
    return ResearchPack(
        voice_of_customer=[
            "I was drowning in password resets before I found Vaultly.",
            "I just want it to sync without me thinking about it.",
        ],
        pain_points=[
            "Frequent password resets breaking flow.",
            "Team billing is a nightmare for solo operators.",
        ],
        desires=[
            "Never thinking about passwords again.",
            "A tool that works across all devices without configuration.",
        ],
        competitor_angles=[
            "1Password marketed as enterprise-grade and secure.",
            "LastPass focuses on family plan value.",
        ],
        objections=[
            "Can I trust a smaller vendor with my passwords?",
            "1Password is the safe default — switching feels risky.",
        ],
        sources=[
            "https://reviews.example.com/vaultly",
            "https://forum.example.com/passwords",
        ],
    )


@pytest.fixture
def valid_blueprint() -> CopyBlueprint:
    return CopyBlueprint(
        chosen_framework=Framework.PAS,
        rationale=(
            "PAS fits a pain-aware audience who feel the problem daily but haven't committed "
            "to a fix. The VoC phrase 'drowning in password resets' shows acute pain — "
            "ideal for PAS's problem-first opening. BAB would soften the hook and lose urgency."
        ),
        big_idea=(
            "Vaultly gives solo founders the 47 minutes a week they lose to password chaos."
        ),
        emotional_angle=(
            "The quiet relief of a problem that was draining you daily, solved in 30 seconds."
        ),
        target_objection_to_crush=(
            "Can I trust a smaller vendor with my passwords?"
        ),
        section_plan=[
            {
                "section": "Problem",
                "intent": "Make the reader feel the cost of password chaos immediately.",
                "key_message": "You reset your Notion password three times last week. That's not normal.",
            },
            {
                "section": "Agitate",
                "intent": "Expand the true cost so the reader can't dismiss it.",
                "key_message": "Every reset is 23 minutes of broken focus — 47 minutes a week for most founders.",
            },
            {
                "section": "Solution",
                "intent": "Position Vaultly as the inevitable, effortless exit.",
                "key_message": "Vaultly sets up in 30 seconds and never asks you to reset again.",
            },
            {
                "section": "Proof",
                "intent": "Defuse the trust objection with specifics.",
                "key_message": "SOC 2 Type II certified. Used by 4 200 solo founders.",
            },
            {
                "section": "CTA",
                "intent": "Make starting feel risk-free.",
                "key_message": "Start free — no card, no IT, no 47-minute week.",
            },
        ],
        cta_strategy=(
            "'Start free — no card, no IT' removes every barrier in four words. "
            "This audience has been burned by enterprise onboarding; zero-friction framing "
            "signals that Vaultly is categorically different."
        ),
    )


@pytest.fixture
def mock_llm(valid_blueprint: CopyBlueprint) -> MagicMock:
    llm = MagicMock()
    llm.route = MagicMock(return_value="gpt-4o")
    llm.complete_json = AsyncMock(return_value=valid_blueprint)
    return llm


@pytest.fixture
def agent(mock_llm: MagicMock) -> StrategistAgent:
    return StrategistAgent(
        llm=mock_llm,
        frameworks_fn=lambda: STUB_FRAMEWORKS,
    )


# ---------------------------------------------------------------------------
# Output type and required field presence
# ---------------------------------------------------------------------------


async def test_run_returns_copy_blueprint(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack
) -> None:
    result = await agent.run(brief, research)
    assert isinstance(result, CopyBlueprint)


async def test_run_chosen_framework_is_valid_enum(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack
) -> None:
    result = await agent.run(brief, research)
    assert result.chosen_framework in Framework


async def test_run_rationale_is_non_empty(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack
) -> None:
    result = await agent.run(brief, research)
    assert isinstance(result.rationale, str)
    assert len(result.rationale.strip()) > 0


async def test_run_big_idea_is_non_empty(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack
) -> None:
    result = await agent.run(brief, research)
    assert isinstance(result.big_idea, str)
    assert len(result.big_idea.strip()) > 0


async def test_run_emotional_angle_is_non_empty(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack
) -> None:
    result = await agent.run(brief, research)
    assert isinstance(result.emotional_angle, str)
    assert len(result.emotional_angle.strip()) > 0


async def test_run_target_objection_is_non_empty(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack
) -> None:
    result = await agent.run(brief, research)
    assert isinstance(result.target_objection_to_crush, str)
    assert len(result.target_objection_to_crush.strip()) > 0


async def test_run_section_plan_is_non_empty(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack
) -> None:
    result = await agent.run(brief, research)
    assert len(result.section_plan) > 0


async def test_run_section_plan_items_have_required_keys(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack
) -> None:
    result = await agent.run(brief, research)
    for item in result.section_plan:
        assert "section" in item, f"Missing 'section' key in: {item}"
        assert "intent" in item, f"Missing 'intent' key in: {item}"
        assert "key_message" in item, f"Missing 'key_message' key in: {item}"


async def test_run_section_plan_labels_are_strings(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack
) -> None:
    result = await agent.run(brief, research)
    for item in result.section_plan:
        assert isinstance(item["section"], str) and item["section"].strip()


async def test_run_cta_strategy_is_non_empty(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack
) -> None:
    result = await agent.run(brief, research)
    assert isinstance(result.cta_strategy, str)
    assert len(result.cta_strategy.strip()) > 0


# ---------------------------------------------------------------------------
# LLM call mechanics
# ---------------------------------------------------------------------------


async def test_run_uses_creative_model_route(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    await agent.run(brief, research)
    mock_llm.route.assert_called_with("creative")


async def test_run_passes_correct_temperature(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    await agent.run(brief, research)
    temperature = mock_llm.complete_json.call_args.kwargs["temperature"]
    assert temperature == _STRATEGY_TEMPERATURE


async def test_run_passes_copy_blueprint_schema(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    await agent.run(brief, research)
    assert mock_llm.complete_json.call_args.kwargs["schema"] is CopyBlueprint


async def test_run_agent_label(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    await agent.run(brief, research)
    assert mock_llm.complete_json.call_args.kwargs["agent"] == "strategist_agent"


async def test_run_calls_llm_once(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    await agent.run(brief, research)
    mock_llm.complete_json.assert_called_once()


# ---------------------------------------------------------------------------
# Prompt content — brief data
# ---------------------------------------------------------------------------


async def test_prompt_contains_product_name(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    await agent.run(brief, research)
    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    assert brief.product_name in prompt


async def test_prompt_contains_primary_goal(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    await agent.run(brief, research)
    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    assert brief.primary_goal in prompt


async def test_prompt_contains_target_audience(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    await agent.run(brief, research)
    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    assert brief.target_audience in prompt


async def test_prompt_contains_content_type(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    await agent.run(brief, research)
    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    assert brief.content_type.value in prompt


async def test_prompt_contains_competitors(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    await agent.run(brief, research)
    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    for comp in brief.competitors:
        assert comp in prompt


# ---------------------------------------------------------------------------
# Prompt content — research data
# ---------------------------------------------------------------------------


async def test_prompt_contains_voice_of_customer_phrases(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    await agent.run(brief, research)
    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    for phrase in research.voice_of_customer:
        assert phrase in prompt, f"VoC phrase missing from prompt: {phrase!r}"


async def test_prompt_contains_pain_points(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    await agent.run(brief, research)
    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    for pain in research.pain_points:
        assert pain in prompt, f"Pain point missing from prompt: {pain!r}"


async def test_prompt_contains_desires(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    await agent.run(brief, research)
    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    for desire in research.desires:
        assert desire in prompt, f"Desire missing from prompt: {desire!r}"


async def test_prompt_contains_objections(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    await agent.run(brief, research)
    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    for obj in research.objections:
        assert obj in prompt, f"Objection missing from prompt: {obj!r}"


async def test_prompt_contains_competitor_angles(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    await agent.run(brief, research)
    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    for angle in research.competitor_angles:
        assert angle in prompt


# ---------------------------------------------------------------------------
# Prompt content — framework reference and schema
# ---------------------------------------------------------------------------


async def test_prompt_contains_frameworks_reference(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    await agent.run(brief, research)
    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    assert STUB_FRAMEWORKS in prompt


async def test_prompt_contains_valid_framework_values(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    await agent.run(brief, research)
    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    for fw in Framework:
        assert fw.value in prompt


async def test_prompt_contains_content_type_guidance(
    agent: StrategistAgent, brief: CopyBrief, research: ResearchPack, mock_llm: MagicMock
) -> None:
    """The template must name different section counts per format."""
    await agent.run(brief, research)
    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    assert "landing_page" in prompt
    assert "section_plan" in prompt


# ---------------------------------------------------------------------------
# frameworks_fn injection (swappability)
# ---------------------------------------------------------------------------


async def test_custom_frameworks_fn_is_used(
    mock_llm: MagicMock, brief: CopyBrief, research: ResearchPack
) -> None:
    custom_summary = "CUSTOM_FRAMEWORKS_SUMMARY_SENTINEL"
    agent = StrategistAgent(llm=mock_llm, frameworks_fn=lambda: custom_summary)

    await agent.run(brief, research)

    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    assert custom_summary in prompt


async def test_default_frameworks_fn_produces_real_reference(
    mock_llm: MagicMock, brief: CopyBrief, research: ResearchPack
) -> None:
    """When no frameworks_fn is injected, the real library is used."""
    agent = StrategistAgent(llm=mock_llm)

    await agent.run(brief, research)

    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    # The real frameworks_summary_for_strategist always emits this header.
    assert "COPYWRITING FRAMEWORKS REFERENCE" in prompt


async def test_frameworks_fn_called_on_each_run(
    mock_llm: MagicMock, brief: CopyBrief, research: ResearchPack
) -> None:
    call_count = 0

    def counting_fn() -> str:
        nonlocal call_count
        call_count += 1
        return "stub"

    agent = StrategistAgent(llm=mock_llm, frameworks_fn=counting_fn)
    await agent.run(brief, research)
    await agent.run(brief, research)

    assert call_count == 2


# ---------------------------------------------------------------------------
# Empty research fields — graceful rendering
# ---------------------------------------------------------------------------


async def test_run_with_empty_research_fields(
    mock_llm: MagicMock, brief: CopyBrief, valid_blueprint: CopyBlueprint
) -> None:
    """Agent must not crash when research lists are all empty."""
    mock_llm.complete_json = AsyncMock(return_value=valid_blueprint)
    empty_research = ResearchPack(
        voice_of_customer=[],
        pain_points=[],
        desires=[],
        competitor_angles=[],
        objections=[],
        sources=[],
    )
    agent = StrategistAgent(llm=mock_llm, frameworks_fn=lambda: "stub")
    result = await agent.run(brief, empty_research)

    assert isinstance(result, CopyBlueprint)


async def test_prompt_with_no_research_objections_contains_fallback_instruction(
    mock_llm: MagicMock, brief: CopyBrief, valid_blueprint: CopyBlueprint
) -> None:
    """When objections list is empty, the prompt must guide the model to infer one."""
    mock_llm.complete_json = AsyncMock(return_value=valid_blueprint)
    empty_research = ResearchPack(
        voice_of_customer=[],
        pain_points=[],
        desires=[],
        competitor_angles=[],
        objections=[],
        sources=[],
    )
    agent = StrategistAgent(llm=mock_llm, frameworks_fn=lambda: "stub")
    await agent.run(brief, empty_research)

    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    assert "infer" in prompt.lower()


async def test_prompt_with_no_competitors_omits_competitor_section(
    mock_llm: MagicMock, valid_blueprint: CopyBlueprint, research: ResearchPack
) -> None:
    mock_llm.complete_json = AsyncMock(return_value=valid_blueprint)
    brief_no_comp = CopyBrief(
        product_name="Anon",
        product_description="A tool.",
        target_audience="Founders.",
        primary_goal="Sign-ups.",
        key_benefits=["Fast"],
        unique_selling_points=["Cheap"],
        competitors=[],
        content_type=ContentType.AD_COPY,
        tone=Tone.BOLD,
        is_complete=True,
        missing_fields=[],
    )
    agent = StrategistAgent(llm=mock_llm, frameworks_fn=lambda: "stub")
    await agent.run(brief_no_comp, research)

    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    assert "Competitive context" not in prompt


# ---------------------------------------------------------------------------
# Prompt template smoke tests (real render, no LLM)
# ---------------------------------------------------------------------------


def test_blueprint_prompt_renders(brief: CopyBrief, research: ResearchPack) -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "strategy",
        "blueprint",
        brief=brief,
        research=research,
        frameworks_reference=STUB_FRAMEWORKS,
        valid_frameworks=[fw.value for fw in Framework],
    )

    assert brief.product_name in rendered
    assert STUB_FRAMEWORKS in rendered
    assert len(rendered) > 400


def test_blueprint_prompt_all_voc_phrases_present(
    brief: CopyBrief, research: ResearchPack
) -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "strategy",
        "blueprint",
        brief=brief,
        research=research,
        frameworks_reference="stub",
        valid_frameworks=[fw.value for fw in Framework],
    )

    for phrase in research.voice_of_customer:
        assert phrase in rendered


def test_blueprint_prompt_all_valid_frameworks_listed(
    brief: CopyBrief, research: ResearchPack
) -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "strategy",
        "blueprint",
        brief=brief,
        research=research,
        frameworks_reference="stub",
        valid_frameworks=[fw.value for fw in Framework],
    )

    for fw in Framework:
        assert fw.value in rendered


def test_blueprint_prompt_objections_numbered(
    brief: CopyBrief, research: ResearchPack
) -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "strategy",
        "blueprint",
        brief=brief,
        research=research,
        frameworks_reference="stub",
        valid_frameworks=[fw.value for fw in Framework],
    )

    # Each objection should appear in context with its rank number
    assert "1." in rendered
    assert research.objections[0] in rendered


def test_blueprint_prompt_renders_without_optional_fields(research: ResearchPack) -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    minimal_brief = CopyBrief(
        product_name="Thing",
        product_description="Does stuff.",
        target_audience="People.",
        primary_goal="Sales.",
        key_benefits=["Useful"],
        unique_selling_points=["Cheap"],
        competitors=[],
        content_type=ContentType.SOCIAL_POST,
        tone=Tone.PLAYFUL,
        extra_notes=None,
        is_complete=True,
        missing_fields=[],
    )

    rendered = pm.render(
        "strategy",
        "blueprint",
        brief=minimal_brief,
        research=research,
        frameworks_reference="stub",
        valid_frameworks=[fw.value for fw in Framework],
    )

    assert "Thing" in rendered
    assert "Competitive context" not in rendered
