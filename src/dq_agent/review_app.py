"""Streamlit review interface (BUILD_SPEC section 10).

Run:  .venv/bin/streamlit run src/dq_agent/app.py   (this is the "Review rules" page)

For each pending rule: the English rule, the specification in plain English with its fields,
the preview (counts, excluded rows, masked examples), and the suggested enhancements. The person
approves, edits fields, accepts or rejects each suggestion, or rejects the rule. The decision
records who and when. After execution the scorecard by dimension is shown.
"""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st
from langgraph.types import Command

from dq_agent import orchestrator as orch
from dq_agent.evidence import now_iso
from dq_agent.profiler import MASKING_DEFERRED_NOTE
from dq_agent.schema import Severity
from dq_agent.settings import FLAG_NAMES, Env, load_flags
from dq_agent.ui.common import graph


def run_step(inp, cfg) -> None:
    """Advance the graph. A failure (model timeout, quota) leaves the run at its last checkpoint,
    so it can be resumed from the failed step instead of starting over."""
    try:
        g.invoke(inp, cfg)
    except Exception as e:  # noqa: BLE001 - shown to the reviewer, run stays resumable
        st.session_state["last_error"] = f"{type(e).__name__}: {e}"


g = graph()
env = Env()

with st.sidebar:
    st.header("Run")
    person = st.text_input("Reviewer name", key="person")
    thread = st.text_input("Run ID (resume an earlier run)", value=st.session_state.get("thread", ""))
    defaults = load_flags()
    flags = {f: st.checkbox(f, value=defaults[f]) for f in FLAG_NAMES}
    if st.button("Start new run", type="primary"):
        state = orch.initial_state(env.client_id, flags)
        st.session_state["thread"] = state["run_id"]
        with st.spinner("Profiling and drafting specifications…"):
            run_step(state, {"configurable": {"thread_id": state["run_id"]}})
        st.rerun()
    if thread:
        st.session_state["thread"] = thread
    st.caption(f"Client: {env.client_id} · profile dataset: {env.profile_dataset} · masking: {env.masking_mode}")
    if env.masking_mode == "none":
        st.warning(MASKING_DEFERRED_NOTE)

tid = st.session_state.get("thread")
if not tid:
    st.info("Enter your name and start a run in the sidebar.")
    st.stop()

cfg = {"configurable": {"thread_id": tid}}
values = g.get_state(cfg).values
st.title(f"Run {tid}")
if not values:
    st.error("No run with this ID.")
    st.stop()
u = values.get("usage") or {}
st.caption(f"Status: {values.get('status')} · LLM calls: {u.get('llm_calls', 0)} · tokens: {u.get('total_tokens', 0)} · "
           f"validator retries: {values.get('validator_retries_total', 0)} · approval edits: {values.get('approval_edits', 0)}")

err = st.session_state.pop("last_error", None)
if err:
    st.error(f"The last step failed: {err[:500]}")
if g.get_state(cfg).next and not orch.interrupt_payload(g, cfg):
    st.warning(f"The run stopped before finishing (next step: {', '.join(g.get_state(cfg).next)}). "
               "Nothing is lost; resume to retry from that step.")
    if st.button("Resume from the failed step", type="primary"):
        with st.spinner("Resuming…"):
            run_step(None, cfg)
        st.rerun()
    st.stop()

if values.get("status") == "stopped_validation":
    st.error(values.get("report"))
    st.stop()

payload = orch.interrupt_payload(g, cfg)
if payload:
    st.subheader(f"Approval round {payload['round']}: {len(payload['pending'])} rules waiting")
    if payload["unfit"]:
        with st.expander(f"{len(payload['unfit'])} rules do not fit a template (Stage 2 fallback)"):
            for rid, why in payload["unfit"].items():
                st.write(f"**{rid}** {payload['rules'][rid]} — {why}")
    with st.form("review"):
        answers = {}
        for rid in payload["pending"]:
            spec, pv = payload["specs"][rid], payload["preview"][rid]
            st.markdown(f"### {rid} · {payload['rules'][rid]}")
            c1, c2 = st.columns([3, 2])
            with c1:
                st.markdown(f"**In plain English:** {spec['description']}")
                st.markdown(f"**Checks** `{spec['table']}.{', '.join(spec['columns'])}` for **{spec['dimension']}** · "
                            f"owner **{spec['owner']}** · severity **{spec['severity']}**")
                if spec["filter"]:
                    st.markdown("**Only rows where:** " + " and ".join(
                        f"`{f['column']} {f['op']} {f['value'] if f['value'] is not None else ''}`" for f in spec["filter"]))
                st.json(spec["parameters"], expanded=False)
            with c2:
                m1, m2, m3 = st.columns(3)
                m1.metric("Evaluated", pv["evaluated"])
                m2.metric("Failing", pv["failing"])
                m3.metric("Excluded by filter", pv["excluded_by_filter"])
                if pv["examples"]:
                    st.caption(f"Failing examples (from {pv['dataset']}, masking: {pv['masking_mode']})")
                    st.dataframe(pd.DataFrame(pv["examples"]), hide_index=True)
            sugg = spec.get("suggested_enhancements") or []
            accepted = []
            for i, e in enumerate(sugg):
                if st.checkbox(f"Accept suggestion: {e['text']} (ref {e['profile_ref']})", key=f"{rid}_s{i}"):
                    accepted.append(i)
            decision = st.radio("Decision", ["approve", "edit", "reject"], key=f"{rid}_d", horizontal=True)
            edits = {}
            if decision == "edit":
                e1, e2 = st.columns(2)
                sev = e1.selectbox("Severity", [s.value for s in Severity],
                                   index=[s.value for s in Severity].index(spec["severity"]), key=f"{rid}_sev")
                own = e2.text_input("Owner", spec["owner"], key=f"{rid}_own")
                params = st.text_area("Parameters (JSON)", json.dumps(spec["parameters"]), key=f"{rid}_par")
                if sev != spec["severity"]:
                    edits["severity"] = sev
                if own != spec["owner"]:
                    edits["owner"] = own
                try:
                    p = json.loads(params)
                    if p != spec["parameters"]:
                        edits["parameters"] = p
                except json.JSONDecodeError:
                    st.error("Parameters are not valid JSON; they will not be changed.")
            comment = st.text_input("Comment", key=f"{rid}_c")
            with st.expander("Compiled SQL (generated from the specification; read-only)"):
                st.code(payload["sql"][rid], language="sql")
            answers[rid] = {"decision": decision, "edits": edits, "suggestions_accepted": accepted, "comment": comment}
            st.divider()
        submitted = st.form_submit_button("Submit decisions", type="primary")
    if submitted:
        if not person.strip():
            st.error("Enter your name in the sidebar first; every decision records who made it.")
            st.stop()
        for a in answers.values():
            a.update(person=person.strip(), time=now_iso())
        with st.spinner("Applying decisions (redrafting, or executing approved rules)…"):
            run_step(Command(resume=answers), cfg)
        st.cache_data.clear()  # approved rules change the dashboard
        st.rerun()
elif values.get("status") == "done":
    st.success(values.get("report"))
    st.page_link("ui/dashboard.py", label="Open the data quality dashboard", icon="📊")
    st.subheader("Scorecard by dimension")
    st.dataframe(pd.DataFrame(values["scores"]).T, use_container_width=True)
    st.subheader("Rule results")
    st.dataframe(pd.DataFrame(values["results"].values()), hide_index=True, use_container_width=True)
else:
    st.info("The run is working or has not reached the approval step.")
