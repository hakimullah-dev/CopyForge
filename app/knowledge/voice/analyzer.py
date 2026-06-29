from __future__ import annotations

from app.core.llm_client import LLMClient
from app.core.prompt_manager import PromptManager
from app.schemas.voice import BrandVoice


async def analyze_voice(
    sample_copy: str,
    brand_name: str,
    llm: LLMClient,
    pm: PromptManager | None = None,
) -> BrandVoice:
    """
    Reverse-engineer a BrandVoice profile from *sample_copy*.

    Uses the voice/analyze prompt template to instruct the model, then parses
    the JSON response into a validated BrandVoice object via complete_json.

    Parameters
    ----------
    sample_copy:
        Raw copy (ads, landing pages, emails, etc.) representative of the brand's voice.
    brand_name:
        The brand name to embed in the prompt and returned profile.
    llm:
        LLMClient instance to use for the completion call.
    pm:
        Optional PromptManager override; defaults to the project prompts directory.
        Pass a custom instance in tests to control template rendering.
    """
    if pm is None:
        pm = PromptManager()

    prompt = pm.render(
        "voice",
        "analyze",
        sample_copy=sample_copy,
        brand_name=brand_name,
    )

    return await llm.complete_json(
        messages=[{"role": "user", "content": prompt}],
        schema=BrandVoice,
        agent="voice_analyzer",
        model=llm.route("parse"),   # analysis is a structured-extraction task → cheap model
    )
