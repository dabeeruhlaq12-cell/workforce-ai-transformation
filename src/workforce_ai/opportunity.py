"""Task-level and role-level AI opportunity assessment.

The scoring rubric is deliberately simple and fully explainable. Every score
comes with the factor contributions and the rule that set its classification,
so an HR partner or consultant can see exactly why a task was rated the way it
was, and change the inputs when they disagree.

An opportunity is a statement about *tasks*, not about people. Time freed on a
task is capacity to redeploy (to backlog, quality, customers, learning); this
module never estimates headcount reductions.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .taxonomy import ROLES, Role, Task

WEIGHTS: dict[str, float] = {
    "repetitive": 0.30,
    "digital": 0.25,
    "ai_maturity": 0.25,
    "low_judgment": 0.20,
}

AUTOMATE = "Automate with human review"
AUGMENT = "Augment"
HUMAN_LED = "Human-led"
PROTECTED = "Human decision (protected)"

# Share of a task's time that could realistically be saved at full exposure.
CEILINGS: dict[str, float] = {AUTOMATE: 0.50, AUGMENT: 0.30, HUMAN_LED: 0.05, PROTECTED: 0.0}
HIGH_RISK_AUGMENT_CEILING = 0.20
HOURS_PER_WEEK = 40.0


def _norm(value: int) -> float:
    return (value - 1) / 4


@dataclass(frozen=True)
class TaskAssessment:
    role_id: str
    task: str
    share: float
    exposure: float
    classification: str
    time_saving: float  # expected share of the task's time saved, 0..1
    hours_per_fte_week: float  # hours per full-time person per week
    contributions: dict[str, float]
    rationale: tuple[str, ...]
    requires_review: bool
    skills: tuple[str, ...]


@dataclass
class RoleAssessment:
    role: Role
    tasks: list[TaskAssessment] = field(default_factory=list)

    @property
    def hours_per_fte_week(self) -> float:
        return round(sum(t.hours_per_fte_week for t in self.tasks), 2)

    @property
    def capacity_share(self) -> float:
        return round(self.hours_per_fte_week / HOURS_PER_WEEK, 3)

    @property
    def ai_touched_share(self) -> float:
        """Share of working time spent on tasks rated Automate or Augment."""
        return round(sum(t.share for t in self.tasks if t.classification in (AUTOMATE, AUGMENT)), 3)

    @property
    def protected_share(self) -> float:
        return round(sum(t.share for t in self.tasks if t.classification == PROTECTED), 3)


def assess_task(role_id: str, task: Task) -> TaskAssessment:
    contributions = {
        "repetitive": WEIGHTS["repetitive"] * _norm(task.repetitive),
        "digital": WEIGHTS["digital"] * _norm(task.digital),
        "ai_maturity": WEIGHTS["ai_maturity"] * _norm(task.ai_maturity),
        "low_judgment": WEIGHTS["low_judgment"] * _norm(6 - task.judgment),
    }
    exposure = round(sum(contributions.values()), 3)
    rationale: list[str] = [
        f"Exposure {exposure:.2f} = repetitive {contributions['repetitive']:.2f} + digital {contributions['digital']:.2f}"
        f" + AI maturity {contributions['ai_maturity']:.2f} + low judgement {contributions['low_judgment']:.2f}."
    ]
    ceiling: float
    if task.protected:
        classification = PROTECTED
        ceiling = CEILINGS[PROTECTED]
        rationale.append("This task is a decision about someone's employment. Policy keeps it with people: AI must not make or rank these decisions.")
    elif exposure >= 0.70 and task.judgment <= 2 and task.error_cost <= 3:
        classification = AUTOMATE
        ceiling = CEILINGS[AUTOMATE]
        rationale.append("High exposure, low judgement and a recoverable error cost: candidate for automation with a person checking outputs.")
    elif exposure >= 0.45:
        classification = AUGMENT
        ceiling = CEILINGS[AUGMENT]
        rationale.append("Moderate exposure: AI drafts or assists, a person stays in charge of the result.")
        if task.error_cost >= 4:
            ceiling = HIGH_RISK_AUGMENT_CEILING
            rationale.append(f"Error cost is {task.error_cost}/5, so expert review is mandatory and the saving ceiling drops to {ceiling:.0%}.")
    else:
        classification = HUMAN_LED
        ceiling = CEILINGS[HUMAN_LED]
        rationale.append("Low exposure or heavy judgement: people lead; AI is limited to small supporting steps.")

    time_saving = round(exposure * ceiling, 3)
    hours = round(task.share * HOURS_PER_WEEK * time_saving, 2)
    rationale.append(f"Expected time saving {time_saving:.0%} of this task ({hours:.1f} h per full-time person per week).")
    requires_review = classification != HUMAN_LED
    return TaskAssessment(
        role_id=role_id,
        task=task.name,
        share=task.share,
        exposure=exposure,
        classification=classification,
        time_saving=time_saving,
        hours_per_fte_week=hours,
        contributions={k: round(v, 3) for k, v in contributions.items()},
        rationale=tuple(rationale),
        requires_review=requires_review,
        skills=task.skills,
    )


def assess_role(role: Role) -> RoleAssessment:
    return RoleAssessment(role=role, tasks=[assess_task(role.id, t) for t in role.tasks])


def assess_all(roles: tuple[Role, ...] = ROLES) -> dict[str, RoleAssessment]:
    return {r.id: assess_role(r) for r in roles}
