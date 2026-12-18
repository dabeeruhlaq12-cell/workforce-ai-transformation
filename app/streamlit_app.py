"""Interactive dashboard: ``streamlit run app/streamlit_app.py``.

Pick a persona in the sidebar to see how access rules change what is shown.
"""

from __future__ import annotations

from dataclasses import replace

import pandas as pd
import plotly.express as px
import streamlit as st

from workforce_ai.assistant import PolicyAssistant, anthropic_client_from_env
from workforce_ai.guardrails import PERMITTED_PURPOSES, PROHIBITED_PURPOSES, PROHIBITED_USE_NOTICE
from workforce_ai.oversight import APPROVED, PENDING
from workforce_ai.pipeline import PipelineResult, run
from workforce_ai.privacy import AccessDenied, Viewer, can_view_employee
from workforce_ai.scenarios import CAPACITY_NOTE, PRESETS, monte_carlo, run_scenario
from workforce_ai.skills import skill_name
from workforce_ai.taxonomy import DEPARTMENTS, PROFICIENCY_LABELS, ROLE_INDEX

st.set_page_config(page_title="Workforce AI transformation", layout="wide")


@st.cache_resource(show_spinner="Generating the synthetic workforce...")
def load(n: int, seed: int) -> PipelineResult:
    return run(n=n, seed=seed, mc_runs=200)


with st.sidebar:
    st.title("Workforce AI")
    st.caption("Synthetic data for a fictional company.")
    n = st.select_slider("Synthetic employees", options=[200, 400, 600, 1000], value=600)
    seed = st.number_input("Seed", value=7, step=1)
    result = load(int(n), int(seed))
    persona = st.selectbox("View as", ["HR admin", "People manager", "Employee", "Consultant", "Executive"])
    if persona == "People manager":
        viewer = Viewer("people_manager", department=st.selectbox("Department", DEPARTMENTS))
    elif persona == "Employee":
        ids = [e.employee_id for e in result.workforce.employees]
        viewer = Viewer("employee", employee_id=st.selectbox("Employee", ids))
    else:
        viewer = Viewer({"HR admin": "hr_admin", "Consultant": "consultant", "Executive": "executive"}[persona])
    page = st.radio(
        "Page",
        ["Overview", "Opportunities", "Skills and training", "Review queue", "Policy assistant", "Scenarios", "Governance"],
    )

st.info(PROHIBITED_USE_NOTICE, icon="ℹ️")
employees = result.workforce.by_id()

if page == "Overview":
    st.header("AI adoption overview")
    org = result.organisation
    base = result.scenarios["base"]
    c = st.columns(4)
    c[0].metric("Licensed", f"{org['licensed_rate']:.0%}")
    c[1].metric("Active users", f"{org['active_rate']:.0%}")
    c[2].metric("Hours released, 12 months (base)", f"{base['total_hours_released']:,.0f}")
    c[3].metric("Capacity to redeploy at M12", f"{base['steady_state_fte_capacity']:.0f} FTE")
    st.caption(CAPACITY_NOTE)
    df = pd.DataFrame(result.adoption)
    st.plotly_chart(
        px.bar(
            df.sort_values("active_rate"),
            x="active_rate",
            y="department",
            orientation="h",
            color="stage",
            labels={"active_rate": "Active 4+ of last 8 weeks", "department": ""},
        ),
        use_container_width=True,
    )
    st.dataframe(
        df[
            ["department", "n", "stage", "licensed_rate", "active_rate", "ai_101_rate", "use_cases", "hours_saved_reported", "sentiment", "readiness"]
        ],
        hide_index=True,
        use_container_width=True,
    )
    st.caption("Groups under 5 people are suppressed. Hours saved are self-reported.")

elif page == "Opportunities":
    st.header("Role and task-level opportunity assessment")
    counts = result.headcount_by_role()
    roles = pd.DataFrame(
        [
            {
                "role": a.role.name,
                "department": a.role.department,
                "people": counts.get(rid, 0),
                "potential h/person/wk": a.hours_per_fte_week,
                "AI-touched time": a.ai_touched_share,
            }
            for rid, a in result.assessments.items()
        ]
    )
    st.plotly_chart(
        px.bar(roles.sort_values("potential h/person/wk"), x="potential h/person/wk", y="role", color="department", orientation="h"),
        use_container_width=True,
    )
    role_id = st.selectbox("Role", list(result.assessments), format_func=lambda r: ROLE_INDEX[r].name)
    for t in result.assessments[role_id].tasks:
        with st.expander(f"{t.classification} · {t.task} · saving {t.time_saving:.0%}"):
            st.write(f"Share of role time: {t.share:.0%} · exposure {t.exposure:.2f} · {t.hours_per_fte_week:.1f} h per person per week")
            st.bar_chart(pd.Series(t.contributions, name="contribution"))
            for line in t.rationale:
                st.write("- " + line)
            st.write("Skills used: " + ", ".join(skill_name(s) for s in t.skills))

elif page == "Skills and training":
    st.header("Skills inventory, gaps and training")
    inv = pd.DataFrame(result.inventory)
    cat = st.selectbox("Category", sorted(inv["category"].unique()))
    st.dataframe(inv[inv["category"] == cat], hide_index=True, use_container_width=True)
    heat = pd.DataFrame(result.heatmap).T.fillna(0)
    heat.columns = [skill_name(c) for c in heat.columns]
    st.subheader("Mean gap to AI-augmented target (levels)")
    st.plotly_chart(px.imshow(heat, color_continuous_scale="Oranges", aspect="auto"), use_container_width=True)

    st.subheader("Individual development view")
    visible = [e for e in result.workforce.employees if can_view_employee(viewer, e.employee_id, e.department)]
    if not visible:
        st.warning("This persona sees aggregates only.")
    else:
        emp_id = st.selectbox("Person", [e.employee_id for e in visible])
        emp = employees[emp_id]
        st.write(f"{ROLE_INDEX[emp.role_id].name} · {emp.department} · readiness {result.analysis.readiness[emp_id]:.0%}")
        gaps = pd.DataFrame(
            [
                {
                    "skill": skill_name(g.skill_id),
                    "current": PROFICIENCY_LABELS[g.current],
                    "target": PROFICIENCY_LABELS[g.target],
                    "evidence": g.evidence,
                    "why the target": "; ".join(g.reasons),
                }
                for g in result.analysis.gaps[emp_id]
            ]
        )
        st.dataframe(gaps, hide_index=True, use_container_width=True)
        items = [i for i in result.queue.items.values() if i.employee_id == emp_id]
        if viewer.role == "employee":
            items = [i for i in items if i.status in (APPROVED, "approved_with_changes")]
            if not items:
                st.info("No approved recommendations yet. Proposals appear here after your manager or HR reviews them.")
        for item in items:
            st.markdown(f"**{item.payload['course']}** ({item.payload['hours']} h) · status: `{item.status}`")
            st.caption(item.payload["explanation"] + " " + item.payload["evidence_note"])
            if viewer.role == "employee":
                reason = st.text_input("Reason to contest", key=f"contest-{item.item_id}")
                if st.button("Contest", key=f"btn-{item.item_id}") and reason:
                    result.queue.contest(viewer, item.item_id, reason)
                    st.rerun()

elif page == "Review queue":
    st.header("Human review of recommendations")
    try:
        pending = result.queue.pending(viewer)
    except AccessDenied as exc:
        pending = []
        st.warning(str(exc))
    if not viewer.can("approve"):
        st.warning("This persona cannot approve recommendations.")
    st.write(f"{len(pending)} items waiting for you. Status counts: {result.queue.counts()}")
    for item in pending[:25]:
        with st.expander(f"{item.employee_id} · {item.payload['course']} · {item.status}"):
            st.write(item.payload["explanation"])
            st.caption(item.payload["evidence_note"])
            reason = st.text_input("Reason (required to reject or change)", key=f"r-{item.item_id}")
            cols = st.columns(2)
            if cols[0].button("Approve", key=f"a-{item.item_id}"):
                result.queue.approve(viewer, item.item_id, reason or None)
                st.rerun()
            if cols[1].button("Reject", key=f"x-{item.item_id}"):
                if reason:
                    result.queue.reject(viewer, item.item_id, reason)
                    st.rerun()
                else:
                    st.error("Please give a reason.")

elif page == "Policy assistant":
    st.header("HR policy assistant")
    st.caption("Answers come only from Example Corp's (synthetic) policies, with sources. Please don't enter personal details.")
    client = anthropic_client_from_env()
    use_llm = st.toggle(
        "Let Claude write the answer from the cited sections",
        value=False,
        disabled=client is None,
        help="Needs the 'llm' extra and ANTHROPIC_API_KEY in the environment.",
    )
    assistant = PolicyAssistant(client=client if use_llm else None, audit=result.audit)
    question = st.chat_input("Ask about leave, learning, AI use, privacy...")
    if question:
        st.chat_message("user").write(question)
        ans = assistant.ask(question)
        with st.chat_message("assistant"):
            st.write(ans.text)
            if ans.citations:
                st.caption("Sources: " + "; ".join(ans.citations))
            if ans.redacted:
                st.caption("Removed before processing: " + ", ".join(ans.redacted))
            if ans.escalate_to_hr:
                st.caption("A person in HR can help with this.")

elif page == "Scenarios":
    st.header("Workforce productivity scenarios")
    preset = PRESETS[st.selectbox("Start from", list(PRESETS), index=1)]
    c = st.columns(3)
    scenario = replace(
        preset,
        adoption_target=c[0].slider("Adoption target", 0.0, 1.0, preset.adoption_target, 0.05),
        realisation=c[1].slider("Realisation of assessed potential", 0.0, 1.0, preset.realisation, 0.05),
        reinvestment_share=c[2].slider("Share of freed time reinvested", 0.0, 1.0, preset.reinvestment_share, 0.05),
        ramp_months=c[0].slider("Months to reach target", 1, 12, preset.ramp_months),
        licence_cost_per_user_month=c[1].number_input("Licence cost per user per month (USD)", value=preset.licence_cost_per_user_month),
        programme_cost_per_month=c[2].number_input("Programme cost per month (USD)", value=preset.programme_cost_per_month),
    )
    out = run_scenario(result.workforce, scenario, result.assessments)
    m = st.columns(4)
    m[0].metric("Hours released", f"{out['total_hours_released']:,.0f}")
    m[1].metric("Capacity at M12", f"{out['steady_state_fte_capacity']} FTE")
    m[2].metric("Net value", f"${out['net_value']:,.0f}")
    m[3].metric("Payback month", out["payback_month"] or "beyond 12")
    months = pd.DataFrame(out["months"])
    st.plotly_chart(px.line(months, x="month", y=["value", "cost", "cumulative_net"]), use_container_width=True)
    st.caption(CAPACITY_NOTE)
    if st.button("Run 300 simulations"):
        st.json(monte_carlo(result.workforce, scenario, runs=300, assessments=result.assessments))

elif page == "Governance":
    st.header("Governance and oversight")
    ok, bad = result.audit.verify()
    st.metric("Audit log entries", len(result.audit.entries), help="Hash-chained; edits are detectable")
    st.write("Audit chain intact." if ok else f"Audit chain broken at entry {bad}.")
    st.subheader("Permitted and prohibited purposes")
    st.write("Permitted: " + ", ".join(sorted(PERMITTED_PURPOSES)))
    st.write("Refused in code: " + ", ".join(sorted(PROHIBITED_PURPOSES)))
    st.subheader("Training equity check")
    if viewer.can("fairness_report"):
        for attr in ("age_band", "gender"):
            st.dataframe(pd.DataFrame(result.equity[attr]), hide_index=True, use_container_width=True)
        st.write("Flags: " + (", ".join(result.equity["flags"]) or "none"))
    else:
        st.warning("Only HR administrators can see the equity report.")
    st.subheader("Recent audit entries")
    st.dataframe(pd.DataFrame(result.audit.entries[-20:]), hide_index=True, use_container_width=True)

st.sidebar.caption(f"Review queue: {result.queue.counts().get(PENDING, 0)} pending")
