.PHONY: install lint test report dashboard

install:
	pip install -e ".[dev,dashboard]"

lint:
	ruff check .
	ruff format --check .
	mypy

test:
	pytest

report:
	wfai report --out reports/workforce-ai-report.html --audit reports/audit-log.jsonl

dashboard:
	streamlit run app/streamlit_app.py
