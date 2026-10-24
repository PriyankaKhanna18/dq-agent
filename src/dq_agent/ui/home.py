"""Landing page: what the agent does, where things stand, and where to go next."""
from __future__ import annotations

import streamlit as st

from dq_agent import dashboard_data as dd
from dq_agent.profiler import MASKING_DEFERRED_NOTE
from dq_agent.settings import Env, load_flags, load_models
from dq_agent.ui.common import evidence, open_run, pct, results, runs

env = Env()

st.title("Data Quality Rule Agent")
st.markdown("Turn data quality rules written in plain English into approved, tested checks on BigQuery. "
            "**The model interprets the rule; code builds, checks and runs the SQL**, and a person approves "
            "every rule before it runs.")

try:
    res = results(env.client_id)
    view = dd.rule_view(res, evidence(env.client_id))
    load_error = None
except Exception as e:  # noqa: BLE001 - the landing page still works without BigQuery
    res, view, load_error = None, None, f"{type(e).__name__}: {e}"
all_runs = runs()
waiting = [r for r in all_runs if r["awaiting"]]

# Where things stand
c1, c2, c3, c4 = st.columns(4)
if view is not None and not view.empty:
    c1.metric("Overall data quality score", pct(view["score"].mean()), border=True,
              help="Average share of checked rows that pass, across the latest result of every rule.")
    c2.metric("Rules running", len(view), border=True)
    c3.metric("Rules needing attention", int((view["status"] != "Healthy").sum()), border=True,
              help=f"Rules scoring below {pct(dd.HEALTHY, 0)} of rows passing.")
    c4.metric("Last checked (UTC)", res["executed_at"].max().strftime("%d %b, %H:%M"), border=True)
else:
    c1.metric("Overall data quality score", "—", border=True)
    c2.metric("Rules running", 0, border=True)
    c3.metric("Rules needing attention", "—", border=True)
    c4.metric("Last checked", "never", border=True)
if load_error:
    st.warning(f"Could not load results from BigQuery, so scores are not shown. {load_error[:300]}")

# Next steps
left, right = st.columns(2)
with left.container(border=True):
    st.subheader("📝 Review rules")
    st.write("Start a run on the client's rules. The agent profiles the data, drafts a specification for each rule, "
             "checks it and previews the counts. You approve, edit or reject each one.")
    if waiting:
        st.write(f"**{sum(r['awaiting'] for r in waiting)} rules** in {len(waiting)} run(s) are waiting for you.")
        for r in waiting[:3]:
            if st.button(f"Continue run {r['run_id']} · {r['awaiting']} rules waiting", key=f"open_{r['run_id']}"):
                open_run(r["run_id"])
    else:
        st.write("No runs are waiting for approval.")
    st.page_link("review_app.py", label="Go to review", icon="➡️")
with right.container(border=True):
    st.subheader("📊 Data quality dashboard")
    st.write("See how the data scores on every approved rule, by dimension, table, owner and severity, "
             "and drill into any rule for its failing examples, SQL and approval record.")
    if view is not None and not view.empty:
        worst = view[view["status"] != "Healthy"].head(3)
        for _, r in worst.iterrows():
            icon = dd.STATUS_ICON[r["status"]]
            st.markdown(f"{icon} **{r['status']}** · {r['rule_id']} · {pct(r['score'])} passing — "
                        f"{r['rule_text'] or r['description']}")
        if worst.empty:
            st.write("✅ Every rule is healthy.")
    st.page_link("ui/dashboard.py", label="Open the dashboard", icon="➡️")

# How it works
st.subheader("How it works")
steps = [
    ("1. Profile", "Reads column statistics and patterns from the profile dataset. No model call."),
    ("2. Draft", "The model turns each English rule into a typed specification."),
    ("3. Validate", "Code checks every table, column, figure and parameter; errors go back to the model."),
    ("4. Preview", "Code compiles the SQL from a fixed template and counts failing rows."),
    ("5. Approve and run", "You approve each rule; it runs on BigQuery and the evidence is committed to Git."),
]
for col, (title, text) in zip(st.columns(len(steps)), steps):
    with col.container(border=True, height="stretch"):
        st.markdown(f"**{title}**")
        st.caption(text)

flags = load_flags()
models = load_models()
on = [f for f, v in flags.items() if v] or ["none"]
st.caption(f"Client **{env.client_id}** · project `{env.project}` · profile dataset `{env.profile_dataset}` · "
           f"drafter `{models.get('drafter_model')}` ({models.get('provider')}) · default flags on: {', '.join(on)} · "
           f"{len(all_runs)} saved run(s)")
if env.masking_mode == "none":
    st.caption(f"⚠️ {MASKING_DEFERRED_NOTE}")
