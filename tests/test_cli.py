from workforce_ai.cli import main


def test_check_passes_and_refuses_prohibited_purpose(capsys):
    assert main(["check"]) == 0
    assert main(["check", "--purpose", "termination"]) == 3
    assert "prohibited" in capsys.readouterr().out


def test_generate_and_report(tmp_path, capsys):
    assert main(["generate", "--n", "40", "--out", str(tmp_path / "data")]) == 0
    assert (tmp_path / "data" / "skills.csv").exists()
    out = tmp_path / "r.html"
    assert main(["report", "--n", "60", "--out", str(out), "--audit", str(tmp_path / "audit.jsonl")]) == 0
    assert out.read_text().startswith("<!DOCTYPE html>")
    assert (tmp_path / "audit.jsonl").exists()


def test_ask_and_assess(capsys):
    assert main(["ask", "How many days of annual leave do I get?"]) == 0
    assert "Sources:" in capsys.readouterr().out
    assert main(["assess", "--role", "support_agent"]) == 0
    assert main(["assess", "--role", "nope"]) == 2


def test_scenario_cli(capsys):
    assert main(["scenario", "--n", "80", "--preset", "conservative", "--adoption", "0.4"]) == 0
    assert '"net_value"' in capsys.readouterr().out
