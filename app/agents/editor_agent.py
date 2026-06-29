from __future__ import annotations

from app.agents.banned_words import scan as scan_banned
from app.agents.writer import parse_sections
from app.core.llm_client import LLMClient
from app.core.prompt_manager import PromptManager
from app.schemas.output import CopyDraft, CritiqueResult
from app.schemas.voice import BrandVoice

_EDITOR_TEMPERATURE: float = 0.4


class EditorAgent:
    """
    Two-stage editor that combines a deterministic banned-word pre-pass with an
    LLM critique-and-rewrite step.

    Stage 1 (deterministic):
        ``scan_banned()`` scans the draft for the canonical banned-word list.
        Results are injected into the prompt so the LLM knows exactly what to fix.

    Stage 2 (LLM):
        The critique prompt instructs the model to act as a brutal senior line-
        editor, fix the flagged words, strengthen verbs, cut hedging, flag
        unverifiable claims, and return a fully revised copy.

    ``polish_loop`` runs ``run()`` up to *rounds* times, stopping early the
    moment a revision comes back clean (no LLM-reported issues, no banned words
    in the revised text).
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

    async def run(
        self,
        draft: CopyDraft,
        brand_voice: BrandVoice | None = None,
        eval_notes: str | None = None,
    ) -> CritiqueResult:
        """
        Run one critique-and-rewrite pass on *draft*.

        1. Deterministic pre-scan for banned words.
        2. Render the editor/critique template with scan results injected.
        3. Call the LLM at temperature 0.4 (precision editing).
        4. Return the structured CritiqueResult.

        Parameters
        ----------
        eval_notes:
            Optional evaluation notes from a prior ``Evaluator.evaluate()`` call.
            When provided, they are injected into the prompt so the editor targets
            the exact dimensions the evaluator flagged as weakest.
        """
        banned_words_found = scan_banned(draft.content)

        prompt = self._pm.render(
            "editor",
            "critique",
            draft=draft,
            brand_voice=brand_voice,
            banned_words_found=banned_words_found,
            eval_notes=eval_notes,
        )

        return await self._llm.complete_json(
            messages=[{"role": "user", "content": prompt}],
            schema=CritiqueResult,
            model=self._llm.route("critique"),
            temperature=_EDITOR_TEMPERATURE,
            agent="editor_agent",
        )

    async def polish_loop(
        self,
        draft: CopyDraft,
        brand_voice: BrandVoice | None = None,
        rounds: int = 2,
    ) -> CopyDraft:
        """
        Repeatedly critique and revise *draft* for up to *rounds* iterations.

        Early-exit condition: the LLM reported no issues AND the deterministic
        scan finds no banned words in the revised text.  In that case the loop
        returns immediately without consuming any remaining rounds.

        Each completed round bumps the draft version by 1 so callers can track
        how many editing passes were applied.
        """
        current = draft
        for _ in range(rounds):
            result = await self.run(current, brand_voice)
            next_draft = CopyDraft(
                content=result.revised_content,
                framework_used=current.framework_used,
                section_breakdown=parse_sections(result.revised_content),
                version=current.version + 1,
            )
            if not result.issues_found and not scan_banned(result.revised_content):
                return next_draft
            current = next_draft
        return current
