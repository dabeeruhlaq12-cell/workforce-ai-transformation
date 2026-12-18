"""Department AI-adoption metrics and a training-equity check, both aggregate-only."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from .guardrails import check_purpose
from .privacy import K_MIN_GROUP, Viewer, aggregate, require
from .recommend import Recommendation
from .skills import GapAnalysis
from .synthetic import Workforce


def stage(active_rate: float | None) -> str:
    if active_rate is None:
        return "Suppressed"
    if active_rate >= 0.6:
        return "Embedded"
    if active_rate >= 0.35:
        return "Scaling"
    if active_rate >= 0.1:
        return "Piloting"
    return "Not started"


def department_adoption(workforce: Workforce, analysis: GapAnalysis | None = None, k: int = K_MIN_GROUP) -> list[dict[str, Any]]:
    """One row per department. Groups smaller than k are suppressed."""
    check_purpose("adoption_tracking")
    readiness = analysis.readiness if analysis else {}
    rows = aggregate(
        workforce.adoption,
        key=lambda a: a.department,
        metrics={
            "licensed_rate": lambda a: float(a.licensed),
            "active_rate": lambda a: float(a.active_weeks_last_8 >= 4),
            "use_cases": lambda a: float(a.use_cases),
            "ai_101_rate": lambda a: float(a.ai_101_completed),
            "hours_saved_reported": lambda a: a.self_reported_hours_saved_per_week,
            "sentiment": lambda a: float(a.sentiment),
            "readiness": lambda a: readiness.get(a.employee_id, 0.0),
        },
        k=k,
    )
    for row in rows:
        row["department"] = row.pop("group")
        row["stage"] = stage(row["active_rate"])
        if not analysis:
            row.pop("readiness")
    return rows


def organisation_summary(workforce: Workforce) -> dict[str, float]:
    n = len(workforce.adoption)
    licensed = [a for a in workforce.adoption if a.licensed]
    return {
        "employees": n,
        "licensed_rate": round(len(licensed) / n, 3),
        "active_rate": round(sum(a.active_weeks_last_8 >= 4 for a in workforce.adoption) / n, 3),
        "active_rate_of_licensed": round(sum(a.active_weeks_last_8 >= 4 for a in licensed) / max(1, len(licensed)), 3),
        "ai_101_rate": round(sum(a.ai_101_completed for a in workforce.adoption) / n, 3),
        "mean_reported_hours_saved_licensed": round(sum(a.self_reported_hours_saved_per_week for a in licensed) / max(1, len(licensed)), 2),
    }


def training_equity(
    workforce: Workforce,
    recs: dict[str, list[Recommendation]],
    viewer: Viewer,
    k: int = K_MIN_GROUP,
    threshold: float = 0.8,
) -> dict[str, Any]:
    """Check that training is being offered fairly across demographic bands.

    Uses the restricted demographics table, in aggregate only, and only for HR
    administrators. A group whose recommendation rate is below `threshold` times
    the highest group's rate is flagged for a person to investigate (a screening
    heuristic adapted from the four-fifths rule, not a legal test).
    """
    require(viewer, "fairness_report")
    check_purpose("development_planning")
    demo = {d.employee_id: d for d in workforce.demographics}
    out: dict[str, Any] = {}
    for attribute in ("age_band", "gender"):
        groups: dict[str, list[str]] = defaultdict(list)
        for emp in workforce.employees:
            groups[getattr(demo[emp.employee_id], attribute)].append(emp.employee_id)
        rows: list[dict[str, Any]] = []
        for name in sorted(groups):
            ids = groups[name]
            if len(ids) < k:
                rows.append({"group": name, "n": f"<{k}", "rate": None, "mean_hours": None, "suppressed": True})
                continue
            rate = sum(1 for i in ids if recs.get(i)) / len(ids)
            hours = sum(sum(r.hours for r in recs.get(i, [])) for i in ids) / len(ids)
            rows.append({"group": name, "n": len(ids), "rate": round(rate, 3), "mean_hours": round(hours, 2), "suppressed": False})
        top_rate = max((r["rate"] for r in rows if r["rate"] is not None), default=0.0)
        top_hours = max((r["mean_hours"] for r in rows if r["mean_hours"] is not None), default=0.0)
        for r in rows:
            if r["rate"] is None or not top_rate or not top_hours:
                r["ratio_to_top"], r["flag"] = None, False
                continue
            # the lower of the two ratios: share of people offered training, and hours offered per person
            r["ratio_to_top"] = round(min(r["rate"] / top_rate, r["mean_hours"] / top_hours), 3)
            r["flag"] = r["ratio_to_top"] < threshold
        out[attribute] = rows
    out["flags"] = [f"{attr}: {r['group']}" for attr in ("age_band", "gender") for r in out[attr] if r["flag"]]
    return out
