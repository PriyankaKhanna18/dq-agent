"""Data quality dashboard: latest score of every approved rule, by dimension, table, owner and severity,
with a drill-down into each rule (wording, specification, failing examples, SQL, approval record)."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from dq_agent import dashboard_data as dd
from dq_agent.settings import Env
from dq_agent.ui.common import SERIES, SERIES_1, STATUS_COLOR, evidence, pct, results

env = Env()

head, refresh = st.columns([5, 1], vertical_alignment="bottom")
head.title("Data quality dashboard")
if refresh.button("Refresh data", icon="🔄", use_container_width=True):
    st.cache_data.clear()
    st.rerun()

try:
    res = results(env.client_id)
except Exception as e:  # noqa: BLE001
    st.error(f"Could not load results from BigQuery: {type(e).__name__}: {str(e)[:400]}")
    st.stop()
view = dd.rule_view(res, evidence(env.client_id))
if view.empty:
    st.info("No rule has run yet. Approve rules on the Review page; their results appear here.")
    st.page_link("review_app.py", label="Go to review", icon="📝")
    st.stop()

last = res["executed_at"].max()
st.caption(f"Client **{env.client_id}** · latest result of each approved rule from `{env.results_dataset}.rule_results` · "
           f"last run {last.strftime('%d %b %Y, %H:%M UTC')} · a rule is ✅ Healthy at {pct(dd.HEALTHY, 0)} of rows "
           f"passing or more, ⚠️ Watch from {pct(dd.WATCH, 0)}, ⛔ Failing below that")

# Filters, one row above everything they affect
f1, f2, f3, f4, f5 = st.columns(5)
opts = lambda col, order=None: [x for x in (order or sorted(view[col].dropna().unique())) if x in set(view[col])]  # noqa: E731
tables = f1.multiselect("Table", opts("table_name"), placeholder="All tables")
dims = f2.multiselect("Dimension", opts("dimension_label"), placeholder="All dimensions")
sevs = f3.multiselect("Severity", opts("severity", dd.SEVERITY_ORDER + ["unknown"]), placeholder="All severities")
owners = f4.multiselect("Owner", opts("owner"), placeholder="All owners")
stats = f5.multiselect("Status", opts("status", dd.STATUS_ORDER), placeholder="All statuses")
v = view
for col, chosen in (("table_name", tables), ("dimension_label", dims), ("severity", sevs), ("owner", owners),
                    ("status", stats)):
    if chosen:
        v = v[v[col].isin(chosen)]
if v.empty:
    st.warning("No rules match these filters.")
    st.stop()

# Headline numbers
n_fail, n_watch = int((v["status"] == "Failing").sum()), int((v["status"] == "Watch").sum())
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Data quality score", pct(v["score"].mean()), border=True,
          help="Average, over rules, of the share of checked rows that pass.")
k2.metric("Rules checked", len(v), border=True)
k3.metric("✅ Healthy", int((v["status"] == "Healthy").sum()), border=True)
k4.metric("⚠️ Watch · ⛔ Failing", f"{n_watch} · {n_fail}", border=True)
k5.metric("Failing rows", f"{int(v['failing'].sum()):,}", border=True,
          help="Rows that break a rule, summed over rules; a row breaking two rules counts twice.")

crit = v[(v["severity"] == "critical") & (v["status"] != "Healthy")]
if not crit.empty:
    st.error("Critical rules needing attention: " + ", ".join(
        f"{dd.STATUS_ICON[r.status]} {r.rule_id} ({pct(r.score)})" for r in crit.itertuples()))

# Charts
status_scale = alt.Scale(domain=dd.STATUS_ORDER, range=[STATUS_COLOR[s] for s in dd.STATUS_ORDER])
status_legend = alt.Legend(title=None, orient="top", labelExpr=(
    "datum.label == 'Healthy' ? '✅ Healthy' : datum.label == 'Watch' ? '⚠️ Watch' : '⛔ Failing'"))
c1, c2 = st.columns(2)
with c1:
    st.subheader("Rule status by dimension")
    counts = v.groupby(["dimension_label", "status"]).size().reset_index(name="rules")
    counts["order"] = counts["status"].map(dd.STATUS_ORDER.index)
    dim_order = dd.group_scores(v, "dimension_label")["dimension_label"].tolist()
    chart = alt.Chart(counts).mark_bar(cornerRadiusEnd=4, height=18, stroke="white", strokeWidth=2).encode(
        y=alt.Y("dimension_label:N", sort=dim_order, title=None),
        x=alt.X("rules:Q", title="Rules", axis=alt.Axis(tickMinStep=1, grid=False)),
        color=alt.Color("status:N", scale=status_scale, legend=status_legend),
        order=alt.Order("order:Q"),
        tooltip=[alt.Tooltip("dimension_label:N", title="Dimension"), alt.Tooltip("status:N", title="Status"),
                 alt.Tooltip("rules:Q", title="Rules")])
    st.altair_chart(chart.properties(height=40 * len(dim_order) + 30), use_container_width=True)
with c2:
    st.subheader("Rules failing the most rows")
    top = v.assign(fail_rate=1 - v["score"]).sort_values("fail_rate", ascending=False).head(10)
    base = alt.Chart(top).encode(
        y=alt.Y("rule_id:N", sort=top["rule_id"].tolist(), title=None),
        x=alt.X("fail_rate:Q", title="Share of checked rows failing", axis=alt.Axis(format="%", grid=False)),
        tooltip=[alt.Tooltip("rule_id:N", title="Rule"), alt.Tooltip("rule_text:N", title="Rule text"),
                 alt.Tooltip("fail_rate:Q", title="Failing", format=".2%"),
                 alt.Tooltip("failing:Q", title="Failing rows", format=","),
                 alt.Tooltip("evaluated:Q", title="Rows checked", format=",")])
    bars = base.mark_bar(cornerRadiusEnd=4, height=16, color=SERIES_1)
    labels = base.mark_text(align="left", dx=4, color="gray").encode(text=alt.Text("fail_rate:Q", format=".1%"))
    st.altair_chart((bars + labels).properties(height=28 * len(top) + 30), use_container_width=True)

# Scorecards
def scorecard(by: str, label: str) -> None:
    g = dd.group_scores(v, by)
    st.dataframe(g.rename(columns={by: label}), hide_index=True, use_container_width=True, column_config={
        "mean_score": st.column_config.ProgressColumn("Score", format="percent", min_value=0.0, max_value=1.0),
        "rules": st.column_config.NumberColumn("Rules"),
        "failing_rows": st.column_config.NumberColumn("Failing rows", format="localized"),
        "below_healthy": st.column_config.NumberColumn("Need attention")})


st.subheader("Scorecards")
t1, t2, t3, t4 = st.tabs(["By dimension", "By table", "By owner", "By severity"])
with t1:
    scorecard("dimension_label", "Dimension")
with t2:
    scorecard("table_name", "Table")
with t3:
    scorecard("owner", "Owner")
with t4:
    scorecard("severity", "Severity")

trend = dd.run_trend(res[res["rule_id"].isin(v["rule_id"])])
st.subheader("Score over time")
if len(trend) < 2:
    st.caption(f"Only {len(trend)} run so far. The trend appears once the rules have run more than once.")
else:
    line = alt.Chart(trend).mark_line(point=alt.OverlayMarkDef(size=64), strokeWidth=2, color=SERIES_1).encode(
        x=alt.X("executed_at:T", title=None),
        y=alt.Y("mean_score:Q", title="Score", axis=alt.Axis(format="%"), scale=alt.Scale(zero=False)),
        tooltip=[alt.Tooltip("run_id:N", title="Run"), alt.Tooltip("executed_at:T", title="Ran at", format="%d %b %H:%M"),
                 alt.Tooltip("mean_score:Q", title="Score", format=".2%"), alt.Tooltip("rules:Q", title="Rules")])
    st.altair_chart(line.properties(height=220), use_container_width=True)

st.subheader("Score trend across runs")
GROUPS = {"Dimension": "dimension_label", "Table": "table_name", "Rule": "rule_id"}
by_label = st.segmented_control("Break down by", list(GROUPS), default="Dimension", key="trend_by") or "Dimension"
by = GROUPS[by_label]
gt = dd.group_trend(res[res["rule_id"].isin(v["rule_id"])], by)
if by == "rule_id":
    # One line per rule would exceed the eight categorical hues; show the chosen rules (lowest scores first).
    worst = v.sort_values("score")["rule_id"].tolist()
    picked = st.multiselect("Rules to show (up to 8)", worst, default=worst[:5], max_selections=8, key="trend_rules")
    gt = gt[gt["rule_id"].isin(picked)]
groups = sorted(gt[by].unique().tolist())[: len(SERIES)]
gt = gt[gt[by].isin(groups)]
n_runs = gt["run_id"].nunique()
if gt.empty:
    st.caption("Nothing to show for this selection.")
else:
    if n_runs < 2:
        st.caption("Only one run so far, so each line is a single point. Lines appear once the rules run again.")
    run_sort = gt.drop_duplicates("run").sort_values("run_order")["run"].tolist()
    trend_chart = alt.Chart(gt).mark_line(point=alt.OverlayMarkDef(size=64), strokeWidth=2).encode(
        x=alt.X("run:O", title="Run", sort=run_sort, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("mean_score:Q", title="Score", axis=alt.Axis(format="%"), scale=alt.Scale(zero=False)),
        color=alt.Color(f"{by}:N", title=by_label, scale=alt.Scale(domain=groups, range=SERIES[: len(groups)]),
                        legend=alt.Legend(orient="bottom")),
        tooltip=[alt.Tooltip(f"{by}:N", title=by_label), alt.Tooltip("run:N", title="Run"),
                 alt.Tooltip("mean_score:Q", title="Score", format=".2%"),
                 alt.Tooltip("rules:Q", title="Rules"), alt.Tooltip("failing_rows:Q", title="Failing rows", format=",")])
    st.altair_chart(trend_chart.properties(height=280), use_container_width=True)

# All rules, with drill-down
st.subheader("Rules")
st.caption("Select a rule to see its details.")
table = v.assign(status_label=v["status"].map(lambda s: f"{dd.STATUS_ICON[s]} {s}"))[
    ["status_label", "rule_id", "rule_text", "dimension_label", "table_name", "severity", "owner", "score",
     "failing", "evaluated", "excluded_by_filter"]]
sel = st.dataframe(table, hide_index=True, use_container_width=True, on_select="rerun", selection_mode="single-row",
                   key="rules_table", column_config={
                       "status_label": "Status", "rule_id": "ID", "rule_text": st.column_config.TextColumn("Rule", width="large"),
                       "dimension_label": "Dimension", "table_name": "Table", "severity": "Severity", "owner": "Owner",
                       "score": st.column_config.ProgressColumn("Score", format="percent", min_value=0.0, max_value=1.0),
                       "failing": st.column_config.NumberColumn("Failing", format="localized"),
                       "evaluated": st.column_config.NumberColumn("Checked", format="localized"),
                       "excluded_by_filter": st.column_config.NumberColumn("Excluded by filter", format="localized")})
st.download_button("Download as CSV", table.to_csv(index=False), f"dq_scores_{env.client_id}.csv", "text/csv")

rows = sel.selection.rows if sel and sel.selection else []
if rows:
    r = table.iloc[rows[0]]
    d = v[v["rule_id"] == r["rule_id"]].iloc[0]
    with st.container(border=True):
        st.markdown(f"### {d['rule_id']} · {dd.STATUS_ICON[d['status']]} {d['status']} · {pct(d['score'], 2)} passing")
        st.markdown(f"**Rule:** {d['rule_text']}")
        st.markdown(f"**In plain English:** {d['description']}")
        a, b, c, e = st.columns(4)
        a.metric("Rows checked", f"{int(d['evaluated']):,}")
        b.metric("Failing", f"{int(d['failing']):,}")
        c.metric("Excluded by filter", f"{int(d['excluded_by_filter']):,}")
        e.metric("Severity", str(d["severity"]).capitalize())
        flt = d.get("filter") if isinstance(d.get("filter"), list) else []
        st.markdown(f"Checks `{d['table_name']}.{d.get('columns', '')}` for **{d['dimension_label']}** · owner "
                    f"**{d['owner']}**" + (" · only rows where " + " and ".join(
                        f"`{f['column']} {f['op']} {f.get('value') if f.get('value') is not None else ''}`" for f in flt)
                        if flt else ""))
        if d.get("decided_by"):
            st.caption(f"Approved by {d['decided_by']} on {d['decided_at']} · run {d['run_id']} · "
                       f"evidence in evidence/{env.client_id}/{d['rule_id']}/")
        ex = d.get("examples") if isinstance(d.get("examples"), list) else []
        if ex:
            st.markdown("**Failing examples** (from the approval preview)")
            st.dataframe(pd.DataFrame(ex), hide_index=True)
        if isinstance(d.get("parameters"), dict) and d["parameters"]:
            with st.expander("Parameters"):
                st.json(d["parameters"])
        if d.get("sql"):
            with st.expander("SQL that runs this check"):
                st.code(d["sql"], language="sql")
