import pytest
from pydantic import ValidationError

from app.schemas import (
    BrandVoice,
    ContentType,
    CopyBlueprint,
    CopyBrief,
    CopyDraft,
    CopyOutput,
    CopyRequest,
    CritiqueResult,
    Framework,
    ResearchPack,
    SectionPlanItem,
    Tone,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

VALID_BRIEF_DATA: dict = {
    "product_name": "Acme SaaS",
    "product_description": "AI-powered project management that cuts planning time in half.",
    "target_audience": "Engineering leads at Series-B startups",
    "primary_goal": "Drive free-trial sign-ups",
    "key_benefits": ["Saves 5 hours/week", "Reduces missed deadlines by 40%"],
    "unique_selling_points": ["Integrates with Jira in one click", "Auto-prioritises by revenue impact"],
    "content_type": ContentType.LANDING_PAGE,
    "tone": Tone.CONVERSATIONAL,
}


def _make_brief(**overrides) -> CopyBrief:
    return CopyBrief(**{**VALID_BRIEF_DATA, **overrides})


# ---------------------------------------------------------------------------
# Enum tests
# ---------------------------------------------------------------------------


class TestContentTypeEnum:
    def test_valid_values_accepted(self):
        for member in ContentType:
            assert ContentType(member.value) is member

    def test_invalid_value_raises(self):
        with pytest.raises(ValueError):
            ContentType("not_a_content_type")

    def test_is_string_subclass(self):
        assert isinstance(ContentType.LANDING_PAGE, str)


class TestFrameworkEnum:
    def test_valid_values_accepted(self):
        for member in Framework:
            assert Framework(member.value) is member

    def test_invalid_value_raises(self):
        with pytest.raises(ValueError):
            Framework("drip")

    def test_none_member_exists(self):
        assert Framework.NONE.value == "none"


class TestToneEnum:
    def test_valid_values_accepted(self):
        for member in Tone:
            assert Tone(member.value) is member

    def test_invalid_value_raises(self):
        with pytest.raises(ValueError):
            Tone("sarcastic")


# ---------------------------------------------------------------------------
# CopyBrief
# ---------------------------------------------------------------------------


class TestCopyBrief:
    def test_valid_brief_constructs(self):
        brief = _make_brief()
        assert brief.product_name == "Acme SaaS"
        assert brief.content_type is ContentType.LANDING_PAGE
        assert brief.tone is Tone.CONVERSATIONAL
        assert brief.is_complete is False
        assert brief.missing_fields == []
        assert brief.competitors == []

    def test_missing_product_name_raises(self):
        data = {k: v for k, v in VALID_BRIEF_DATA.items() if k != "product_name"}
        with pytest.raises(ValidationError) as exc_info:
            CopyBrief(**data)
        assert "product_name" in str(exc_info.value)

    def test_missing_content_type_raises(self):
        data = {k: v for k, v in VALID_BRIEF_DATA.items() if k != "content_type"}
        with pytest.raises(ValidationError):
            CopyBrief(**data)

    def test_invalid_content_type_raises(self):
        with pytest.raises(ValidationError):
            _make_brief(content_type="brochure")

    def test_invalid_tone_raises(self):
        with pytest.raises(ValidationError):
            _make_brief(tone="aggressive")

    def test_optional_fields_default_to_none(self):
        brief = _make_brief()
        assert brief.word_count_target is None
        assert brief.extra_notes is None

    def test_optional_fields_accept_values(self):
        brief = _make_brief(word_count_target=500, extra_notes="Keep it punchy.")
        assert brief.word_count_target == 500
        assert brief.extra_notes == "Keep it punchy."

    def test_competitors_accepts_list(self):
        brief = _make_brief(competitors=["Rival.io", "OtherTool.com"])
        assert len(brief.competitors) == 2

    def test_key_benefits_must_be_list(self):
        with pytest.raises(ValidationError):
            _make_brief(key_benefits="not a list")

    def test_serialises_enum_as_string(self):
        brief = _make_brief()
        payload = brief.model_dump()
        assert payload["content_type"] == "landing_page"
        assert payload["tone"] == "conversational"


# ---------------------------------------------------------------------------
# ResearchPack
# ---------------------------------------------------------------------------


class TestResearchPack:
    def test_valid_pack_constructs(self):
        pack = ResearchPack(
            voice_of_customer=["I just need something that works"],
            pain_points=["Too many manual steps"],
            desires=["Ship faster without burnout"],
            competitor_angles=["We're the affordable option"],
            objections=["Too expensive for our stage"],
            sources=["https://example.com/reviews"],
        )
        assert len(pack.voice_of_customer) == 1

    def test_missing_pain_points_raises(self):
        with pytest.raises(ValidationError):
            ResearchPack(
                voice_of_customer=[],
                desires=[],
                competitor_angles=[],
                objections=[],
                sources=[],
            )


# ---------------------------------------------------------------------------
# CopyBlueprint
# ---------------------------------------------------------------------------


class TestCopyBlueprint:
    def test_valid_blueprint_constructs(self):
        bp = CopyBlueprint(
            chosen_framework=Framework.PAS,
            rationale="The audience already feels the pain; PAS meets them there.",
            big_idea="Stop firefighting. Start shipping.",
            emotional_angle="Relief from chaos",
            target_objection_to_crush="We already use spreadsheets and they work fine.",
            section_plan=[
                {"section": "Hero", "intent": "Hook", "key_message": "Reclaim your Fridays."}
            ],
            cta_strategy="Low-friction 'Start free trial' — no credit card required.",
        )
        assert bp.chosen_framework is Framework.PAS

    def test_invalid_framework_raises(self):
        with pytest.raises(ValidationError):
            CopyBlueprint(
                chosen_framework="xyz",
                rationale="r",
                big_idea="b",
                emotional_angle="e",
                target_objection_to_crush="t",
                section_plan=[],
                cta_strategy="c",
            )


# ---------------------------------------------------------------------------
# BrandVoice
# ---------------------------------------------------------------------------


class TestBrandVoice:
    def test_valid_voice_constructs(self):
        voice = BrandVoice(
            brand_name="Acme",
            personality_traits=["direct", "warm"],
            vocabulary_do=["unlock", "effortless"],
            vocabulary_dont=["synergy", "leverage"],
            reading_level="Grade 8",
            sample_sentences=["We built this so you don't have to think about it."],
        )
        assert voice.tagline is None

    def test_tagline_accepted(self):
        voice = BrandVoice(
            brand_name="Acme",
            personality_traits=["bold"],
            vocabulary_do=["crush it"],
            vocabulary_dont=["paradigm"],
            reading_level="conversational",
            sample_sentences=["Built for winners."],
            tagline="Work less. Win more.",
        )
        assert voice.tagline == "Work less. Win more."

    def test_missing_brand_name_raises(self):
        with pytest.raises(ValidationError):
            BrandVoice(
                personality_traits=[],
                vocabulary_do=[],
                vocabulary_dont=[],
                reading_level="Grade 8",
                sample_sentences=[],
            )


# ---------------------------------------------------------------------------
# Output models
# ---------------------------------------------------------------------------


class TestCopyDraft:
    def test_constructs(self):
        draft = CopyDraft(
            content="Headline copy here.",
            framework_used=Framework.AIDA,
            section_breakdown={"hero": "Headline copy here."},
            version=1,
        )
        assert draft.version == 1


class TestCritiqueResult:
    def test_constructs(self):
        critique = CritiqueResult(
            issues_found=["Passive voice in paragraph 2"],
            banned_words_removed=["synergy"],
            revised_content="Better copy here.",
            critique_notes="Replaced passive constructions and stripped jargon.",
        )
        assert "synergy" in critique.banned_words_removed


class TestCopyOutput:
    def test_constructs(self):
        brief = _make_brief(is_complete=True)
        bp = CopyBlueprint(
            chosen_framework=Framework.BAB,
            rationale="r",
            big_idea="b",
            emotional_angle="e",
            target_objection_to_crush="t",
            section_plan=[],
            cta_strategy="c",
        )
        draft = CopyDraft(
            content="Draft content.",
            framework_used=Framework.BAB,
            section_breakdown={},
            version=1,
        )
        output = CopyOutput(
            final_content="Final copy.",
            brief=brief,
            blueprint=bp,
            versions=[draft],
        )
        assert output.eval_score is None
        assert len(output.versions) == 1


# ---------------------------------------------------------------------------
# CopyRequest
# ---------------------------------------------------------------------------


class TestCopyRequest:
    def test_valid_request_constructs(self):
        req = CopyRequest(
            raw_user_input="Write me a hero section for my SaaS landing page.",
            content_type=ContentType.WEBSITE_HERO,
        )
        assert req.brand_voice_id is None
        assert req.tone is None
        assert req.tenant_id is None

    def test_all_optional_fields_accepted(self):
        req = CopyRequest(
            raw_user_input="Email campaign for our new feature.",
            content_type=ContentType.EMAIL,
            brand_voice_id="voice-abc123",
            tone=Tone.PROFESSIONAL,
            tenant_id="tenant-99",
        )
        assert req.tone is Tone.PROFESSIONAL
        assert req.tenant_id == "tenant-99"

    def test_missing_raw_input_raises(self):
        with pytest.raises(ValidationError):
            CopyRequest(content_type=ContentType.EMAIL)

    def test_missing_content_type_raises(self):
        with pytest.raises(ValidationError):
            CopyRequest(raw_user_input="Write something.")

    def test_invalid_content_type_raises(self):
        with pytest.raises(ValidationError):
            CopyRequest(raw_user_input="hi", content_type="podcast")


# ---------------------------------------------------------------------------
# SectionPlanItem (strategy helper model)
# ---------------------------------------------------------------------------


class TestSectionPlanItem:
    def test_constructs(self):
        item = SectionPlanItem(
            section="Hero",
            intent="Hook the reader immediately",
            key_message="You deserve a tool that thinks ahead.",
        )
        assert item.section == "Hero"

    def test_missing_field_raises(self):
        with pytest.raises(ValidationError):
            SectionPlanItem(section="Hero", intent="Hook")
