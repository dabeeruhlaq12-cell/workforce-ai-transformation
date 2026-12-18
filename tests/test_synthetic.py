from dataclasses import fields

from workforce_ai.synthetic import Employee, export_csv, generate_workforce, pseudonymise


def test_generation_is_deterministic():
    a = generate_workforce(n=120, seed=42)
    b = generate_workforce(n=120, seed=42)
    assert [e.employee_id for e in a.employees] == [e.employee_id for e in b.employees]
    assert a.employees[5].skills == b.employees[5].skills
    assert a.adoption == b.adoption


def test_seed_changes_data():
    a = generate_workforce(n=120, seed=1)
    b = generate_workforce(n=120, seed=2)
    assert a.adoption != b.adoption


def test_requested_size_and_unique_ids(workforce):
    assert len(workforce.employees) == 300
    assert len({e.employee_id for e in workforce.employees}) == 300


def test_no_direct_identifiers_or_demographics_on_employee_records():
    names = {f.name for f in fields(Employee)}
    assert not names & {"name", "email", "phone", "age", "age_band", "gender", "date_of_birth", "address"}


def test_pseudonyms_depend_on_salt():
    assert pseudonymise(1, "a") != pseudonymise(1, "b")
    assert pseudonymise(1, "a") == pseudonymise(1, "a")
    assert pseudonymise(1).startswith("E-")


def test_skill_levels_in_range(workforce):
    for e in workforce.employees:
        for rec in e.skills.values():
            assert 0 <= rec.level <= 4
            assert rec.evidence in {"self-assessed", "manager-validated", "certified"}


def test_export_writes_restricted_file_separately(tmp_path):
    paths = export_csv(generate_workforce(n=50, seed=1), tmp_path)
    names = {p.name for p in paths}
    assert names == {"employees.csv", "skills.csv", "adoption.csv", "RESTRICTED_demographics.csv"}
    header = (tmp_path / "employees.csv").read_text().splitlines()[0]
    assert "gender" not in header and "age" not in header
