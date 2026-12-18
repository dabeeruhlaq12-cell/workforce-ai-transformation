"""Workforce productivity scenario model.

Turns the task-level opportunity assessment into a 12-month view of capacity
released, its value, and programme cost, under explicit assumptions:

* adoption ramps linearly to a target share of staff over ``ramp_months``;
* only ``realisation`` of the assessed potential is actually captured
  (tools, habits and process change rarely deliver the theoretical maximum);
* only ``reinvestment_share`` of released hours is counted as value, because
  freed time has value only when it is redeployed to useful work;
* costs include licences, the paid time people spend learning, and a fixed
  monthly programme cost (change management, governance, enablement).

Capacity is reported in hours and FTE-equivalents of *capacity to redeploy*.
The model has no headcount-reduction lever by design.
"""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass, replace
from statistics import quantiles
from typing import Any

from .guardrails import check_purpose
from .opportunity import HOURS_PER_WEEK, RoleAssessment, assess_all
from .synthetic import Workforce
from .taxonomy import ROLE_INDEX

WEEKS_PER_MONTH = 52 / 12


@dataclass(frozen=True)
class ScenarioInput:
    name: str = "Base"
    adoption_target: float = 0.70
    ramp_months: int = 6
    realisation: float = 0.45
    reinvestment_share: float = 0.60
    licence_cost_per_user_month: float = 30.0
    training_hours_per_user: float = 12.0
    programme_cost_per_month: float = 25_000.0
    horizon_months: int = 12

    def validate(self) -> None:
        for field_name in ("adoption_target", "realisation", "reinvestment_share"):
            value = getattr(self, field_name)
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{field_name} must be between 0 and 1, got {value}")
        if self.ramp_months < 1 or self.horizon_months < 1:
            raise ValueError("ramp_months and horizon_months must be at least 1")


PRESETS: dict[str, ScenarioInput] = {
    "conservative": ScenarioInput("Conservative", adoption_target=0.50, ramp_months=9, realisation=0.30, reinvestment_share=0.50),
    "base": ScenarioInput("Base"),
    "ambitious": ScenarioInput("Ambitious", adoption_target=0.85, ramp_months=4, realisation=0.60, reinvestment_share=0.70),
}

CAPACITY_NOTE = (
    "FTE-equivalent figures describe capacity available to redeploy to higher-value work, "
    "quality and learning. They are not headcount reduction targets."
)


def _role_headcount(workforce: Workforce) -> dict[str, int]:
    counts: dict[str, int] = {}
    for e in workforce.employees:
        counts[e.role_id] = counts.get(e.role_id, 0) + 1
    return counts


def run_scenario(workforce: Workforce, scenario: ScenarioInput, assessments: dict[str, RoleAssessment] | None = None) -> dict[str, Any]:
    check_purpose("scenario_modelling")
    scenario.validate()
    assessments = assessments or assess_all()
    headcount = _role_headcount(workforce)
    months: list[dict[str, float]] = []
    cumulative_net = 0.0
    payback_month: int | None = None
    by_department: dict[str, dict[str, float]] = {}

    for m in range(1, scenario.horizon_months + 1):
        adoption = scenario.adoption_target * min(1.0, m / scenario.ramp_months)
        hours = value = licence = learning = users = 0.0
        for role_id, n in headcount.items():
            role = ROLE_INDEX[role_id]
            role_users = n * adoption
            role_hours = role_users * assessments[role_id].hours_per_fte_week * scenario.realisation * WEEKS_PER_MONTH
            hours += role_hours
            value += role_hours * scenario.reinvestment_share * role.loaded_hourly_cost
            licence += role_users * scenario.licence_cost_per_user_month
            users += role_users
            new_users = max(0.0, role_users - n * scenario.adoption_target * min(1.0, (m - 1) / scenario.ramp_months))
            learning += new_users * scenario.training_hours_per_user * role.loaded_hourly_cost
            dept = by_department.setdefault(role.department, {"hours": 0.0, "value": 0.0, "headcount": 0.0})
            dept["hours"] += role_hours
            dept["value"] += role_hours * scenario.reinvestment_share * role.loaded_hourly_cost
            if m == 1:
                dept["headcount"] += n
        cost = licence + learning + scenario.programme_cost_per_month
        net = value - cost
        cumulative_net += net
        if payback_month is None and cumulative_net >= 0:
            payback_month = m
        months.append(
            {
                "month": m,
                "adoption": round(adoption, 3),
                "active_users": round(users, 1),
                "hours_released": round(hours, 1),
                "value": round(value, 0),
                "cost": round(cost, 0),
                "net": round(net, 0),
                "cumulative_net": round(cumulative_net, 0),
            }
        )

    total_hours = sum(x["hours_released"] for x in months)
    total_value = sum(x["value"] for x in months)
    total_cost = sum(x["cost"] for x in months)
    fte_month = HOURS_PER_WEEK * WEEKS_PER_MONTH
    steady = months[-1]["hours_released"] / fte_month
    return {
        "scenario": asdict(scenario),
        "months": months,
        "total_hours_released": round(total_hours, 0),
        "steady_state_fte_capacity": round(steady, 1),
        "total_value": round(total_value, 0),
        "total_cost": round(total_cost, 0),
        "net_value": round(total_value - total_cost, 0),
        "roi": round((total_value - total_cost) / total_cost, 2) if total_cost else None,
        "payback_month": payback_month,
        "by_department": {
            d: {"hours": round(v["hours"], 0), "value": round(v["value"], 0), "headcount": v["headcount"]} for d, v in sorted(by_department.items())
        },
        "note": CAPACITY_NOTE,
    }


def monte_carlo(
    workforce: Workforce,
    scenario: ScenarioInput,
    runs: int = 500,
    seed: int = 11,
    assessments: dict[str, RoleAssessment] | None = None,
) -> dict[str, Any]:
    """Sample uncertain inputs (realisation, adoption, reinvestment) and report P10/P50/P90."""
    rng = random.Random(seed)
    assessments = assessments or assess_all()
    nets: list[float] = []
    hours: list[float] = []
    for _ in range(runs):
        sample = replace(
            scenario,
            realisation=min(1.0, max(0.0, rng.triangular(scenario.realisation * 0.5, scenario.realisation * 1.3, scenario.realisation))),
            adoption_target=min(
                1.0, max(0.0, rng.triangular(scenario.adoption_target * 0.7, min(1.0, scenario.adoption_target * 1.1), scenario.adoption_target))
            ),
            reinvestment_share=min(
                1.0,
                max(0.0, rng.triangular(scenario.reinvestment_share * 0.6, min(1.0, scenario.reinvestment_share * 1.2), scenario.reinvestment_share)),
            ),
        )
        result = run_scenario(workforce, sample, assessments)
        nets.append(result["net_value"])
        hours.append(result["total_hours_released"])
    q_net = quantiles(nets, n=10)
    q_hours = quantiles(hours, n=10)
    return {
        "runs": runs,
        "net_value": {"p10": round(q_net[0]), "p50": round(q_net[4]), "p90": round(q_net[8])},
        "hours_released": {"p10": round(q_hours[0]), "p50": round(q_hours[4]), "p90": round(q_hours[8])},
        "probability_net_positive": round(sum(1 for n in nets if n > 0) / runs, 3),
    }
