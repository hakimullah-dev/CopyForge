from typing import Any

from pydantic import BaseModel, Field

from app.schemas.brief import CopyBrief
from app.schemas.enums import Framework
from app.schemas.eval import EvalScore
from app.schemas.strategy import CopyBlueprint


class CopyDraft(BaseModel):
    content: str = Field(description="The raw copy text for this draft.")
    framework_used: Framework = Field(description="The copywriting framework applied in this draft.")
    section_breakdown: dict[str, Any] = Field(
        description="Map of section label to its generated text, for granular review and editing."
    )
    version: int = Field(description="Monotonically increasing draft number (1-based).")
    variants: list[str] = Field(
        default_factory=list,
        description=(
            "Extracted variant strings for content types that require multiple options "
            "(e.g. subject-line variants for EMAIL, ad angles for AD_COPY). "
            "Empty for content types that don't produce variants."
        ),
    )


class CritiqueResult(BaseModel):
    issues_found: list[str] = Field(
        description="List of problems identified in the draft (weak claims, passive voice, banned words, etc.)."
    )
    banned_words_removed: list[str] = Field(
        description="Specific words or phrases that were stripped out during revision."
    )
    revised_content: str = Field(description="The improved copy after applying all critique fixes.")
    critique_notes: str = Field(
        description="Narrative explanation of what was changed and why."
    )


class CopyOutput(BaseModel):
    final_content: str = Field(description="The approved, delivery-ready copy.")
    brief: CopyBrief = Field(description="The brief that drove this output, for full traceability.")
    blueprint: CopyBlueprint = Field(description="The strategic blueprint the copy was built on.")
    eval_score: EvalScore | None = Field(
        default=None,
        description="Structured quality score assigned by the Evaluator after the final polish pass.",
    )
    versions: list[CopyDraft] = Field(
        description="All drafts produced during the session, oldest first."
    )
