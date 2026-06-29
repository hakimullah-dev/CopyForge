from pydantic import BaseModel, Field

from app.schemas.enums import ContentType, Tone


class CopyRequest(BaseModel):
    raw_user_input: str = Field(
        description="The user's unstructured request exactly as submitted — the brief-gathering agent will extract structured data from this."
    )
    content_type: ContentType = Field(
        description="The format or placement the user wants the copy written for."
    )
    brand_voice_id: str | None = Field(
        default=None,
        description="Optional reference ID for a stored BrandVoice profile to apply.",
    )
    tone: Tone | None = Field(
        default=None,
        description="Desired tone override; if omitted the agent infers tone from the brief.",
    )
    tenant_id: str | None = Field(
        default=None,
        description="Multi-tenant identifier for routing, billing, and data isolation.",
    )
    skip_research: bool = Field(
        default=False,
        description=(
            "Skip live web research for this request. "
            "Research is ON by default — set to True only when lower latency or "
            "reduced API cost matters more than real-time sources."
        ),
    )
