"""
Tests for the Brand Voice engine.

No real LLM calls are made — LLMClient is mocked throughout.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.schemas.voice import BrandVoice

# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_voice() -> BrandVoice:
    return BrandVoice(
        brand_name="Acme",
        personality_traits=["direct", "quietly confident", "a little dry"],
        vocabulary_do=["ship it", "own the outcome", "make the call"],
        vocabulary_dont=["synergy", "leverage", "seamless", "empower", "robust"],
        reading_level="Grade 8 — avg 13 words/sentence, active voice throughout",
        sample_sentences=[
            "We built this so you don't have to think about it.",
            "No onboarding call. No setup wizard. Just log in and plan.",
            "Your engineers start coding at 9:01.",
        ],
        tagline="Plan less. Ship more.",
    )


@pytest.fixture
def mock_llm(sample_voice: BrandVoice) -> AsyncMock:
    """LLMClient stub whose complete_json returns sample_voice."""
    llm = MagicMock()
    llm.complete_json = AsyncMock(return_value=sample_voice)
    llm.route = MagicMock(return_value="gpt-4o-mini")
    return llm


# ---------------------------------------------------------------------------
# analyze_voice
# ---------------------------------------------------------------------------


async def test_analyze_voice_returns_brand_voice(mock_llm: AsyncMock) -> None:
    from app.knowledge.voice.analyzer import analyze_voice

    result = await analyze_voice("We ship fast. No BS.", "Acme", mock_llm)

    assert isinstance(result, BrandVoice)


async def test_analyze_voice_uses_complete_json(mock_llm: AsyncMock) -> None:
    from app.knowledge.voice.analyzer import analyze_voice

    await analyze_voice("Sample copy.", "Acme", mock_llm)

    mock_llm.complete_json.assert_called_once()


async def test_analyze_voice_passes_brand_voice_schema(mock_llm: AsyncMock) -> None:
    from app.knowledge.voice.analyzer import analyze_voice

    await analyze_voice("Sample copy.", "Acme", mock_llm)

    schema_arg = mock_llm.complete_json.call_args.kwargs["schema"]
    assert schema_arg is BrandVoice


async def test_analyze_voice_uses_parse_model_route(mock_llm: AsyncMock) -> None:
    from app.knowledge.voice.analyzer import analyze_voice

    await analyze_voice("Sample copy.", "Acme", mock_llm)

    mock_llm.route.assert_called_once_with("parse")


async def test_analyze_voice_prompt_contains_sample_copy(mock_llm: AsyncMock) -> None:
    from app.knowledge.voice.analyzer import analyze_voice

    sample = "Your deploys take 47 minutes. Fix that."
    await analyze_voice(sample, "DevCo", mock_llm)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    assert sample in full_text


async def test_analyze_voice_prompt_contains_brand_name(mock_llm: AsyncMock) -> None:
    from app.knowledge.voice.analyzer import analyze_voice

    await analyze_voice("Some copy.", "VaultBrand", mock_llm)

    messages = mock_llm.complete_json.call_args.kwargs["messages"]
    full_text = " ".join(m["content"] for m in messages)
    assert "VaultBrand" in full_text


async def test_analyze_voice_sets_agent_label(mock_llm: AsyncMock) -> None:
    from app.knowledge.voice.analyzer import analyze_voice

    await analyze_voice("Copy.", "Brand", mock_llm)

    agent_arg = mock_llm.complete_json.call_args.kwargs.get("agent")
    assert agent_arg == "voice_analyzer"


async def test_analyze_voice_result_brand_name_matches_fixture(
    mock_llm: AsyncMock, sample_voice: BrandVoice
) -> None:
    from app.knowledge.voice.analyzer import analyze_voice

    result = await analyze_voice("Copy.", "Acme", mock_llm)

    assert result.brand_name == sample_voice.brand_name


# ---------------------------------------------------------------------------
# Prompt template smoke test
# ---------------------------------------------------------------------------


def test_analyze_prompt_template_renders() -> None:
    """The real Jinja2 template renders without error given valid context."""
    from app.core.prompt_manager import PromptManager

    pm = PromptManager()
    rendered = pm.render(
        "voice",
        "analyze",
        sample_copy="We ship fast. No BS. Built for people who hate meetings.",
        brand_name="Acme",
    )

    assert "Acme" in rendered
    assert "We ship fast" in rendered
    assert len(rendered) > 200


# ---------------------------------------------------------------------------
# voice_directive
# ---------------------------------------------------------------------------


def test_voice_directive_contains_do_words(sample_voice: BrandVoice) -> None:
    from app.knowledge.voice.applier import voice_directive

    directive = voice_directive(sample_voice)

    for word in sample_voice.vocabulary_do:
        assert word in directive, f"vocabulary_do word {word!r} missing from directive"


def test_voice_directive_contains_dont_words(sample_voice: BrandVoice) -> None:
    from app.knowledge.voice.applier import voice_directive

    directive = voice_directive(sample_voice)

    for word in sample_voice.vocabulary_dont:
        assert word in directive, f"vocabulary_dont word {word!r} missing from directive"


def test_voice_directive_contains_brand_name(sample_voice: BrandVoice) -> None:
    from app.knowledge.voice.applier import voice_directive

    directive = voice_directive(sample_voice)

    assert sample_voice.brand_name.upper() in directive


def test_voice_directive_contains_personality_traits(sample_voice: BrandVoice) -> None:
    from app.knowledge.voice.applier import voice_directive

    directive = voice_directive(sample_voice)

    for trait in sample_voice.personality_traits:
        assert trait in directive


def test_voice_directive_contains_sample_sentences(sample_voice: BrandVoice) -> None:
    from app.knowledge.voice.applier import voice_directive

    directive = voice_directive(sample_voice)

    for sentence in sample_voice.sample_sentences:
        assert sentence in directive


def test_voice_directive_contains_tagline_when_present(sample_voice: BrandVoice) -> None:
    from app.knowledge.voice.applier import voice_directive

    directive = voice_directive(sample_voice)

    assert sample_voice.tagline in directive


def test_voice_directive_no_tagline_section_when_absent() -> None:
    from app.knowledge.voice.applier import voice_directive

    voice_no_tagline = BrandVoice(
        brand_name="Anon",
        personality_traits=["calm"],
        vocabulary_do=["simple"],
        vocabulary_dont=["complex"],
        reading_level="Grade 6",
        sample_sentences=["Keep it simple."],
        tagline=None,
    )
    directive = voice_directive(voice_no_tagline)

    assert "Tagline:" not in directive


def test_voice_directive_reading_level_present(sample_voice: BrandVoice) -> None:
    from app.knowledge.voice.applier import voice_directive

    directive = voice_directive(sample_voice)

    assert sample_voice.reading_level in directive


def test_voice_directive_is_non_trivially_long(sample_voice: BrandVoice) -> None:
    from app.knowledge.voice.applier import voice_directive

    directive = voice_directive(sample_voice)

    assert len(directive) > 200
