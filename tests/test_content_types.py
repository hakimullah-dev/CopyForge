"""
Tests for app/content_types/specs.py — ContentSpec registry and agent integration.

Coverage:
  - Every ContentType has an entry in the registry
  - Registry correctness: field types, non-empty required fields
  - PROPOSAL spec has an Investment/Pricing section + placeholder rule
  - EMAIL spec requests subject-line variants (variant_sections populated)
  - AD_COPY spec has 2 ad-angle variants
  - Non-variant types have empty variant_sections
  - Strategist and Writer templates accept content_spec without errors
  - WriterAgent.run() populates CopyDraft.variants for EMAIL and AD_COPY
  - WriterAgent.run() leaves CopyDraft.variants empty for non-variant types
"""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.content_types.specs import ContentSpec, get_spec
from app.schemas.brief import CopyBrief
from app.schemas.enums import ContentType, Framework, Tone
from app.schemas.output import CopyDraft

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

_VARIANT_TYPES = {ContentType.EMAIL, ContentType.AD_COPY}
_ALL_TYPES = list(ContentType)
_VALID_FORMATS = {"markdown", "sectioned_json", "plain"}


def _make_brief(content_type: ContentType) -> CopyBrief:
    return CopyBrief(
        product_name="Vaultly",
        product_description="A password manager for solo founders.",
        target_audience="Solo founders aged 25-40.",
        primary_goal="Drive sign-ups.",
        key_benefits=["Zero setup", "Cross-device sync"],
        unique_selling_points=["Flat pricing", "No IT required"],
        competitors=["1Password"],
        content_type=content_type,
        tone=Tone.CONVERSATIONAL,
        is_complete=True,
        missing_fields=[],
    )


# ---------------------------------------------------------------------------
# Registry completeness
# ---------------------------------------------------------------------------


def test_every_content_type_has_a_spec():
    for ct in ContentType:
        spec = get_spec(ct)
        assert isinstance(spec, ContentSpec), f"No ContentSpec for {ct!r}"


def test_get_spec_returns_matching_content_type():
    for ct in ContentType:
        assert get_spec(ct).content_type is ct


# ---------------------------------------------------------------------------
# Field correctness for all specs
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("ct", _ALL_TYPES)
def test_typical_sections_is_non_empty(ct: ContentType):
    assert len(get_spec(ct).typical_sections) > 0, f"{ct}: typical_sections is empty"


@pytest.mark.parametrize("ct", _ALL_TYPES)
def test_length_guidance_is_non_empty(ct: ContentType):
    spec = get_spec(ct)
    assert spec.length_guidance.strip(), f"{ct}: length_guidance is empty"


@pytest.mark.parametrize("ct", _ALL_TYPES)
def test_structural_rules_is_non_empty(ct: ContentType):
    spec = get_spec(ct)
    assert len(spec.structural_rules) > 0, f"{ct}: structural_rules is empty"


@pytest.mark.parametrize("ct", _ALL_TYPES)
def test_type_specific_instructions_is_non_empty(ct: ContentType):
    spec = get_spec(ct)
    assert spec.type_specific_instructions.strip(), f"{ct}: type_specific_instructions is empty"


@pytest.mark.parametrize("ct", _ALL_TYPES)
def test_output_format_is_valid(ct: ContentType):
    assert get_spec(ct).output_format in _VALID_FORMATS, (
        f"{ct}: output_format {get_spec(ct).output_format!r} not in {_VALID_FORMATS}"
    )


@pytest.mark.parametrize("ct", _ALL_TYPES)
def test_all_structural_rules_are_non_empty_strings(ct: ContentType):
    for rule in get_spec(ct).structural_rules:
        assert isinstance(rule, str) and rule.strip(), f"{ct}: blank structural rule found"


@pytest.mark.parametrize("ct", _ALL_TYPES)
def test_all_typical_sections_are_non_empty_strings(ct: ContentType):
    for section in get_spec(ct).typical_sections:
        assert isinstance(section, str) and section.strip(), f"{ct}: blank section name found"


# ---------------------------------------------------------------------------
# PROPOSAL spec — pricing requirements
# ---------------------------------------------------------------------------


def test_proposal_spec_includes_investment_section():
    spec = get_spec(ContentType.PROPOSAL)
    sections_lower = [s.lower() for s in spec.typical_sections]
    assert any("investment" in s or "pricing" in s for s in sections_lower), (
        "PROPOSAL spec must include an Investment or Pricing section"
    )


def test_proposal_spec_structural_rules_mention_pricing_placeholder():
    spec = get_spec(ContentType.PROPOSAL)
    all_text = " ".join(spec.structural_rules) + " " + spec.type_specific_instructions
    assert "PRICING_PLACEHOLDER" in all_text, (
        "PROPOSAL spec must reference PRICING_PLACEHOLDER in rules or instructions"
    )


def test_proposal_spec_has_executive_summary_section():
    spec = get_spec(ContentType.PROPOSAL)
    assert any("executive" in s.lower() for s in spec.typical_sections)


def test_proposal_spec_has_scope_section():
    spec = get_spec(ContentType.PROPOSAL)
    assert any("scope" in s.lower() for s in spec.typical_sections)


def test_proposal_spec_has_next_steps_section():
    spec = get_spec(ContentType.PROPOSAL)
    assert any("next" in s.lower() for s in spec.typical_sections)


def test_proposal_output_format_is_sectioned_json():
    assert get_spec(ContentType.PROPOSAL).output_format == "sectioned_json"


# ---------------------------------------------------------------------------
# EMAIL spec — subject-line variant requirements
# ---------------------------------------------------------------------------


def test_email_spec_has_non_empty_variant_sections():
    spec = get_spec(ContentType.EMAIL)
    assert len(spec.variant_sections) > 0


def test_email_spec_has_three_subject_line_variants():
    spec = get_spec(ContentType.EMAIL)
    subject_lines = [v for v in spec.variant_sections if "Subject Line" in v]
    assert len(subject_lines) == 3, (
        f"EMAIL spec must have exactly 3 Subject Line variant sections, got {subject_lines}"
    )


def test_email_spec_has_subject_line_1():
    assert "Subject Line 1" in get_spec(ContentType.EMAIL).variant_sections


def test_email_spec_has_subject_line_2():
    assert "Subject Line 2" in get_spec(ContentType.EMAIL).variant_sections


def test_email_spec_has_subject_line_3():
    assert "Subject Line 3" in get_spec(ContentType.EMAIL).variant_sections


def test_email_spec_has_preview_text_variant():
    assert "Preview Text" in get_spec(ContentType.EMAIL).variant_sections


def test_email_spec_structural_rules_mention_subject_line_limit():
    spec = get_spec(ContentType.EMAIL)
    rules_text = " ".join(spec.structural_rules)
    assert "60" in rules_text, "EMAIL rules must specify ≤60 char limit for subject lines"


def test_email_spec_structural_rules_mention_preview_text_limit():
    spec = get_spec(ContentType.EMAIL)
    rules_text = " ".join(spec.structural_rules)
    assert "50" in rules_text, "EMAIL rules must specify ≤50 char limit for preview text"


def test_email_spec_type_specific_instructions_mention_variants():
    spec = get_spec(ContentType.EMAIL)
    assert "variant" in spec.type_specific_instructions.lower()


# ---------------------------------------------------------------------------
# AD_COPY spec — multiple angle requirements
# ---------------------------------------------------------------------------


def test_ad_copy_spec_has_non_empty_variant_sections():
    spec = get_spec(ContentType.AD_COPY)
    assert len(spec.variant_sections) > 0


def test_ad_copy_spec_has_exactly_two_angle_variants():
    spec = get_spec(ContentType.AD_COPY)
    angles = [v for v in spec.variant_sections if "Ad Angle" in v]
    assert len(angles) == 2, f"AD_COPY spec must have exactly 2 Ad Angle variants, got {angles}"


def test_ad_copy_spec_has_angle_1():
    assert "Ad Angle 1" in get_spec(ContentType.AD_COPY).variant_sections


def test_ad_copy_spec_has_angle_2():
    assert "Ad Angle 2" in get_spec(ContentType.AD_COPY).variant_sections


def test_ad_copy_spec_has_shared_cta_section():
    spec = get_spec(ContentType.AD_COPY)
    assert any("shared cta" in s.lower() or "cta" in s.lower() for s in spec.typical_sections)


def test_ad_copy_spec_instructions_mention_ab_testing():
    spec = get_spec(ContentType.AD_COPY)
    assert "a/b" in spec.type_specific_instructions.lower() or "tested" in spec.type_specific_instructions.lower()


# ---------------------------------------------------------------------------
# Non-variant types have empty variant_sections
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("ct", [
    ContentType.WEBSITE_HERO,
    ContentType.LANDING_PAGE,
    ContentType.PRODUCT_PAGE,
    ContentType.PROPOSAL,
    ContentType.BLOG_INTRO,
    ContentType.SOCIAL_POST,
])
def test_non_variant_types_have_empty_variant_sections(ct: ContentType):
    assert get_spec(ct).variant_sections == (), (
        f"{ct} should have no variant_sections"
    )


# ---------------------------------------------------------------------------
# Template smoke tests — renders without errors
# ---------------------------------------------------------------------------


def test_strategist_template_renders_with_content_spec(research):
    from app.core.prompt_manager import PromptManager

    brief = _make_brief(ContentType.LANDING_PAGE)
    spec = get_spec(brief.content_type)
    pm = PromptManager()
    rendered = pm.render(
        "strategy", "blueprint",
        brief=brief,
        research=research,
        frameworks_reference="STUB_FRAMEWORKS",
        valid_frameworks=[fw.value for fw in Framework],
        content_spec=spec,
    )
    assert spec.length_guidance in rendered
    assert spec.type_specific_instructions in rendered
    assert spec.typical_sections[0] in rendered


def test_strategist_template_renders_proposal_spec(research):
    from app.core.prompt_manager import PromptManager

    brief = _make_brief(ContentType.PROPOSAL)
    spec = get_spec(brief.content_type)
    pm = PromptManager()
    rendered = pm.render(
        "strategy", "blueprint",
        brief=brief,
        research=research,
        frameworks_reference="stub",
        valid_frameworks=[fw.value for fw in Framework],
        content_spec=spec,
    )
    assert "Investment" in rendered
    assert "PRICING_PLACEHOLDER" in rendered


def test_strategist_template_renders_email_spec(research):
    from app.core.prompt_manager import PromptManager

    brief = _make_brief(ContentType.EMAIL)
    spec = get_spec(brief.content_type)
    pm = PromptManager()
    rendered = pm.render(
        "strategy", "blueprint",
        brief=brief,
        research=research,
        frameworks_reference="stub",
        valid_frameworks=[fw.value for fw in Framework],
        content_spec=spec,
    )
    assert "Subject Line 1" in rendered
    assert "Preview Text" in rendered


def test_writer_template_renders_with_email_content_spec(brief_landing, blueprint):
    from app.core.prompt_manager import PromptManager

    brief = _make_brief(ContentType.EMAIL)
    spec = get_spec(brief.content_type)
    pm = PromptManager()
    rendered = pm.render(
        "writer", "draft",
        brief=brief,
        blueprint=blueprint,
        brand_voice=None,
        swipe_examples=None,
        framework_entry=None,
        content_spec=spec,
    )
    assert "CONTENT-TYPE SPECIFICATION" in rendered
    assert "Subject Line 1" in rendered
    assert "VARIANT SECTIONS" in rendered


def test_writer_template_renders_with_proposal_content_spec(blueprint):
    from app.core.prompt_manager import PromptManager

    brief = _make_brief(ContentType.PROPOSAL)
    spec = get_spec(brief.content_type)
    pm = PromptManager()
    rendered = pm.render(
        "writer", "draft",
        brief=brief,
        blueprint=blueprint,
        brand_voice=None,
        swipe_examples=None,
        framework_entry=None,
        content_spec=spec,
    )
    assert "Investment" in rendered
    assert "PRICING_PLACEHOLDER" in rendered


def test_writer_template_no_variant_block_for_landing_page(blueprint):
    from app.core.prompt_manager import PromptManager

    brief = _make_brief(ContentType.LANDING_PAGE)
    spec = get_spec(brief.content_type)
    pm = PromptManager()
    rendered = pm.render(
        "writer", "draft",
        brief=brief,
        blueprint=blueprint,
        brand_voice=None,
        swipe_examples=None,
        framework_entry=None,
        content_spec=spec,
    )
    assert "CONTENT-TYPE SPECIFICATION" in rendered
    assert "VARIANT SECTIONS" not in rendered


def test_writer_template_still_works_without_content_spec(blueprint):
    """Backward-compat: existing callers that don't pass content_spec must not crash."""
    from app.core.prompt_manager import PromptManager

    brief = _make_brief(ContentType.LANDING_PAGE)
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
    assert "CONTENT-TYPE SPECIFICATION" not in rendered


# ---------------------------------------------------------------------------
# WriterAgent integration — variants extraction
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_llm() -> MagicMock:
    llm = MagicMock()
    llm.route = MagicMock(return_value="gpt-4o")
    return llm


@pytest.fixture
def research():
    from app.schemas.research import ResearchPack
    return ResearchPack(
        voice_of_customer=[],
        pain_points=[],
        desires=[],
        competitor_angles=[],
        objections=[],
        sources=[],
    )


@pytest.fixture
def blueprint() -> CopyBlueprint:  # noqa: F821
    from app.schemas.strategy import CopyBlueprint
    return CopyBlueprint(
        chosen_framework=Framework.PAS,
        rationale="PAS fits pain-aware audience.",
        big_idea="Vaultly gives founders back 47 minutes a week.",
        emotional_angle="Relief of a daily problem solved in 30 seconds.",
        target_objection_to_crush="Can I trust a smaller vendor?",
        section_plan=[
            {"section": "Problem", "intent": "Feel the cost.", "key_message": "Reset chaos is real."},
            {"section": "Agitate", "intent": "Expand the pain.", "key_message": "47 minutes a week."},
            {"section": "Solution", "intent": "Exit is easy.", "key_message": "30 seconds to set up."},
            {"section": "CTA", "intent": "Risk-free start.", "key_message": "Start free."},
        ],
        cta_strategy="'Start free — no card' removes every barrier.",
    )


@pytest.fixture
def brief_landing() -> CopyBrief:
    return _make_brief(ContentType.LANDING_PAGE)


_EMAIL_LLM_RESPONSE = (
    "[Subject Line 1]\nNever reset your password again.\n\n"
    "[Subject Line 2]\n30 seconds to fix a daily drain.\n\n"
    "[Subject Line 3]\nThe password manager for founders who work alone.\n\n"
    "[Preview Text]\nNo IT. No resets.\n\n"
    "[Opening]\nYou've reset your Figma password twice this week.\n\n"
    "[CTA]\nStart free — no card required."
)

_AD_COPY_LLM_RESPONSE = (
    "[Ad Angle 1]\nYou lost two hours to password resets last week. "
    "That's not a bad memory — it's a broken system.\n\n"
    "[Ad Angle 2]\nImagine opening your laptop and just working. "
    "No reset prompts. No locked accounts. Just momentum.\n\n"
    "[Shared CTA]\nStart free — 30 seconds, no card required."
)

_LANDING_LLM_RESPONSE = (
    "[Hero]\nYou reset your Notion password three times last week.\n\n"
    "[Problem]\nEvery reset is 23 minutes of broken focus.\n\n"
    "[Solution]\nVaultly sets up in 30 seconds.\n\n"
    "[CTA]\nStart free — no card."
)


def _make_response(text: str) -> MagicMock:
    r = MagicMock()
    r.text = text
    return r


async def test_writer_run_email_populates_variants(mock_llm: MagicMock, blueprint):
    from app.agents.writer_agent import WriterAgent

    mock_llm.complete = AsyncMock(return_value=_make_response(_EMAIL_LLM_RESPONSE))
    agent = WriterAgent(llm=mock_llm)

    brief = _make_brief(ContentType.EMAIL)
    draft = await agent.run(brief, blueprint)

    assert isinstance(draft.variants, list)
    assert len(draft.variants) == 4  # 3 subject lines + 1 preview text


def test_email_draft_variants_contain_subject_lines(mock_llm: MagicMock, blueprint):
    import asyncio

    from app.agents.writer_agent import WriterAgent

    mock_llm.complete = AsyncMock(return_value=_make_response(_EMAIL_LLM_RESPONSE))
    agent = WriterAgent(llm=mock_llm)
    brief = _make_brief(ContentType.EMAIL)
    draft = asyncio.get_event_loop().run_until_complete(agent.run(brief, blueprint))

    assert "Never reset your password again." in draft.variants
    assert "30 seconds to fix a daily drain." in draft.variants
    assert "The password manager for founders who work alone." in draft.variants


def test_email_draft_variants_contain_preview_text(mock_llm: MagicMock, blueprint):
    import asyncio

    from app.agents.writer_agent import WriterAgent

    mock_llm.complete = AsyncMock(return_value=_make_response(_EMAIL_LLM_RESPONSE))
    agent = WriterAgent(llm=mock_llm)
    brief = _make_brief(ContentType.EMAIL)
    draft = asyncio.get_event_loop().run_until_complete(agent.run(brief, blueprint))

    assert "No IT. No resets." in draft.variants


async def test_writer_run_ad_copy_populates_variants(mock_llm: MagicMock, blueprint):
    from app.agents.writer_agent import WriterAgent

    mock_llm.complete = AsyncMock(return_value=_make_response(_AD_COPY_LLM_RESPONSE))
    agent = WriterAgent(llm=mock_llm)

    brief = _make_brief(ContentType.AD_COPY)
    draft = await agent.run(brief, blueprint)

    assert isinstance(draft.variants, list)
    assert len(draft.variants) == 2  # Angle 1 + Angle 2


async def test_writer_run_ad_copy_variants_match_angles(mock_llm: MagicMock, blueprint):
    from app.agents.writer_agent import WriterAgent

    mock_llm.complete = AsyncMock(return_value=_make_response(_AD_COPY_LLM_RESPONSE))
    agent = WriterAgent(llm=mock_llm)

    brief = _make_brief(ContentType.AD_COPY)
    draft = await agent.run(brief, blueprint)

    # Variants are in variant_sections order: Angle 1, then Angle 2
    assert "broken system" in draft.variants[0]
    assert "momentum" in draft.variants[1]


async def test_writer_run_landing_page_has_empty_variants(mock_llm: MagicMock, blueprint):
    from app.agents.writer_agent import WriterAgent

    mock_llm.complete = AsyncMock(return_value=_make_response(_LANDING_LLM_RESPONSE))
    agent = WriterAgent(llm=mock_llm)

    brief = _make_brief(ContentType.LANDING_PAGE)
    draft = await agent.run(brief, blueprint)

    assert draft.variants == []


async def test_writer_run_proposal_has_empty_variants(mock_llm: MagicMock, blueprint):
    from app.agents.writer_agent import WriterAgent

    mock_llm.complete = AsyncMock(return_value=_make_response(_LANDING_LLM_RESPONSE))
    agent = WriterAgent(llm=mock_llm)

    brief = _make_brief(ContentType.PROPOSAL)
    draft = await agent.run(brief, blueprint)

    assert draft.variants == []


async def test_writer_run_returns_copy_draft_with_variants_field(mock_llm: MagicMock, blueprint):
    from app.agents.writer_agent import WriterAgent

    mock_llm.complete = AsyncMock(return_value=_make_response(_LANDING_LLM_RESPONSE))
    agent = WriterAgent(llm=mock_llm)

    brief = _make_brief(ContentType.LANDING_PAGE)
    draft = await agent.run(brief, blueprint)

    assert isinstance(draft, CopyDraft)
    assert hasattr(draft, "variants")
    assert isinstance(draft.variants, list)


# ---------------------------------------------------------------------------
# CopyDraft schema — backward compatibility
# ---------------------------------------------------------------------------


def test_copy_draft_variants_defaults_to_empty_list():
    from app.schemas.enums import Framework
    draft = CopyDraft(
        content="Some copy.",
        framework_used=Framework.PAS,
        section_breakdown={},
        version=1,
    )
    assert draft.variants == []


def test_copy_draft_variants_can_be_set():
    from app.schemas.enums import Framework
    draft = CopyDraft(
        content="Some copy.",
        framework_used=Framework.PAS,
        section_breakdown={},
        version=1,
        variants=["Variant A", "Variant B"],
    )
    assert draft.variants == ["Variant A", "Variant B"]


# ---------------------------------------------------------------------------
# StrategistAgent prompt contains content_spec data
# ---------------------------------------------------------------------------


async def test_strategist_prompt_contains_spec_sections(research):
    from app.agents.strategist_agent import StrategistAgent
    from app.schemas.strategy import CopyBlueprint

    mock_llm = MagicMock()
    mock_llm.route = MagicMock(return_value="gpt-4o")
    mock_llm.complete_json = AsyncMock(return_value=MagicMock(spec=CopyBlueprint))
    # Set required fields on the blueprint mock
    bp = MagicMock(spec=CopyBlueprint)
    bp.chosen_framework = Framework.PAS
    mock_llm.complete_json = AsyncMock(return_value=bp)

    brief = _make_brief(ContentType.PROPOSAL)
    agent = StrategistAgent(llm=mock_llm, frameworks_fn=lambda: "stub")
    await agent.run(brief, research)

    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    assert "Investment" in prompt
    assert "PRICING_PLACEHOLDER" in prompt


async def test_strategist_prompt_contains_email_variant_instructions(research):
    from app.agents.strategist_agent import StrategistAgent
    from app.schemas.strategy import CopyBlueprint

    mock_llm = MagicMock()
    mock_llm.route = MagicMock(return_value="gpt-4o")
    bp = MagicMock(spec=CopyBlueprint)
    bp.chosen_framework = Framework.PAS
    mock_llm.complete_json = AsyncMock(return_value=bp)

    brief = _make_brief(ContentType.EMAIL)
    agent = StrategistAgent(llm=mock_llm, frameworks_fn=lambda: "stub")
    await agent.run(brief, research)

    prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
    assert "Subject Line 1" in prompt
    assert "Preview Text" in prompt


async def test_writer_prompt_contains_content_spec_for_email(mock_llm: MagicMock, blueprint):
    from app.agents.writer_agent import WriterAgent

    mock_llm.complete = AsyncMock(return_value=_make_response(_EMAIL_LLM_RESPONSE))
    agent = WriterAgent(llm=mock_llm)

    brief = _make_brief(ContentType.EMAIL)
    await agent.run(brief, blueprint)

    prompt = mock_llm.complete.call_args.kwargs["messages"][0]["content"]
    assert "CONTENT-TYPE SPECIFICATION" in prompt
    assert "Subject Line 1" in prompt
    assert "VARIANT SECTIONS" in prompt
