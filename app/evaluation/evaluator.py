"""
Evaluator — combines deterministic checks with an LLM-as-judge pass.

The overall score is computed deterministically from the seven dimension scores
using fixed weights, then penalised for each banned word found.  This keeps the
scoring reproducible across LLM versions and prevents the model from gaming its
own overall.

Weights
-------
  hook_strength  0.20   (if the hook fails, nothing else matters)
  persuasion     0.20
  human_feel     0.20   (key differentiator for AI-generated copy)
  clarity        0.15
  specificity    0.15
  cta_strength   0.05
  voice_match    0.05
                 ────
                 1.00

Banned-word penalty
-------------------
  0.5 points per unique banned word, capped at 2.0 points.
  Applied to the weighted overall after the LLM scoring.
"""
from __future__ import annotations

from pydantic import BaseModel

from app.core.llm_client import LLMClient
from app.core.prompt_manager import PromptManager
from app.evaluation.deterministic import run_checks
from app.schemas.brief import CopyBrief
from app.schemas.eval import DimensionScore, EvalScore
from app.schemas.voice import BrandVoice

_EVAL_TEMPERATURE: float = 0.2  # low — we want consistent, calibrated scores

_WEIGHTS: dict[str, float] = {
    "hook_strength": 0.20,
    "persuasion": 0.20,
    "human_feel": 0.20,
    "clarity": 0.15,
    "specificity": 0.15,
    "cta_strength": 0.05,
    "voice_match": 0.05,
}

_BANNED_WORD_PENALTY: float = 0.5
_MAX_PENALTY: float = 2.0


# ---------------------------------------------------------------------------
# Internal LLM output schema (7 dimensions + notes — no overall)
# ---------------------------------------------------------------------------


class _LLMJudgeOutput(BaseModel):
    """Schema the LLM must produce.  Overall is computed in Python, not by the LLM."""

    clarity: DimensionScore
    specificity: DimensionScore
    persuasion: DimensionScore
    voice_match: DimensionScore
    hook_strength: DimensionScore
    cta_strength: DimensionScore
    human_feel: DimensionScore
    notes: str


# ---------------------------------------------------------------------------
# Evaluator
# ---------------------------------------------------------------------------


class Evaluator:
    """
    Two-stage copy evaluator: deterministic checks + LLM judge.

    Usage
    -----
    ::

        evaluator = Evaluator(llm=llm_client)
        score = await evaluator.evaluate(content, brief, brand_voice)
        if not Evaluator.passes(score):
            # trigger a remediation pass
    """

    def __init__(
        self,
        llm: LLMClient,
        pm: PromptManager | None = None,
    ) -> None:
        self._llm = llm
        self._pm = pm or PromptManager()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def evaluate(
        self,
        content: str,
        brief: CopyBrief,
        brand_voice: BrandVoice | None = None,
    ) -> EvalScore:
        """
        Evaluate *content* and return a structured ``EvalScore``.

        Steps:
          1. Run deterministic checks (banned words, reading grade, sentence
             length, word count).
          2. Render the LLM-judge prompt, injecting the deterministic signals
             so the model has objective data to anchor its subjective scores.
          3. Call the LLM at temperature 0.2 for consistent, calibrated scoring.
          4. Compute the weighted overall from the seven dimension scores.
          5. Apply a deterministic banned-word penalty to the overall.
          6. Return a merged ``EvalScore`` with all deterministic fields populated.
        """
        checks = run_checks(content, brief.word_count_target)

        prompt = self._pm.render(
            "eval",
            "judge",
            content=content,
            brief=brief,
            brand_voice=brand_voice,
            checks=checks,
        )

        judge: _LLMJudgeOutput = await self._llm.complete_json(
            messages=[{"role": "user", "content": prompt}],
            schema=_LLMJudgeOutput,
            model=self._llm.route("critique"),
            temperature=_EVAL_TEMPERATURE,
            agent="evaluator",
        )

        overall = self._weighted_overall(judge)
        penalty = min(checks["banned_word_count"] * _BANNED_WORD_PENALTY, _MAX_PENALTY)
        penalised = round(max(0.0, overall - penalty), 2)

        return EvalScore(
            clarity=judge.clarity,
            specificity=judge.specificity,
            persuasion=judge.persuasion,
            voice_match=judge.voice_match,
            hook_strength=judge.hook_strength,
            cta_strength=judge.cta_strength,
            human_feel=judge.human_feel,
            overall=penalised,
            notes=judge.notes,
            banned_word_count=checks["banned_word_count"],
            reading_grade=checks["reading_grade"],
            avg_sentence_length=checks["avg_sentence_length"],
            word_count=checks["word_count"],
            word_count_delta=checks["word_count_delta"],
        )

    @staticmethod
    def passes(score: EvalScore, threshold: float = 7.5) -> bool:
        """Return ``True`` when ``score.overall`` meets or exceeds *threshold*."""
        return score.overall >= threshold

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _weighted_overall(judge: _LLMJudgeOutput) -> float:
        total = sum(
            getattr(judge, dim).score * weight
            for dim, weight in _WEIGHTS.items()
        )
        return round(total, 2)
