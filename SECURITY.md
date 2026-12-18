# Security and responsible use

## Reporting a vulnerability

Please open a private security advisory on GitHub ("Security" tab, "Report a vulnerability") rather than a public issue. I aim to respond within 7 days.

## Scope

This is a reference implementation that runs on synthetic data. If you adapt it for real employee data:

- keep `WFAI_PSEUDONYM_SALT`-style secrets and `ANTHROPIC_API_KEY` in a secrets manager or environment variables, never in the repository;
- put the dashboard behind your identity provider and map its personas to real roles;
- complete a data protection impact assessment before go-live;
- keep the prohibited-purpose guardrails in place (see `docs/GOVERNANCE.md`).

Reports of ways to bypass the people-decision guardrails are treated as security issues.
