"""
Tests for PromptManager.

Functional tests (auto-version, render, partial includes, error cases) all run
against isolated tmp_path directories so they are independent of the real
prompts/ files.

Smoke tests at the bottom verify the shipped starter prompts render without error.
"""

from pathlib import Path

import pytest

from app.core.prompt_manager import PromptManager

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def prompts_dir(tmp_path: Path) -> Path:
    """A minimal prompts tree used by functional tests."""
    writer = tmp_path / "writer"
    writer.mkdir()
    partials = tmp_path / "_partials"
    partials.mkdir()

    # Two versions of the same template
    (writer / "draft.v1.jinja2").write_text("v1: {{ topic }}", encoding="utf-8")
    (writer / "draft.v2.jinja2").write_text("v2: {{ topic }}", encoding="utf-8")

    # Template that uses a context list
    (writer / "list.v1.jinja2").write_text(
        "{% for item in items %}- {{ item }}\n{% endfor %}",
        encoding="utf-8",
    )

    # Template that includes a partial
    (writer / "with_partial.v1.jinja2").write_text(
        "{% include '_partials/greeting.jinja2' %}\nBody: {{ person }}",
        encoding="utf-8",
    )

    # The partial itself
    (partials / "greeting.jinja2").write_text(
        "Hello from the partial!",
        encoding="utf-8",
    )

    return tmp_path


@pytest.fixture
def pm(prompts_dir: Path) -> PromptManager:
    return PromptManager(prompts_dir)


# ---------------------------------------------------------------------------
# list_versions()
# ---------------------------------------------------------------------------


def test_list_versions_returns_sorted_ints(pm: PromptManager) -> None:
    assert pm.list_versions("writer", "draft") == [1, 2]


def test_list_versions_single_version(pm: PromptManager) -> None:
    assert pm.list_versions("writer", "list") == [1]


def test_list_versions_missing_agent_returns_empty(pm: PromptManager) -> None:
    assert pm.list_versions("nonexistent_agent", "draft") == []


def test_list_versions_missing_name_returns_empty(pm: PromptManager) -> None:
    assert pm.list_versions("writer", "no_such_template") == []


# ---------------------------------------------------------------------------
# render() — context and basic rendering
# ---------------------------------------------------------------------------


def test_render_injects_context(pm: PromptManager) -> None:
    result = pm.render("writer", "draft", version=1, topic="landing pages")
    assert result == "v1: landing pages"


def test_render_list_context(pm: PromptManager) -> None:
    result = pm.render("writer", "list", version=1, items=["alpha", "beta", "gamma"])
    assert "- alpha" in result
    assert "- beta" in result
    assert "- gamma" in result


# ---------------------------------------------------------------------------
# render() — auto-version selection
# ---------------------------------------------------------------------------


def test_autoversion_picks_highest(pm: PromptManager) -> None:
    result = pm.render("writer", "draft", topic="autoversion")
    # v2 should be selected, not v1
    assert result.startswith("v2:")


def test_autoversion_matches_explicit_highest(pm: PromptManager) -> None:
    auto = pm.render("writer", "draft", topic="x")
    explicit = pm.render("writer", "draft", version=2, topic="x")
    assert auto == explicit


def test_explicit_lower_version_still_renders(pm: PromptManager) -> None:
    result = pm.render("writer", "draft", version=1, topic="old")
    assert result.startswith("v1:")


# ---------------------------------------------------------------------------
# render() — error cases
# ---------------------------------------------------------------------------


def test_missing_template_raises_file_not_found(pm: PromptManager) -> None:
    with pytest.raises(FileNotFoundError, match="not found"):
        pm.render("writer", "ghost", version=99, topic="x")


def test_no_versions_raises_file_not_found(pm: PromptManager) -> None:
    with pytest.raises(FileNotFoundError, match="No templates found"):
        pm.render("writer", "ghost")


def test_missing_agent_dir_raises_file_not_found(pm: PromptManager) -> None:
    with pytest.raises(FileNotFoundError):
        pm.render("phantom_agent", "draft")


# ---------------------------------------------------------------------------
# render() — partial includes
# ---------------------------------------------------------------------------


def test_partial_include_renders_content(pm: PromptManager) -> None:
    result = pm.render("writer", "with_partial", version=1, person="Alice")
    assert "Hello from the partial!" in result


def test_partial_include_plus_context(pm: PromptManager) -> None:
    result = pm.render("writer", "with_partial", version=1, person="Alice")
    assert "Body: Alice" in result  # person="Alice" passed as context


def test_partial_content_precedes_body(pm: PromptManager) -> None:
    result = pm.render("writer", "with_partial", version=1, person="Alice")
    partial_pos = result.index("Hello from the partial!")
    body_pos = result.index("Body: Alice")
    assert partial_pos < body_pos


# ---------------------------------------------------------------------------
# PromptManager default path resolution
# ---------------------------------------------------------------------------


def test_default_prompts_dir_points_to_project_prompts(tmp_path: Path) -> None:
    """The no-arg constructor should resolve to <project_root>/prompts/."""
    pm_default = PromptManager()
    expected = (Path(__file__).parent.parent / "prompts").resolve()
    assert pm_default._base == expected


# ---------------------------------------------------------------------------
# Smoke tests — real starter prompt files
# ---------------------------------------------------------------------------

REAL_PROMPTS = Path(__file__).parent.parent / "prompts"

MINIMAL_BRIEF = {
    "product_name": "Acme SaaS",
    "product_description": "AI-powered project management that cuts planning time in half.",
    "target_audience": "Engineering leads at Series-B startups",
    "primary_goal": "Drive free-trial sign-ups",
    "content_type": "landing_page",
    "tone": "conversational",
    "key_benefits": ["Saves 5 hours/week", "Cuts missed deadlines by 40%"],
    "unique_selling_points": ["One-click Jira sync", "Auto-prioritises by revenue impact"],
    "competitors": ["Jira", "Linear"],
    "extra_notes": None,
    "word_count_target": 400,
}

MINIMAL_BLUEPRINT = {
    "chosen_framework": "pas",
    "rationale": "Audience already feels the pain; PAS meets them where they are.",
    "big_idea": "Stop firefighting. Start shipping.",
    "emotional_angle": "Relief from chaos and perpetual catch-up",
    "target_objection_to_crush": "We already use spreadsheets and they work fine.",
    "cta_strategy": "Low-friction 'Start free trial' — no credit card required.",
    "section_plan": [
        {"section": "Hero Headline", "intent": "Arrest attention", "key_message": "Reclaim your Fridays."},
        {"section": "Subheadline", "intent": "Qualify the reader", "key_message": "Built for eng leads who are tired of planning the planning."},
        {"section": "Pain block", "intent": "Amplify the problem", "key_message": "Three-hour sprint planning. Status updates nobody reads. Deadlines that slip."},
        {"section": "CTA", "intent": "Convert", "key_message": "Start free — see your first automated sprint plan in under 10 minutes."},
    ],
}

MINIMAL_BRAND_VOICE = {
    "brand_name": "Acme",
    "personality_traits": ["direct", "a little dry", "competent"],
    "vocabulary_do": ["ship", "own it", "make the call"],
    "vocabulary_dont": ["synergy", "leverage", "ecosystem"],
    "reading_level": "Grade 8 — conversational but sharp",
    "sample_sentences": [
        "Built for people who have already tried the alternatives.",
        "No setup calls. No onboarding webinars. Just log in and plan.",
    ],
    "tagline": "Plan less. Ship more.",
}


def test_writer_draft_v1_renders_without_error() -> None:
    pm = PromptManager(REAL_PROMPTS)
    result = pm.render(
        "writer",
        "draft",
        version=1,
        brief=MINIMAL_BRIEF,
        blueprint=MINIMAL_BLUEPRINT,
        brand_voice=MINIMAL_BRAND_VOICE,
        swipe_examples=[],
    )
    assert len(result) > 500


def test_writer_draft_v1_contains_partial_content() -> None:
    pm = PromptManager(REAL_PROMPTS)
    result = pm.render(
        "writer",
        "draft",
        version=1,
        brief=MINIMAL_BRIEF,
        blueprint=MINIMAL_BLUEPRINT,
        brand_voice=None,
        swipe_examples=None,
    )
    # Both partials must be present in the rendered output
    assert "20 years" in result
    assert "BANNED WORDS" in result


def test_writer_draft_v1_contains_brief_data() -> None:
    pm = PromptManager(REAL_PROMPTS)
    result = pm.render(
        "writer",
        "draft",
        version=1,
        brief=MINIMAL_BRIEF,
        blueprint=MINIMAL_BLUEPRINT,
        brand_voice=None,
        swipe_examples=None,
    )
    assert "Acme SaaS" in result
    assert "Engineering leads" in result
    assert "Drive free-trial sign-ups" in result


def test_writer_draft_v1_renders_swipe_examples() -> None:
    pm = PromptManager(REAL_PROMPTS)
    swipes = ["Copy example alpha.", "Copy example beta."]
    result = pm.render(
        "writer",
        "draft",
        version=1,
        brief=MINIMAL_BRIEF,
        blueprint=MINIMAL_BLUEPRINT,
        brand_voice=None,
        swipe_examples=swipes,
    )
    assert "Copy example alpha." in result
    assert "SWIPE FILE" in result


def test_writer_draft_v1_brand_voice_section_conditional() -> None:
    pm = PromptManager(REAL_PROMPTS)

    with_voice = pm.render(
        "writer", "draft", version=1,
        brief=MINIMAL_BRIEF, blueprint=MINIMAL_BLUEPRINT,
        brand_voice=MINIMAL_BRAND_VOICE, swipe_examples=None,
    )
    without_voice = pm.render(
        "writer", "draft", version=1,
        brief=MINIMAL_BRIEF, blueprint=MINIMAL_BLUEPRINT,
        brand_voice=None, swipe_examples=None,
    )

    assert "BRAND VOICE" in with_voice
    assert "BRAND VOICE" not in without_voice


def test_writer_draft_autoversion_resolves() -> None:
    """Auto-version must resolve to the highest available version."""
    pm = PromptManager(REAL_PROMPTS)
    versions = pm.list_versions("writer", "draft")
    assert 1 in versions
    # Render without specifying version — must not raise
    result = pm.render(
        "writer", "draft",
        brief=MINIMAL_BRIEF, blueprint=MINIMAL_BLUEPRINT,
        brand_voice=None, swipe_examples=None,
    )
    assert result  # non-empty
