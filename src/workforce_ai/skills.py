"""Skills inventory, future role profiles and skills-gap analysis.

The *future* profile of a role is derived from its opportunity assessment by
three written rules (see :func:`future_profile`), so every target level has a
reason a person can read and dispute.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from statistics import mean

from .opportunity import AUGMENT, AUTOMATE, HUMAN_LED, PROTECTED, RoleAssessment, assess_all
from .synthetic import Employee, Workforce
from .taxonomy import AI_BASELINE_PROFILE, ROLE_INDEX, SKILL_INDEX, SKILLS

EVIDENCE_CONFIDENCE = {"self-assessed": 0.6, "manager-validated": 0.85, "certified": 1.0}


@dataclass(frozen=True)
class TargetLevel:
    skill_id: str
    current_requirement: int
    target: int
    reasons: tuple[str, ...]


def future_profile(assessment: RoleAssessment) -> dict[str, TargetLevel]:
    """Derive the AI-augmented target profile for a role.

    Rule 1: every role gets the AI baseline (AI literacy, prompting, output review,
            data privacy at Working level; responsible AI at Awareness).
    Rule 2: roles where at least half of working time is on Automate/Augment tasks
            need workflow automation at Working level and output review at Proficient.
    Rule 3: skills used in Human-led or protected tasks go up one level (max Expert),
            because freed time moves toward judgement-heavy work.
    """
    role = assessment.role
    reasons: dict[str, list[str]] = defaultdict(list)
    target: dict[str, int] = dict(role.profile)

    def raise_to(skill_id: str, level: int, reason: str) -> None:
        if target.get(skill_id, 0) < level:
            target[skill_id] = level
            reasons[skill_id].append(reason)

    for skill_id, level in AI_BASELINE_PROFILE.items():
        raise_to(skill_id, level, "AI baseline for every role")

    if assessment.ai_touched_share >= 0.5:
        share = f"{assessment.ai_touched_share:.0%} of time is on tasks AI will automate or augment"
        raise_to("workflow_automation", 2, share)
        raise_to("ai_output_review", 3, share)

    for task in assessment.tasks:
        if task.classification in (HUMAN_LED, PROTECTED):
            for skill_id in task.skills:
                if skill_id in role.profile:
                    raise_to(skill_id, min(4, role.profile[skill_id] + 1), f"more time on '{task.task}'")

    return {
        skill_id: TargetLevel(skill_id, role.profile.get(skill_id, 0), level, tuple(reasons.get(skill_id, ("current role requirement",))))
        for skill_id, level in sorted(target.items())
    }


def skill_importance(assessment: RoleAssessment) -> dict[str, float]:
    """How much of the role's time depends on each skill (task share, plus a floor for AI baseline skills)."""
    importance: dict[str, float] = defaultdict(float)
    for task in assessment.tasks:
        for skill_id in task.skills:
            importance[skill_id] += task.share
    for skill_id in AI_BASELINE_PROFILE:
        importance[skill_id] = max(importance[skill_id], 0.3)
    if assessment.ai_touched_share >= 0.5:
        importance["workflow_automation"] = max(importance["workflow_automation"], assessment.ai_touched_share)
        importance["ai_output_review"] = max(importance["ai_output_review"], assessment.ai_touched_share)
    return dict(importance)


@dataclass(frozen=True)
class SkillGap:
    employee_id: str
    role_id: str
    skill_id: str
    current: int
    target: int
    gap: int
    importance: float
    evidence: str
    confidence: float
    reasons: tuple[str, ...]

    @property
    def priority(self) -> float:
        return round(self.gap * (0.5 + self.importance), 3)


def employee_gaps(employee: Employee, targets: dict[str, TargetLevel], importance: dict[str, float]) -> list[SkillGap]:
    gaps: list[SkillGap] = []
    for skill_id, tgt in targets.items():
        record = employee.skills.get(skill_id)
        current = record.level if record else 0
        if current >= tgt.target:
            continue
        evidence = record.evidence if record else "no record"
        gaps.append(
            SkillGap(
                employee_id=employee.employee_id,
                role_id=employee.role_id,
                skill_id=skill_id,
                current=current,
                target=tgt.target,
                gap=tgt.target - current,
                importance=round(importance.get(skill_id, 0.1), 3),
                evidence=evidence,
                confidence=EVIDENCE_CONFIDENCE.get(evidence, 0.4),
                reasons=tgt.reasons,
            )
        )
    return sorted(gaps, key=lambda g: g.priority, reverse=True)


def readiness(employee: Employee, targets: dict[str, TargetLevel]) -> float:
    """Share of target skill levels already met (0..1)."""
    needed = sum(t.target for t in targets.values())
    if needed == 0:
        return 1.0
    met = sum(min(employee.skills[s].level if s in employee.skills else 0, t.target) for s, t in targets.items())
    return round(met / needed, 3)


@dataclass
class GapAnalysis:
    targets: dict[str, dict[str, TargetLevel]]
    importance: dict[str, dict[str, float]]
    gaps: dict[str, list[SkillGap]]
    readiness: dict[str, float]


def analyse(workforce: Workforce, assessments: dict[str, RoleAssessment] | None = None) -> GapAnalysis:
    assessments = assessments or assess_all()
    targets = {rid: future_profile(a) for rid, a in assessments.items()}
    importance = {rid: skill_importance(a) for rid, a in assessments.items()}
    gaps: dict[str, list[SkillGap]] = {}
    ready: dict[str, float] = {}
    for emp in workforce.employees:
        gaps[emp.employee_id] = employee_gaps(emp, targets[emp.role_id], importance[emp.role_id])
        ready[emp.employee_id] = readiness(emp, targets[emp.role_id])
    return GapAnalysis(targets, importance, gaps, ready)


def inventory(workforce: Workforce) -> list[dict[str, object]]:
    """Organisation-wide skills inventory: one row per skill with coverage and depth."""
    rows: list[dict[str, object]] = []
    n = len(workforce.employees)
    for skill in SKILLS:
        levels = [e.skills[skill.id].level for e in workforce.employees if skill.id in e.skills]
        validated = sum(1 for e in workforce.employees if skill.id in e.skills and e.skills[skill.id].evidence != "self-assessed")
        rows.append(
            {
                "skill_id": skill.id,
                "skill": skill.name,
                "category": skill.category,
                "people_with_record": len(levels),
                "coverage": round(len(levels) / n, 3) if n else 0.0,
                "proficient_or_above": sum(1 for lv in levels if lv >= 3),
                "mean_level": round(mean(levels), 2) if levels else 0.0,
                "validated_share": round(validated / len(levels), 3) if levels else 0.0,
            }
        )
    return rows


def gap_heatmap(workforce: Workforce, analysis: GapAnalysis) -> dict[str, dict[str, float]]:
    """Department x skill: mean gap (levels) across people whose role targets that skill."""
    sums: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    for emp in workforce.employees:
        targets = analysis.targets[emp.role_id]
        for skill_id, tgt in targets.items():
            current = emp.skills[skill_id].level if skill_id in emp.skills else 0
            sums[emp.department][skill_id].append(max(0, tgt.target - current))
    return {dept: {s: round(mean(v), 2) for s, v in skills.items()} for dept, skills in sums.items()}


def role_summary(role_id: str, assessments: dict[str, RoleAssessment]) -> dict[str, object]:
    a = assessments[role_id]
    return {
        "role_id": role_id,
        "role": ROLE_INDEX[role_id].name,
        "department": ROLE_INDEX[role_id].department,
        "hours_per_fte_week": a.hours_per_fte_week,
        "ai_touched_share": a.ai_touched_share,
        "protected_share": a.protected_share,
        "tasks_automate": sum(1 for t in a.tasks if t.classification == AUTOMATE),
        "tasks_augment": sum(1 for t in a.tasks if t.classification == AUGMENT),
    }


def skill_name(skill_id: str) -> str:
    return SKILL_INDEX[skill_id].name if skill_id in SKILL_INDEX else skill_id
