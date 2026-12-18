"""Human oversight: a review queue for recommendations and a tamper-evident audit log.

Nothing the platform recommends reaches an employee until an authorised person
has approved it. Every decision, override and contest is written to an
append-only log whose entries are hash-chained, so later edits are detectable.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .privacy import AccessDenied, Viewer, can_decide_for

PENDING = "pending_review"
APPROVED = "approved"
REJECTED = "rejected"
MODIFIED = "approved_with_changes"
CONTESTED = "contested"
DECIDED = {APPROVED, REJECTED, MODIFIED}

GENESIS = "0" * 64


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class AuditLog:
    entries: list[dict[str, Any]] = field(default_factory=list)
    clock: Callable[[], str] = _utc_now

    def append(self, actor: Viewer | str, action: str, subject: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
        actor_label = actor if isinstance(actor, str) else actor.role + (f":{actor.department}" if actor.department else "")
        prev = self.entries[-1]["hash"] if self.entries else GENESIS
        entry = {
            "seq": len(self.entries),
            "ts": self.clock(),
            "actor": actor_label,
            "action": action,
            "subject": subject,
            "details": details or {},
            "prev": prev,
        }
        entry["hash"] = _hash(entry)
        self.entries.append(entry)
        return entry

    def verify(self) -> tuple[bool, int | None]:
        """Return (True, None) if the chain is intact, else (False, index of first bad entry)."""
        prev = GENESIS
        for i, entry in enumerate(self.entries):
            body = {k: v for k, v in entry.items() if k != "hash"}
            if entry.get("prev") != prev or _hash(body) != entry.get("hash"):
                return False, i
            prev = entry["hash"]
        return True, None

    def write_jsonl(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(e, sort_keys=True) + "\n" for e in self.entries))

    @classmethod
    def read_jsonl(cls, path: Path) -> AuditLog:
        return cls(entries=[json.loads(line) for line in path.read_text().splitlines() if line.strip()])


def _hash(body: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()


@dataclass
class ReviewItem:
    item_id: str
    kind: str
    employee_id: str
    department: str
    payload: dict[str, Any]
    status: str = PENDING
    decided_by: str | None = None
    decision_reason: str | None = None
    history: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ReviewQueue:
    """Recommendations wait here until a person with authority decides on them."""

    def __init__(self, audit: AuditLog | None = None) -> None:
        self.items: dict[str, ReviewItem] = {}
        self.audit = audit or AuditLog()

    def submit(self, item: ReviewItem) -> ReviewItem:
        if item.item_id in self.items:
            raise ValueError(f"duplicate item {item.item_id}")
        item.status = PENDING
        self.items[item.item_id] = item
        self.audit.append("system", "submitted", item.item_id, {"kind": item.kind, "employee": item.employee_id})
        return item

    def _authorise(self, viewer: Viewer, item: ReviewItem) -> None:
        if not can_decide_for(viewer, item.department):
            raise AccessDenied(f"role '{viewer.role}' cannot decide on items for {item.department}")
        if viewer.employee_id and viewer.employee_id == item.employee_id:
            raise AccessDenied("people cannot approve their own recommendations")

    def _decide(self, viewer: Viewer, item_id: str, status: str, reason: str | None, changes: dict[str, Any] | None = None) -> ReviewItem:
        item = self.items[item_id]
        self._authorise(viewer, item)
        if item.status not in (PENDING, CONTESTED):
            raise ValueError(f"{item_id} is already {item.status}")
        if status in (REJECTED, MODIFIED) and not (reason and reason.strip()):
            raise ValueError("a reason is required to reject or change a recommendation")
        if changes:
            item.history.append({"before": dict(item.payload), "changes": changes})
            item.payload.update(changes)
        item.status = status
        item.decided_by = viewer.role
        item.decision_reason = reason
        self.audit.append(viewer, status, item_id, {"reason": reason, "changes": changes or {}})
        return item

    def approve(self, viewer: Viewer, item_id: str, reason: str | None = None) -> ReviewItem:
        return self._decide(viewer, item_id, APPROVED, reason)

    def reject(self, viewer: Viewer, item_id: str, reason: str) -> ReviewItem:
        return self._decide(viewer, item_id, REJECTED, reason)

    def modify(self, viewer: Viewer, item_id: str, changes: dict[str, Any], reason: str) -> ReviewItem:
        return self._decide(viewer, item_id, MODIFIED, reason, changes)

    def contest(self, viewer: Viewer, item_id: str, reason: str) -> ReviewItem:
        """An employee can contest a decided recommendation about themselves; it goes back for review."""
        item = self.items[item_id]
        if viewer.role != "employee" or viewer.employee_id != item.employee_id:
            raise AccessDenied("only the employee concerned can contest a recommendation")
        if not reason.strip():
            raise ValueError("please give a reason")
        item.status = CONTESTED
        self.audit.append(viewer, CONTESTED, item_id, {"reason": reason})
        return item

    def pending(self, viewer: Viewer) -> list[ReviewItem]:
        return [i for i in self.items.values() if i.status in (PENDING, CONTESTED) and can_decide_for(viewer, i.department)]

    def visible_to_employee(self, employee_id: str) -> list[ReviewItem]:
        return [i for i in self.items.values() if i.employee_id == employee_id and i.status in (APPROVED, MODIFIED)]

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for i in self.items.values():
            out[i.status] = out.get(i.status, 0) + 1
        return out
