"""Executor (BUILD_SPEC step 8): run approved SQL on real data, store counts and scores in dq_results.

No LLM is involved. Results are written with a batch load job (free tier), not streaming inserts.
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict

from google.cloud import bigquery
from pydantic import BaseModel

from . import bq as bqmod
from . import compiler
from .schema import Spec
from .settings import Env

RESULTS_TABLE = "rule_results"
RESULTS_SCHEMA = [
    bigquery.SchemaField("run_id", "STRING"), bigquery.SchemaField("client_id", "STRING"),
    bigquery.SchemaField("rule_id", "STRING"), bigquery.SchemaField("dimension", "STRING"),
    bigquery.SchemaField("table_name", "STRING"), bigquery.SchemaField("evaluated", "INT64"),
    bigquery.SchemaField("failing", "INT64"), bigquery.SchemaField("excluded_by_filter", "INT64"),
    bigquery.SchemaField("score", "FLOAT64"), bigquery.SchemaField("template_hash", "STRING"),
    bigquery.SchemaField("executed_at", "TIMESTAMP"),
]


class Result(BaseModel):
    rule_id: str
    dimension: str
    table: str
    evaluated: int
    failing: int
    excluded_by_filter: int
    score: float


def execute(env: Env, spec: Spec, sql: str, bq=None) -> Result:
    row = bqmod.run_query(env, sql, compiler.params(spec), env.execute_dataset, bq=bq)[0]
    ev, fail = int(row["evaluated"]), int(row["failing"])
    return Result(rule_id=spec.rule_id, dimension=spec.dimension.value, table=spec.table, evaluated=ev, failing=fail,
                  excluded_by_filter=int(row["excluded_by_filter"]), score=round(1 - fail / ev, 6) if ev else 1.0)


def ensure_results_dataset(env: Env, bq=None) -> None:
    """Creates dq_results and its table if missing (approved by the user on 2026-10-23)."""
    bq = bq or bqmod.client(env)
    ds = bigquery.Dataset(f"{env.project}.{env.results_dataset}")
    ds.location = env.location
    bq.create_dataset(ds, exists_ok=True)
    bq.create_table(bigquery.Table(f"{env.project}.{env.results_dataset}.{RESULTS_TABLE}", schema=RESULTS_SCHEMA),
                    exists_ok=True)


def store_results(env: Env, run_id: str, client_id: str, results: list[Result], bq=None) -> None:
    if not results:
        return
    bq = bq or bqmod.client(env)
    ensure_results_dataset(env, bq)
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    th = compiler.template_hash()
    rows = [dict(run_id=run_id, client_id=client_id, rule_id=r.rule_id, dimension=r.dimension, table_name=r.table,
                 evaluated=r.evaluated, failing=r.failing, excluded_by_filter=r.excluded_by_filter, score=r.score,
                 template_hash=th, executed_at=now) for r in results]
    cfg = bigquery.LoadJobConfig(schema=RESULTS_SCHEMA, write_disposition="WRITE_APPEND")
    bq.load_table_from_json(rows, f"{env.project}.{env.results_dataset}.{RESULTS_TABLE}", job_config=cfg).result()


def scorecard(results: list[Result]) -> dict[str, dict]:
    """Score by dimension: mean rule score, rules, failing rows."""
    agg: dict[str, list[Result]] = defaultdict(list)
    for r in results:
        agg[r.dimension].append(r)
    return {d: {"rules": len(rs), "mean_score": round(sum(r.score for r in rs) / len(rs), 4),
                "failing_rows": sum(r.failing for r in rs)} for d, rs in sorted(agg.items())}
