from pydantic import BaseModel, Field


class DimensionScore(BaseModel):
    score: float = Field(ge=0.0, le=10.0, description="Score for this dimension (0–10).")
    reason: str = Field(description="One-line justification for the score.")


class EvalScore(BaseModel):
    """
    Structured quality score for a piece of copy.

    LLM-judged dimensions (0–10 each):
        clarity       — Is the copy easy to follow and understand?
        specificity   — Are claims concrete and backed by specifics, or vague?
        persuasion    — Does the copy move the reader toward action?
        voice_match   — How well does it match the intended brand voice?
        hook_strength — Does the opening sentence arrest attention immediately?
        cta_strength  — Is the call-to-action clear, credible, and compelling?
        human_feel    — Inverse of AI-smell: does it sound like a real person wrote it?

    ``overall`` is a Python-computed weighted average of the seven dimensions,
    with a deterministic penalty applied for each banned word found.

    Deterministic signals (computed without the LLM):
        banned_word_count   — Number of banned words/phrases detected.
        reading_grade       — Flesch-Kincaid grade level.
        avg_sentence_length — Mean words per sentence.
        word_count          — Total words in the copy.
        word_count_delta    — word_count minus the brief's target (None if no target).
    """

    # LLM-judged dimensions
    clarity: DimensionScore
    specificity: DimensionScore
    persuasion: DimensionScore
    voice_match: DimensionScore
    hook_strength: DimensionScore
    cta_strength: DimensionScore
    human_feel: DimensionScore

    # Merged overall (weighted + deterministic penalty)
    overall: float = Field(ge=0.0, le=10.0, description="Weighted overall score (0–10).")
    notes: str = Field(description="Narrative summary of the evaluation findings.")

    # Deterministic signals injected after LLM scoring
    banned_word_count: int = Field(default=0, description="Count of banned words/phrases found.")
    reading_grade: float = Field(default=0.0, description="Flesch-Kincaid grade level.")
    avg_sentence_length: float = Field(default=0.0, description="Mean words per sentence.")
    word_count: int = Field(default=0, description="Total word count of the copy.")
    word_count_delta: int | None = Field(
        default=None,
        description="word_count minus the brief's target. None when no target was set.",
    )
