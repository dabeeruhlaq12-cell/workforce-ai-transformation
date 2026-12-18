"""Deterministic synthetic workforce generator.

Produces a fictional company's employees, skill assessments, AI-tool adoption
telemetry and (in a separate, restricted table) demographic bands used only
for aggregate fairness checks. No real person's data is used or needed.

Design choices that support privacy by default:

* no names, emails or free-text fields: employees are pseudonymous tokens;
* demographics live in their own table and never travel with skill records;
* the generator is seeded, so every run with the same seed is identical.
"""

from __future__ import annotations

import csv
import hashlib
import hmac
import random
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from pathlib import Path

from .taxonomy import AI_BASELINE_PROFILE, ROLES, SKILLS, Role

EVIDENCE_TYPES = ("self-assessed", "manager-validated", "certified")
EVIDENCE_WEIGHTS = (0.6, 0.3, 0.1)
LOCATIONS = ("Bengaluru", "Pune", "Gurugram", "London", "Remote")
AGE_BANDS = ("18-24", "25-34", "35-44", "45-54", "55+")
GENDERS = ("Woman", "Man", "Non-binary", "Prefer not to say")

# How early each department joined the AI-tool rollout (affects adoption telemetry).
ROLLOUT_WAVE: dict[str, int] = {
    "Engineering": 1,
    "Customer Support": 1,
    "Marketing": 2,
    "Sales": 2,
    "Finance": 3,
    "Operations": 3,
    "People": 2,
    "Legal": 4,
}
AI_FLUENCY_BIAS: dict[str, float] = {
    "Engineering": 1.0,
    "Marketing": 0.5,
    "Customer Support": 0.3,
    "Sales": 0.2,
    "People": 0.1,
    "Finance": 0.0,
    "Operations": -0.2,
    "Legal": -0.3,
}
DEFAULT_SALT = "demo-salt-not-secret"
AS_OF = date(2026, 12, 1)


@dataclass(frozen=True)
class SkillRecord:
    level: int
    evidence: str
    assessed_on: str


@dataclass
class Employee:
    employee_id: str
    department: str
    role_id: str
    grade: int
    tenure_years: float
    location: str
    learning_hours_per_quarter: int
    skills: dict[str, SkillRecord] = field(default_factory=dict)


@dataclass(frozen=True)
class AdoptionRecord:
    employee_id: str
    department: str
    licensed: bool
    active_weeks_last_8: int
    use_cases: int
    ai_101_completed: bool
    self_reported_hours_saved_per_week: float
    sentiment: int  # 1 (negative) .. 5 (positive)


@dataclass(frozen=True)
class Demographics:
    employee_id: str
    age_band: str
    gender: str


@dataclass
class Workforce:
    employees: list[Employee]
    adoption: list[AdoptionRecord]
    demographics: list[Demographics]  # restricted: aggregate fairness checks only
    seed: int

    def by_id(self) -> dict[str, Employee]:
        return {e.employee_id: e for e in self.employees}


def pseudonymise(index: int, salt: str = DEFAULT_SALT) -> str:
    """Stable, non-reversible employee token (keyed hash of an internal index)."""
    digest = hmac.new(salt.encode(), str(index).encode(), hashlib.sha256).hexdigest()
    return f"E-{digest[:10]}"


def _clamp(value: float, low: int = 0, high: int = 4) -> int:
    return max(low, min(high, round(value)))


def _headcounts(n: int, roles: tuple[Role, ...]) -> dict[str, int]:
    total = sum(r.headcount_weight for r in roles)
    raw = {r.id: n * r.headcount_weight / total for r in roles}
    counts = {k: int(v) for k, v in raw.items()}
    remainder = n - sum(counts.values())
    for role_id, _ in sorted(raw.items(), key=lambda kv: kv[1] - int(kv[1]), reverse=True)[:remainder]:
        counts[role_id] += 1
    return counts


def generate_workforce(n: int = 600, seed: int = 7, salt: str = DEFAULT_SALT) -> Workforce:
    if n < 1:
        raise ValueError("n must be at least 1")
    rng = random.Random(seed)
    employees: list[Employee] = []
    adoption: list[AdoptionRecord] = []
    demographics: list[Demographics] = []
    index = 0
    counts = _headcounts(n, ROLES)
    for role in ROLES:
        for _ in range(counts[role.id]):
            index += 1
            emp_id = pseudonymise(index, salt)
            grade = rng.choices((1, 2, 3, 4, 5), weights=(25, 35, 25, 10, 5))[0]
            tenure = round(min(30.0, rng.expovariate(1 / 4.5) + 0.2), 1)
            seniority = (grade - 2) * 0.35
            skills: dict[str, SkillRecord] = {}
            relevant = set(role.profile) | set(AI_BASELINE_PROFILE) | {"workflow_automation"}
            for skill in SKILLS:
                if skill.id in role.profile:
                    mean = role.profile[skill.id] - 0.3 + seniority
                elif skill.id in relevant:
                    mean = 0.9 + AI_FLUENCY_BIAS[role.department] + seniority * 0.5
                else:
                    if rng.random() > 0.15:
                        continue
                    mean = 1.0
                level = _clamp(rng.gauss(mean, 0.85))
                evidence = rng.choices(EVIDENCE_TYPES, weights=EVIDENCE_WEIGHTS)[0]
                assessed = AS_OF - timedelta(days=rng.randint(10, 540))
                skills[skill.id] = SkillRecord(level, evidence, assessed.isoformat())
            employees.append(
                Employee(
                    employee_id=emp_id,
                    department=role.department,
                    role_id=role.id,
                    grade=grade,
                    tenure_years=tenure,
                    location=rng.choice(LOCATIONS),
                    learning_hours_per_quarter=rng.choice((12, 16, 20, 24)),
                    skills=skills,
                )
            )
            wave = ROLLOUT_WAVE[role.department]
            licensed = rng.random() < {1: 0.95, 2: 0.75, 3: 0.45, 4: 0.15}[wave]
            ai_level = skills.get("ai_literacy", SkillRecord(0, "", "")).level
            if licensed:
                engagement = min(1.0, max(0.0, rng.gauss(0.45 + 0.12 * ai_level - 0.06 * (wave - 1), 0.22)))
                active = round(engagement * 8)
                use_cases = max(0, round(engagement * 6 + rng.gauss(0, 1)))
                hours_saved = round(max(0.0, rng.gauss(engagement * 3.2, 0.9)), 1)
                sentiment = _clamp(rng.gauss(2.6 + engagement * 2, 0.7), 1, 5)
            else:
                active, use_cases, hours_saved = 0, 0, 0.0
                sentiment = _clamp(rng.gauss(3.0, 0.9), 1, 5)
            adoption.append(
                AdoptionRecord(
                    employee_id=emp_id,
                    department=role.department,
                    licensed=licensed,
                    active_weeks_last_8=active,
                    use_cases=use_cases,
                    ai_101_completed=rng.random() < 0.25 + 0.12 * ai_level,
                    self_reported_hours_saved_per_week=hours_saved,
                    sentiment=sentiment,
                )
            )
            demographics.append(
                Demographics(
                    employee_id=emp_id,
                    age_band=rng.choices(AGE_BANDS, weights=(10, 38, 30, 15, 7))[0],
                    gender=rng.choices(GENDERS, weights=(44, 50, 3, 3))[0],
                )
            )
    return Workforce(employees, adoption, demographics, seed)


def export_csv(workforce: Workforce, out_dir: Path) -> list[Path]:
    """Write the synthetic tables as CSV. Demographics go to a clearly marked restricted file."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    path = out_dir / "employees.csv"
    with path.open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["employee_id", "department", "role_id", "grade", "tenure_years", "location", "learning_hours_per_quarter"])
        for e in workforce.employees:
            writer.writerow([e.employee_id, e.department, e.role_id, e.grade, e.tenure_years, e.location, e.learning_hours_per_quarter])
    written.append(path)

    path = out_dir / "skills.csv"
    with path.open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["employee_id", "skill_id", "level", "evidence", "assessed_on"])
        for e in workforce.employees:
            for skill_id, rec in sorted(e.skills.items()):
                writer.writerow([e.employee_id, skill_id, rec.level, rec.evidence, rec.assessed_on])
    written.append(path)

    path = out_dir / "adoption.csv"
    with path.open("w", newline="") as fh:
        rows = [asdict(a) for a in workforce.adoption]
        dict_writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        dict_writer.writeheader()
        dict_writer.writerows(rows)
    written.append(path)

    path = out_dir / "RESTRICTED_demographics.csv"
    with path.open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["employee_id", "age_band", "gender"])
        for d in workforce.demographics:
            writer.writerow([d.employee_id, d.age_band, d.gender])
    written.append(path)
    return written
