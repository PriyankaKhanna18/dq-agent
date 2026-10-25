"""The only place that talks to BigQuery.

Every query is dry-run first, refused if it would scan more than `maximum_bytes_billed`,
then run with `maximum_bytes_billed` set on the job.
"""
from __future__ import annotations

from typing import Any

from google.cloud import bigquery

from .settings import Env


class BytesLimitExceeded(RuntimeError):
    pass


_clients: dict[tuple[str, str], bigquery.Client] = {}


def client(env: Env) -> bigquery.Client:
    key = (env.project, env.location)
    if key not in _clients:
        _clients[key] = bigquery.Client(project=env.project, location=env.location)
    return _clients[key]


def to_query_params(params: dict[str, Any]) -> list:
    out = []
    for name, value in params.items():
        if isinstance(value, list):
            out.append(bigquery.ArrayQueryParameter(name, "STRING", [str(v) for v in value]))
        else:
            out.append(bigquery.ScalarQueryParameter(name, "STRING", None if value is None else str(value)))
    return out


def run_query(env: Env, sql: str, params: dict[str, Any] | None, dataset: str, *, bq: bigquery.Client | None = None,
              append_to: str | None = None) -> list[dict]:
    """Dry-run, check the byte budget, then run. `dataset` is the default dataset for unqualified table names.

    With `append_to` (a full table ID) the result is appended to that table inside BigQuery and nothing is returned.
    """
    bq = bq or client(env)
    base = dict(
        query_parameters=to_query_params(params or {}),
        default_dataset=f"{env.project}.{dataset}",
        maximum_bytes_billed=env.max_bytes_billed,
    )
    dry = bq.query(sql, job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False, **base))
    if (dry.total_bytes_processed or 0) > env.max_bytes_billed:
        raise BytesLimitExceeded(f"query would process {dry.total_bytes_processed} bytes > limit {env.max_bytes_billed}")
    if append_to:
        job = bq.query(sql, job_config=bigquery.QueryJobConfig(destination=append_to, write_disposition="WRITE_APPEND",
                                                               **base))
        job.result()
        return []
    job = bq.query(sql, job_config=bigquery.QueryJobConfig(**base))
    return [dict(row.items()) for row in job.result()]
