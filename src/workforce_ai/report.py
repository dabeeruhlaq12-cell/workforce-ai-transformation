"""Self-contained HTML report (no JavaScript, no external assets)."""

from __future__ import annotations

from html import escape
from statistics import mean
from typing import Any

from .guardrails import PROHIBITED_USE_NOTICE
from .opportunity import AUGMENT, AUTOMATE, HUMAN_LED, PROTECTED
from .pipeline import PipelineResult
from .privacy import K_MIN_GROUP
from .scenarios import CAPACITY_NOTE
from .skills import skill_name

CLASS_COLOURS = {AUTOMATE: "#2f6f9f", AUGMENT: "#5aa36b", HUMAN_LED: "#9aa3ad", PROTECTED: "#b5523b"}
HEAT_SKILLS = (
    "ai_literacy",
    "prompt_engineering",
    "ai_output_review",
    "workflow_automation",
    "data_privacy",
    "responsible_ai",
    "data_literacy",
    "stakeholder_management",
)

CSS = """
:root { --ink:#1d2430; --muted:#5b6573; --line:#dfe3e8; --panel:#f6f7f9; --accent:#2f6f9f; }
* { box-sizing:border-box; }
body { font:15px/1.5 -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; color:var(--ink); margin:0; background:#fff; }
main { max-width:1080px; margin:0 auto; padding:32px 24px 64px; }
h1 { font-size:28px; margin:0 0 4px; } h2 { font-size:20px; margin:40px 0 8px; border-top:1px solid var(--line); padding-top:24px; }
p.lede, .muted { color:var(--muted); }
.banner { background:#fff6e5; border:1px solid #f0d9a8; padding:10px 14px; border-radius:6px; margin:16px 0; font-size:14px; }
.tiles { display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:12px; margin:20px 0; }
.tile { background:var(--panel); border-radius:8px; padding:14px 16px; }
.tile .v { font-size:24px; font-weight:600; } .tile .l { color:var(--muted); font-size:13px; }
table { border-collapse:collapse; width:100%; font-size:13.5px; margin:8px 0; }
th, td { text-align:left; padding:6px 8px; border-bottom:1px solid var(--line); vertical-align:top; }
th { font-weight:600; color:var(--muted); font-size:12.5px; text-transform:uppercase; letter-spacing:.03em; }
td.num, th.num { text-align:right; font-variant-numeric:tabular-nums; }
.pill { display:inline-block; padding:1px 8px; border-radius:10px; color:#fff; font-size:12px; white-space:nowrap; }
.bar { height:10px; background:var(--accent); border-radius:2px; }
.heat td { text-align:center; font-variant-numeric:tabular-nums; }
.small { font-size:12.5px; color:var(--muted); }
footer { margin-top:48px; font-size:12.5px; color:var(--muted); }
"""


def _pct(x: float | None) -> str:
    return "–" if x is None else f"{x:.0%}"


def _money(x: float) -> str:
    sign = "-" if x < 0 else ""
    x = abs(x)
    if x >= 1_000_000:
        return f"{sign}${x / 1_000_000:.2f}M"
    if x >= 1_000:
        return f"{sign}${x / 1_000:.0f}k"
    return f"{sign}${x:.0f}"


def _pill(classification: str) -> str:
    return f'<span class="pill" style="background:{CLASS_COLOURS[classification]}">{escape(classification)}</span>'


def _heat_colour(gap: float) -> str:
    # 0 gap -> near white, 2+ levels -> strong orange
    t = max(0.0, min(1.0, gap / 2))
    r, g, b = (255 - int(t * 20), 255 - int(t * 120), 255 - int(t * 190))
    return f"rgb({r},{g},{b})"


def _line_chart(values: list[float], width: int = 520, height: int = 140) -> str:
    lo, hi = min(min(values), 0), max(max(values), 0)
    span = (hi - lo) or 1
    step = width / max(1, len(values) - 1)
    pts = " ".join(f"{i * step:.1f},{height - (v - lo) / span * height:.1f}" for i, v in enumerate(values))
    zero = height - (0 - lo) / span * height
    return (
        f'<svg viewBox="-4 -4 {width + 8} {height + 24}" width="100%" style="max-width:{width + 8}px" role="img" '
        f'aria-label="Cumulative net value by month">'
        f'<line x1="0" x2="{width}" y1="{zero:.1f}" y2="{zero:.1f}" stroke="#c6ccd3" stroke-dasharray="3 3"/>'
        f'<polyline points="{pts}" fill="none" stroke="#2f6f9f" stroke-width="2.5"/>'
        f'<text x="0" y="{height + 18}" font-size="11" fill="#5b6573">Month 1</text>'
        f'<text x="{width}" y="{height + 18}" font-size="11" fill="#5b6573" text-anchor="end">Month {len(values)}</text>'
        f"</svg>"
    )


def render(result: PipelineResult) -> str:
    org = result.organisation
    base = result.scenarios["base"]
    unc = result.uncertainty
    readiness = mean(result.analysis.readiness.values())
    total_recs = sum(len(v) for v in result.recommendations.values())
    rec_hours = sum(r.hours for v in result.recommendations.values() for r in v)
    queue_counts = result.queue.counts()
    audit_ok, _ = result.audit.verify()
    parts: list[str] = []
    add = parts.append

    add("<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>")
    add(f"<title>Workforce AI transformation report</title><style>{CSS}</style></head><body><main>")
    add("<h1>Workforce AI transformation report</h1>")
    add(f"<p class='lede'>Example Corp (fictional) · {org['employees']} synthetic employees · seed {result.workforce.seed}</p>")
    add(
        f"<div class='banner'><strong>Synthetic data.</strong> Every person, number and policy in this report is generated. {escape(PROHIBITED_USE_NOTICE)}</div>"
    )

    add("<div class='tiles'>")
    for value, label in (
        (_pct(org["licensed_rate"]), "staff licensed for AI tools"),
        (_pct(org["active_rate"]), "active 4+ of the last 8 weeks"),
        (_pct(readiness), "average skills readiness for AI-augmented roles"),
        (f"{base['total_hours_released']:,.0f} h", "capacity released in 12 months (base case)"),
        (f"{base['steady_state_fte_capacity']:.0f} FTE", "capacity to redeploy at month 12 (base)"),
        (f"{_money(unc['net_value']['p10'])} to {_money(unc['net_value']['p90'])}", "12-month net value, P10 to P90"),
    ):
        add(f"<div class='tile'><div class='v'>{value}</div><div class='l'>{escape(label)}</div></div>")
    add("</div>")
    add(f"<p class='small'>{escape(CAPACITY_NOTE)}</p>")

    # Adoption
    add("<h2>AI adoption by department</h2>")
    add(f"<p class='muted'>Aggregates only; groups under {K_MIN_GROUP} people are suppressed. Hours saved are self-reported by licensed users.</p>")
    add(
        "<table><tr><th>Department</th><th class='num'>People</th><th>Stage</th><th>Active users</th><th class='num'>Licensed</th>"
        "<th class='num'>AI 101 done</th><th class='num'>Use cases</th><th class='num'>Hours saved / wk</th><th class='num'>Sentiment</th><th class='num'>Readiness</th></tr>"
    )
    for row in sorted(result.adoption, key=lambda r: -(r["active_rate"] or 0)):
        width = int((row["active_rate"] or 0) * 120)
        add(
            f"<tr><td>{escape(row['department'])}</td><td class='num'>{row['n']}</td><td>{escape(row['stage'])}</td>"
            f"<td><div class='bar' style='width:{width}px'></div><span class='small'>{_pct(row['active_rate'])}</span></td>"
            f"<td class='num'>{_pct(row['licensed_rate'])}</td><td class='num'>{_pct(row['ai_101_rate'])}</td>"
            f"<td class='num'>{row['use_cases']}</td><td class='num'>{row['hours_saved_reported']}</td>"
            f"<td class='num'>{row['sentiment']}/5</td><td class='num'>{_pct(row.get('readiness'))}</td></tr>"
        )
    add("</table>")

    # Opportunities
    add("<h2>Largest task-level opportunities</h2>")
    add(
        "<p class='muted'>Potential hours per week across everyone in the role, before adoption and realisation are applied. "
        "Each rating comes from five written factors; see the methodology.</p>"
    )
    add(
        "<table><tr><th>Task</th><th>Role</th><th>Rating</th><th class='num'>Exposure</th><th class='num'>Saving</th><th class='num'>People</th><th class='num'>Hours / wk</th><th>Why</th></tr>"
    )
    for task, people, hours in result.top_task_opportunities():
        add(
            f"<tr><td>{escape(task.task)}</td><td>{escape(result.role_name(task.role_id))}</td><td>{_pill(task.classification)}</td>"
            f"<td class='num'>{task.exposure:.2f}</td><td class='num'>{task.time_saving:.0%}</td><td class='num'>{people}</td>"
            f"<td class='num'>{hours:,.0f}</td><td class='small'>{escape(task.rationale[1])}</td></tr>"
        )
    add("</table>")

    add(
        "<h2>Roles</h2><table><tr><th>Role</th><th>Department</th><th class='num'>People</th><th class='num'>Time on AI-touched tasks</th><th class='num'>Potential h / person / wk</th><th>Protected decisions</th></tr>"
    )
    counts = result.headcount_by_role()
    for rid, a in sorted(result.assessments.items(), key=lambda kv: -kv[1].hours_per_fte_week):
        protected = ", ".join(t.task for t in a.tasks if t.classification == PROTECTED) or "–"
        add(
            f"<tr><td>{escape(a.role.name)}</td><td>{escape(a.role.department)}</td><td class='num'>{counts.get(rid, 0)}</td>"
            f"<td class='num'>{_pct(a.ai_touched_share)}</td><td class='num'>{a.hours_per_fte_week:.1f}</td><td class='small'>{escape(protected)}</td></tr>"
        )
    add("</table>")

    # Skills
    add("<h2>Skills gaps for AI-augmented roles</h2>")
    add("<p class='muted'>Mean gap in proficiency levels (0 to 4 scale) between today's assessed skills and each role's AI-augmented target.</p>")
    add("<table class='heat'><tr><th>Department</th>" + "".join(f"<th>{escape(skill_name(s))}</th>" for s in HEAT_SKILLS) + "</tr>")
    for dept in sorted(result.heatmap):
        cells = []
        for s in HEAT_SKILLS:
            gap = result.heatmap[dept].get(s)
            cells.append("<td>–</td>" if gap is None else f"<td style='background:{_heat_colour(gap)}'>{gap:.1f}</td>")
        add(f"<tr><td style='text-align:left'>{escape(dept)}</td>{''.join(cells)}</tr>")
    add("</table>")

    add(
        "<h3>Skills inventory: AI and data foundations</h3><table><tr><th>Skill</th><th class='num'>Coverage</th><th class='num'>Mean level</th><th class='num'>Proficient+</th><th class='num'>Validated evidence</th></tr>"
    )
    for row in result.inventory:
        if row["category"] != "AI & data foundations":
            continue
        add(
            f"<tr><td>{escape(str(row['skill']))}</td><td class='num'>{_pct(float(row['coverage']))}</td><td class='num'>{row['mean_level']}</td>"
            f"<td class='num'>{row['proficient_or_above']}</td><td class='num'>{_pct(float(row['validated_share']))}</td></tr>"
        )
    add("</table>")

    # Training
    add("<h2>Training recommendations</h2>")
    add(
        f"<p>{total_recs:,} recommendations ({rec_hours:,} learning hours) were generated, each within the person's quarterly learning budget. "
        f"All {queue_counts.get('pending_review', 0):,} are waiting for review by a manager or HR; none is shown to an employee before approval.</p>"
    )
    course_counts: dict[str, int] = {}
    for recs in result.recommendations.values():
        for r in recs:
            course_counts[r.course_title] = course_counts.get(r.course_title, 0) + 1
    add("<table><tr><th>Most recommended courses</th><th class='num'>People</th></tr>")
    for title, n in sorted(course_counts.items(), key=lambda kv: -kv[1])[:8]:
        add(f"<tr><td>{escape(title)}</td><td class='num'>{n}</td></tr>")
    add("</table>")
    example_id = next(iter(result.recommendations))
    example = result.recommendations[example_id][0] if result.recommendations[example_id] else None
    if example:
        add(
            f"<p class='small'><strong>Example explanation shown to the reviewer:</strong> {escape(example.explanation)} {escape(example.evidence_note)}</p>"
        )

    # Scenarios
    add("<h2>Productivity scenarios, 12 months</h2>")
    add(
        "<table><tr><th>Scenario</th><th class='num'>Adoption</th><th class='num'>Realisation</th><th class='num'>Hours released</th>"
        "<th class='num'>FTE capacity at M12</th><th class='num'>Value</th><th class='num'>Cost</th><th class='num'>Net</th><th class='num'>Payback month</th></tr>"
    )
    for scen in result.scenarios.values():
        inp = scen["scenario"]
        add(
            f"<tr><td>{escape(inp['name'])}</td><td class='num'>{_pct(inp['adoption_target'])}</td><td class='num'>{_pct(inp['realisation'])}</td>"
            f"<td class='num'>{scen['total_hours_released']:,.0f}</td><td class='num'>{scen['steady_state_fte_capacity']}</td>"
            f"<td class='num'>{_money(scen['total_value'])}</td><td class='num'>{_money(scen['total_cost'])}</td><td class='num'>{_money(scen['net_value'])}</td>"
            f"<td class='num'>{scen['payback_month'] or 'not in 12 months'}</td></tr>"
        )
    add("</table>")
    add("<p class='muted'>Base case cumulative net value:</p>")
    add(_line_chart([m["cumulative_net"] for m in base["months"]]))
    add(
        f"<p class='small'>Uncertainty ({unc['runs']} simulations of realisation, adoption and reinvestment): net value P10 {_money(unc['net_value']['p10'])}, "
        f"P50 {_money(unc['net_value']['p50'])}, P90 {_money(unc['net_value']['p90'])}; chance of a positive 12-month net: {_pct(unc['probability_net_positive'])}.</p>"
    )

    # Governance
    add("<h2>Governance checks</h2><table>")
    flags = result.equity["flags"]
    for check, status in (
        (
            "Employment decisions excluded",
            "Hiring, termination, promotion, pay, rating and discipline purposes are refused in code; protected tasks are never scored for automation.",
        ),
        (
            "Human review",
            f"{queue_counts.get('pending_review', 0):,} recommendations pending review; employees see only approved items and can contest them.",
        ),
        ("Audit log", "Hash chain intact" if audit_ok else "Hash chain BROKEN - investigate"),
        ("Small-group suppression", f"Aggregates hide groups under {K_MIN_GROUP} people."),
        (
            "Training equity",
            "No group below 80% of the best-served group on training offered" if not flags else "Flagged for review: " + ", ".join(flags),
        ),
        ("Data minimisation", "No names, contact details or free text; demographics stored separately and used only in aggregate."),
    ):
        add(f"<tr><td><strong>{escape(check)}</strong></td><td>{escape(status)}</td></tr>")
    add("</table>")

    add("<h2>How to read this report</h2><ul>")
    add(
        "<li>Task ratings are expert judgements written into the taxonomy. Treat them as hypotheses to test in a pilot with time studies, not as measurements.</li>"
    )
    add("<li>Skill levels are mostly self-assessed. Recommendations carry the evidence type so reviewers can ask for re-assessment.</li>")
    add("<li>Scenario value counts only reinvested hours at loaded cost. It is a planning estimate, not a forecast of savings.</li>")
    add(f"<li>Rating legend: {_pill(AUTOMATE)} {_pill(AUGMENT)} {_pill(HUMAN_LED)} {_pill(PROTECTED)}</li></ul>")
    add(
        "<footer>Generated by workforce-ai-transformation. Methodology: docs/METHODOLOGY.md. Strategy and 90-day roadmap: docs/STRATEGY.md, docs/ROADMAP_90_DAYS.md.</footer>"
    )
    add("</main></body></html>")
    return "".join(parts)


def summary(result: PipelineResult) -> dict[str, Any]:
    """Compact, JSON-friendly summary for the CLI."""
    base = result.scenarios["base"]
    return {
        "employees": result.organisation["employees"],
        "licensed_rate": result.organisation["licensed_rate"],
        "active_rate": result.organisation["active_rate"],
        "mean_readiness": round(mean(result.analysis.readiness.values()), 3),
        "recommendations": sum(len(v) for v in result.recommendations.values()),
        "review_queue": result.queue.counts(),
        "base_hours_released_12m": base["total_hours_released"],
        "base_fte_capacity_m12": base["steady_state_fte_capacity"],
        "base_net_value_12m": base["net_value"],
        "net_value_p10_p50_p90": result.uncertainty["net_value"],
        "equity_flags": result.equity["flags"],
        "audit_chain_intact": result.audit.verify()[0],
    }
