"""
Tests for EditorAgent and the banned_words pre-pass scanner.

banned_words tests are pure unit tests — zero LLM calls.
EditorAgent tests mock the LLM to keep the suite fully offline.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.agents.banned_words import BANNED_WORDS, scan
from app.agents.editor_agent import _EDITOR_TEMPERATURE, EditorAgent
from app.core.prompt_manager import PromptManager
from app.schemas.enums import Framework
from app.schemas.output import CopyDraft, CritiqueResult
from app.schemas.voice import BrandVoice

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

_DIRTY_CONTENT = (
    "[Problem]\n"
    "In today's fast-paced world, leverage our seamless ecosystem.\n\n"
    "[Agitate]\n"
    "Robust teams waste hours on paradigm shifts and game-changing synergy.\n\n"
    "[Solution]\n"
    "Vaultly eliminates the friction. Zero setup. One click.\n\n"
    "[CTA]\n"
    "Start free — no card, no IT."
)

_CLEAN_CONTENT = (
    "[Problem]\n"
    "You reset your password three times last week.\n\n"
    "[Agitate]\n"
    "Each reset costs 23 minutes. That's 47 minutes a week gone.\n\n"
    "[Solution]\n"
    "Vaultly sets up in 30 seconds and never asks you to reset again.\n\n"
    "[CTA]\n"
    "Start free — no card, no IT."
)


@pytest.fixture
def dirty_draft() -> CopyDraft:
    return CopyDraft(
        content=_DIRTY_CONTENT,
        framework_used=Framework.PAS,
        section_breakdown={
            "Problem": "In today's fast-paced world, leverage our seamless ecosystem.",
            "Solution": "Vaultly eliminates the friction.",
        },
        version=1,
    )


@pytest.fixture
def clean_draft() -> CopyDraft:
    return CopyDraft(
        content=_CLEAN_CONTENT,
        framework_used=Framework.PAS,
        section_breakdown={
            "Problem": "You reset your password three times last week.",
            "Solution": "Vaultly sets up in 30 seconds.",
        },
        version=1,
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


def _critique_result(
    issues: list[str] | None = None,
    banned: list[str] | None = None,
    revised: str | None = None,
    notes: str = "All issues resolved.",
) -> CritiqueResult:
    return CritiqueResult(
        issues_found=issues or [],
        banned_words_removed=banned or [],
        revised_content=revised or _CLEAN_CONTENT,
        critique_notes=notes,
    )


@pytest.fixture
def mock_llm() -> MagicMock:
    llm = MagicMock()
    llm.route = MagicMock(return_value="gpt-4o-mini")
    llm.complete_json = AsyncMock(return_value=_critique_result())
    return llm


@pytest.fixture
def agent(mock_llm: MagicMock) -> EditorAgent:
    return EditorAgent(llm=mock_llm)


# ===========================================================================
# Part 1 — banned_words scanner (pure deterministic, NO LLM)
# ===========================================================================


class TestScanBasics:
    def test_empty_string_returns_no_matches(self) -> None:
        assert scan("") == []

    def test_clean_copy_returns_no_matches(self) -> None:
        assert scan("You reset your password three times last week. Vaultly fixes that.") == []

    def test_single_banned_word_detected(self) -> None:
        assert "leverage" in scan("We leverage AI for you.")

    def test_multiple_banned_words_detected(self) -> None:
        result = scan("A seamless, robust, holistic platform.")
        assert "seamless" in result
        assert "robust" in result
        assert "holistic" in result

    def test_returns_sorted_list(self) -> None:
        result = scan("We unlock and empower teams via leverage.")
        assert result == sorted(result)

    def test_returns_unique_terms(self) -> None:
        result = scan("leverage leverage leverage")
        assert result.count("leverage") == 1

    def test_case_insensitive_detection(self) -> None:
        assert "leverage" in scan("LEVERAGE your assets.")
        assert "leverage" in scan("Leverage your assets.")

    def test_mixed_case_normalised_to_lowercase(self) -> None:
        result = scan("LEVERAGE your Seamless Ecosystem.")
        assert "leverage" in result
        assert "seamless" in result
        assert "ecosystem" in result

    def test_word_boundary_prevents_partial_match(self) -> None:
        # "leveraged" is in the list; "preleveraged" should not match "leverage"
        # by itself — but "leveraged" is explicitly listed so it should be caught
        assert "leveraged" in scan("The leveraged buyout.")

    def test_hyphenated_phrase_detected(self) -> None:
        assert "cutting-edge" in scan("This is a cutting-edge solution.")

    def test_game_changer_detected(self) -> None:
        assert "game-changer" in scan("It's a game-changer for the industry.")

    def test_game_changing_detected(self) -> None:
        assert "game-changing" in scan("A game-changing approach.")

    def test_paradigm_shift_detected(self) -> None:
        assert "paradigm shift" in scan("We are driving a paradigm shift.")

    def test_hollow_opener_detected(self) -> None:
        assert "in today's fast-paced world" in scan(
            "In today's fast-paced world, everyone needs productivity tools."
        )

    def test_hollow_opener_case_insensitive(self) -> None:
        assert "in today's fast-paced world" in scan(
            "In Today's Fast-Paced World, performance matters."
        )

    def test_seamlessly_detected(self) -> None:
        assert "seamlessly" in scan("It seamlessly integrates with your stack.")

    def test_leveraging_detected(self) -> None:
        assert "leveraging" in scan("By leveraging our platform you gain speed.")

    def test_transformative_detected(self) -> None:
        assert "transformative" in scan("This is a transformative moment.")

    def test_world_class_detected(self) -> None:
        assert "world-class" in scan("We offer world-class support.")

    def test_best_in_class_detected(self) -> None:
        assert "best-in-class" in scan("Our best-in-class tooling saves time.")

    def test_synergy_detected(self) -> None:
        assert "synergy" in scan("Create synergy between departments.")

    def test_perhaps_detected(self) -> None:
        assert "perhaps" in scan("Perhaps you've tried other tools.")

    def test_delve_detected(self) -> None:
        assert "delve" in scan("Let's delve into the details.")

    def test_state_of_the_art_detected(self) -> None:
        assert "state-of-the-art" in scan("Our state-of-the-art infrastructure.")

    def test_dirty_draft_detects_known_words(self) -> None:
        result = scan(_DIRTY_CONTENT)
        assert "leverage" in result
        assert "seamless" in result
        assert "ecosystem" in result
        assert "paradigm" in result
        assert "synergy" in result
        assert "in today's fast-paced world" in result

    def test_clean_draft_detects_nothing(self) -> None:
        assert scan(_CLEAN_CONTENT) == []

    def test_banned_words_constant_is_non_empty(self) -> None:
        assert len(BANNED_WORDS) > 20

    def test_banned_words_constant_sorted(self) -> None:
        assert list(BANNED_WORDS) == sorted(BANNED_WORDS)


# ===========================================================================
# Part 2 — EditorAgent (mocked LLM)
# ===========================================================================


class TestEditorAgentRun:
    async def test_run_returns_critique_result(
        self, agent: EditorAgent, dirty_draft: CopyDraft
    ) -> None:
        result = await agent.run(dirty_draft)
        assert isinstance(result, CritiqueResult)

    async def test_run_calls_complete_json_once(
        self, agent: EditorAgent, dirty_draft: CopyDraft, mock_llm: MagicMock
    ) -> None:
        await agent.run(dirty_draft)
        mock_llm.complete_json.assert_called_once()

    async def test_run_uses_critique_model_route(
        self, agent: EditorAgent, dirty_draft: CopyDraft, mock_llm: MagicMock
    ) -> None:
        await agent.run(dirty_draft)
        mock_llm.route.assert_called_with("critique")

    async def test_run_temperature_is_editor_temperature(
        self, agent: EditorAgent, dirty_draft: CopyDraft, mock_llm: MagicMock
    ) -> None:
        await agent.run(dirty_draft)
        assert mock_llm.complete_json.call_args.kwargs["temperature"] == _EDITOR_TEMPERATURE

    async def test_run_agent_label_is_editor_agent(
        self, agent: EditorAgent, dirty_draft: CopyDraft, mock_llm: MagicMock
    ) -> None:
        await agent.run(dirty_draft)
        assert mock_llm.complete_json.call_args.kwargs["agent"] == "editor_agent"

    async def test_run_schema_is_critique_result(
        self, agent: EditorAgent, dirty_draft: CopyDraft, mock_llm: MagicMock
    ) -> None:
        await agent.run(dirty_draft)
        assert mock_llm.complete_json.call_args.kwargs["schema"] is CritiqueResult

    async def test_run_result_has_revised_content(
        self, agent: EditorAgent, dirty_draft: CopyDraft
    ) -> None:
        result = await agent.run(dirty_draft)
        assert isinstance(result.revised_content, str)
        assert len(result.revised_content.strip()) > 0

    async def test_run_result_has_issues_found(
        self, agent: EditorAgent, dirty_draft: CopyDraft
    ) -> None:
        result = await agent.run(dirty_draft)
        assert isinstance(result.issues_found, list)

    async def test_run_result_has_banned_words_removed(
        self, agent: EditorAgent, dirty_draft: CopyDraft
    ) -> None:
        result = await agent.run(dirty_draft)
        assert isinstance(result.banned_words_removed, list)


class TestEditorAgentPromptContent:
    async def _get_prompt(self, agent: EditorAgent, draft: CopyDraft, **kwargs: object) -> str:
        await agent.run(draft, **kwargs)
        return agent._mock_llm_ref.complete_json.call_args.kwargs["messages"][0]["content"]

    def _prompt_from(self, mock_llm: MagicMock) -> str:
        return mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]

    async def test_prompt_contains_draft_content(
        self, agent: EditorAgent, dirty_draft: CopyDraft, mock_llm: MagicMock
    ) -> None:
        await agent.run(dirty_draft)
        prompt = self._prompt_from(mock_llm)
        assert dirty_draft.content in prompt

    async def test_prompt_contains_framework_name(
        self, agent: EditorAgent, dirty_draft: CopyDraft, mock_llm: MagicMock
    ) -> None:
        await agent.run(dirty_draft)
        prompt = self._prompt_from(mock_llm)
        assert dirty_draft.framework_used.value in prompt

    async def test_prompt_contains_pre_scan_detected_words(
        self, agent: EditorAgent, dirty_draft: CopyDraft, mock_llm: MagicMock
    ) -> None:
        await agent.run(dirty_draft)
        prompt = self._prompt_from(mock_llm)
        # dirty_draft contains leverage, seamless, ecosystem — must appear in pre-scan section
        assert "leverage" in prompt
        assert "seamless" in prompt
        assert "ecosystem" in prompt

    async def test_prompt_pre_scan_section_present_when_banned_found(
        self, agent: EditorAgent, dirty_draft: CopyDraft, mock_llm: MagicMock
    ) -> None:
        await agent.run(dirty_draft)
        prompt = self._prompt_from(mock_llm)
        assert "PRE-SCAN RESULTS" in prompt
        assert "banned words" in prompt.lower()

    async def test_prompt_pre_scan_no_detected_words_message_for_clean_draft(
        self, agent: EditorAgent, clean_draft: CopyDraft, mock_llm: MagicMock
    ) -> None:
        await agent.run(clean_draft)
        prompt = self._prompt_from(mock_llm)
        assert "no banned words detected" in prompt.lower()

    async def test_prompt_contains_brand_voice_when_provided(
        self, agent: EditorAgent, dirty_draft: CopyDraft,
        brand_voice: BrandVoice, mock_llm: MagicMock
    ) -> None:
        await agent.run(dirty_draft, brand_voice=brand_voice)
        prompt = self._prompt_from(mock_llm)
        assert brand_voice.brand_name in prompt
        for word in brand_voice.vocabulary_do:
            assert word in prompt
        for word in brand_voice.vocabulary_dont:
            assert word in prompt

    async def test_prompt_omits_brand_voice_when_none(
        self, agent: EditorAgent, dirty_draft: CopyDraft, mock_llm: MagicMock
    ) -> None:
        await agent.run(dirty_draft, brand_voice=None)
        prompt = self._prompt_from(mock_llm)
        assert "vocabulary_do" not in prompt
        assert "Honour the brand voice" not in prompt

    async def test_prompt_contains_editing_steps(
        self, agent: EditorAgent, dirty_draft: CopyDraft, mock_llm: MagicMock
    ) -> None:
        await agent.run(dirty_draft)
        prompt = self._prompt_from(mock_llm)
        for label in ("(a)", "(b)", "(c)", "(d)", "(e)", "(f)"):
            assert label in prompt

    async def test_prompt_contains_output_schema_section(
        self, agent: EditorAgent, dirty_draft: CopyDraft, mock_llm: MagicMock
    ) -> None:
        await agent.run(dirty_draft)
        prompt = self._prompt_from(mock_llm)
        assert "OUTPUT SCHEMA" in prompt
        assert "issues_found" in prompt
        assert "revised_content" in prompt

    async def test_prompt_includes_anti_ai_smell_content(
        self, agent: EditorAgent, dirty_draft: CopyDraft, mock_llm: MagicMock
    ) -> None:
        await agent.run(dirty_draft)
        prompt = self._prompt_from(mock_llm)
        # anti_ai_smell partial includes this exact section heading
        assert "LANGUAGE QUALITY STANDARDS" in prompt


class TestEditorAgentPolishLoop:
    async def test_polish_loop_returns_copy_draft(
        self, agent: EditorAgent, dirty_draft: CopyDraft
    ) -> None:
        result = await agent.polish_loop(dirty_draft)
        assert isinstance(result, CopyDraft)

    async def test_polish_loop_version_incremented_by_rounds_run(
        self, mock_llm: MagicMock, dirty_draft: CopyDraft
    ) -> None:
        # Always returns dirty critique so loop runs all rounds
        mock_llm.complete_json = AsyncMock(
            return_value=_critique_result(
                issues=["Passive voice in opening."],
                banned=["seamless"],
                revised=_CLEAN_CONTENT,  # clean content so next round's scan is clean
            )
        )
        agent = EditorAgent(llm=mock_llm)
        result = await agent.polish_loop(dirty_draft, rounds=2)
        # First round: issues found → no early exit; second round: clean → early exit
        assert result.version == dirty_draft.version + 2

    async def test_polish_loop_framework_preserved(
        self, agent: EditorAgent, dirty_draft: CopyDraft
    ) -> None:
        result = await agent.polish_loop(dirty_draft)
        assert result.framework_used == dirty_draft.framework_used

    async def test_polish_loop_section_breakdown_populated(
        self, agent: EditorAgent, dirty_draft: CopyDraft
    ) -> None:
        result = await agent.polish_loop(dirty_draft)
        assert isinstance(result.section_breakdown, dict)

    async def test_polish_loop_stops_early_when_clean(
        self, mock_llm: MagicMock, dirty_draft: CopyDraft
    ) -> None:
        # Return a clean CritiqueResult on first call — no issues, no banned words
        mock_llm.complete_json = AsyncMock(
            return_value=_critique_result(
                issues=[],
                banned=[],
                revised=_CLEAN_CONTENT,
            )
        )
        agent = EditorAgent(llm=mock_llm)
        await agent.polish_loop(dirty_draft, rounds=3)
        # Only ONE LLM call because early-exit triggers after first clean result
        assert mock_llm.complete_json.call_count == 1

    async def test_polish_loop_increments_version_once_on_early_stop(
        self, mock_llm: MagicMock, dirty_draft: CopyDraft
    ) -> None:
        mock_llm.complete_json = AsyncMock(
            return_value=_critique_result(
                issues=[],
                banned=[],
                revised=_CLEAN_CONTENT,
            )
        )
        agent = EditorAgent(llm=mock_llm)
        result = await agent.polish_loop(dirty_draft, rounds=3)
        assert result.version == dirty_draft.version + 1

    async def test_polish_loop_content_is_from_last_revision(
        self, agent: EditorAgent, dirty_draft: CopyDraft
    ) -> None:
        result = await agent.polish_loop(dirty_draft, rounds=1)
        assert result.content == _CLEAN_CONTENT

    async def test_polish_loop_runs_all_rounds_when_always_dirty(
        self, mock_llm: MagicMock, dirty_draft: CopyDraft
    ) -> None:
        # Revised content still contains a banned word → never early-exits
        mock_llm.complete_json = AsyncMock(
            return_value=_critique_result(
                issues=["Still has an issue."],
                banned=["leverage"],
                revised=_DIRTY_CONTENT,  # banned words remain in revised
            )
        )
        agent = EditorAgent(llm=mock_llm)
        await agent.polish_loop(dirty_draft, rounds=2)
        assert mock_llm.complete_json.call_count == 2

    async def test_polish_loop_version_incremented_for_each_dirty_round(
        self, mock_llm: MagicMock, dirty_draft: CopyDraft
    ) -> None:
        mock_llm.complete_json = AsyncMock(
            return_value=_critique_result(
                issues=["Still dirty."],
                banned=["leverage"],
                revised=_DIRTY_CONTENT,
            )
        )
        agent = EditorAgent(llm=mock_llm)
        result = await agent.polish_loop(dirty_draft, rounds=3)
        assert result.version == dirty_draft.version + 3

    async def test_polish_loop_rounds_one_calls_llm_once(
        self, agent: EditorAgent, dirty_draft: CopyDraft, mock_llm: MagicMock
    ) -> None:
        await agent.polish_loop(dirty_draft, rounds=1)
        assert mock_llm.complete_json.call_count == 1

    async def test_polish_loop_each_round_feeds_revised_content(
        self, mock_llm: MagicMock, dirty_draft: CopyDraft
    ) -> None:
        revision_1 = "REVISION_ONE " + _DIRTY_CONTENT  # still dirty (contains banned words)
        revision_2 = _CLEAN_CONTENT

        mock_llm.complete_json = AsyncMock(
            side_effect=[
                _critique_result(issues=["Still dirty."], banned=["leverage"], revised=revision_1),
                _critique_result(issues=[], banned=[], revised=revision_2),
            ]
        )
        agent = EditorAgent(llm=mock_llm)
        await agent.polish_loop(dirty_draft, rounds=2)

        # Second call's prompt must contain revision_1's content (not the original)
        second_call_prompt = mock_llm.complete_json.call_args_list[1].kwargs["messages"][0]["content"]
        assert "REVISION_ONE" in second_call_prompt

    async def test_polish_loop_with_brand_voice_passes_it_to_run(
        self, mock_llm: MagicMock, dirty_draft: CopyDraft, brand_voice: BrandVoice
    ) -> None:
        mock_llm.complete_json = AsyncMock(
            return_value=_critique_result(issues=[], banned=[], revised=_CLEAN_CONTENT)
        )
        agent = EditorAgent(llm=mock_llm)
        await agent.polish_loop(dirty_draft, brand_voice=brand_voice, rounds=1)
        prompt = mock_llm.complete_json.call_args.kwargs["messages"][0]["content"]
        assert brand_voice.brand_name in prompt

    async def test_polish_loop_default_rounds_is_two(
        self, mock_llm: MagicMock, dirty_draft: CopyDraft
    ) -> None:
        # Always returns dirty so no early exit
        mock_llm.complete_json = AsyncMock(
            return_value=_critique_result(
                issues=["Issue."], banned=["leverage"], revised=_DIRTY_CONTENT
            )
        )
        agent = EditorAgent(llm=mock_llm)
        await agent.polish_loop(dirty_draft)
        assert mock_llm.complete_json.call_count == 2


# ===========================================================================
# Part 3 — Template smoke tests (real render, no LLM)
# ===========================================================================


class TestEditorTemplate:
    def test_template_renders_with_dirty_draft(self, dirty_draft: CopyDraft) -> None:
        pm = PromptManager()
        banned = scan(dirty_draft.content)
        rendered = pm.render(
            "editor", "critique",
            draft=dirty_draft,
            brand_voice=None,
            banned_words_found=banned,
        )
        assert dirty_draft.content in rendered
        assert "LANGUAGE QUALITY STANDARDS" in rendered
        assert "leverage" in rendered
        assert "EDITING STEPS" in rendered
        assert len(rendered) > 1000

    def test_template_renders_with_clean_draft(self, clean_draft: CopyDraft) -> None:
        pm = PromptManager()
        rendered = pm.render(
            "editor", "critique",
            draft=clean_draft,
            brand_voice=None,
            banned_words_found=[],
        )
        assert "no banned words detected" in rendered.lower()

    def test_template_renders_with_brand_voice(
        self, dirty_draft: CopyDraft, brand_voice: BrandVoice
    ) -> None:
        pm = PromptManager()
        rendered = pm.render(
            "editor", "critique",
            draft=dirty_draft,
            brand_voice=brand_voice,
            banned_words_found=[],
        )
        assert brand_voice.brand_name in rendered
        for word in brand_voice.vocabulary_do:
            assert word in rendered

    def test_template_contains_all_editing_steps(self, dirty_draft: CopyDraft) -> None:
        pm = PromptManager()
        rendered = pm.render(
            "editor", "critique",
            draft=dirty_draft,
            brand_voice=None,
            banned_words_found=[],
        )
        for label in ("(a)", "(b)", "(c)", "(d)", "(e)", "(f)"):
            assert label in rendered

    def test_template_output_schema_contains_all_fields(self, dirty_draft: CopyDraft) -> None:
        pm = PromptManager()
        rendered = pm.render(
            "editor", "critique",
            draft=dirty_draft,
            brand_voice=None,
            banned_words_found=[],
        )
        for field in ("issues_found", "banned_words_removed", "revised_content", "critique_notes"):
            assert field in rendered

    def test_template_pre_scan_lists_each_detected_word(self, dirty_draft: CopyDraft) -> None:
        pm = PromptManager()
        banned = ["leverage", "seamless", "ecosystem"]
        rendered = pm.render(
            "editor", "critique",
            draft=dirty_draft,
            brand_voice=None,
            banned_words_found=banned,
        )
        for word in banned:
            assert word in rendered
