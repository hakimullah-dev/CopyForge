from pydantic import BaseModel, Field


class BrandVoice(BaseModel):
    brand_name: str = Field(description="The brand this voice profile belongs to.")
    personality_traits: list[str] = Field(
        description="Adjectives that capture the brand's character (e.g. 'witty', 'dependable', 'no-nonsense')."
    )
    vocabulary_do: list[str] = Field(
        description="Words, phrases, and expressions this brand actively uses and encourages."
    )
    vocabulary_dont: list[str] = Field(
        description="Words, phrases, and clichés this brand explicitly avoids."
    )
    reading_level: str = Field(
        description="Target reading complexity, e.g. 'Grade 8', 'conversational', 'expert-level technical'."
    )
    sample_sentences: list[str] = Field(
        description="Representative sentences that exemplify how this brand sounds in practice."
    )
    tagline: str | None = Field(default=None, description="Brand tagline or strapline if one exists.")
