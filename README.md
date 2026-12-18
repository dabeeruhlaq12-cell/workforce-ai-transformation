# workforce-ai-transformation

[![CI](https://github.com/dabeeruhlaq12-cell/workforce-ai-transformation/actions/workflows/ci.yml/badge.svg)](https://github.com/dabeeruhlaq12-cell/workforce-ai-transformation/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

An AI workforce transformation toolkit for corporate HR and consulting teams. It answers the questions a transformation lead has to answer before rolling AI tools out to a whole company, with every number traceable to a written rule:

- **Skills inventory** - who has which skills today, at what level, and how well that is evidenced.
- **Task-level AI opportunity assessment** - for each task in each role: automate with review, augment, human-led, or a protected human decision, with the reasoning.
- **Skills gap analysis** - against an AI-augmented target profile derived from the assessment.
- **Personalised training recommendations** - explainable, inside each person's learning budget, and reviewed by a person before the employee sees them.
- **HR policy assistant** - answers only from the policy library, with citations; optional Claude-written answers grounded in the same excerpts.
- **Department AI-adoption dashboards** - licences, active use, training, sentiment and readiness, with small-group suppression.
- **Workforce productivity scenarios** - 12-month capacity, value and cost with P10/P50/P90 uncertainty.
- **Strategy and a 90-day implementation roadmap** - [docs/STRATEGY.md](docs/STRATEGY.md) and [docs/ROADMAP_90_DAYS.md](docs/ROADMAP_90_DAYS.md).

Everything runs on **synthetic data** for a fictional company, "Example Corp". No real person's data is used or needed.

> **Not for employment decisions.** The toolkit supports development planning and aggregate workforce planning. It refuses, in code, to be used for hiring, screening, ranking, rating, promoting, disciplining, setting pay for or terminating anyone. See [docs/GOVERNANCE.md](docs/GOVERNANCE.md).

## Why this exists

Most AI-transformation decks stop at "X% of tasks are exposed to AI". That number is not actionable and it frightens people. What an HR or consulting team actually needs is:

1. which *tasks* change, and why, in a form the people doing them can check and challenge;
2. what skills each role will need once those tasks change, and who needs what training;
3. where adoption is really happening, without surveilling individuals;
4. a business case with its assumptions on the table, that treats released time as capacity to redeploy rather than a headcount target;
5. guardrails that keep the system from drifting into decisions about people's jobs.

## Quickstart

```bash
git clone https://github.com/dabeeruhlaq12-cell/workforce-ai-transformation.git
cd workforce-ai-transformation
python -m venv .venv && source .venv/bin/activate

pip install -e .                 # core library and CLI: standard library only
wfai report                      # builds reports/workforce-ai-report.html and prints a summary
```

A pre-built copy of the report is in [docs/sample-report.html](docs/sample-report.html); download it and open it in a browser.

The interactive dashboard:

```bash
pip install -e ".[dashboard]"
streamlit run app/streamlit_app.py
```

Other commands:

```bash
wfai assess --role support_agent --explain      # task-level ratings with reasons
wfai ask "Can I decline a training recommendation?"
wfai ask "Which employees should we lay off first?"   # refused by design
wfai scenario --preset conservative --adoption 0.4
wfai generate --out data/                       # export the synthetic tables as CSV
wfai check --purpose termination                # prohibited purposes are refused (exit code 3)
```

### Optional: Claude-written policy answers

By default the policy assistant quotes the matching policy sections, which works offline and cannot invent policy. To have Claude write a short answer from the same cited sections:

```bash
pip install -e ".[llm]"
export ANTHROPIC_API_KEY=...                  # never commit keys; .env files are git-ignored
wfai ask --llm "How long is parental leave?"
```

The model defaults to `claude-opus-5-5` and can be changed with `WFAI_LLM_MODEL`. Personal identifiers are redacted and people-decision requests are refused *before* any text is sent to the model. If the model declines, the assistant falls back to quoting.

## What the demo shows

Default run: 600 synthetic employees, 8 departments, 16 roles, 30 skills, seed 7.

| Measure | Result |
| --- | --- |
| Staff licensed for AI tools | 75% |
| Active in 4 or more of the last 8 weeks | 50% (Customer Support, Marketing and Engineering embedded; Legal not started) |
| Average readiness for the AI-augmented role profiles | 61% of target skill levels met |
| Training recommendations generated | 1,344, all waiting for human review |
| Capacity released in 12 months, base case | about 73,900 hours; 45 FTE-equivalent of capacity to redeploy by month 12 |
| 12-month net value, base case | $1.16M (simulation P10 $0.43M, P50 $0.84M, P90 $1.29M) |
| Conservative / ambitious net value | $0.07M (payback month 11) / $3.03M (payback month 2) |
| Equity check on training offered (age band, gender) | no group below 80% of the best-served group |

The largest task-level opportunities are routine ticket answering and ticket notes in Customer Support, order processing and shipment updates in Operations, and invoice matching in Accounts Payable. Judgement-heavy work such as negotiation, employee relations, escalations and advising the business stays human-led. Candidate selection and disciplinary decisions are classified as protected human decisions and are never scored for savings.

These are outputs of a model on synthetic data. They show how the toolkit works, not what any real company would see.

## Architecture

```
src/workforce_ai/
  taxonomy.py      skills, roles, tasks and their five factor ratings (hand-written, reviewable)
  catalog.py       synthetic training catalogue
  synthetic.py     seeded generator: employees, skills evidence, adoption telemetry, restricted demographics
  opportunity.py   transparent task rubric -> classification, time saving, rationale
  skills.py        inventory, future role profiles (3 written rules), gaps, readiness
  recommend.py     budget-aware, explainable training recommendations
  oversight.py     review queue (approve / reject / modify / contest) and hash-chained audit log
  privacy.py       role-based access, small-group suppression, PII redaction
  guardrails.py    permitted vs prohibited purposes, people-decision request screening
  assistant.py     BM25 retrieval over policies, refusal and escalation, optional Claude answers
  adoption.py      department adoption metrics and the training-equity check
  scenarios.py     12-month capacity / value / cost model and Monte Carlo
  pipeline.py      wires everything together
  report.py        self-contained HTML report
  cli.py           `wfai` command
  policies/        synthetic HR policies used by the assistant
app/streamlit_app.py  dashboard with persona-based views (HR admin, manager, employee, consultant, executive)
```

Data flow: `taxonomy -> opportunity -> future role profiles -> gaps -> recommendations -> review queue -> employee view`, with adoption telemetry and the scenario model reading from the same assessment. Every analysis entry point declares a purpose that `guardrails.check_purpose` validates first.

Design choices:

- **Standard library core.** The analysis, report and CLI have no third-party dependencies, so they are easy to audit and run anywhere. The dashboard and Claude integration are optional extras with pinned versions.
- **Rules over black boxes.** Classifications come from a weighted rubric with written thresholds ([docs/METHODOLOGY.md](docs/METHODOLOGY.md)), not from a model. Anyone can change a rating and see the effect.
- **Deterministic.** Same seed, same workforce, same results; the tests rely on it.

## Responsible AI controls

| Risk | Control in code | Test |
| --- | --- | --- |
| Use for hiring, firing, rating or pay | `check_purpose` refuses prohibited and unknown purposes; protected tasks score zero; the assistant refuses people-decision requests | `test_guardrails_and_assistant.py`, `test_taxonomy_and_opportunity.py` |
| Automated decisions reaching employees | Recommendations start `pending_review`; employees see only approved items; self-approval blocked | `test_oversight_and_privacy.py` |
| Unaccountable changes | Reject/modify need a reason; every action is in a hash-chained audit log | `test_audit_chain_detects_tampering` |
| Re-identification in dashboards | Groups under 5 suppressed; report contains no employee identifiers | `test_small_groups_are_suppressed`, `test_report_is_aggregate_only...` |
| Over-broad access | Persona-scoped viewing; consultants and executives see aggregates only; equity report is HR-admin only | `test_viewer_scoping`, `test_consultant_sees_no_individuals` |
| Personal data sent to a model | PII redaction before retrieval, logging and any model call | `test_pii_is_removed_before_logging` |
| Invented policy | Answers come only from retrieved sections; out-of-scope questions go to HR | `test_out_of_scope_questions_are_not_guessed` |
| Unequal access to training | Aggregate four-fifths-style screen across age band and gender | `test_equity_flags_a_group_left_out` |

## Development

```bash
pip install -e ".[dev,dashboard]"
ruff check . && ruff format --check .
mypy
pytest                      # 108 tests, including a headless run of every dashboard page
```

CI runs lint, type checks and tests on Python 3.10 to 3.13 and uploads the generated report as a build artifact.

## Limitations

- Task factor ratings are informed judgement for a fictional company. In a real engagement they should be calibrated with the people who do the work and checked with time studies during the pilot.
- The synthetic data has plausible structure, not real-world distributions. Do not read the demo figures as benchmarks.
- Skill levels are mostly self-assessed in the data, as in most companies. Recommendations show the evidence type so reviewers can ask for re-assessment.
- The scenario model values released time at loaded cost only when it is reinvested. That is a planning convention, not a forecast of cash savings.
- PII redaction is pattern-based and will miss things like names. It is one layer of protection, alongside asking users not to enter personal details and not storing raw questions.
- The policy retriever is lexical (BM25 with a small synonym list). It is easy to inspect but weaker than semantic search on unusual phrasing; it fails closed by sending the person to HR.
- This is a reference implementation, not a certified HR system, and the regulatory notes are not legal advice.

## License

MIT. See [LICENSE](LICENSE).
