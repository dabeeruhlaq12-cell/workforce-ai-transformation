# Contributing

Thanks for your interest. Issues and pull requests are welcome.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,dashboard]"     # dashboard extra needs Python 3.11+
```

## Before opening a pull request

```bash
ruff check . && ruff format --check .
mypy
pytest
```

## Ground rules

- Keep the core library free of third-party dependencies.
- Every new rating, threshold or rule needs a written reason (in code and in `docs/METHODOLOGY.md`) and a test.
- Do not add features that make, rank or recommend decisions about hiring, termination, promotion, pay, performance ratings or discipline. Pull requests that weaken the guardrails will not be merged.
- Use synthetic data only. Never commit real personal data.
