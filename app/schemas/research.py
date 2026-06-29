from pydantic import BaseModel, Field


class ResearchPack(BaseModel):
    voice_of_customer: list[str] = Field(
        description="Verbatim or near-verbatim phrases the target audience uses when describing their problem or the product category."
    )
    pain_points: list[str] = Field(
        description="Specific frustrations, fears, or failures the audience experiences before finding this solution."
    )
    desires: list[str] = Field(
        description="Outcomes, feelings, and results the audience wants to achieve."
    )
    competitor_angles: list[str] = Field(
        description="The core positioning claims competitors make in their own copy."
    )
    objections: list[str] = Field(
        description="Reasons a prospect might hesitate or refuse to buy; used to pre-empt doubt in the copy."
    )
    sources: list[str] = Field(
        description="URLs or references where this research data was gathered."
    )
