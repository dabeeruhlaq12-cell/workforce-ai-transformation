# Governance, privacy and human oversight

This page is written as the governance pack an HR team would take to its works council, data protection officer and AI governance board before using a tool like this with real data.

## Intended use

| Permitted purposes (`guardrails.PERMITTED_PURPOSES`) | Prohibited purposes (`guardrails.PROHIBITED_PURPOSES`) |
| --- | --- |
| Development planning for individuals, with their manager | Hiring decisions and candidate screening |
| Learning budgeting | Termination and layoff selection |
| Aggregate workforce planning | Promotion decisions |
| Adoption tracking (aggregate) | Compensation decisions |
| Policy information | Performance ratings |
| Scenario modelling | Disciplinary action |

Unknown purposes are refused as well as prohibited ones, so a new use has to be added deliberately and reviewed.

**Why the line is drawn here.** Decisions about who is hired, rated, promoted, paid or let go carry the highest stakes for people, are the hardest to contest, and are where historical data most often carries bias. Under the EU AI Act, AI systems used for recruitment and selection, for decisions on promotion and termination, for allocating tasks based on personal traits or behaviour, and for monitoring and evaluating performance are classed as high-risk (Annex III); after the 2026 Digital Omnibus those obligations apply from 2 December 2027. Keeping the toolkit out of those uses keeps it a decision-support tool for development and planning. (This is a design rationale, not legal advice.)

## Human oversight

- Every training recommendation is a proposal in a review queue. Only HR admins, or people managers for their own department, can approve, reject or change it. Nobody can approve their own.
- Rejecting or changing a recommendation requires a written reason.
- Employees see only approved items, can decline any course without consequence, and can contest a recommendation (for example if their recorded skill level is wrong). A contested item goes back to a person.
- Every submission, decision, contest and policy-assistant answer is written to an append-only audit log whose entries are SHA-256 hash-chained; `AuditLog.verify()` reports the first altered entry.
- Opportunity ratings are flagged `requires_review` for all Automate and Augment tasks: a person signs off on any process change.

## Transparency

- Every task rating shows its factor contributions and the rule that set it.
- Every target skill level shows the rule that created it.
- Every recommendation explains the gap, the target, why the target exists, the tasks that use the skill, and how well the current level is evidenced.
- The policy assistant cites the policy sections behind each answer and says when it does not know.

## Privacy by design

| Principle | Implementation |
| --- | --- |
| Data minimisation | No names, contact details or free text. Employees are keyed by an HMAC pseudonym (salt from configuration). |
| Separation of sensitive data | Demographics live in a separate, clearly marked restricted table, used only in aggregate for the equity check, and only by HR admins. |
| Purpose limitation | `check_purpose` at every analysis entry point. |
| Access control | Personas: HR admin (individual and aggregate), people manager (own department), employee (self), consultant and executive (aggregates only). |
| Small-group suppression | Aggregates over fewer than 5 people are hidden. The HTML report contains no employee identifiers. |
| Model calls | Optional. Questions are redacted for emails, phone, Aadhaar, PAN, SSN, card and employee-ID patterns and screened before anything is sent; only retrieved policy text and the redacted question go to the model. |
| Retention (policy) | Skills data for employment plus 12 months; individual telemetry 90 days, then aggregate only. |

For a deployment in India, the Digital Personal Data Protection Act 2023 and the DPDP Rules notified in November 2025 apply, with most obligations phased in over 18 months (to around May 2027). A real deployment needs a documented notice to employees, a lawful basis for each purpose, a data-principal rights process and a data processing agreement with any consultant, as the synthetic policies in `src/workforce_ai/policies/` describe. In the EU and UK, a DPIA should be completed before go-live.

## Fairness

- The equity screen compares training offered across age bands and genders and flags any group below 80% of the best-served group.
- Skill evidence is shown, not used to down-rank anyone, because self-assessment confidence differs across groups.
- Recommendations are bounded by each person's learning budget, so no group can be "over-served" at others' expense within a quarter.

## Known gaps before production use

1. Calibrate task ratings with workers and validate with time studies in the pilot.
2. Replace pattern-based PII redaction with a reviewed DLP service if free text is ever allowed.
3. Add authentication and map personas to the identity provider; the dashboard personas are for demonstration.
4. Run a bias review of the real skills data (who self-assesses low, who gets manager validation) before using gaps at scale.
5. Store the audit log in write-once storage; the hash chain detects edits but does not prevent deletion of the whole file.
6. Agree escalation owners for the policy assistant's "talk to HR" routes.

## Model card: HR policy assistant

| Item | Detail |
| --- | --- |
| Task | Answer employee questions about HR policy from a fixed library |
| Default mode | Extractive: returns the matching policy sections with citations (no generative model) |
| Optional mode | Claude (`claude-opus-5-5` by default, configurable) writes an answer of up to 120 words using only the retrieved sections, with citations; low effort; refusals fall back to quoting |
| Out of scope | Legal advice, individual cases, any people decision, questions the library does not cover |
| Failure behaviour | Fails closed: "I couldn't find this in the policy library" plus a route to HR |
| Evaluation | `tests/test_guardrails_and_assistant.py`: retrieval on representative questions, refusal of 9 decision-request phrasings, acceptance of 5 informational phrasings, PII-safe logging, grounded prompting, refusal fallback |
