import pytest

from app.knowledge.frameworks.library import (
    FrameworkEntry,
    StructureStep,
    frameworks_summary_for_strategist,
    get_framework,
    load_frameworks,
)
from app.schemas.enums import Framework

# Every Framework value that should have a data entry
NON_NONE_FRAMEWORKS = [fw for fw in Framework if fw is not Framework.NONE]

# Expected step counts per framework (matches the acronym letter count)
EXPECTED_STEP_COUNTS = {
    Framework.PAS: 3,
    Framework.AIDA: 4,
    Framework.BAB: 3,
    Framework.FAB: 3,
    Framework.FOUR_PS: 4,
    Framework.PASTOR: 6,
}


# ---------------------------------------------------------------------------
# load_frameworks()
# ---------------------------------------------------------------------------


def test_load_frameworks_returns_dict() -> None:
    result = load_frameworks()
    assert isinstance(result, dict)


def test_load_frameworks_has_all_non_none_entries() -> None:
    result = load_frameworks()
    for fw in NON_NONE_FRAMEWORKS:
        assert fw.value in result, f"Missing entry for Framework.{fw.name} (key={fw.value!r})"


def test_load_frameworks_values_are_framework_entries() -> None:
    for entry in load_frameworks().values():
        assert isinstance(entry, FrameworkEntry)


def test_load_frameworks_is_cached() -> None:
    assert load_frameworks() is load_frameworks()


# ---------------------------------------------------------------------------
# get_framework() — presence and structure for every non-NONE framework
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("fw", NON_NONE_FRAMEWORKS)
def test_get_framework_returns_framework_entry(fw: Framework) -> None:
    assert isinstance(get_framework(fw), FrameworkEntry)


@pytest.mark.parametrize("fw", NON_NONE_FRAMEWORKS)
def test_framework_name_is_non_empty(fw: Framework) -> None:
    assert get_framework(fw).name


@pytest.mark.parametrize("fw", NON_NONE_FRAMEWORKS)
def test_framework_full_name_is_non_empty(fw: Framework) -> None:
    assert get_framework(fw).full_name


@pytest.mark.parametrize("fw", NON_NONE_FRAMEWORKS)
def test_framework_best_for_has_at_least_two_items(fw: Framework) -> None:
    assert len(get_framework(fw).best_for) >= 2, f"{fw.name}: best_for must have ≥2 entries"


@pytest.mark.parametrize("fw", NON_NONE_FRAMEWORKS)
def test_framework_avoid_when_has_at_least_two_items(fw: Framework) -> None:
    assert len(get_framework(fw).avoid_when) >= 2, f"{fw.name}: avoid_when must have ≥2 entries"


@pytest.mark.parametrize("fw", NON_NONE_FRAMEWORKS)
def test_framework_mini_example_is_substantive(fw: Framework) -> None:
    example = get_framework(fw).mini_example
    assert len(example) >= 80, f"{fw.name}: mini_example is too short ({len(example)} chars)"


@pytest.mark.parametrize("fw", NON_NONE_FRAMEWORKS)
def test_framework_structure_steps_are_non_empty(fw: Framework) -> None:
    for step in get_framework(fw).structure:
        assert isinstance(step, StructureStep)
        assert step.step, f"{fw.name}: step name must not be blank"
        assert step.description, f"{fw.name}: step description must not be blank"


@pytest.mark.parametrize("fw, expected_count", EXPECTED_STEP_COUNTS.items())
def test_framework_step_count_matches_acronym(fw: Framework, expected_count: int) -> None:
    steps = get_framework(fw).structure
    assert len(steps) == expected_count, (
        f"{fw.name}: expected {expected_count} steps, got {len(steps)}"
    )


# ---------------------------------------------------------------------------
# get_framework() — specific content spot-checks
# ---------------------------------------------------------------------------


def test_pas_steps_are_problem_agitate_solution() -> None:
    names = [s.step for s in get_framework(Framework.PAS).structure]
    assert names == ["Problem", "Agitate", "Solution"]


def test_aida_steps_are_attention_interest_desire_action() -> None:
    names = [s.step for s in get_framework(Framework.AIDA).structure]
    assert names == ["Attention", "Interest", "Desire", "Action"]


def test_bab_steps_are_before_after_bridge() -> None:
    names = [s.step for s in get_framework(Framework.BAB).structure]
    assert names == ["Before", "After", "Bridge"]


def test_fab_steps_are_feature_advantage_benefit() -> None:
    names = [s.step for s in get_framework(Framework.FAB).structure]
    assert names == ["Feature", "Advantage", "Benefit"]


def test_four_ps_steps_are_promise_picture_proof_push() -> None:
    names = [s.step for s in get_framework(Framework.FOUR_PS).structure]
    assert names == ["Promise", "Picture", "Proof", "Push"]


def test_pastor_steps_are_all_six() -> None:
    names = [s.step for s in get_framework(Framework.PASTOR).structure]
    assert names == ["Problem", "Amplify", "Story", "Transformation", "Offer", "Response"]


def test_get_framework_none_raises_value_error() -> None:
    with pytest.raises(ValueError, match="NONE"):
        get_framework(Framework.NONE)


def test_get_framework_name_matches_enum_name() -> None:
    # The 'name' field in the entry should match the enum's own name (case-insensitive)
    for fw in NON_NONE_FRAMEWORKS:
        entry = get_framework(fw)
        assert entry.name.upper() == fw.name.upper(), (
            f"Entry name {entry.name!r} doesn't match enum name {fw.name!r}"
        )


# ---------------------------------------------------------------------------
# frameworks_summary_for_strategist()
# ---------------------------------------------------------------------------


def test_summary_is_a_string() -> None:
    assert isinstance(frameworks_summary_for_strategist(), str)


def test_summary_contains_every_framework_name() -> None:
    summary = frameworks_summary_for_strategist()
    for fw in NON_NONE_FRAMEWORKS:
        assert fw.name in summary, f"Framework name {fw.name!r} missing from summary"


def test_summary_contains_best_for_label() -> None:
    assert "BEST FOR" in frameworks_summary_for_strategist()


def test_summary_contains_avoid_when_label() -> None:
    assert "AVOID WHEN" in frameworks_summary_for_strategist()


def test_summary_contains_step_names() -> None:
    summary = frameworks_summary_for_strategist()
    for step_name in ("Problem", "Attention", "Before", "Feature", "Promise", "Amplify"):
        assert step_name in summary, f"Step name {step_name!r} missing from summary"


def test_summary_is_non_trivially_long() -> None:
    # A meaningful prompt injection block should be more than a few lines
    assert len(frameworks_summary_for_strategist()) > 1000
