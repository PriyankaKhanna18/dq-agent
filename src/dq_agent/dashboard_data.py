"""Data for the landing page and the data quality dashboard. No LLM is involved.

Scores come from dq_results.rule_results (written by the executor); rule wording, owner, severity
and the reviewer's decision come from the Git evidence folders. Failing examples shown on the
dashboard are the preview examples already committed as evidence (masked, or from a dataset
labelled synthetic=true), so the dashboard never reads raw tables itself.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from . import bq as bqmod
from .executor import RESULTS_TABLE
from .settings import ROOT, Env

# Score bands for a rule (share of evaluated rows that pass). Status always ships with an icon and a label.
HEALTHY, WATCH = 0.99, 0.95
STATUS_ORDER = ["Failing", "Watch", "Healthy"]
STATUS_ICON = {"Healthy": "✅", "Watch": "⚠️", "Failing": "⛔"}
SEVERITY_ORDER = ["critical", "high", "medium", "low"]
DIMENSION_LABEL = {"no_data": "Completeness", "range": "Range", "duplicate": "Uniqueness",
                   "reference_data": "Reference data", "data_type": "Data type", "pattern": "Pattern",
                   "language": "Language"}

RESULT_COLUMNS = ["run_id", "client_id", "rule_id", "dimension", "table_name", "evaluated", "failing",
                  "excluded_by_filter", "score", "template_hash", "executed_at"]


def status(score: float) -> str:
    return "Healthy" if score >= HEALTHY else "Watch" if score >= WATCH else "Failing"


def load_results(env: Env, client_id: str, bq=None) -> pd.DataFrame:
    """Every stored execution for the client, oldest first. Empty frame when nothing has run yet."""
    sql = (f"SELECT {', '.join(RESULT_COLUMNS)} FROM `{env.project}.{env.results_dataset}.{RESULTS_TABLE}` "
           "WHERE client_id = @client_id ORDER BY executed_at")
    try:
        rows = bqmod.run_query(env, sql, {"client_id": client_id}, env.results_dataset, bq=bq)
    except Exception as e:  # noqa: BLE001 - a missing results table just means nothing has run
        if "Not found" in str(e):
            return pd.DataFrame(columns=RESULT_COLUMNS)
        raise
    df = pd.DataFrame(rows, columns=RESULT_COLUMNS)
    df["executed_at"] = pd.to_datetime(df["executed_at"], utc=True)
    return df


def load_evidence(client_id: str, repo: Path = ROOT) -> pd.DataFrame:
    """One row per approved rule from evidence/<client_id>/<rule_id>/."""
    rules = _rule_text(repo)
    rows = []
    for folder in sorted((repo / "evidence" / client_id).glob("*/")):
        spec_f = folder / "spec.json"
        if not spec_f.exists():
            continue
        spec = json.loads(spec_f.read_text())
        dec = _read_json(folder / "decision.json")
        prev = _read_json(folder / "preview.json")
        rows.append(dict(
            rule_id=spec["rule_id"], rule_text=rules.get(spec["rule_id"], ""), description=spec["description"],
            dimension=spec["dimension"], table_name=spec["table"], columns=", ".join(spec["columns"]),
            severity=spec["severity"], owner=spec["owner"], filter=spec.get("filter") or [],
            parameters=spec.get("parameters") or {}, decided_by=dec.get("person", ""), decided_at=dec.get("time", ""),
            decision=dec.get("decision", ""), comment=dec.get("comment", ""),
            suggestions=spec.get("suggested_enhancements") or [],
            suggestions_accepted=dec.get("suggestions_accepted") or [], profile_refs=spec.get("profile_refs") or [],
            preview_evaluated=prev.get("evaluated"), preview_failing=prev.get("failing"),
            preview_excluded=prev.get("excluded_by_filter"), examples=prev.get("examples") or [],
            sql=(folder / "query.sql").read_text() if (folder / "query.sql").exists() else ""))
    return pd.DataFrame(rows)


def latest_per_rule(results: pd.DataFrame) -> pd.DataFrame:
    if results.empty:
        return results
    return results.sort_values("executed_at").groupby("rule_id", as_index=False).tail(1).reset_index(drop=True)


def rule_view(results: pd.DataFrame, evidence: pd.DataFrame) -> pd.DataFrame:
    """Latest result per rule joined with its evidence, plus status. Rules with results but no evidence still show."""
    latest = latest_per_rule(results)
    if latest.empty:
        return latest
    ev = evidence.drop(columns=["dimension", "table_name"], errors="ignore") if not evidence.empty else \
        pd.DataFrame(columns=["rule_id"])
    df = latest.merge(ev, on="rule_id", how="left")
    df["status"] = df["score"].map(status)
    df["dimension_label"] = df["dimension"].map(lambda d: DIMENSION_LABEL.get(d, d))
    for col, default in (("severity", "unknown"), ("owner", "unknown"), ("rule_text", ""), ("description", "")):
        df[col] = df[col].fillna(default) if col in df else default
    return df.sort_values(["score", "rule_id"]).reset_index(drop=True)


def run_trend(results: pd.DataFrame) -> pd.DataFrame:
    """Mean rule score per execution run, in time order."""
    if results.empty:
        return pd.DataFrame(columns=["run_id", "executed_at", "mean_score", "rules", "failing_rows"])
    g = results.groupby("run_id").agg(executed_at=("executed_at", "max"), mean_score=("score", "mean"),
                                      rules=("rule_id", "nunique"), failing_rows=("failing", "sum"))
    return g.reset_index().sort_values("executed_at").reset_index(drop=True)


def group_trend(results: pd.DataFrame, by: str) -> pd.DataFrame:
    """Mean rule score per run and per group (dimension_label, table_name or rule_id), in run order.
    `run` is a readable label ordered by when the run executed, so a single run still plots."""
    cols = ["run_id", "run", "run_order", by, "mean_score", "rules", "failing_rows"]
    if results.empty:
        return pd.DataFrame(columns=cols)
    df = results.copy()
    df["dimension_label"] = df["dimension"].map(lambda d: DIMENSION_LABEL.get(d, d))
    at = df.groupby("run_id")["executed_at"].max().sort_values()
    order = {rid: i for i, rid in enumerate(at.index)}
    g = df.groupby(["run_id", by]).agg(mean_score=("score", "mean"), rules=("rule_id", "nunique"),
                                       failing_rows=("failing", "sum")).reset_index()
    g["run_order"] = g["run_id"].map(order)
    g["run"] = g["run_id"].map(lambda r: f"{pd.Timestamp(at[r]):%d %b %H:%M} · {r[:6]}")
    return g[cols].sort_values(["run_order", by]).reset_index(drop=True)


def group_scores(view: pd.DataFrame, by: str) -> pd.DataFrame:
    """Mean rule score, rule count, failing rows and rules below the healthy band per group."""
    if view.empty:
        return pd.DataFrame(columns=[by, "mean_score", "rules", "failing_rows", "below_healthy"])
    g = view.groupby(by).agg(mean_score=("score", "mean"), rules=("rule_id", "count"), failing_rows=("failing", "sum"),
                             below_healthy=("status", lambda s: int((s != "Healthy").sum())))
    return g.reset_index().sort_values("mean_score").reset_index(drop=True)


def all_rules(results: pd.DataFrame, evidence: pd.DataFrame, repo: Path = ROOT) -> pd.DataFrame:
    """Every input rule in rule order: approved rules with their evidence and latest score, and rules with no
    approved specification yet (long-tail rules that fit no template, or rules still in review)."""
    view = rule_view(results, evidence) if not results.empty else evidence.assign(score=None, status=None)
    if not view.empty and "dimension_label" not in view:
        view["dimension_label"] = view["dimension"].map(lambda d: DIMENSION_LABEL.get(d, d))
    known = set(view["rule_id"]) if not view.empty else set()
    missing = [dict(rule_id=rid, rule_text=text, status="Not built") for rid, text in _rule_text(repo).items()
               if rid not in known]
    df = pd.concat([view, pd.DataFrame(missing)], ignore_index=True) if missing else view
    return df.sort_values("rule_id").reset_index(drop=True)


def _rule_text(repo: Path) -> dict[str, str]:
    path = repo / "data" / "rules_25.csv"
    if not path.exists():
        return {}
    return dict(pd.read_csv(path, dtype=str)[["rule_id", "text"]].itertuples(index=False, name=None))


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}
