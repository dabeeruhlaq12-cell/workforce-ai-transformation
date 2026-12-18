"""Privacy controls: role-based access, small-group suppression and PII redaction."""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from statistics import mean
from typing import Any

K_MIN_GROUP = 5  # aggregates over fewer people than this are suppressed

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "hr_admin": frozenset({"view_individual", "approve", "aggregates", "audit_log", "fairness_report"}),
    "people_manager": frozenset({"view_individual", "approve", "aggregates"}),
    "employee": frozenset({"view_individual", "aggregates", "contest"}),
    "consultant": frozenset({"aggregates"}),
    "executive": frozenset({"aggregates"}),
}


class AccessDenied(PermissionError):
    pass


@dataclass(frozen=True)
class Viewer:
    role: str
    department: str | None = None  # scope for people managers
    employee_id: str | None = None  # identity for employees

    def __post_init__(self) -> None:
        if self.role not in ROLE_PERMISSIONS:
            raise ValueError(f"unknown viewer role {self.role!r}")
        if self.role == "people_manager" and not self.department:
            raise ValueError("a people manager must be scoped to a department")
        if self.role == "employee" and not self.employee_id:
            raise ValueError("an employee viewer needs an employee_id")

    def can(self, permission: str) -> bool:
        return permission in ROLE_PERMISSIONS[self.role]


def require(viewer: Viewer, permission: str) -> None:
    if not viewer.can(permission):
        raise AccessDenied(f"role '{viewer.role}' lacks '{permission}'")


def can_view_employee(viewer: Viewer, employee_id: str, department: str) -> bool:
    if not viewer.can("view_individual"):
        return False
    if viewer.role == "hr_admin":
        return True
    if viewer.role == "people_manager":
        return viewer.department == department
    return viewer.employee_id == employee_id


def can_decide_for(viewer: Viewer, department: str) -> bool:
    """Who may approve, reject or modify a recommendation for someone in `department`."""
    if not viewer.can("approve"):
        return False
    return viewer.role == "hr_admin" or viewer.department == department


def aggregate(
    records: Iterable[Any],
    key: Callable[[Any], str],
    metrics: dict[str, Callable[[Any], float]],
    k: int = K_MIN_GROUP,
) -> list[dict[str, Any]]:
    """Group records and compute mean metrics, suppressing any group smaller than k."""
    groups: dict[str, list[Any]] = defaultdict(list)
    for r in records:
        groups[key(r)].append(r)
    rows: list[dict[str, Any]] = []
    for name in sorted(groups):
        members = groups[name]
        row: dict[str, Any] = {"group": name, "n": len(members), "suppressed": len(members) < k}
        for metric, fn in metrics.items():
            row[metric] = None if row["suppressed"] else round(mean(fn(m) for m in members), 3)
        if row["suppressed"]:
            row["n"] = f"<{k}"
        rows.append(row)
    return rows


_PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    ("AADHAAR", re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b")),
    ("CARD", re.compile(r"\b(?:\d[ -]?){13,16}\b")),
    ("PHONE", re.compile(r"(?:\+?\d{1,3}[\s-]?)?\b\d{5}[\s-]?\d{5}\b")),
    ("PHONE", re.compile(r"(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{2,5}\)?[\s-]?)\d{3,5}[\s-]?\d{4}\b")),
    ("PAN", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")),
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("EMPLOYEE_ID", re.compile(r"\bE-[0-9a-f]{10}\b")),
)


def redact_pii(text: str) -> tuple[str, list[str]]:
    """Replace common identifiers with placeholders. Returns the text and the kinds found.

    Pattern matching cannot catch everything (names, for example), so redaction
    is one layer of protection, not a guarantee: the assistant also avoids
    storing raw questions and tells users not to enter personal details.
    """
    found: list[str] = []
    for label, pattern in _PII_PATTERNS:
        text, count = pattern.subn(f"[{label}]", text)
        if count and label not in found:
            found.append(label)
    return text, found
