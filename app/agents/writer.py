from __future__ import annotations

import re

from app.core.llm_client import LLMClient
from app.core.prompt_manager import PromptManager
from app.schemas.brief import CopyBrief
from app.schemas.output import CopyDraft
from app.schemas.strategy import CopyBlueprint
from app.schemas.voice import BrandVoice

_SECTION_RE = re.compile(r"\[([^\]]+)\]")


def parse_sections(text: str) -> dict[str, str]:
    """
    Split copy text into a section map keyed by the [Label] markers the draft
    template emits.  Returns an empty dict when no markers are found.
    """
    parts = _SECTION_RE.split(text)
    sections: dict[str, str] = {}
    for i in range(1, len(parts) - 1, 2):
        name = parts[i].strip()
        content = parts[i + 1].strip() if i + 1 < len(parts) else ""
        sections[name] = content
    return sections


async def write_draft(
    brief: CopyBrief,
    blueprint: CopyBlueprint,
    llm: LLMClient,
    brand_voice: BrandVoice | None = None,
    swipe_examples: list[str] | None = None,
    pm: PromptManager | None = None,
    version: int = 1,
) -> CopyDraft:
    """
    Render the writer/draft template and call the LLM to produce a CopyDraft.

    Parameters
    ----------
    brief:
        Completed CopyBrief driving the copy.
    blueprint:
        CopyBlueprint produced by the strategist — determines framework and structure.
    llm:
        LLMClient instance.
    brand_voice:
        Optional BrandVoice; injected into the prompt's BRAND VOICE block when supplied.
    swipe_examples:
        Optional list of exemplar copy strings to inject into the SWIPE FILE block.
    pm:
        PromptManager override for testing.
    version:
        Monotonically increasing draft number written into the returned CopyDraft.
    """
    if pm is None:
        pm = PromptManager()

    prompt = pm.render(
        "writer",
        "draft",
        brief=brief,
        blueprint=blueprint,
        brand_voice=brand_voice,
        swipe_examples=swipe_examples,
    )

    response = await llm.complete(
        messages=[{"role": "user", "content": prompt}],
        model=llm.route("creative"),
        temperature=0.8,
        max_tokens=3000,
        agent="writer",
    )

    return CopyDraft(
        content=response.text,
        framework_used=blueprint.chosen_framework,
        section_breakdown=parse_sections(response.text),
        version=version,
    )
