"""
Deterministic pre-pass banned-word scanner.

No LLM — pure regex/string matching so results are reproducible and can be
fed verbatim into the critique prompt.  Kept in sync with anti_ai_smell.jinja2
and critic/review.v1.jinja2.
"""
from __future__ import annotations

import re

# ---------------------------------------------------------------------------
# Canonical banned term lists
# ---------------------------------------------------------------------------

_BANNED_SINGLE: tuple[str, ...] = (
    # Generic power-words
    "elevate",
    "unleash",
    "unlock",
    "empower",
    "transform",
    "transforms",
    "transforming",
    "transformed",
    "transformative",
    "revolutionize",
    "revolutionizes",
    "revolutionizing",
    "revolutionized",
    "disrupt",
    "disrupts",
    "disrupting",
    "disrupted",
    "disruptive",
    "reimagine",
    "reimagines",
    "reimagining",
    "pioneering",
    "groundbreaking",
    # Corporate jargon
    "leverage",
    "leverages",
    "leveraging",
    "leveraged",
    "robust",
    "seamless",
    "seamlessly",
    "delve",
    "delves",
    "delving",
    "ecosystem",
    "synergy",
    "holistic",
    "scalable",
    "paradigm",
    "innovative",
    "underscore",
    "underscores",
    "underscoring",
    "streamline",
    "streamlines",
    "streamlining",
    "streamlined",
    # Hedging
    "perhaps",
)

_BANNED_PHRASES: tuple[str, ...] = (
    "cutting-edge",
    "state-of-the-art",
    "game-changer",
    "game-changing",
    "paradigm shift",
    "next-level",
    "world-class",
    "best-in-class",
    "end-to-end",
    "in today's fast-paced world",
    "are you tired of",
    "welcome to the future of",
    "we're excited to announce",
    "might want to consider",
    "could potentially",
    "in some cases",
    "it's possible that",
    "for many people",
)

# Public view — useful in tests and downstream reporting
BANNED_WORDS: tuple[str, ...] = tuple(sorted(set(_BANNED_SINGLE + _BANNED_PHRASES)))

# ---------------------------------------------------------------------------
# Compiled pattern — longer phrases before shorter single words so a phrase
# match takes priority over a partial single-word match.
# ---------------------------------------------------------------------------

_ALL_TERMS: tuple[str, ...] = tuple(
    sorted(BANNED_WORDS, key=len, reverse=True)
)

_PATTERN: re.Pattern[str] = re.compile(
    r"\b(?:" + "|".join(re.escape(t) for t in _ALL_TERMS) + r")\b",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def scan(text: str) -> list[str]:
    """
    Return a sorted list of unique banned words/phrases detected in *text*.

    Matching is case-insensitive; returned terms are lowercased for consistency.
    The caller can inject this list directly into a critique prompt.

    Examples
    --------
    >>> scan("We leverage a seamless ecosystem.")
    ['ecosystem', 'leverage', 'seamless']
    >>> scan("No issues here.")
    []
    """
    matches = _PATTERN.findall(text)
    return sorted({m.lower() for m in matches})
