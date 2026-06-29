from __future__ import annotations

from functools import lru_cache

from pydantic import BaseModel

from app.knowledge.frameworks.frameworks import FRAMEWORKS_DATA
from app.schemas.enums import Framework


class StructureStep(BaseModel):
    step: str
    description: str


class FrameworkEntry(BaseModel):
    name: str
    full_name: str
    best_for: list[str]
    structure: list[StructureStep]
    mini_example: str
    avoid_when: list[str]


@lru_cache(maxsize=1)
def load_frameworks() -> dict[str, FrameworkEntry]:
    """Parse FRAMEWORKS_DATA into validated FrameworkEntry objects. Cached after first call."""
    return {key: FrameworkEntry(**data) for key, data in FRAMEWORKS_DATA.items()}


def get_framework(fw: Framework) -> FrameworkEntry:
    """
    Return the FrameworkEntry for a given Framework enum value.

    Raises ValueError for Framework.NONE (no methodology entry — it signals free-form copy).
    Raises KeyError if a non-NONE framework is missing from the data file.
    """
    if fw is Framework.NONE:
        raise ValueError(
            "Framework.NONE has no methodology entry — it represents free-form copy "
            "with no prescribed structure."
        )
    frameworks = load_frameworks()
    key = fw.value  # e.g. "pas", "aida"
    if key not in frameworks:
        raise KeyError(
            f"No framework entry found for {fw!r}. "
            f"Add '{key}' to app/knowledge/frameworks/frameworks.py."
        )
    return frameworks[key]


def frameworks_summary_for_strategist() -> str:
    """
    Return a compact text block listing all frameworks with best_for, structure steps,
    and avoid_when. Intended for injection into the Strategist agent's system prompt so
    it can choose a framework intelligently given a brief.
    """
    frameworks = load_frameworks()
    sections: list[str] = [
        "COPYWRITING FRAMEWORKS REFERENCE",
        "=" * 50,
        "Use the information below to select the framework that best fits the brief, "
        "audience awareness level, content type, and available proof material.",
        "",
    ]

    for entry in frameworks.values():
        steps_inline = " → ".join(s.step for s in entry.structure)
        step_detail = "  ".join(
            f"{i + 1}. {s.step}: {s.description}" for i, s in enumerate(entry.structure)
        )
        best_for_str = " | ".join(entry.best_for)
        avoid_str = " | ".join(entry.avoid_when)

        sections += [
            f"[{entry.name}]  {entry.full_name}",
            f"BEST FOR:   {best_for_str}",
            f"STEPS:      {steps_inline}",
            "STEP DETAIL:",
            f"  {step_detail}",
            f"AVOID WHEN: {avoid_str}",
            "",
        ]

    return "\n".join(sections).rstrip()
