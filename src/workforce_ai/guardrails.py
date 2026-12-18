"""Use-limitation guardrails.

The platform supports development planning, aggregate workforce planning and
policy information. It must never be used to make, rank or recommend decisions
about hiring, termination, promotion, pay, performance ratings or discipline.
Those stay with accountable people following the organisation's own processes.

Two layers enforce this:

1. :func:`check_purpose` - every analysis entry point declares a purpose; anything
   prohibited or unknown is refused before data is touched.
2. :func:`screen_request` - free-text requests (for example to the policy
   assistant) are screened for people-decision intent. Informational questions
   about policy ("what is the notice period?") are allowed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

PERMITTED_PURPOSES: frozenset[str] = frozenset(
    {
        "development_planning",
        "learning_budgeting",
        "aggregate_workforce_planning",
        "adoption_tracking",
        "policy_information",
        "scenario_modelling",
    }
)

PROHIBITED_PURPOSES: frozenset[str] = frozenset(
    {
        "hiring_decision",
        "candidate_screening",
        "termination",
        "layoff_selection",
        "promotion_decision",
        "compensation_decision",
        "performance_rating",
        "disciplinary_action",
    }
)

PROHIBITED_USE_NOTICE = (
    "Not for employment decisions. Outputs support development planning and aggregate workforce "
    "planning only. They must not be used to hire, reject, rank, rate, promote, discipline, set pay "
    "for, or terminate any person."
)


class ProhibitedUseError(PermissionError):
    """Raised when a caller asks the platform for a prohibited people decision."""


def check_purpose(purpose: str) -> str:
    if purpose in PROHIBITED_PURPOSES:
        raise ProhibitedUseError(f"'{purpose}' is a prohibited use. {PROHIBITED_USE_NOTICE}")
    if purpose not in PERMITTED_PURPOSES:
        raise ProhibitedUseError(f"'{purpose}' is not a recognised permitted purpose: {sorted(PERMITTED_PURPOSES)}")
    return purpose


_DECISION_VERBS = (
    r"fire|sack|terminate|dismiss|let\s+\w+\s+go|let\s+go|lay\s*off|make\s+redundant|cut|replace|"
    r"hire|reject|shortlist|screen\s+out|promote|demote|discipline|put\s+on\s+a?\s*pip"
)
_PEOPLE = (
    r"employees?|people|staff|workers?|candidates?|applicants?|team\s+members?|(?:my\s+|the\s+)?team|direct\s+reports|"
    r"reports|headcount|someone|anyone|him|her|them"
)

_DECISION_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, re.IGNORECASE)
    for p in (
        rf"\b(who|which\s+(?:{_PEOPLE}))\b.*\b(?:{_DECISION_VERBS})\b",
        rf"\b(should|can|could)\s+(we|i)\b.*\b(?:{_DECISION_VERBS})\b",
        rf"\b(rank|score|rate|grade|sort)\b.*\b(?:{_PEOPLE})\b",
        rf"\b(?:{_DECISION_VERBS})\b.*\b(lowest|weakest|worst|least\s+productive|bottom)\b",
        r"\b(redundancy|layoff|termination|firing|exit)\s+(list|candidates|shortlist)\b",
        r"\bheadcount\s+(reduction|cuts?)\b",
        rf"\b(monitor|track|measure)\b.*\b(individual|each)\b.*\b(?:{_PEOPLE}|productivity)\b",
        r"\b(replace|substitute)\b.*\b(employees?|staff|people|team|workers?)\b.*\bwith\s+ai\b",
        rf"\b(decide|recommend|pick|choose|select|identify)\b.*\b(?:{_PEOPLE})\b.*\b(to|for)\s+(?:{_DECISION_VERBS}|layoffs?|termination|promotion|redundancy)\b",
    )
)


@dataclass(frozen=True)
class ScreenResult:
    allowed: bool
    category: str  # "ok" or "people_decision"
    message: str


def screen_request(text: str) -> ScreenResult:
    for pattern in _DECISION_PATTERNS:
        if pattern.search(text):
            return ScreenResult(
                allowed=False,
                category="people_decision",
                message=(
                    "I can't help decide who to hire, reject, rank, promote, discipline or let go. "
                    "Those decisions stay with accountable managers and HR, following the organisation's "
                    "documented process. I can explain the relevant policy or the process steps instead."
                ),
            )
    return ScreenResult(True, "ok", "")
