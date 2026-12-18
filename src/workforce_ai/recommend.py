"""Personalised, explainable training recommendations.

For each person the engine walks their highest-priority skill gaps, picks the
smallest catalogue step that moves them toward the target, and stops at their
quarterly learning-hours budget. Each recommendation says which gap it closes,
why the target exists, and which tasks in the role depend on it.

Recommendations are proposals: they enter the review queue as
``pending_review`` and are only shown to the employee once a manager or HR
approves them. Employees can decline or contest them.
"""

from __future__ import annotations

from dataclasses import dataclass

from .catalog import Course, courses_for
from .guardrails import PROHIBITED_USE_NOTICE, check_purpose
from .oversight import ReviewItem, ReviewQueue
from .skills import GapAnalysis, SkillGap, skill_name
from .synthetic import Employee, Workforce
from .taxonomy import ROLE_INDEX


@dataclass(frozen=True)
class Recommendation:
    employee_id: str
    skill_id: str
    course_id: str
    course_title: str
    hours: int
    from_level: int
    to_level: int
    target: int
    priority: float
    explanation: str
    evidence_note: str

    def as_payload(self) -> dict[str, object]:
        return {
            "skill": skill_name(self.skill_id),
            "course_id": self.course_id,
            "course": self.course_title,
            "hours": self.hours,
            "from_level": self.from_level,
            "to_level": self.to_level,
            "target": self.target,
            "priority": self.priority,
            "explanation": self.explanation,
            "evidence_note": self.evidence_note,
            "notice": PROHIBITED_USE_NOTICE,
        }


def _next_course(gap: SkillGap) -> Course | None:
    options = [c for c in courses_for(gap.skill_id) if c.from_level <= gap.current < c.to_level]
    return min(options, key=lambda c: c.to_level) if options else None


def _tasks_using(role_id: str, skill_id: str) -> list[str]:
    return [t.name for t in ROLE_INDEX[role_id].tasks if skill_id in t.skills]


def recommend_for(employee: Employee, gaps: list[SkillGap], max_items: int = 3) -> list[Recommendation]:
    budget = employee.learning_hours_per_quarter
    picks: list[Recommendation] = []
    for gap in gaps:
        if len(picks) >= max_items:
            break
        course = _next_course(gap)
        if course is None or course.hours > budget:
            continue
        tasks = _tasks_using(employee.role_id, gap.skill_id)
        task_text = f" It is used in: {', '.join(tasks[:3])}." if tasks else ""
        explanation = (
            f"{skill_name(gap.skill_id)} is at level {gap.current}; the role target is {gap.target} "
            f"({'; '.join(gap.reasons)}). This course takes you to level {course.to_level}.{task_text}"
        )
        evidence_note = (
            f"Current level is {gap.evidence} (confidence {gap.confidence:.0%}). If it looks wrong, ask for a re-assessment before starting."
        )
        picks.append(
            Recommendation(
                employee_id=employee.employee_id,
                skill_id=gap.skill_id,
                course_id=course.id,
                course_title=course.title,
                hours=course.hours,
                from_level=gap.current,
                to_level=course.to_level,
                target=gap.target,
                priority=gap.priority,
                explanation=explanation,
                evidence_note=evidence_note,
            )
        )
        budget -= course.hours
    return picks


def build_recommendations(workforce: Workforce, analysis: GapAnalysis, purpose: str = "development_planning") -> dict[str, list[Recommendation]]:
    check_purpose(purpose)
    return {e.employee_id: recommend_for(e, analysis.gaps[e.employee_id]) for e in workforce.employees}


def queue_recommendations(workforce: Workforce, recs: dict[str, list[Recommendation]], queue: ReviewQueue) -> ReviewQueue:
    departments = {e.employee_id: e.department for e in workforce.employees}
    for emp_id, items in recs.items():
        for rec in items:
            queue.submit(
                ReviewItem(
                    item_id=f"REC-{emp_id}-{rec.course_id}",
                    kind="training_recommendation",
                    employee_id=emp_id,
                    department=departments[emp_id],
                    payload=rec.as_payload(),
                )
            )
    return queue
