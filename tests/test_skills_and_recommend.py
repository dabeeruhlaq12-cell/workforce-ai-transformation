import pytest

from workforce_ai.guardrails import ProhibitedUseError
from workforce_ai.oversight import PENDING, ReviewQueue
from workforce_ai.recommend import build_recommendations, queue_recommendations
from workforce_ai.skills import future_profile, inventory
from workforce_ai.taxonomy import AI_BASELINE_PROFILE, SKILLS


def test_future_profiles_include_ai_baseline_with_reasons(assessments):
    for a in assessments.values():
        targets = future_profile(a)
        for skill_id, level in AI_BASELINE_PROFILE.items():
            assert targets[skill_id].target >= level
        for t in targets.values():
            assert t.target >= t.current_requirement
            assert t.reasons


def test_heavily_ai_touched_roles_need_workflow_automation(assessments):
    a = assessments["sales_ops_analyst"]
    assert a.ai_touched_share >= 0.5
    assert future_profile(a)["workflow_automation"].target >= 2


def test_gaps_only_where_below_target(workforce, analysis):
    for e in workforce.employees[:50]:
        for g in analysis.gaps[e.employee_id]:
            assert g.gap == g.target - g.current > 0
        assert 0 <= analysis.readiness[e.employee_id] <= 1


def test_inventory_covers_every_skill(workforce):
    assert len(inventory(workforce)) == len(SKILLS)


def test_recommendations_fit_budget_and_explain_themselves(workforce, analysis):
    recs = build_recommendations(workforce, analysis)
    by_id = workforce.by_id()
    for emp_id, items in recs.items():
        assert sum(r.hours for r in items) <= by_id[emp_id].learning_hours_per_quarter
        assert len(items) <= 3
        for r in items:
            assert r.to_level > r.from_level
            assert "target" in r.explanation and "level" in r.explanation
            assert "confidence" in r.evidence_note


@pytest.mark.parametrize("purpose", ["termination", "promotion_decision", "performance_rating", "something_else"])
def test_recommendations_refuse_other_purposes(workforce, analysis, purpose):
    with pytest.raises(ProhibitedUseError):
        build_recommendations(workforce, analysis, purpose=purpose)


def test_all_recommendations_start_pending_and_hidden(workforce, analysis):
    recs = build_recommendations(workforce, analysis)
    queue = queue_recommendations(workforce, recs, ReviewQueue())
    assert set(queue.counts()) == {PENDING}
    some_emp = next(iter(recs))
    assert queue.visible_to_employee(some_emp) == []
    assert all("Not for employment decisions" in i.payload["notice"] for i in queue.items.values())
