"""
CopyPipeline — end-to-end orchestrator for the CopyForge agent chain.

Stage order:
  1. brief     BriefAgent.run(request)           → CopyBrief
  2. clarify   BriefAgent.clarifying_questions() → list[str]   [only if incomplete]
  3. research  ResearchAgent.run(brief)          → ResearchPack [skippable]
  4. strategy  StrategistAgent.run(brief, res)  → CopyBlueprint
  5. write     WriterAgent.run(brief, bp, voice) → CopyDraft
  6. edit      EditorAgent.polish_loop(…)        → CopyDraft

Every stage is wrapped in structured logging and a try/except that re-raises
unexpected failures as PipelineStageError so callers always know where things
broke.  An incomplete brief raises IncompleteBriefError before any expensive
stage runs.
"""

from __future__ import annotations

import time
import uuid
from typing import Any

from app.agents.brief_agent import BriefAgent
from app.agents.editor_agent import EditorAgent
from app.agents.research_agent import ResearchAgent
from app.agents.strategist_agent import StrategistAgent
from app.agents.writer import parse_sections
from app.agents.writer_agent import WriterAgent
from app.core.llm_client import LLMClient
from app.evaluation.evaluator import Evaluator
from app.logging_conf import get_logger
from app.schemas.brief import CopyBrief
from app.schemas.eval import EvalScore
from app.schemas.output import CopyDraft, CopyOutput
from app.schemas.request import CopyRequest
from app.schemas.research import ResearchPack
from app.schemas.voice import BrandVoice

# ---------------------------------------------------------------------------
# Typed exceptions
# ---------------------------------------------------------------------------


class IncompleteBriefError(Exception):
    """
    Raised when the BriefAgent marks the brief as incomplete.

    The pipeline stops immediately — no expensive LLM stages run — and returns
    control to the caller with the list of questions the user must answer.

    Attributes
    ----------
    brief:
        The partial CopyBrief as extracted so far.  Useful for displaying
        already-captured information alongside the clarifying questions.
    questions:
        Ordered list of questions the user must answer before the pipeline
        can proceed.
    """

    def __init__(self, brief: CopyBrief, questions: list[str]) -> None:
        self.brief = brief
        self.questions = questions
        super().__init__(
            f"Brief is incomplete — {len(questions)} clarifying question(s) needed."
        )


class PipelineStageError(Exception):
    """
    Raised when an unexpected exception escapes a named pipeline stage.

    Wraps the original error as ``__cause__`` so the full traceback is always
    available.  The ``stage`` attribute lets callers branch on which agent
    failed without parsing the message string.

    Attributes
    ----------
    stage:
        Pipeline stage name, e.g. ``'research'``, ``'write'``.
    original:
        The exception that caused the failure.
    """

    def __init__(self, stage: str, original: BaseException) -> None:
        self.stage = stage
        self.original = original
        super().__init__(f"Pipeline failed at stage '{stage}': {original!r}")


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------


def _empty_research() -> ResearchPack:
    """Minimal ResearchPack used when ``skip_research=True``."""
    return ResearchPack(
        voice_of_customer=[],
        pain_points=[],
        desires=[],
        competitor_angles=[],
        objections=[],
        sources=[],
    )


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------


class CopyPipeline:
    """
    Dependency-injected pipeline that wires all CopyForge agents into a single
    ``run()`` call.

    Inject concrete agent instances for production use, or mock agents for
    testing — the pipeline is agnostic to which implementation it receives.

    Parameters
    ----------
    brief_agent:
        Extracts a structured CopyBrief and generates clarifying questions.
    research_agent:
        Runs web searches and synthesises a ResearchPack.
    strategist_agent:
        Chooses a copywriting framework and produces a CopyBlueprint.
    writer_agent:
        Writes the first draft of copy from the brief and blueprint.
    editor_agent:
        Runs one or more critique-and-rewrite passes to polish the draft.
    """

    def __init__(
        self,
        brief_agent: BriefAgent,
        research_agent: ResearchAgent,
        strategist_agent: StrategistAgent,
        writer_agent: WriterAgent,
        editor_agent: EditorAgent,
        evaluator: Evaluator | None = None,
        llm_client: LLMClient | None = None,
    ) -> None:
        self._brief = brief_agent
        self._research = research_agent
        self._strategist = strategist_agent
        self._writer = writer_agent
        self._editor = editor_agent
        self._evaluator = evaluator
        self._llm_client = llm_client
        self._log = get_logger(__name__)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run(
        self,
        request: CopyRequest,
        *,
        brand_voice: BrandVoice | None = None,
        polish_rounds: int = 2,
        skip_research: bool = False,
        eval_threshold: float = 7.5,
        eval_budget: int = 1,
    ) -> CopyOutput:
        """
        Execute the full agent pipeline and return a ``CopyOutput``.

        Parameters
        ----------
        request:
            The raw copy request from the user.
        brand_voice:
            Optional brand-voice profile injected into the writer and editor.
        polish_rounds:
            Number of edit/polish iterations the EditorAgent performs.
            Passed directly to ``EditorAgent.polish_loop``.
        skip_research:
            When ``True`` the research stage is bypassed and the strategist
            receives an empty ``ResearchPack``.  Useful for fast iteration or
            when the caller already has external research data.
        eval_threshold:
            Minimum ``overall`` score required to pass evaluation.  When the
            polished copy scores below this and ``eval_budget > 0``, one
            targeted remediation pass is performed before returning.
        eval_budget:
            How many remediation passes to attempt if the copy scores below
            *eval_threshold*.  Set to 0 to skip evaluation entirely even
            when an ``Evaluator`` is wired in.

        Raises
        ------
        IncompleteBriefError
            When the BriefAgent marks the brief as incomplete.  Callers should
            surface ``error.questions`` to the user and resubmit the request.
        PipelineStageError
            When any stage raises an unexpected exception.  ``error.stage``
            identifies the failing stage; ``error.__cause__`` carries the
            original traceback.
        """
        request_id = str(uuid.uuid4())
        log = self._log.bind(request_id=request_id)
        timings: dict[str, float] = {}
        t_pipeline = time.perf_counter()

        log.info(
            "pipeline_start",
            content_type=request.content_type.value,
            skip_research=skip_research,
            polish_rounds=polish_rounds,
        )

        # ------------------------------------------------------------------
        # Stage 1 — Brief extraction
        # ------------------------------------------------------------------
        brief: CopyBrief = await self._stage(
            "brief", log, timings, self._brief.run(request)
        )

        # ------------------------------------------------------------------
        # Stage 2 — Completeness gate
        # ------------------------------------------------------------------
        if not brief.is_complete:
            questions: list[str] = await self._stage(
                "clarify", log, timings, self._brief.clarifying_questions(brief)
            )
            log.info(
                "pipeline_needs_clarification",
                question_count=len(questions),
                missing_fields=brief.missing_fields,
            )
            raise IncompleteBriefError(brief=brief, questions=questions)

        # ------------------------------------------------------------------
        # Stage 3 — Research (skippable)
        # ------------------------------------------------------------------
        if skip_research:
            research = _empty_research()
            log.info("research_skipped")
        else:
            research: ResearchPack = await self._stage(
                "research", log, timings, self._research.run(brief)
            )

        # ------------------------------------------------------------------
        # Stage 4 — Strategy
        # ------------------------------------------------------------------
        blueprint = await self._stage(
            "strategy", log, timings, self._strategist.run(brief, research)
        )

        # ------------------------------------------------------------------
        # Stage 5 — Write
        # ------------------------------------------------------------------
        draft: CopyDraft = await self._stage(
            "write",
            log,
            timings,
            self._writer.run(brief, blueprint, brand_voice),
        )

        # ------------------------------------------------------------------
        # Stage 6 — Edit / polish
        # ------------------------------------------------------------------
        polished: CopyDraft = await self._stage(
            "edit",
            log,
            timings,
            self._editor.polish_loop(draft, brand_voice, polish_rounds),
        )

        # ------------------------------------------------------------------
        # Stage 7 — Evaluate + optional remediation
        # ------------------------------------------------------------------
        eval_score: EvalScore | None = None
        versions: list[CopyDraft] = [draft, polished]

        if self._evaluator is not None and eval_budget > 0:
            eval_score = await self._stage(
                "evaluate",
                log,
                timings,
                self._evaluator.evaluate(polished.content, brief, brand_voice),
            )
            log.info(
                "eval_score",
                overall=eval_score.overall,
                passes=Evaluator.passes(eval_score, eval_threshold),
                banned_word_count=eval_score.banned_word_count,
            )

            if not Evaluator.passes(eval_score, eval_threshold):
                log.info(
                    "remediation_triggered",
                    overall=eval_score.overall,
                    threshold=eval_threshold,
                )
                remediation = await self._stage(
                    "remediate",
                    log,
                    timings,
                    self._editor.run(polished, brand_voice, eval_notes=eval_score.notes),
                )
                polished = CopyDraft(
                    content=remediation.revised_content,
                    framework_used=polished.framework_used,
                    section_breakdown=parse_sections(remediation.revised_content),
                    version=polished.version + 1,
                )
                versions.append(polished)

                # Re-evaluate after remediation
                eval_score = await self._stage(
                    "re_evaluate",
                    log,
                    timings,
                    self._evaluator.evaluate(polished.content, brief, brand_voice),
                )
                log.info(
                    "re_eval_score",
                    overall=eval_score.overall,
                    passes=Evaluator.passes(eval_score, eval_threshold),
                )

        # ------------------------------------------------------------------
        # Completion summary
        # ------------------------------------------------------------------
        total_ms = (time.perf_counter() - t_pipeline) * 1000
        total_cost = self._llm_client.total_cost_usd if self._llm_client else None
        log.info(
            "pipeline_complete",
            total_latency_ms=round(total_ms, 1),
            stage_latencies={k: round(v, 1) for k, v in timings.items()},
            polish_rounds=polish_rounds,
            skip_research=skip_research,
            final_version=polished.version,
            eval_overall=eval_score.overall if eval_score else None,
            total_cost_usd=round(total_cost, 6) if total_cost is not None else None,
        )

        return CopyOutput(
            final_content=polished.content,
            brief=brief,
            blueprint=blueprint,
            eval_score=eval_score,
            versions=versions,
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    async def _stage(
        self,
        stage: str,
        log: Any,
        timings: dict[str, float],
        coro: Any,
    ) -> Any:
        """
        Await *coro* under a structured log envelope and error wrapper.

        Logs ``stage_start`` before awaiting, then either ``stage_complete``
        (with latency) on success or ``stage_failed`` (with latency + error)
        before re-raising as ``PipelineStageError``.

        Timing is recorded into *timings* in both the success and failure paths
        so the pipeline_complete event always has a full latency breakdown.
        """
        log.info("stage_start", stage=stage)
        t0 = time.perf_counter()
        try:
            result = await coro
        except Exception as exc:
            ms = (time.perf_counter() - t0) * 1000
            timings[stage] = ms
            log.error(
                "stage_failed",
                stage=stage,
                latency_ms=round(ms, 1),
                error=repr(exc),
                exc_info=True,
            )
            raise PipelineStageError(stage, exc) from exc
        else:
            ms = (time.perf_counter() - t0) * 1000
            timings[stage] = ms
            log.info("stage_complete", stage=stage, latency_ms=round(ms, 1))
            return result
