"""All rules: one read-only card per input rule, laid out like the review screen. Each approved rule shows its
wording, specification, preview counts, failing examples, suggestions, approval record, SQL and latest score.
Rules with no approved specification (long-tail rules that fit no template) are listed at the end."""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from dq_agent import dashboard_data as dd
from dq_agent.settings import Env
from dq_agent.ui.common import evidence, pct, results

env = Env()
st.title("All rules")

try:
    res = results(env.client_id)
    load_error = None
except Exception as e:  # noqa: BLE001 - cards still show from the evidence without BigQuery scores
    res, load_error = pd.DataFrame(columns=dd.RESULT_COLUMNS), f"{type(e).__name__}: {e}"
rules = dd.all_rules(res, evidence(env.client_id))
if load_error:
    st.warning(f"Could not load scores from BigQuery, so only the approved specifications are shown. {load_error[:300]}")

built = rules[rules["status"] != "Not built"]
not_built = rules[rules["status"] == "Not built"]
st.caption(f"Client **{env.client_id}** · {len(rules)} rules · {len(built)} approved and running · "
           f"{len(not_built)} without an approved specification · read-only; to change a rule, start a run on the "
           "Review page")

f1, f2, f3, f4 = st.columns([2, 1, 1, 1])
query = f1.text_input("Search", placeholder="Rule ID, wording, column or owner")
tables = f2.multiselect("Table", sorted(built["table_name"].dropna().unique()), placeholder="All tables")
dims = f3.multiselect("Dimension", sorted(built["dimension_label"].dropna().unique()), placeholder="All dimensions")
stats = f4.multiselect("Status", [s for s in dd.STATUS_ORDER if s in set(built["status"])], placeholder="All statuses")
v = built
for col, chosen in (("table_name", tables), ("dimension_label", dims), ("status", stats)):
    if chosen:
        v = v[v[col].isin(chosen)]
if query:
    q = query.lower()
    hay = v[["rule_id", "rule_text", "description", "table_name", "columns", "owner"]].astype(str).agg(" ".join, axis=1)
    v = v[hay.str.lower().str.contains(q, regex=False)]
st.caption(f"Showing {len(v)} of {len(built)} approved rules")


def score_line(r) -> str:
    if pd.isna(r.get("score")):
        return "No result yet"
    return f"{dd.STATUS_ICON[r['status']]} **{r['status']}** · {pct(r['score'])} of rows passing"


for _, r in v.iterrows():
    with st.container(border=True):
        top, badge = st.columns([4, 1])
        top.markdown(f"### {r['rule_id']} · {r['rule_text'] or r['description']}")
        badge.markdown(score_line(r))
        c1, c2 = st.columns([3, 2])
        with c1:
            st.markdown(f"**In plain English:** {r['description']}")
            st.markdown(f"**Checks** `{r['table_name']}.{r['columns']}` for **{r['dimension_label']}** · "
                        f"owner **{r['owner']}** · severity **{r['severity']}**")
            if r["filter"]:
                st.markdown("**Only rows where:** " + " and ".join(
                    f"`{f['column']} {f['op']} {f['value'] if f['value'] is not None else ''}`" for f in r["filter"]))
            st.json(r["parameters"], expanded=False)
            st.caption(f"Approved by **{r['decided_by'] or 'unknown'}** · {str(r['decided_at'])[:16].replace('T', ' ')} UTC"
                       + (f" · comment: {r['comment']}" if r.get("comment") else ""))
        with c2:
            if pd.notna(r.get("evaluated")):
                m1, m2, m3 = st.columns(3)
                m1.metric("Evaluated", int(r["evaluated"]))
                m2.metric("Failing", int(r["failing"]))
                m3.metric("Excluded by filter", int(r["excluded_by_filter"]))
                st.caption("Counts from the latest run on BigQuery")
            elif pd.notna(r.get("preview_evaluated")):
                m1, m2, m3 = st.columns(3)
                m1.metric("Evaluated", int(r["preview_evaluated"]))
                m2.metric("Failing", int(r["preview_failing"]))
                m3.metric("Excluded by filter", int(r["preview_excluded"]))
                st.caption("Counts from the preview at approval")
            if r["examples"]:
                st.caption("Failing examples (from the preview, dataset labelled synthetic)")
                st.dataframe(pd.DataFrame(r["examples"]), hide_index=True)
        sugg = r["suggestions"] or []
        if sugg:
            accepted = set(r["suggestions_accepted"] or [])
            st.markdown("**Suggested enhancements**")
            for i, e in enumerate(sugg):
                mark = "✅ accepted" if i in accepted else "not accepted"
                st.markdown(f"- {e['text']} ({mark}; ref `{e['profile_ref']}`)")
        with st.expander("Compiled SQL (generated from the specification; read-only)"):
            st.code(r["sql"], language="sql")

if not not_built.empty and not (query or tables or dims or stats):
    st.subheader(f"{len(not_built)} rules without an approved specification")
    st.caption("Long-tail rules that fit no template (cross-table or conditional) wait for the Stage 2 fallback path; "
               "other rules here are still in review.")
    for _, r in not_built.iterrows():
        st.markdown(f"- **{r['rule_id']}** · {r['rule_text']}")

with st.expander("Download"):
    cols = ["rule_id", "rule_text", "description", "dimension", "table_name", "columns", "severity", "owner",
            "score", "status", "evaluated", "failing", "excluded_by_filter", "decided_by", "decided_at"]
    out = rules[[c for c in cols if c in rules]].copy()
    if "parameters" in rules:
        out["parameters"] = rules["parameters"].map(lambda p: json.dumps(p) if isinstance(p, dict) else "")
    st.download_button("Download all rules (CSV)", out.to_csv(index=False), "all_rules.csv", "text/csv")
