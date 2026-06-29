from __future__ import annotations

from pydantic import BaseModel, Field

from app.core.llm_client import LLMClient
from app.core.prompt_manager import PromptManager
from app.schemas.brief import CopyBrief
from app.schemas.enums import Tone
from app.schemas.request import CopyRequest

# Fields that must be substantively filled before a brief is considered complete.
_CRITICAL_FIELDS: tuple[str, ...] = (
    "target_audience",
    "primary_goal",
    "key_benefits",
    "unique_selling_points",
)

# Small schema used only for the clarifying-questions call.
class _ClarifyingQs(BaseModel):
    questions: list[str] = Field(
        description="2-4 specific questions that would fill the gaps in the brief."
    )


class BriefAgent:
    """
    Responsible for one thing: turn a raw CopyRequest into a validated CopyBrief.

    Two-step lifecycle:
      1. run()                  — extract what we can from the raw input.
      2. clarifying_questions() — if the brief is incomplete, produce targeted
                                  questions to fill exactly the missing fields.
    """

    def __init__(self, llm: LLMClient, pm: PromptManager | None = None) -> None:
        self._llm = llm
        self._pm = pm or PromptManager()

    async def run(self, request: CopyRequest) -> CopyBrief:
        """
        Parse request.raw_user_input into a structured CopyBrief.

        Uses the cheap model — this is a classification / extraction task.
        The returned brief may be incomplete; call clarifying_questions() to
        generate follow-up prompts for the user.
        """
        prompt = self._pm.render(
            "brief",
            "extract",
            raw_input=request.raw_user_input,
            content_type=request.content_type.value,
            tone=request.tone.value if request.tone else None,
            valid_tones=[t.value for t in Tone],
        )
        return await self._llm.complete_json(
            messages=[{"role": "user", "content": prompt}],
            schema=CopyBrief,
            agent="brief_agent",
            model=self._llm.route("parse"),
        )

    async def clarifying_questions(self, brief: CopyBrief) -> list[str]:
        """
        Return 2-4 targeted questions that would fill the gaps in *brief*.

        Returns an empty list immediately (no LLM call) when the brief is already
        complete. Questions are product-specific — never generic.
        """
        if brief.is_complete:
            return []

        missing = brief.missing_fields or list(_CRITICAL_FIELDS)
        product = brief.product_name or "the product"

        prompt = (
            f"A copywriting brief for '{product}' is incomplete.\n"
            f"The following critical fields are missing: {', '.join(missing)}.\n\n"
            "Write 2–4 short, specific questions to fill exactly these gaps.\n"
            "Rules:\n"
            "  - Each question targets one of the missing fields above.\n"
            "  - Make them product-specific, not generic placeholders.\n"
            '    BAD: "What is your target audience?"\n'
            f'    GOOD: "Which type of {product} user are you trying to reach — '
            'indie hackers, SMB teams, or enterprise buyers?"\n'
            "  - Do not ask about fields already supplied in the brief.\n"
            "  - Ask at most one question per missing field.\n\n"
            'Return JSON: {"questions": ["...", "..."]}'
        )

        result = await self._llm.complete_json(
            messages=[{"role": "user", "content": prompt}],
            schema=_ClarifyingQs,
            agent="brief_agent_clarify",
            model=self._llm.route("parse"),
        )
        return result.questions
