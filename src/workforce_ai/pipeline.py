"""End-to-end pipeline used by the CLI, the HTML report and the dashboard."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .adoption import department_adoption, organisation_summary, training_equity
from .opportunity import RoleAssessment, TaskAssessment, assess_all
from .oversight import AuditLog, ReviewQueue
from .privacy import Viewer
from .recommend import Recommendation, build_recommendations, queue_recommendations
from .scenarios import PRESETS, monte_carlo, run_scenario
from .skills import GapAnalysis, analyse, gap_heatmap, inventory
from .synthetic import Workforce, generate_workforce
from .taxonomy import ROLE_INDEX


@dataclass
class PipelineResult:
    workforce: Workforce
    assessments: dict[str, RoleAssessment]
    analysis: GapAnalysis
    recommendations: dict[str, list[Recommendation]]
    queue: ReviewQueue
    audit: AuditLog
    adoption: list[dict[str, Any]]
    organisation: dict[str, float]
    inventory: list[dict[str, Any]]
    heatmap: dict[str, dict[str, float]]
    scenarios: dict[str, dict[str, Any]]
    uncertainty: dict[str, Any]
    equity: dict[str, Any]

    def headcount_by_role(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for e in self.workforce.employees:
            counts[e.role_id] = counts.get(e.role_id, 0) + 1
        return counts

    def top_task_opportunities(self, limit: int = 12) -> list[tuple[TaskAssessment, int, float]]:
        """Tasks ranked by total weekly hours of potential across everyone in the role."""
        counts = self.headcount_by_role()
        rows = [(t, counts.get(rid, 0), round(t.hours_per_fte_week * counts.get(rid, 0), 1)) for rid, a in self.assessments.items() for t in a.tasks]
        return sorted(rows, key=lambda r: r[2], reverse=True)[:limit]

    def role_name(self, role_id: str) -> str:
        return ROLE_INDEX[role_id].name


def run(n: int = 600, seed: int = 7, mc_runs: int = 300) -> PipelineResult:
    workforce = generate_workforce(n=n, seed=seed)
    assessments = assess_all()
    analysis = analyse(workforce, assessments)
    recommendations = build_recommendations(workforce, analysis)
    audit = AuditLog()
    queue = queue_recommendations(workforce, recommendations, ReviewQueue(audit))
    scenarios = {name: run_scenario(workforce, preset, assessments) for name, preset in PRESETS.items()}
    return PipelineResult(
        workforce=workforce,
        assessments=assessments,
        analysis=analysis,
        recommendations=recommendations,
        queue=queue,
        audit=audit,
        adoption=department_adoption(workforce, analysis),
        organisation=organisation_summary(workforce),
        inventory=inventory(workforce),
        heatmap=gap_heatmap(workforce, analysis),
        scenarios=scenarios,
        uncertainty=monte_carlo(workforce, PRESETS["base"], runs=mc_runs, assessments=assessments),
        equity=training_equity(workforce, recommendations, Viewer("hr_admin")),
    )
