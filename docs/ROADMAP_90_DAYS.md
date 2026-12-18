# 90-day implementation roadmap

Three phases, each ending in a decision gate. The goal at day 90 is not "AI everywhere"; it is four pilots with measured results, a trained and supported workforce, working governance, and an evidence-based decision on what to scale.

## Phase 1: Mobilise and baseline (days 1 to 30)

| Week | Workstream | Activities | Deliverable | Owner |
| --- | --- | --- | --- | --- |
| 1 | Governance | Stand up the AI Governance Board (with employee representative); adopt the acceptable-use and job-security commitments | Board charter, signed commitments | Executive sponsor |
| 1 | Change | Leadership and manager briefing; announce principles before any change | Manager pack, FAQ | AI Transformation Office (ATO) |
| 1-2 | Data and privacy | DPIA for the skills platform; employee privacy notice; role-based access set up; pseudonymisation salt in a secrets store | Approved DPIA, notice published | DPO, IT |
| 2-3 | Skills | Skills self-assessment plus manager validation for pilot teams; load role and task taxonomy; workers review task ratings for their own roles | Validated inventory for pilot teams, rating corrections logged | HRBPs, champions |
| 2-4 | Use cases | Score candidate use cases on value, feasibility and risk; select four pilots | Pilot charters with owners, metrics, stop rules | ATO, department heads |
| 3-4 | Measurement | Time studies and baseline metrics for pilot processes; pick comparison teams | Baseline report | ATO analysts |
| 4 | Learning | Launch AI 101 and "checking AI output" for everyone; appoint and train champions | Learning paths live; champion network | L&D |

**Proposed pilots** (from the opportunity assessment):

1. **Customer Support:** AI-drafted replies to routine tickets and automatic ticket notes, agent approves every reply.
2. **Finance AP:** invoice data capture and three-way matching with exception queues for people.
3. **Operations:** order processing and proactive shipment updates, coordinator reviews exceptions.
4. **People:** HR policy assistant for routine questions, with citations and routing to HRBPs.

Legal is deliberately not a pilot: it starts with training and governance, because its error costs are highest and its adoption is lowest.

**Gate 1 (day 30):** DPIA approved, commitments published, baselines captured, pilot charters signed, at least 80% of pilot-team staff through AI 101. If not met, pilots wait.

## Phase 2: Pilot and learn (days 31 to 60)

| Week | Workstream | Activities | Deliverable | Owner |
| --- | --- | --- | --- | --- |
| 5 | Pilots | Go live in pilot teams with human review at every Automate step; daily stand-ups in week 1 | Pilots running | Process owners |
| 5-8 | Evaluation | Weekly evaluation-set runs; error log by type; customer-facing sample QA | Weekly quality report | ATO, QA |
| 5-8 | Learning | Role-specific courses from the reviewed recommendations; champions run clinics | Recommendations approved and in progress | Managers, L&D |
| 6 | Reinvestment | Each pilot team agrees where released hours go (backlog, quality checks, customer outreach, learning) | Reinvestment plan per team | Team leads |
| 6-8 | Adoption | Department dashboards (aggregate, groups of 5 or more) reviewed fortnightly | Adoption review notes | ATO |
| 7 | Trust | First equity check on training offered; review contested recommendations and assistant escalations | Governance Board review | HR, DPO |
| 8 | People | Pulse survey for pilot and comparison teams | Sentiment readout | HR |

**Stop rules:** pause a pilot if customer-facing error rates exceed baseline, if a privacy incident occurs, or if sentiment in the pilot team falls materially below the comparison team.

**Gate 2 (day 60):** each pilot shows its metrics against baseline and comparison group; incidents are reviewed; the Board approves continuation, changes or stops.

## Phase 3: Prove and decide (days 61 to 90)

| Week | Workstream | Activities | Deliverable | Owner |
| --- | --- | --- | --- | --- |
| 9-10 | Measurement | Repeat time studies; compute realised savings vs the scenario model's realisation assumption | Pilot results pack | ATO |
| 9-10 | Process | Decide per task: stay at Augment, move to Automate with review, or revert | Updated task ratings and process designs | Process owners |
| 10 | Scenario | Re-run the scenario model with measured realisation and adoption | Updated 12-month business case with ranges | ATO, Finance |
| 11 | Scale plan | Wave plan for the next 9 months by department readiness; learning plan per role family | Scale roadmap | ATO, HR |
| 11 | People | Consultation on any material role changes identified; redeployment and training offers | Consultation record | HR, employee reps |
| 12 | Decision | Executive review: scale, adjust or stop each use case | Signed decision and funding | Executive sponsor |
| 13 | Communication | Share results, including what did not work, with the whole company | All-hands and written update | Executive sponsor |

**Gate 3 (day 90):** scale only what has measured benefit, acceptable quality, no unresolved trust issues and a reinvestment plan.

## Day-90 targets

| Metric | Target |
| --- | --- |
| AI 101 completion, all staff | 80% |
| Active users in pilot teams | 75% |
| Pilot quality | Error and rework rates at or below baseline |
| Realised time saving in pilot tasks | Measured; the business case is updated with it, whatever it is |
| Recommendations reviewed by a person | 100% before employees see them |
| Equity screen | No unexplained flags |
| Pilot-team sentiment | Not below the comparison teams |
| Employment decisions made or ranked by AI | Zero |

## How the toolkit supports each phase

| Phase | Toolkit feature |
| --- | --- |
| Mobilise | Skills inventory, task ratings for worker review, scenario model for the initial case |
| Pilot | Review queue and audit log, adoption dashboards, policy assistant, equity check |
| Decide | Scenario re-run with measured realisation, updated gaps and training plans |
