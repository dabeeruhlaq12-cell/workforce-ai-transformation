"""Synthetic training catalogue.

Each skill gets a foundations course (to "Working", level 2) and a practitioner
course (to "Proficient", level 3); a few skills also get an expert track
(level 4). Providers, hours and costs are synthetic placeholders that an L&D
team would replace with its own catalogue.
"""

from __future__ import annotations

from dataclasses import dataclass

from .taxonomy import SKILLS


@dataclass(frozen=True)
class Course:
    id: str
    title: str
    skill_id: str
    from_level: int  # learner should be at least this level to start
    to_level: int  # level the course is designed to reach
    hours: int
    format: str  # "self-paced", "cohort" or "on-the-job"
    cost_usd: int


# Hand-written titles for the AI skills the transformation depends on most.
_TITLES: dict[str, tuple[str, str]] = {
    "ai_literacy": ("AI 101: what generative AI can and cannot do", "AI in your role: patterns, limits and good habits"),
    "prompt_engineering": ("Writing clear instructions and context for AI tools", "Prompt and context design for repeatable work"),
    "ai_output_review": ("Checking AI output: accuracy, sources and bias", "Review protocols for AI-assisted decisions"),
    "workflow_automation": ("Automating a workflow with no-code tools", "Designing human-in-the-loop automations"),
    "responsible_ai": ("Responsible AI essentials", "AI risk assessment in practice"),
    "data_privacy": ("Handling personal data safely", "Privacy by design for AI use cases"),
}

_HOURS = {2: 6, 3: 14, 4: 24}
_COST = {2: 0, 3: 350, 4: 900}
_FORMAT = {2: "self-paced", 3: "cohort", 4: "on-the-job"}
_EXPERT_TRACK = {"workflow_automation", "ai_output_review", "python", "system_design", "contract_review", "coaching"}


def _build_catalog() -> tuple[Course, ...]:
    courses: list[Course] = []
    for skill in SKILLS:
        foundation, practitioner = _TITLES.get(skill.id, (f"{skill.name}: foundations", f"{skill.name}: practitioner"))
        courses.append(Course(f"{skill.id}-201", foundation, skill.id, 0, 2, _HOURS[2], _FORMAT[2], _COST[2]))
        courses.append(Course(f"{skill.id}-301", practitioner, skill.id, 2, 3, _HOURS[3], _FORMAT[3], _COST[3]))
        if skill.id in _EXPERT_TRACK:
            courses.append(Course(f"{skill.id}-401", f"{skill.name}: expert project", skill.id, 3, 4, _HOURS[4], _FORMAT[4], _COST[4]))
    return tuple(courses)


COURSES: tuple[Course, ...] = _build_catalog()
COURSE_INDEX: dict[str, Course] = {c.id: c for c in COURSES}


def courses_for(skill_id: str) -> list[Course]:
    return sorted((c for c in COURSES if c.skill_id == skill_id), key=lambda c: c.to_level)
