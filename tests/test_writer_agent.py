"""
Tests for WriterAgent.

All LLM calls and SwipeStore queries are mocked — no API keys or Qdrant required.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.agents.writer_agent import _SWIPE_TOP_K, _WRITER_TEMPERATURE, WriterAgent
from app.knowledge.frameworks.library import FrameworkEntry, StructureStep, get_framework
from app.knowledge.rag.store import SwipeStore
from app.schemas.brief import CopyBrief
from app.schemas.enums import ContentType, Framework, Tone
from app.schemas.output import CopyDraft
from app.schemas.strategy import CopyBlueprint
from app.schemas.voice import BrandVoice

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

_DRAFT_TEXT = (
    "[Problem]\n"
    "You reset your Notion password three times last week.\n\n"
    "[Agitate]\n"
    "Every reset costs 23 minutes of broken focus — 47 minutes a week for most founders.\n\n"
    "[Solution]\n"
    "Vaultly sets up in 30 seconds and never asks you to reset again.\n\n"
    "[CTA]\n"
    "Start free — no card, no IT."
)

_SWIPE_HITS = [
    {"text": "Ship faster than your competitors.", "content_type": "landing_page", "score": 0.92},
    {"text": "No meetings. Just code.", "content_type": "landing_page", "score": 0.88},
]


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
        word_count_target=300,
        is_complete=True,
        missing_fields=[],
    )


@pytest.fixture
def blueprint() -> CopyBlueprint:
    return CopyBlueprint(
        chosen_framework=Framework.PAS,
        rationale="PAS suits this pain-aware audience who feel the problem daily.",
        big_idea="Vaultly gives solo founders the 47 minutes a week lost to password chaos.",
        emotional_angle="Quiet relief of a recurring problem finally solved without effort.",
        target_objection_to_crush="Can I trust a smaller vendor with my passwords?",
        section_plan=[
            {"section": "Problem", "intent": "Name the pain", "key_message": "Password resets cost you daily."},
            {"section": "Agitate", "intent": "Expand the cost", "key_message": "47 minutes a week gone."},
            {"section": "Solution", "intent": "Position the exit", "key_message": "30 seconds. Done forever."},
            {"section": "CTA", "intent": "Make starting free", "key_message": "No card, no IT."},
        ],
        cta_strategy="'Start free — no card, no IT' removes every barrier in four words.",
    )


@pytest.fixture
def brand_voice() -> BrandVoice:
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
def mock_llm() -> MagicMock:
    llm = MagicMock()
    llm.route = MagicMock(return_value="gpt-4o")
    llm.complete = AsyncMock(return_value=MagicMock(text=_DRAFT_TEXT))
    return llm


@pytest.fixture
def mock_swipe_store() -> MagicMock:
    store = MagicMock(spec=SwipeStore)
    store.search = AsyncMock(return_value=_SWIPE_HITS)
    return store


@pytest.fixture
def agent(mock_llm: MagicMock, mock_swipe_store: MagicMock) -> WriterAgent:
    return WriterAgent(llm=mock_llm, swipe_store=mock_swipe_store)


# ---------------------------------------------------------------------------
# Output shape — CopyDraft fields
# ---------------------------------------------------------------------------


async def test_run_returns_copy_draft(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint
) -> None:
    result = await agent.run(brief, blueprint)
    assert isinstance(result, CopyDraft)


async def test_run_content_is_non_empty(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint
) -> None:
    result = await agent.run(brief, blueprint)
    assert isinstance(result.content, str)
    assert len(result.content.strip()) > 0


async def test_run_framework_used_matches_blueprint(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint
) -> None:
    result = await agent.run(brief, blueprint)
    assert result.framework_used == blueprint.chosen_framework


async def test_run_version_is_one(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint
) -> None:
    result = await agent.run(brief, blueprint)
    assert result.version == 1


async def test_run_section_breakdown_is_dict(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint
) -> None:
    result = await agent.run(brief, blueprint)
    assert isinstance(result.section_breakdown, dict)


async def test_run_section_breakdown_keys_match_labels(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint
) -> None:
    result = await agent.run(brief, blueprint)
    # _DRAFT_TEXT has [Problem], [Agitate], [Solution], [CTA]
    for label in ("Problem", "Agitate", "Solution", "CTA"):
        assert label in result.section_breakdown


async def test_run_section_breakdown_values_are_strings(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint
) -> None:
    result = await agent.run(brief, blueprint)
    for v in result.section_breakdown.values():
        assert isinstance(v, str)


# ---------------------------------------------------------------------------
# LLM call mechanics
# ---------------------------------------------------------------------------


async def test_run_calls_complete_once(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    mock_llm.complete.assert_called_once()


async def test_run_uses_creative_model_route(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    mock_llm.route.assert_called_with("creative")


async def test_run_temperature_is_writer_temperature(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    temp = mock_llm.complete.call_args.kwargs["temperature"]
    assert temp == _WRITER_TEMPERATURE


async def test_run_agent_label_is_writer_agent(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    assert mock_llm.complete.call_args.kwargs["agent"] == "writer_agent"


async def test_run_max_tokens_at_least_2000(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    assert mock_llm.complete.call_args.kwargs["max_tokens"] >= 2000


# ---------------------------------------------------------------------------
# Prompt content — brief
# ---------------------------------------------------------------------------


async def test_prompt_contains_product_name(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert brief.product_name in prompt


async def test_prompt_contains_primary_goal(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert brief.primary_goal in prompt


async def test_prompt_contains_word_count_cap(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert str(brief.word_count_target) in prompt


# ---------------------------------------------------------------------------
# Prompt content — blueprint
# ---------------------------------------------------------------------------


async def test_prompt_contains_big_idea(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert blueprint.big_idea in prompt


async def test_prompt_contains_framework_name(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert blueprint.chosen_framework.value in prompt


async def test_prompt_contains_section_plan_labels(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    for item in blueprint.section_plan:
        assert item["section"] in prompt


async def test_prompt_contains_cta_strategy(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert blueprint.cta_strategy in prompt


async def test_prompt_contains_objection_to_crush(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert blueprint.target_objection_to_crush in prompt


# ---------------------------------------------------------------------------
# Prompt content — framework guide
# ---------------------------------------------------------------------------


async def test_prompt_contains_framework_guide_heading(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert "FRAMEWORK GUIDE" in prompt


async def test_prompt_contains_framework_step_descriptions(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    fw_entry = get_framework(blueprint.chosen_framework)
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    for step in fw_entry.structure:
        assert step.step in prompt


async def test_prompt_contains_mini_example(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    fw_entry = get_framework(blueprint.chosen_framework)
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    # Mini example is long — just check the first 30 chars to be stable
    assert fw_entry.mini_example[:30] in prompt


async def test_framework_guide_absent_for_none_framework(
    mock_llm: MagicMock, brief: CopyBrief
) -> None:
    blueprint_none = CopyBlueprint(
        chosen_framework=Framework.NONE,
        rationale="No specific framework needed.",
        big_idea="Vaultly is the password manager that disappears.",
        emotional_angle="Relief.",
        target_objection_to_crush="Do I need another app?",
        section_plan=[{"section": "Body", "intent": "Describe", "key_message": "Zero setup."}],
        cta_strategy="Click to start free.",
    )
    agent = WriterAgent(llm=mock_llm)
    await agent.run(brief, blueprint_none)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert "FRAMEWORK GUIDE" not in prompt


async def test_custom_get_fw_callable_used(
    mock_llm: MagicMock, brief: CopyBrief, blueprint: CopyBlueprint
) -> None:
    custom_entry = FrameworkEntry(
        name="CUSTOM",
        full_name="Custom → Framework",
        best_for=["tests"],
        structure=[StructureStep(step="TestStep", description="A custom test step.")],
        mini_example="Custom mini example.",
        avoid_when=[],
    )
    agent = WriterAgent(llm=mock_llm, get_fw=lambda _: custom_entry)
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert "Custom → Framework" in prompt
    assert "A custom test step." in prompt


async def test_get_fw_returning_none_produces_no_guide_section(
    mock_llm: MagicMock, brief: CopyBrief, blueprint: CopyBlueprint
) -> None:
    agent = WriterAgent(llm=mock_llm, get_fw=lambda _: None)
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert "FRAMEWORK GUIDE" not in prompt


# ---------------------------------------------------------------------------
# Prompt content — brand voice
# ---------------------------------------------------------------------------


async def test_prompt_contains_brand_voice_when_provided(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint,
    brand_voice: BrandVoice, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint, brand_voice=brand_voice)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert brand_voice.brand_name in prompt
    assert "BRAND VOICE" in prompt


async def test_prompt_omits_brand_voice_section_when_none(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint, brand_voice=None)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert "BRAND VOICE" not in prompt


async def test_prompt_brand_voice_do_words_present(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint,
    brand_voice: BrandVoice, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint, brand_voice=brand_voice)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    for word in brand_voice.vocabulary_do:
        assert word in prompt


async def test_prompt_brand_voice_dont_words_present(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint,
    brand_voice: BrandVoice, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint, brand_voice=brand_voice)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    for word in brand_voice.vocabulary_dont:
        assert word in prompt


# ---------------------------------------------------------------------------
# Prompt content — swipe file
# ---------------------------------------------------------------------------


async def test_prompt_contains_swipe_text(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    for hit in _SWIPE_HITS:
        assert hit["text"] in prompt


async def test_prompt_swipe_section_contains_no_copy_instruction(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert "SWIPE FILE" in prompt
    # The instruction must warn against reproducing content
    assert any(
        phrase in prompt
        for phrase in ("never reproduce", "Do not reproduce", "not the words")
    )


async def test_prompt_swipe_section_references_product_name(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint, mock_llm: MagicMock
) -> None:
    """Swipe section must anchor the 'write for THIS product' instruction."""
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    swipe_idx = prompt.index("SWIPE FILE")
    swipe_section = prompt[swipe_idx:]
    assert brief.product_name in swipe_section


async def test_prompt_swipe_section_absent_when_no_hits(
    mock_llm: MagicMock, brief: CopyBrief, blueprint: CopyBlueprint
) -> None:
    empty_store = MagicMock(spec=SwipeStore)
    empty_store.search = AsyncMock(return_value=[])
    agent = WriterAgent(llm=mock_llm, swipe_store=empty_store)
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert "SWIPE FILE" not in prompt


async def test_prompt_swipe_section_absent_when_no_store(
    mock_llm: MagicMock, brief: CopyBrief, blueprint: CopyBlueprint
) -> None:
    agent = WriterAgent(llm=mock_llm, swipe_store=None)
    await agent.run(brief, blueprint)
    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert "SWIPE FILE" not in prompt


# ---------------------------------------------------------------------------
# SwipeStore mechanics
# ---------------------------------------------------------------------------


async def test_swipe_store_called_with_correct_content_type(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint,
    mock_swipe_store: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    call_kwargs = mock_swipe_store.search.call_args.kwargs
    assert call_kwargs["content_type"] == brief.content_type.value


async def test_swipe_store_query_contains_big_idea(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint,
    mock_swipe_store: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    query = mock_swipe_store.search.call_args.kwargs["query"]
    assert blueprint.big_idea in query


async def test_swipe_store_query_contains_content_type(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint,
    mock_swipe_store: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    query = mock_swipe_store.search.call_args.kwargs["query"]
    assert brief.content_type.value in query


async def test_swipe_store_called_with_correct_top_k(
    agent: WriterAgent, brief: CopyBrief, blueprint: CopyBlueprint,
    mock_swipe_store: MagicMock
) -> None:
    await agent.run(brief, blueprint)
    assert mock_swipe_store.search.call_args.kwargs["top_k"] == _SWIPE_TOP_K


async def test_swipe_text_extracted_from_text_key(
    mock_llm: MagicMock, brief: CopyBrief, blueprint: CopyBlueprint
) -> None:
    """Only the 'text' field of each hit dict goes into the prompt."""
    custom_hits = [
        {"text": "SENTINEL_SWIPE_TEXT", "content_type": "landing_page", "score": 0.9, "source": "http://x.com"},
    ]
    store = MagicMock(spec=SwipeStore)
    store.search = AsyncMock(return_value=custom_hits)
    agent = WriterAgent(llm=mock_llm, swipe_store=store)

    await agent.run(brief, blueprint)

    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert "SENTINEL_SWIPE_TEXT" in prompt
    assert "http://x.com" not in prompt


async def test_no_crash_when_swipe_store_is_none(
    mock_llm: MagicMock, brief: CopyBrief, blueprint: CopyBlueprint
) -> None:
    agent = WriterAgent(llm=mock_llm, swipe_store=None)
    result = await agent.run(brief, blueprint)
    assert isinstance(result, CopyDraft)


async def test_no_crash_when_swipe_store_returns_empty(
    mock_llm: MagicMock, brief: CopyBrief, blueprint: CopyBlueprint
) -> None:
    store = MagicMock(spec=SwipeStore)
    store.search = AsyncMock(return_value=[])
    agent = WriterAgent(llm=mock_llm, swipe_store=store)
    result = await agent.run(brief, blueprint)
    assert isinstance(result, CopyDraft)


# ---------------------------------------------------------------------------
# Prompt template smoke tests (real render, no LLM)
# ---------------------------------------------------------------------------


def test_draft_template_renders_with_all_variables(
    brief: CopyBrief, blueprint: CopyBlueprint, brand_voice: BrandVoice
) -> None:
    from app.core.prompt_manager import PromptManager
    from app.knowledge.frameworks.library import get_framework

    pm = PromptManager()
    fw_entry = get_framework(blueprint.chosen_framework)
    rendered = pm.render(
        "writer", "draft",
        brief=brief,
        blueprint=blueprint,
        brand_voice=brand_voice,
        swipe_examples=["Swipe example one.", "Swipe example two."],
        framework_entry=fw_entry,
    )

    assert brief.product_name in rendered
    assert blueprint.big_idea in rendered
    assert brand_voice.brand_name in rendered
    assert "Swipe example one." in rendered
    assert "FRAMEWORK GUIDE" in rendered
    assert fw_entry.structure[0].step in rendered
    assert len(rendered) > 500


def test_draft_template_renders_without_optional_fields(
    brief: CopyBrief, blueprint: CopyBlueprint
) -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "writer", "draft",
        brief=brief,
        blueprint=blueprint,
        brand_voice=None,
        swipe_examples=None,
        framework_entry=None,
    )

    assert brief.product_name in rendered
    assert "BRAND VOICE" not in rendered
    assert "SWIPE FILE" not in rendered
    assert "FRAMEWORK GUIDE" not in rendered


def test_draft_template_swipe_section_contains_no_copy_instruction(
    brief: CopyBrief, blueprint: CopyBlueprint
) -> None:
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "writer", "draft",
        brief=brief,
        blueprint=blueprint,
        brand_voice=None,
        swipe_examples=["A swipe example."],
        framework_entry=None,
    )

    assert "SWIPE FILE" in rendered
    assert "Do not reproduce" in rendered


def test_draft_template_framework_guide_has_all_steps(
    brief: CopyBrief, blueprint: CopyBlueprint
) -> None:
    from app.core.prompt_manager import PromptManager
    from app.knowledge.frameworks.library import get_framework

    pm = PromptManager()
    fw_entry = get_framework(blueprint.chosen_framework)
    rendered = pm.render(
        "writer", "draft",
        brief=brief,
        blueprint=blueprint,
        brand_voice=None,
        swipe_examples=None,
        framework_entry=fw_entry,
    )

    for step in fw_entry.structure:
        assert step.step in rendered
        assert step.description in rendered
