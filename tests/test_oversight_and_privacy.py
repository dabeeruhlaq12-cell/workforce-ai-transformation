import pytest

from workforce_ai.oversight import APPROVED, CONTESTED, MODIFIED, REJECTED, AuditLog, ReviewItem, ReviewQueue
from workforce_ai.privacy import AccessDenied, Viewer, aggregate, can_view_employee, redact_pii


def _queue():
    q = ReviewQueue()
    q.submit(ReviewItem("R1", "training_recommendation", "E-1", "Finance", {"course": "x", "hours": 6}))
    q.submit(ReviewItem("R2", "training_recommendation", "E-2", "Sales", {"course": "y", "hours": 6}))
    return q


def test_hr_admin_and_scoped_manager_can_decide():
    q = _queue()
    assert q.approve(Viewer("hr_admin"), "R1").status == APPROVED
    assert q.reject(Viewer("people_manager", department="Sales"), "R2", "already did this course").status == REJECTED


@pytest.mark.parametrize(
    "viewer",
    [Viewer("consultant"), Viewer("executive"), Viewer("employee", employee_id="E-9"), Viewer("people_manager", department="Sales")],
)
def test_others_cannot_approve(viewer):
    with pytest.raises(AccessDenied):
        _queue().approve(viewer, "R1")


def test_reject_and_modify_need_a_reason():
    q = _queue()
    with pytest.raises(ValueError):
        q.reject(Viewer("hr_admin"), "R1", "  ")
    item = q.modify(Viewer("hr_admin"), "R1", {"hours": 4}, "shorter version available")
    assert item.status == MODIFIED and item.payload["hours"] == 4 and item.history


def test_cannot_decide_twice_but_employee_can_contest():
    q = _queue()
    q.approve(Viewer("hr_admin"), "R1")
    with pytest.raises(ValueError):
        q.approve(Viewer("hr_admin"), "R1")
    with pytest.raises(AccessDenied):
        q.contest(Viewer("employee", employee_id="E-2"), "R1", "not me")
    assert q.contest(Viewer("employee", employee_id="E-1"), "R1", "my level is wrong").status == CONTESTED
    assert [i.item_id for i in q.pending(Viewer("hr_admin"))] == ["R1", "R2"]


def test_employees_see_only_approved_items():
    q = _queue()
    assert q.visible_to_employee("E-1") == []
    q.approve(Viewer("hr_admin"), "R1")
    assert [i.item_id for i in q.visible_to_employee("E-1")] == ["R1"]


def test_audit_chain_detects_tampering():
    q = _queue()
    q.approve(Viewer("hr_admin"), "R1")
    assert q.audit.verify() == (True, None)
    q.audit.entries[1]["details"]["employee"] = "E-999"
    ok, index = q.audit.verify()
    assert not ok and index == 1


def test_audit_log_round_trip(tmp_path):
    log = AuditLog(clock=lambda: "2026-12-01T00:00:00+00:00")
    log.append("system", "test", "s", {"a": 1})
    log.append(Viewer("hr_admin"), "approved", "s")
    path = tmp_path / "audit.jsonl"
    log.write_jsonl(path)
    assert AuditLog.read_jsonl(path).verify() == (True, None)


def test_viewer_scoping():
    assert can_view_employee(Viewer("hr_admin"), "E-1", "Finance")
    assert can_view_employee(Viewer("people_manager", department="Finance"), "E-1", "Finance")
    assert not can_view_employee(Viewer("people_manager", department="Sales"), "E-1", "Finance")
    assert can_view_employee(Viewer("employee", employee_id="E-1"), "E-1", "Finance")
    assert not can_view_employee(Viewer("employee", employee_id="E-1"), "E-2", "Finance")
    assert not can_view_employee(Viewer("consultant"), "E-1", "Finance")
    with pytest.raises(ValueError):
        Viewer("people_manager")
    with pytest.raises(ValueError):
        Viewer("ceo")


def test_small_groups_are_suppressed():
    rows = aggregate([("a", 1)] * 6 + [("b", 1)] * 2, key=lambda r: r[0], metrics={"x": lambda r: r[1]}, k=5)
    by_group = {r["group"]: r for r in rows}
    assert by_group["a"]["x"] == 1 and not by_group["a"]["suppressed"]
    assert by_group["b"]["x"] is None and by_group["b"]["n"] == "<5"


@pytest.mark.parametrize(
    ("text", "label"),
    [
        ("mail me at priya.s@example.com", "EMAIL"),
        ("call +91 98765 43210", "PHONE"),
        ("aadhaar 1234 5678 9012", "AADHAAR"),
        ("PAN ABCDE1234F", "PAN"),
        ("ssn 123-45-6789", "SSN"),
        ("about E-1a2b3c4d5e", "EMPLOYEE_ID"),
    ],
)
def test_pii_redaction(text, label):
    clean, found = redact_pii(text)
    assert label in found
    assert f"[{label}]" in clean
