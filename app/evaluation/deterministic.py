"""
Deterministic copy-quality checks — no LLM, no network, fully reproducible.

Every check is intentionally cheap so it can run inside the evaluate() call
without adding meaningful latency.
"""
from __future__ import annotations

import textstat

from app.agents.banned_words import scan as scan_banned


def run_checks(content: str, word_count_target: int | None = None) -> dict:
    """
    Run all deterministic quality checks on *content*.

    Returns a plain dict with the following keys:

    ``banned_word_count``
        Number of unique banned words/phrases detected by the canonical scanner.
    ``reading_grade``
        Flesch-Kincaid grade level.  Typical conversational target: 6–9.
        Returns 0.0 if the text is too short for a meaningful reading.
    ``avg_sentence_length``
        Mean words per sentence.  Direct-response sweet spot: 12–18 words.
        Returns 0.0 if no sentences are detected.
    ``word_count``
        Raw whitespace-split word count.
    ``word_count_delta``
        ``word_count - word_count_target``.  Positive means over; negative
        means under.  ``None`` when no target is set in the brief.
    """
    banned = scan_banned(content)
    banned_count = len(banned)

    try:
        grade = round(float(textstat.flesch_kincaid_grade(content)), 2)
    except Exception:
        grade = 0.0

    try:
        sentence_n = textstat.sentence_count(content)
        word_n = textstat.lexicon_count(content, removepunct=True)
        avg_sent = round(word_n / sentence_n, 2) if sentence_n > 0 else 0.0
    except Exception:
        avg_sent = 0.0

    word_count = len(content.split())

    delta: int | None = None
    if word_count_target is not None:
        delta = word_count - word_count_target

    return {
        "banned_word_count": banned_count,
        "reading_grade": grade,
        "avg_sentence_length": avg_sent,
        "word_count": word_count,
        "word_count_delta": delta,
    }
