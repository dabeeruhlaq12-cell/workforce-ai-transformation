# Methodology

How every number in the toolkit is produced. All thresholds live in code next to the logic that uses them, so this page and the code can be checked against each other.

## 1. Task ratings

Each role is broken into five or six tasks with a share of working time (shares sum to 100%). Each task is rated 1 to 5 on five factors:

| Factor | Question | Effect |
| --- | --- | --- |
| Repetitive | How rule-based and repeatable is it? | raises exposure |
| Digital | Are inputs and outputs already digital and structured? | raises exposure |
| AI maturity | How good are today's AI tools at this kind of work? | raises exposure |
| Judgement | How much human judgement, empathy or negotiation does it need? | lowers exposure |
| Error cost | How costly or hard to reverse is a mistake? | caps the saving, gates automation |

Tasks that decide something about a person's employment (selection, discipline, pay, termination) are marked `protected`.

## 2. Exposure and classification (`opportunity.py`)

Each factor is normalised to 0..1 as `(rating - 1) / 4`, and judgement is inverted. Exposure is the weighted sum:

```
exposure = 0.30 * repetitive + 0.25 * digital + 0.25 * ai_maturity + 0.20 * (low judgement)
```

| Classification | Rule | Saving ceiling |
| --- | --- | --- |
| Human decision (protected) | task is protected | 0% |
| Automate with human review | exposure >= 0.70, judgement <= 2, error cost <= 3 | 50% |
| Augment | exposure >= 0.45 | 30%, or 20% when error cost >= 4 (expert review mandatory) |
| Human-led | otherwise | 5% |

Expected time saving on a task = `exposure x ceiling`. Hours per full-time person per week = `share x 40 x saving`. These are *potential* figures before adoption and realisation.

"Automate" never means unattended: every Automate and Augment task is flagged `requires_review`.

## 3. Future role profiles (`skills.py`)

The AI-augmented target profile for each role starts from today's requirements and applies three rules, each recorded as the reason for the target:

1. **AI baseline.** Every role needs AI literacy, prompt and context design, critical review of AI output and data privacy at Working level (2), and responsible AI at Awareness (1).
2. **Heavily AI-touched roles.** Where at least 50% of working time is on Automate or Augment tasks, workflow automation rises to Working (2) and output review to Proficient (3).
3. **Shift to judgement work.** Skills used in Human-led or protected tasks rise one level (max Expert), because released time moves toward that work.

## 4. Gaps, priority and readiness

- Gap = target level - current level, only where current is below target.
- Importance of a skill to a role = sum of the time shares of tasks that use it (minimum 0.3 for AI-baseline skills).
- Priority = `gap x (0.5 + importance)`.
- Readiness = sum over target skills of `min(current, target)` / sum of targets.
- Evidence confidence: self-assessed 60%, manager-validated 85%, certified 100%. It is shown to reviewers, not used to hide or upgrade anyone.

## 5. Training recommendations (`recommend.py`)

Walk a person's gaps in priority order; for each, pick the smallest catalogue course that starts at or below their current level and moves them up; stop at three items or when the next course would exceed their quarterly learning-hours budget. Each recommendation carries its explanation (current level, target, the rule behind the target, the tasks that use the skill) and an evidence note. All recommendations enter the review queue as `pending_review`.

## 6. Adoption metrics (`adoption.py`)

Per department: licensed rate, active rate (active in at least 4 of the last 8 weeks), AI 101 completion, use cases, self-reported hours saved, sentiment and mean readiness. Stages: Embedded (active >= 60%), Scaling (>= 35%), Piloting (>= 10%), Not started. Groups smaller than 5 are suppressed. Telemetry is aggregate by design; nothing ranks individuals.

## 7. Scenario model (`scenarios.py`)

For each month *m* of 12:

```
adoption(m)      = target x min(1, m / ramp_months)
hours(m)         = sum over roles of headcount x adoption(m) x potential hours per person per week x realisation x 52/12
value(m)         = sum over roles of hours x reinvestment share x loaded hourly cost
cost(m)          = licences for active users + paid learning time for new users + fixed programme cost
```

| Preset | Adoption | Ramp | Realisation | Reinvested |
| --- | --- | --- | --- | --- |
| Conservative | 50% | 9 months | 30% | 50% |
| Base | 70% | 6 months | 45% | 60% |
| Ambitious | 85% | 4 months | 60% | 70% |

Defaults for cost: $30 per active user per month for licences, 12 learning hours per new user at their loaded cost, and $25,000 a month of programme cost. The Monte Carlo samples realisation, adoption and reinvestment from triangular distributions skewed below the preset (realisation 50% to 130% of the preset, mode at the preset), so the P50 sits below the deterministic base case. That skew is deliberate: transformation programmes more often under-deliver than over-deliver.

FTE-equivalent capacity = hours released in the final month / (40 x 52/12). It describes capacity available to redeploy, not a headcount reduction. The model has no lever for headcount cuts.

## 8. Training equity screen

For age band and gender separately (from the restricted demographics table, HR admins only): share of people offered at least one recommendation and mean hours offered. A group is flagged when the lower of its two ratios to the best-served group is under 0.8, adapted from the four-fifths rule of thumb. A flag is a prompt for a person to investigate, not a legal finding.

## 9. Policy assistant

Policies are split into sections. Questions are redacted for common identifiers, screened for people-decision intent, then matched with BM25 plus a small synonym list. A section is used only if it scores at least 1.5 and contains at least 55% (IDF-weighted) of the question's terms; otherwise the assistant says the library does not cover it and points to HR. Sensitive topics (harassment, discrimination, health) are answered from policy and flagged for a person.
