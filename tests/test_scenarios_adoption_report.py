from dataclasses import replace

import pytest

from workforce_ai.adoption import department_adoption, training_equity
from workforce_ai.privacy import AccessDenied, Viewer
from workforce_ai.recommend import build_recommendations
from workforce_ai.report import render, summary
from workforce_ai.scenarios import PRESETS, ScenarioInput, monte_carlo, run_scenario


def test_more_adoption_releases_more_hours(workforce, assessments):
    low = run_scenario(workforce, replace(PRESETS["base"], adoption_target=0.3), assessments)
    high = run_scenario(workforce, replace(PRESETS["base"], adoption_target=0.9), assessments)
    assert high["total_hours_released"] > low["total_hours_released"]


def test_zero_realisation_releases_nothing_but_still_costs(workforce, assessments):
    out = run_scenario(workforce, replace(PRESETS["base"], realisation=0.0), assessments)
    assert out["total_hours_released"] == 0
    assert out["net_value"] < 0 and out["payback_month"] is None


def test_presets_are_ordered(workforce, assessments):
    nets = [run_scenario(workforce, PRESETS[p], assessments)["net_value"] for p in ("conservative", "base", "ambitious")]
    assert nets == sorted(nets)


def test_scenario_has_no_headcount_reduction_output(workforce, assessments):
    out = run_scenario(workforce, PRESETS["base"], assessments)
    assert not any("reduction" in k or "layoff" in k for k in out)
    assert "not headcount reduction targets" in out["note"]


@pytest.mark.parametrize("bad", [{"adoption_target": 1.5}, {"realisation": -0.1}, {"ramp_months": 0}])
def test_invalid_inputs_rejected(workforce, bad):
    with pytest.raises(ValueError):
        run_scenario(workforce, replace(ScenarioInput(), **bad))


def test_monte_carlo_is_ordered_and_reproducible(workforce, assessments):
    a = monte_carlo(workforce, PRESETS["base"], runs=30, seed=1, assessments=assessments)
    b = monte_carlo(workforce, PRESETS["base"], runs=30, seed=1, assessments=assessments)
    assert a == b
    assert a["net_value"]["p10"] <= a["net_value"]["p50"] <= a["net_value"]["p90"]


def test_department_adoption_suppresses_small_groups(workforce, analysis):
    rows = department_adoption(workforce, analysis, k=10_000)
    assert all(r["suppressed"] and r["active_rate"] is None and r["stage"] == "Suppressed" for r in rows)


def test_equity_report_is_hr_admin_only(workforce, analysis):
    recs = build_recommendations(workforce, analysis)
    with pytest.raises(AccessDenied):
        training_equity(workforce, recs, Viewer("consultant"))
    report = training_equity(workforce, recs, Viewer("hr_admin"))
    assert {"age_band", "gender", "flags"} <= set(report)


def test_equity_flags_a_group_left_out(workforce, analysis):
    recs = build_recommendations(workforce, analysis)
    demo = {d.employee_id: d for d in workforce.demographics}
    skewed = {k: ([] if demo[k].age_band == "45-54" else v) for k, v in recs.items()}
    report = training_equity(workforce, skewed, Viewer("hr_admin"))
    assert "age_band: 45-54" in report["flags"]


def test_report_is_aggregate_only_and_carries_the_notice(pipeline_result):
    html = render(pipeline_result)
    assert "Not for employment decisions" in html
    assert "Synthetic data" in html
    for emp in pipeline_result.workforce.employees:
        assert emp.employee_id not in html
    s = summary(pipeline_result)
    assert s["audit_chain_intact"] is True
    assert s["review_queue"] == {"pending_review": s["recommendations"]}
