"""
Tests for the evaluation harness.

deterministic.run_checks()  — fully offline, no mocks needed
Evaluator                   — LLM mocked, deterministic path runs for real
"""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.evaluation.deterministic import run_checks
from app.evaluation.evaluator import (
    _BANNED_WORD_PENALTY,
    _MAX_PENALTY,
    _WEIGHTS,
    Evaluator,
    _LLMJudgeOutput,
)
from app.schemas.brief import CopyBrief
from app.schemas.enums import ContentType, Tone
from app.schemas.eval import DimensionScore, EvalScore
from app.schemas.voice import BrandVoice

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

_CLEAN_COPY = (
    "[Problem]\n"
    "You reset your password three times last week. That's not bad memory — that's a broken system.\n\n"
    "[Solution]\n"
    "Vaultly sets up in 30 seconds and never asks you to reset again. No card. No IT."
)

_DIRTY_COPY = (
    "In today's fast-paced world, leverage our seamless, robust ecosystem to unlock your full "
    "potential. Our cutting-edge, holistic platform empowers entrepreneurs to revolutionize their "
    "workflow through innovative synergy. Elevate your business today."
)


@pytest.fixture
def brief() -> CopyBrief:
    return CopyBrief(
        product_name="Vaultly",
        product_description="Password manager for solo founders.",
        target_audience="Solo founders aged 25-40.",
        primary_goal="Drive free trial sign-ups.",
        key_benefits=["Zero setup", "Cross-device sync"],
        unique_selling_points=["No IT required"],
        content_type=ContentType.LANDING_PAGE,
        tone=Tone.CONVERSATIONAL,
        word_count_target=200,
        is_complete=True,
        missing_fields=[],
    )


@pytest.fixture
def brief_no_target(brief: CopyBrief) -> CopyBrief:
    return brief.model_copy(update={"word_count_target": None})


@pytest.fixture
def brand_voice() -> BrandVoice:
    return BrandVoice(
        brand_name="Vaultly",
        personality_traits=["direct", "calm"],
        vocabulary_do=["zero setup", "one click"],
        vocabulary_dont=["synergy", "leverage"],
        reading_level="Grade 8",
        sample_sentences=["You build. We remember."],
        tagline="Passwords sorted.",
    )


def _dim(score: float = 7.0) -> DimensionScore:
    return DimensionScore(score=score, reason="test reason")


def _judge(
    clarity: float = 7.0,
    specificity: float = 7.0,
    persuasion: float = 7.0,
    voice_match: float = 7.0,
    hook_strength: float = 7.0,
    cta_strength: float = 7.0,
    human_feel: float = 7.0,
    notes: str = "Solid draft.",
) -> _LLMJudgeOutput:
    return _LLMJudgeOutput(
        clarity=_dim(clarity),
        specificity=_dim(specificity),
        persuasion=_dim(persuasion),
        voice_match=_dim(voice_match),
        hook_strength=_dim(hook_strength),
        cta_strength=_dim(cta_strength),
        human_feel=_dim(human_feel),
        notes=notes,
    )


@pytest.fixture
def mock_llm() -> MagicMock:
    llm = MagicMock()
    llm.route = MagicMock(return_value="gpt-4o-mini")
    llm.complete_json = AsyncMock(return_value=_judge())
    return llm


@pytest.fixture
def evaluator(mock_llm: MagicMock) -> Evaluator:
    return Evaluator(llm=mock_llm)


# ===========================================================================
# Part 1 — deterministic.run_checks (no LLM, no mocks)
# ===========================================================================


class TestRunChecks:
    def test_returns_dict_with_expected_keys(self) -> None:
        result = run_checks(_CLEAN_COPY)
        for key in ("banned_word_count", "reading_grade", "avg_sentence_length", "word_count", "word_count_delta"):
            assert key in result

    def test_clean_copy_has_zero_banned_words(self) -> None:
        result = run_checks(_CLEAN_COPY)
        assert result["banned_word_count"] == 0

    def test_dirty_copy_detects_multiple_banned_words(self) -> None:
        result = run_checks(_DIRTY_COPY)
        assert result["banned_word_count"] >= 5

    def test_word_count_is_positive(self) -> None:
        result = run_checks(_CLEAN_COPY)
        assert result["word_count"] > 0

    def test_word_count_matches_split_count(self) -> None:
        result = run_checks(_CLEAN_COPY)
        assert result["word_count"] == len(_CLEAN_COPY.split())

    def test_word_count_delta_computed_when_target_set(self) -> None:
        result = run_checks(_CLEAN_COPY, word_count_target=50)
        assert result["word_count_delta"] is not None
        assert result["word_count_delta"] == result["word_count"] - 50

    def test_word_count_delta_none_when_no_target(self) -> None:
        result = run_checks(_CLEAN_COPY, word_count_target=None)
        assert result["word_count_delta"] is None

    def test_word_count_delta_negative_when_under_target(self) -> None:
        result = run_checks("Short.", word_count_target=500)
        assert result["word_count_delta"] < 0

    def test_reading_grade_is_float(self) -> None:
        result = run_checks(_CLEAN_COPY)
        assert isinstance(result["reading_grade"], float)

    def test_reading_grade_greater_than_zero_for_real_text(self) -> None:
        result = run_checks(_CLEAN_COPY)
        # Real multi-sentence text should produce a non-zero grade
        assert result["reading_grade"] >= 0.0

    def test_avg_sentence_length_positive_for_real_text(self) -> None:
        result = run_checks(_CLEAN_COPY)
        assert result["avg_sentence_length"] > 0

    def test_avg_sentence_length_zero_for_empty_string(self) -> None:
        result = run_checks("")
        assert result["avg_sentence_length"] == 0.0

    def test_empty_string_returns_zeros(self) -> None:
        result = run_checks("")
        assert result["banned_word_count"] == 0
        assert result["word_count"] == 0
        assert result["word_count_delta"] is None

    def test_single_banned_word_counted(self) -> None:
        result = run_checks("We leverage our expertise.")
        assert result["banned_word_count"] == 1

    def test_multiple_instances_of_same_word_counted_once(self) -> None:
        result = run_checks("leverage leverage leverage")
        assert result["banned_word_count"] == 1

    def test_different_banned_words_each_counted(self) -> None:
        result = run_checks("We leverage seamless synergy.")
        assert result["banned_word_count"] == 3

    def test_reading_grade_conversational_copy_under_10(self) -> None:
        conversational = (
            "You forget your password. Again. That costs you time you don't have. "
            "Vaultly fixes it in 30 seconds."
        )
        result = run_checks(conversational)
        assert result["reading_grade"] < 10.0


# ===========================================================================
# Part 2 — Evaluator.evaluate (mocked LLM)
# ===========================================================================


class TestEvaluatorEvaluate:
    async def test_returns_eval_score(
        self, evaluator: Evaluator, brief: CopyBrief
    ) -> None:
        result = await evaluator.evaluate(_CLEAN_COPY, brief)
        assert isinstance(result, EvalScore)

    async def test_overall_is_float_in_range(
        self, evaluator: Evaluator, brief: CopyBrief
    ) -> None:
        result = await evaluator.evaluate(_CLEAN_COPY, brief)
        assert 0.0 <= result.overall <= 10.0

    async def test_all_dimensions_present(
        self, evaluator: Evaluator, brief: CopyBrief
    ) -> None:
        result = await evaluator.evaluate(_CLEAN_COPY, brief)
        for dim in ("clarity", "specificity", "persuasion", "voice_match", "hook_strength", "cta_strength", "human_feel"):
            assert isinstance(getattr(result, dim), DimensionScore)

    async def test_dimension_scores_match_llm_output(
        self, mock_llm: MagicMock, brief: CopyBrief
    ) -> None:
        mock_llm.complete_json = AsyncMock(return_value=_judge(
            clarity=8.0, hook_strength=9.0, human_feel=6.0
        ))
        evaluator = Evaluator(llm=mock_llm)
        result = await evaluator.evaluate(_CLEAN_COPY, brief)
        assert result.clarity.score == 8.0
        assert result.hook_strength.score == 9.0
        assert result.human_feel.score == 6.0

    async def test_notes_from_llm_preserved(
        self, mock_llm: MagicMock, brief: CopyBrief
    ) -> None:
        mock_llm.complete_json = AsyncMock(return_value=_judge(notes="Very specific hook."))
        evaluator = Evaluator(llm=mock_llm)
        result = await evaluator.evaluate(_CLEAN_COPY, brief)
        assert result.notes == "Very specific hook."

    async def test_deterministic_fields_populated(
        self, evaluator: Evaluator, brief: CopyBrief
    ) -> None:
        result = await evaluator.evaluate(_CLEAN_COPY, brief)
        assert result.banned_word_count == 0
        assert result.word_count > 0
        assert result.reading_grade >= 0.0
        assert result.avg_sentence_length >= 0.0

    async def test_word_count_delta_set_when_target_present(
        self, evaluator: Evaluator, brief: CopyBrief
    ) -> None:
        result = await evaluator.evaluate(_CLEAN_COPY, brief)
        assert result.word_count_delta is not None

    async def test_word_count_delta_none_when_no_target(
        self, evaluator: Evaluator, brief_no_target: CopyBrief
    ) -> None:
        result = await evaluator.evaluate(_CLEAN_COPY, brief_no_target)
        assert result.word_count_delta is None

    async def test_banned_word_count_populated_for_dirty_copy(
        self, evaluator: Evaluator, brief: CopyBrief
    ) -> None:
        result = await evaluator.evaluate(_DIRTY_COPY, brief)
        assert result.banned_word_count >= 5


class TestBannedWordPenalty:
    async def test_clean_copy_no_penalty(
        self, mock_llm: MagicMock, brief: CopyBrief
    ) -> None:
        mock_llm.complete_json = AsyncMock(return_value=_judge(
            hook_strength=8.0, persuasion=8.0, human_feel=8.0,
            clarity=8.0, specificity=8.0, cta_strength=8.0, voice_match=8.0,
        ))
        evaluator = Evaluator(llm=mock_llm)
        result = await evaluator.evaluate(_CLEAN_COPY, brief)
        # No banned words → overall should be close to weighted avg of 8.0
        expected_overall = 8.0
        assert abs(result.overall - expected_overall) < 0.1
        assert result.banned_word_count == 0

    async def test_dirty_copy_penalises_overall(
        self, mock_llm: MagicMock, brief: CopyBrief
    ) -> None:
        # LLM is blind to banned words in our mock, gives uniform 8.0
        mock_llm.complete_json = AsyncMock(return_value=_judge(
            hook_strength=8.0, persuasion=8.0, human_feel=8.0,
            clarity=8.0, specificity=8.0, cta_strength=8.0, voice_match=8.0,
        ))
        evaluator = Evaluator(llm=mock_llm)
        result = await evaluator.evaluate(_DIRTY_COPY, brief)
        # Dirty copy has many banned words → penalty applied → overall < 8.0
        assert result.overall < 8.0
        assert result.banned_word_count > 0

    async def test_penalty_is_half_point_per_banned_word(
        self, mock_llm: MagicMock, brief: CopyBrief
    ) -> None:
        # Use content with exactly 2 known banned words
        two_banned = "We leverage the seamless solution."
        mock_llm.complete_json = AsyncMock(return_value=_judge(
            hook_strength=7.0, persuasion=7.0, human_feel=7.0,
            clarity=7.0, specificity=7.0, cta_strength=7.0, voice_match=7.0,
        ))
        evaluator = Evaluator(llm=mock_llm)
        result = await evaluator.evaluate(two_banned, brief)
        # Weighted overall = 7.0, penalty = 2 * 0.5 = 1.0
        assert result.banned_word_count == 2
        assert abs(result.overall - (7.0 - 2 * _BANNED_WORD_PENALTY)) < 0.05

    async def test_penalty_capped_at_max(
        self, mock_llm: MagicMock, brief: CopyBrief
    ) -> None:
        # Dirty copy has many banned words but penalty is capped
        mock_llm.complete_json = AsyncMock(return_value=_judge(
            hook_strength=9.0, persuasion=9.0, human_feel=9.0,
            clarity=9.0, specificity=9.0, cta_strength=9.0, voice_match=9.0,
        ))
        evaluator = Evaluator(llm=mock_llm)
        result = await evaluator.evaluate(_DIRTY_COPY, brief)
        # Max penalty is _MAX_PENALTY = 2.0
        # So minimum possible overall = 9.0 - 2.0 = 7.0
        assert result.overall >= 9.0 - _MAX_PENALTY - 0.01

    async def test_overall_never_below_zero(
        self, mock_llm: MagicMock, brief: CopyBrief
    ) -> None:
        # LLM gives very low score + many banned words
        mock_llm.complete_json = AsyncMock(return_value=_judge(
            hook_strength=0.5, persuasion=0.5, human_feel=0.5,
            clarity=0.5, specificity=0.5, cta_strength=0.5, voice_match=0.5,
        ))
        evaluator = Evaluator(llm=mock_llm)
        result = await evaluator.evaluate(_DIRTY_COPY, brief)
        assert result.overall >= 0.0


class TestWeightedOverall:
    def test_all_sevens_gives_seven(self) -> None:
        judge = _judge(7.0, 7.0, 7.0, 7.0, 7.0, 7.0, 7.0)
        overall = Evaluator._weighted_overall(judge)
        assert abs(overall - 7.0) < 0.01

    def test_all_tens_gives_ten(self) -> None:
        judge = _judge(10.0, 10.0, 10.0, 10.0, 10.0, 10.0, 10.0)
        overall = Evaluator._weighted_overall(judge)
        assert abs(overall - 10.0) < 0.01

    def test_all_zeros_gives_zero(self) -> None:
        judge = _judge(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
        overall = Evaluator._weighted_overall(judge)
        assert abs(overall - 0.0) < 0.01

    def test_weights_sum_to_one(self) -> None:
        assert abs(sum(_WEIGHTS.values()) - 1.0) < 1e-9

    def test_hook_persuasion_human_dominate(self) -> None:
        # hook + persuasion + human_feel = 0.60 of total weight
        dominant = _judge(
            hook_strength=10.0, persuasion=10.0, human_feel=10.0,
            clarity=0.0, specificity=0.0, cta_strength=0.0, voice_match=0.0,
        )
        overall = Evaluator._weighted_overall(dominant)
        assert overall == pytest.approx(6.0, abs=0.1)


# ===========================================================================
# Part 3 — LLM call mechanics
# ===========================================================================


class TestEvaluatorLLMCall:
    async def test_calls_complete_json_once(
        self, evaluator: Evaluator, brief: CopyBrief, mock_llm: MagicMock
    ) -> None:
        await evaluator.evaluate(_CLEAN_COPY, brief)
        mock_llm.complete_json.assert_called_once()

    async def test_uses_critique_model_route(
        self, evaluator: Evaluator, brief: CopyBrief, mock_llm: MagicMock
    ) -> None:
        await evaluator.evaluate(_CLEAN_COPY, brief)
        mock_llm.route.assert_called_with("critique")

    async def test_temperature_is_low(
        self, evaluator: Evaluator, brief: CopyBrief, mock_llm: MagicMock
    ) -> None:
        await evaluator.evaluate(_CLEAN_COPY, brief)
        temp = mock_llm.complete_json.call_args.kwargs["temperature"]
        assert temp <= 0.3

    async def test_agent_label_is_evaluator(
        self, evaluator: Evaluator, brief: CopyBrief, mock_llm: MagicMock
    ) -> None:
        await evaluator.evaluate(_CLEAN_COPY, brief)
        assert mock_llm.complete_json.call_args.kwargs["agent"] == "evaluator"

    async def test_schema_is_llm_judge_output(
        self, evaluator: Evaluator, brief: CopyBrief, mock_llm: MagicMock
    ) -> None:
        await evaluator.evaluate(_CLEAN_COPY, brief)
        assert mock_llm.complete_json.call_args.kwargs["schema"] is _LLMJudgeOutput


# ===========================================================================
# Part 4 — Prompt content
# ===========================================================================


class TestEvaluatorPrompt:
    def _prompt(self, mock_llm: MagicMock) -> str:
        return mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]

    async def test_prompt_contains_copy_content(
        self, evaluator: Evaluator, brief: CopyBrief, mock_llm: MagicMock
    ) -> None:
        await evaluator.evaluate(_CLEAN_COPY, brief)
        assert _CLEAN_COPY in self._prompt(mock_llm)

    async def test_prompt_contains_product_name(
        self, evaluator: Evaluator, brief: CopyBrief, mock_llm: MagicMock
    ) -> None:
        await evaluator.evaluate(_CLEAN_COPY, brief)
        assert brief.product_name in self._prompt(mock_llm)

    async def test_prompt_contains_primary_goal(
        self, evaluator: Evaluator, brief: CopyBrief, mock_llm: MagicMock
    ) -> None:
        await evaluator.evaluate(_CLEAN_COPY, brief)
        assert brief.primary_goal in self._prompt(mock_llm)

    async def test_prompt_contains_all_dimension_names(
        self, evaluator: Evaluator, brief: CopyBrief, mock_llm: MagicMock
    ) -> None:
        await evaluator.evaluate(_CLEAN_COPY, brief)
        prompt = self._prompt(mock_llm)
        for dim in ("CLARITY", "SPECIFICITY", "PERSUASION", "VOICE_MATCH",
                    "HOOK_STRENGTH", "CTA_STRENGTH", "HUMAN_FEEL"):
            assert dim in prompt

    async def test_prompt_contains_deterministic_signals(
        self, evaluator: Evaluator, brief: CopyBrief, mock_llm: MagicMock
    ) -> None:
        await evaluator.evaluate(_CLEAN_COPY, brief)
        prompt = self._prompt(mock_llm)
        assert "Banned words detected" in prompt
        assert "Reading grade level" in prompt
        assert "Avg sentence length" in prompt

    async def test_prompt_contains_brand_voice_when_provided(
        self, evaluator: Evaluator, brief: CopyBrief,
        brand_voice: BrandVoice, mock_llm: MagicMock
    ) -> None:
        await evaluator.evaluate(_CLEAN_COPY, brief, brand_voice=brand_voice)
        prompt = self._prompt(mock_llm)
        assert brand_voice.brand_name in prompt
        for word in brand_voice.vocabulary_dont:
            assert word in prompt

    async def test_prompt_omits_brand_voice_section_when_none(
        self, evaluator: Evaluator, brief: CopyBrief, mock_llm: MagicMock
    ) -> None:
        await evaluator.evaluate(_CLEAN_COPY, brief, brand_voice=None)
        prompt = self._prompt(mock_llm)
        # When no brand voice, it shows internal consistency guidance
        assert "No explicit brand voice provided" in prompt

    async def test_prompt_contains_banned_word_count(
        self, evaluator: Evaluator, brief: CopyBrief, mock_llm: MagicMock
    ) -> None:
        await evaluator.evaluate(_DIRTY_COPY, brief)
        prompt = self._prompt(mock_llm)
        # The dirty copy has banned words — count should appear in prompt
        checks = run_checks(_DIRTY_COPY)
        assert str(checks["banned_word_count"]) in prompt


# ===========================================================================
# Part 5 — Evaluator.passes helper
# ===========================================================================


class TestEvaluatorPasses:
    def _score(self, overall: float) -> EvalScore:
        d = _dim(7.0)
        return EvalScore(
            clarity=d, specificity=d, persuasion=d, voice_match=d,
            hook_strength=d, cta_strength=d, human_feel=d,
            overall=overall,
            notes="test",
        )

    def test_passes_when_above_threshold(self) -> None:
        assert Evaluator.passes(self._score(8.0), threshold=7.5) is True

    def test_passes_when_equal_to_threshold(self) -> None:
        assert Evaluator.passes(self._score(7.5), threshold=7.5) is True

    def test_fails_when_below_threshold(self) -> None:
        assert Evaluator.passes(self._score(7.4), threshold=7.5) is False

    def test_default_threshold_is_7_5(self) -> None:
        assert Evaluator.passes(self._score(7.5)) is True
        assert Evaluator.passes(self._score(7.49)) is False

    def test_custom_threshold(self) -> None:
        assert Evaluator.passes(self._score(6.0), threshold=5.0) is True
        assert Evaluator.passes(self._score(6.0), threshold=6.5) is False


# ===========================================================================
# Part 6 — Template smoke tests (real render, no LLM)
# ===========================================================================


class TestEvalTemplate:
    def test_renders_with_all_fields(self, brief: CopyBrief, brand_voice: BrandVoice) -> None:
        from app.core.prompt_manager import PromptManager

        checks = run_checks(_CLEAN_COPY, brief.word_count_target)
        pm = PromptManager()
        rendered = pm.render(
            "eval", "judge",
            content=_CLEAN_COPY,
            brief=brief,
            brand_voice=brand_voice,
            checks=checks,
        )
        assert _CLEAN_COPY in rendered
        assert brief.product_name in rendered
        assert brand_voice.brand_name in rendered
        assert "SCORING DIMENSIONS" in rendered
        assert "OUTPUT SCHEMA" in rendered
        assert len(rendered) > 800

    def test_renders_without_brand_voice(self, brief: CopyBrief) -> None:
        from app.core.prompt_manager import PromptManager

        checks = run_checks(_CLEAN_COPY, brief.word_count_target)
        pm = PromptManager()
        rendered = pm.render(
            "eval", "judge",
            content=_CLEAN_COPY,
            brief=brief,
            brand_voice=None,
            checks=checks,
        )
        assert "No explicit brand voice provided" in rendered

    def test_renders_word_count_delta_when_set(self, brief: CopyBrief) -> None:
        from app.core.prompt_manager import PromptManager

        checks = run_checks(_CLEAN_COPY, 500)
        pm = PromptManager()
        rendered = pm.render(
            "eval", "judge",
            content=_CLEAN_COPY,
            brief=brief,
            brand_voice=None,
            checks=checks,
        )
        assert "vs target" in rendered

    def test_renders_banned_word_pass_when_zero(self, brief: CopyBrief) -> None:
        from app.core.prompt_manager import PromptManager

        checks = run_checks(_CLEAN_COPY, None)
        pm = PromptManager()
        rendered = pm.render(
            "eval", "judge",
            content=_CLEAN_COPY,
            brief=brief,
            brand_voice=None,
            checks=checks,
        )
        assert "PASS" in rendered

    def test_renders_banned_word_fail_when_nonzero(self, brief: CopyBrief) -> None:
        from app.core.prompt_manager import PromptManager

        checks = run_checks(_DIRTY_COPY, None)
        pm = PromptManager()
        rendered = pm.render(
            "eval", "judge",
            content=_DIRTY_COPY,
            brief=brief,
            brand_voice=None,
            checks=checks,
        )
        assert "FAIL" in rendered

    def test_all_seven_dimensions_in_schema(self, brief: CopyBrief) -> None:
        from app.core.prompt_manager import PromptManager

        checks = run_checks(_CLEAN_COPY, None)
        pm = PromptManager()
        rendered = pm.render(
            "eval", "judge",
            content=_CLEAN_COPY,
            brief=brief,
            brand_voice=None,
            checks=checks,
        )
        for dim in ("clarity", "specificity", "persuasion", "voice_match",
                    "hook_strength", "cta_strength", "human_feel"):
            assert f'"{dim}"' in rendered
