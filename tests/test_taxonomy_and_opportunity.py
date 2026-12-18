import pytest

from workforce_ai.opportunity import AUGMENT, AUTOMATE, HOURS_PER_WEEK, HUMAN_LED, PROTECTED, assess_task
from workforce_ai.taxonomy import ROLES, Task, validate_taxonomy


def test_taxonomy_is_valid():
    assert validate_taxonomy() == []


def test_employment_decisions_are_marked_protected():
    protected = {t.name for r in ROLES for t in r.tasks if t.protected}
    assert "Candidate selection and shortlisting decisions" in protected
    assert "Performance management and disciplinary decisions" in protected


def test_protected_task_is_never_scored_for_savings():
    # even a task whose factors scream "automate" stays a human decision
    task = Task("Pick who to let go", 1.0, 5, 5, 1, 1, 5, ("coaching",), protected=True)
    result = assess_task("x", task)
    assert result.classification == PROTECTED
    assert result.time_saving == 0
    assert result.hours_per_fte_week == 0


def test_rules_and_bounds(assessments):
    for a in assessments.values():
        for t in a.tasks:
            assert 0 <= t.exposure <= 1
            assert 0 <= t.time_saving <= 0.5
            assert t.rationale, "every task carries an explanation"
            if t.classification == AUTOMATE:
                assert t.exposure >= 0.70
            if t.classification == HUMAN_LED:
                assert not t.requires_review
        assert 0 <= a.hours_per_fte_week < HOURS_PER_WEEK


def test_high_error_cost_caps_augment_savings():
    low_risk = assess_task("x", Task("draft", 1.0, 3, 5, 3, 2, 4, ()))
    high_risk = assess_task("x", Task("draft", 1.0, 3, 5, 3, 5, 4, ()))
    assert low_risk.classification == high_risk.classification == AUGMENT
    assert high_risk.time_saving < low_risk.time_saving
    assert any("expert review" in line for line in high_risk.rationale)


@pytest.mark.parametrize("judgment", [3, 4, 5])
def test_judgement_heavy_work_is_not_automated(judgment):
    result = assess_task("x", Task("t", 1.0, 5, 5, judgment, 1, 5, ()))
    assert result.classification != AUTOMATE
