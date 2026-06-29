#!/usr/bin/env python3
"""
Offline eval runner — quality regression test for prompt tweaks.

Reads data/eval_cases.json, runs each piece of copy through the Evaluator
(deterministic checks + LLM judge), and prints a scoreboard.

Usage
-----
    python scripts/eval_suite.py                # full LLM judge
    python scripts/eval_suite.py --det-only     # deterministic checks only (no API key needed)

Requirements
------------
    OPENAI_API_KEY must be set (unless --det-only).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(_ROOT))

from app.evaluation.deterministic import run_checks  # noqa: E402
from app.schemas.brief import CopyBrief  # noqa: E402
from app.schemas.eval import EvalScore  # noqa: E402

# ---------------------------------------------------------------------------
# Scoreboard formatting
# ---------------------------------------------------------------------------

_DIM_COLS = (
    "hook_strength",
    "persuasion",
    "human_feel",
    "clarity",
    "specificity",
    "cta_strength",
    "voice_match",
)

_HEADER = (
    f"{'ID':<28} {'OVERALL':>7} "
    f"{'HOOK':>5} {'PERS':>5} {'HMN':>5} {'CLAR':>5} {'SPEC':>5} {'CTA':>5} {'VOICE':>6} "
    f"{'BAN':>4} {'WC':>5} {'GRADE':>6} {'PASS':>5}"
)
_SEP = "─" * len(_HEADER)


def _row(case_id: str, score: EvalScore, threshold: float, expected: float | None) -> str:
    dim_scores = " ".join(
        f"{getattr(score, d).score:>5.1f}" for d in _DIM_COLS
    )
    passes = "✓" if Evaluator.passes(score, threshold) else "✗"
    exp_flag = ""
    if expected is not None and score.overall < expected:
        exp_flag = " ▼"
    return (
        f"{case_id:<28} {score.overall:>7.2f} "
        f"{dim_scores} "
        f"{score.banned_word_count:>4} {score.word_count:>5} {score.reading_grade:>6.1f} "
        f"{passes:>4}{exp_flag}"
    )


# ---------------------------------------------------------------------------
# Deterministic-only run (no LLM)
# ---------------------------------------------------------------------------


def _det_only_scoreboard(cases: list[dict], threshold: float) -> None:
    print("\n[DETERMINISTIC-ONLY MODE — no LLM judge, no overall score]\n")
    print(f"{'ID':<28} {'WC':>5} {'BAN':>4} {'GRADE':>6} {'AVG_SEN':>8} {'DELTA':>6}")
    print("─" * 65)
    for case in cases:
        content = case["content"]
        brief_data = case["brief"]
        target = brief_data.get("word_count_target")
        checks = run_checks(content, target)
        delta = f"{checks['word_count_delta']:+d}" if checks["word_count_delta"] is not None else "—"
        print(
            f"{case['id']:<28} {checks['word_count']:>5} "
            f"{checks['banned_word_count']:>4} {checks['reading_grade']:>6.1f} "
            f"{checks['avg_sentence_length']:>8.1f} {delta:>6}"
        )
    print()


# ---------------------------------------------------------------------------
# Full LLM run
# ---------------------------------------------------------------------------


async def _full_run(cases: list[dict], threshold: float) -> None:
    from app.config import get_settings
    from app.core.llm_client import LLMClient
    from app.core.prompt_manager import PromptManager
    from app.evaluation.evaluator import Evaluator

    settings = get_settings()
    llm = LLMClient(settings)
    pm = PromptManager()
    evaluator = Evaluator(llm=llm, pm=pm)

    results: list[tuple[dict, EvalScore]] = []

    for case in cases:
        case_id = case["id"]
        content = case["content"]
        brief_data = case["brief"]

        brief = CopyBrief(**brief_data)

        print(f"  Evaluating {case_id!r}…", end=" ", flush=True)
        try:
            score = await evaluator.evaluate(content, brief)
            results.append((case, score))
            print(f"overall={score.overall:.2f}")
        except Exception as exc:
            print(f"FAILED: {exc}")
            results.append((case, None))  # type: ignore[arg-type]

    print(f"\n{_HEADER}")
    print(_SEP)
    passed = 0
    for case, score in results:
        if score is None:
            print(f"{case['id']:<28}  {'ERROR':>7}")
            continue
        expected = case.get("expected_min_score")
        print(_row(case["id"], score, threshold, expected))
        if Evaluator.passes(score, threshold):
            passed += 1

    print(_SEP)
    print(f"Passed: {passed}/{len(results)}  (threshold={threshold})\n")

    # Per-case notes
    print("NOTES")
    print("─" * 65)
    for case, score in results:
        if score is not None:
            print(f"[{case['id']}]")
            print(f"  {score.notes}")
            print()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description="CopyForge eval suite")
    parser.add_argument(
        "--det-only",
        action="store_true",
        help="Run deterministic checks only (no API key required).",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=7.5,
        help="Pass/fail threshold for overall score (default: 7.5).",
    )
    parser.add_argument(
        "--cases",
        type=Path,
        default=_ROOT / "data" / "eval_cases.json",
        help="Path to eval_cases.json.",
    )
    args = parser.parse_args()

    cases_path: Path = args.cases
    if not cases_path.exists():
        print(f"ERROR: eval cases file not found: {cases_path}", file=sys.stderr)
        sys.exit(1)

    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    if not cases:
        print("ERROR: eval_cases.json is empty.", file=sys.stderr)
        sys.exit(1)

    print(f"\nCopyForge Eval Suite — {len(cases)} case(s)  threshold={args.threshold}")

    if args.det_only:
        _det_only_scoreboard(cases, args.threshold)
        return

    try:
        from app.evaluation.evaluator import Evaluator  # noqa: F401 (needed for _row)
    except ImportError as exc:
        print(f"ERROR: could not import Evaluator: {exc}", file=sys.stderr)
        sys.exit(1)

    # Patch Evaluator into module scope for _row() usage in full-run
    import app.evaluation.evaluator as _ev_mod
    global Evaluator  # noqa: PLW0603
    Evaluator = _ev_mod.Evaluator

    print("Running LLM judge (requires OPENAI_API_KEY)…\n")
    asyncio.run(_full_run(cases, args.threshold))


if __name__ == "__main__":
    main()
