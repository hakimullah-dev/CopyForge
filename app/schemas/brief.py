from pydantic import BaseModel, Field

from app.schemas.enums import ContentType, Tone


class CopyBrief(BaseModel):
    product_name: str = Field(description="Name of the product or service being promoted.")
    product_description: str = Field(description="What the product does and why it exists.")
    target_audience: str = Field(description="Who this copy is written for (demographics, psychographics, job title, etc.).")
    primary_goal: str = Field(description="The single most important outcome this copy must achieve (e.g. 'drive trial sign-ups').")
    key_benefits: list[str] = Field(description="Concrete benefits the product delivers to the user.")
    unique_selling_points: list[str] = Field(description="What makes this product meaningfully different from alternatives.")
    competitors: list[str] = Field(default_factory=list, description="Direct competitor names or URLs for context.")
    content_type: ContentType = Field(description="The format / placement of the copy to be written.")
    tone: Tone = Field(description="Desired voice and emotional register for the copy.")
    word_count_target: int | None = Field(default=None, description="Approximate word count the finished copy should hit.")
    extra_notes: str | None = Field(default=None, description="Any additional constraints, brand rules, or context.")
    is_complete: bool = Field(default=False, description="True once all required fields are confirmed by the brief-gathering agent.")
    missing_fields: list[str] = Field(default_factory=list, description="Field names that still need to be filled in before the brief is complete.")
