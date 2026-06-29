#!/usr/bin/env python3
"""
CopyForge production smoke test — manual go/no-go gate.

Prerequisites
-------------
* OPENAI_API_KEY must be set (in environment or .env).
* Run from the project root: python scripts/smoke_live.py

What it tests
-------------
1. OpenAIWebSearchProvider returns real sources (non-empty URL list).
2. The full pipeline (brief → research → strategy → write → edit) completes
   using the DEFAULT request path (skip_research not set → research ON), and
   produces non-empty final copy.

Exit codes
----------
0  PASS — both checks passed.
1  FAIL — at least one check failed.

The PASS/FAIL gate mirrors what production actually does: CopyRequest defaults
to skip_research=False, so research runs on every job unless the caller
explicitly opts out.
"""
import asyncio
import sys
import time
import traceback
from pathlib import Path

# Allow running directly from the project root without installing the package.
sys.path.insert(0, str(Path(__file__).parent.parent))


def _banner(label: str) -> None:
    print(f"\n{'─' * 64}")
    print(f"  {label}")
    print(f"{'─' * 64}")


async def main() -> bool:
    from app.agents.research_agent import OpenAIWebSearchProvider
    from app.api.jobs import build_pipeline
    from app.config import Settings
    from app.schemas.enums import ContentType
    from app.schemas.request import CopyRequest

    # ── Load settings ──────────────────────────────────────────────────────
    try:
        settings = Settings()
    except Exception as exc:
        print(f"FAIL — cannot load settings: {exc}")
        print("Ensure OPENAI_API_KEY is set in the environment or .env file.")
        return False

    api_key = settings.openai_api_key.get_secret_value()
    passes: list[str] = []
    failures: list[str] = []

    # ── Stage 1: Web search (direct) ───────────────────────────────────────
    _banner("Stage 1 · Web search (OpenAIWebSearchProvider)")
    search = OpenAIWebSearchProvider(api_key=api_key)
    query = '"Notion" productivity tool reviews 2024'
    print(f"Query: {query!r}")
    t0 = time.perf_counter()
    search_sources: list[str] = []
    try:
        results = await search.search(query)
        elapsed = time.perf_counter() - t0
        print(f"Returned {len(results)} source(s) in {elapsed:.1f}s")
        for r in results[:5]:
            print(f"  • {r.url}")
            if r.snippet:
                preview = r.snippet[:100].replace("\n", " ")
                print(f"    snippet: {preview!r}")
        search_sources = [r.url for r in results]
        if search_sources:
            passes.append(f"research returned {len(search_sources)} real source(s)")
        else:
            failures.append("web search returned no sources (empty URL list)")
    except Exception as exc:
        elapsed = time.perf_counter() - t0
        traceback.print_exc()
        failures.append(f"web search raised {type(exc).__name__} after {elapsed:.1f}s: {exc}")

    # ── Stage 2: Full pipeline ──────────────────────────────────────────────
    _banner("Stage 2 · Full pipeline  brief → research → strategy → write → edit")

    # Provide enough detail so BriefAgent marks the brief as complete.
    request = CopyRequest(
        raw_user_input=(
            "Write a landing page for Notion, the all-in-one workspace that "
            "replaces your notes, docs, and project management tools. "
            "Target audience: solo founders and small teams aged 25-40 who are "
            "overwhelmed by tool sprawl and want one calm place for everything. "
            "Primary goal: drive sign-ups for the free plan. "
            "Key benefits: no setup required, works on all devices, replaces "
            "Evernote + Trello + Google Docs. "
            "Tone: conversational and confident."
        ),
        content_type=ContentType.LANDING_PAGE,
    )
    print(f"Content type : {request.content_type.value}")
    print(f"Input length : {len(request.raw_user_input)} chars")

    pipeline = build_pipeline(settings)
    t0 = time.perf_counter()
    try:
        # Mirror what the production endpoint does: honour request.skip_research.
        # CopyRequest defaults skip_research=False, so research runs here.
        output = await pipeline.run(request, skip_research=request.skip_research)
        elapsed = time.perf_counter() - t0
        print(f"\nPipeline completed in {elapsed:.1f}s")

        # Brief
        print("\n[Brief]")
        print(f"  Product  : {output.brief.product_name!r}")
        print(f"  Audience : {output.brief.target_audience!r}")
        print(f"  Goal     : {output.brief.primary_goal!r}")
        print(f"  Tone     : {output.brief.tone.value}")
        print(f"  Complete : {output.brief.is_complete}")
        print(f"  Benefits : {output.brief.key_benefits[:3]}")

        # Blueprint
        print("\n[Blueprint]")
        print(f"  Framework  : {output.blueprint.chosen_framework.value}")
        print(f"  Rationale  : {output.blueprint.rationale[:120]!r}")
        print(f"  Big idea   : {output.blueprint.big_idea[:120]!r}")
        print(f"  Sections   : {len(output.blueprint.section_plan)}")

        # Drafts
        print(f"\n[Versions produced] : {len(output.versions)}")
        for v in output.versions:
            print(
                f"  v{v.version}: {len(v.content):,} chars  "
                f"framework={v.framework_used.value}"
            )

        # Eval (will be None — no Evaluator wired in build_pipeline)
        print(f"\n[Eval score] : {output.eval_score!r}")

        # Cost
        cost = (
            pipeline._llm_client.total_cost_usd  # type: ignore[union-attr]
            if pipeline._llm_client else 0.0
        )
        print(f"[Total cost] : ${cost:.4f} USD")

        # Final copy preview
        print("\n[Final copy — first 600 chars]")
        print("─" * 40)
        print(output.final_content[:600])
        if len(output.final_content) > 600:
            print(f"\n… ({len(output.final_content):,} total chars)")
        print("─" * 40)

        if output.final_content.strip():
            passes.append("final copy is non-empty")
        else:
            failures.append("final copy is empty string")

    except Exception as exc:
        elapsed = time.perf_counter() - t0
        traceback.print_exc()
        failures.append(
            f"pipeline raised {type(exc).__name__} after {elapsed:.1f}s: {exc}"
        )

    # ── Verdict ────────────────────────────────────────────────────────────
    _banner("Verdict")
    if passes:
        for p in passes:
            print(f"  ✓  {p}")
    if failures:
        for f in failures:
            print(f"  ✗  {f}")

    print()
    if not failures:
        print("PASS")
        return True
    else:
        print("FAIL")
        return False


if __name__ == "__main__":
    ok = asyncio.run(main())
    sys.exit(0 if ok else 1)
