"""Shared, cached resources for the Streamlit pages."""
from __future__ import annotations

import sqlite3

import pandas as pd
import streamlit as st

from dq_agent import dashboard_data as dd
from dq_agent import orchestrator as orch
from dq_agent.settings import ROOT, Env

CHECKPOINTS = ROOT / "runs" / "checkpoints.sqlite"
# Status palette (fixed, never reused for series); always shown with an icon and a label.
STATUS_COLOR = {"Healthy": "#0ca30c", "Watch": "#fab219", "Failing": "#d03b3b"}
SERIES_1 = "#2a78d6"
# Categorical slots in fixed order (never cycled); a chart shows at most eight series.
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]


@st.cache_resource
def graph():
    return orch.build_graph(checkpointer=orch.sqlite_checkpointer())


@st.cache_data(ttl=300, show_spinner="Loading results from BigQuery…")
def results(client_id: str) -> pd.DataFrame:
    return dd.load_results(Env(), client_id)


@st.cache_data(ttl=60)
def evidence(client_id: str) -> pd.DataFrame:
    return dd.load_evidence(client_id)


def runs() -> list[dict]:
    """Every saved run with its status and whether it is paused for approval, newest first."""
    if not CHECKPOINTS.exists():
        return []
    with sqlite3.connect(CHECKPOINTS) as con:
        ids = [r[0] for r in con.execute("SELECT thread_id, MAX(rowid) FROM checkpoints GROUP BY thread_id ORDER BY 2 DESC")]
    out = []
    g = graph()
    for tid in ids:
        cfg = {"configurable": {"thread_id": tid}}
        snap = g.get_state(cfg)
        v = snap.values or {}
        payload = orch.interrupt_payload(g, cfg)
        out.append(dict(run_id=tid, status=v.get("status") or ("stopped" if snap.next else "unknown"),
                        awaiting=len(payload["pending"]) if payload else 0, stopped=bool(snap.next) and not payload,
                        rules=len(v.get("rules") or [])))
    return out


def open_run(run_id: str) -> None:
    st.session_state["thread"] = run_id
    st.switch_page("review_app.py")


def pct(x: float, digits: int = 1) -> str:
    return f"{x * 100:.{digits}f}%"
