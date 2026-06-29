from typing import Any

from pydantic import BaseModel, Field

from app.schemas.enums import Framework


class SectionPlanItem(BaseModel):
    section: str = Field(description="Short label for this section of the copy (e.g. 'Hero headline').")
    intent: str = Field(description="What this section is designed to make the reader feel or believe.")
    key_message: str = Field(description="The single most important point this section must communicate.")


class CopyBlueprint(BaseModel):
    chosen_framework: Framework = Field(
        description="The copywriting framework that will govern the structure of the piece."
    )
    rationale: str = Field(
        description="Why this framework was chosen given the brief, audience, and goal."
    )
    big_idea: str = Field(
        description="The one central, memorable concept the entire copy revolves around."
    )
    emotional_angle: str = Field(
        description="The primary emotion to evoke in the reader (e.g. 'fear of missing out', 'pride of ownership')."
    )
    target_objection_to_crush: str = Field(
        description="The single most likely objection this copy must defuse to convert the reader."
    )
    section_plan: list[dict[str, Any]] = Field(
        description="Ordered list of sections; each entry should contain 'section', 'intent', and 'key_message' keys."
    )
    cta_strategy: str = Field(
        description="How the call-to-action is framed and why it will motivate the audience to act."
    )
