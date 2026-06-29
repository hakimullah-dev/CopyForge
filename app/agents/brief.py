from __future__ import annotations

from app.core.llm_client import LLMClient
from app.core.prompt_manager import PromptManager
from app.schemas.brief import CopyBrief
from app.schemas.enums import Tone
from app.schemas.request import CopyRequest


async def extract_brief(
    request: CopyRequest,
    llm: LLMClient,
    pm: PromptManager | None = None,
) -> CopyBrief:
    """
    Parse a structured CopyBrief from the unstructured CopyRequest.raw_user_input.

    The content_type is taken directly from the request (already validated by the
    caller); tone is locked if the request provides one, otherwise the model infers
    it from the text.

    Uses the cheap model — this is an extraction/parsing task, not a creative one.
    """
    if pm is None:
        pm = PromptManager()

    prompt = pm.render(
        "brief",
        "extract",
        raw_input=request.raw_user_input,
        content_type=request.content_type.value,
        tone=request.tone.value if request.tone else None,
        valid_tones=[t.value for t in Tone],
    )

    return await llm.complete_json(
        messages=[{"role": "user", "content": prompt}],
        schema=CopyBrief,
        agent="brief_extractor",
        model=llm.route("parse"),
    )
