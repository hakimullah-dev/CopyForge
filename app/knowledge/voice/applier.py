from __future__ import annotations

from app.schemas.voice import BrandVoice

_DIVIDER = "─" * 50


def voice_directive(voice: BrandVoice) -> str:
    """
    Produce a compact, injection-ready instruction block that tells a Writer agent
    how to match this brand's voice.

    The block is designed to slot directly into any copy prompt without further
    formatting — it is plain text, not Markdown.
    """
    lines: list[str] = [
        f"BRAND VOICE DIRECTIVE — {voice.brand_name.upper()}",
        "=" * 50,
        "",
        f"Personality:    {', '.join(voice.personality_traits)}",
        f"Reading level:  {voice.reading_level}",
    ]

    if voice.tagline:
        lines.append(f"Tagline:        \"{voice.tagline}\"")

    lines += [
        "",
        "USE these words and expressions (on-brand):",
        f"  {', '.join(voice.vocabulary_do)}",
        "",
        "NEVER USE these words and expressions (off-brand):",
        f"  {', '.join(voice.vocabulary_dont)}",
        "",
        "Reference sentences — study the rhythm and register, do not copy verbatim:",
    ]

    for sentence in voice.sample_sentences:
        lines.append(f"  \"{sentence}\"")

    lines += [
        "",
        _DIVIDER,
        "Write every sentence as if this brand wrote it. If a sentence would look",
        "wrong in their Instagram bio or homepage hero, rewrite it until it wouldn't.",
    ]

    return "\n".join(lines)
