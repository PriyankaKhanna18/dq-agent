"""Profiling and the single guarded read path (BUILD_SPEC steps 0 and 1).

Every profile or preview query goes through `guarded_read`, which reads `PROFILE_DATASET` and
checks access before each query. In MASKING_MODE=none the dataset must carry the label
synthetic=true (hard rule 1). Masked modes (views, policy_tags) are designed but not built.
"""
from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, Field

from . import bq as bqmod
from .settings import Env


class AccessError(RuntimeError):
    pass


MASKING_DEFERRED_NOTE = (
    "Masking designed but not exercised: MASKING_MODE=none on a dataset labelled synthetic=true. "
    "Acceptance test 'the LLM only ever sees masked data' was not run."
)


def check_access(env: Env, bq=None) -> None:
    """Step 0. Called before every profile or preview query."""
    if env.masking_mode == "none":
        ds = (bq or bqmod.client(env)).get_dataset(f"{env.project}.{env.profile_dataset}")
        labels = ds.labels or {}
        if labels.get("synthetic") != "true":
            raise AccessError(
                f"Refusing to read {env.project}.{env.profile_dataset}: MASKING_MODE=none is allowed only on a dataset "
                f"labelled synthetic=true (labels found: {labels or 'none'})."
            )
        return
    if env.masking_mode in ("views", "policy_tags"):
        raise NotImplementedError(
            f"MASKING_MODE={env.masking_mode} is designed but not built in the prototype; "
            "the masked read-only role check would run here."
        )
    raise AccessError(f"Unknown MASKING_MODE={env.masking_mode!r}")


def guarded_read(env: Env, sql: str, params: dict | None = None, bq=None) -> list[dict]:
    """The one function for profiling and preview reads."""
    check_access(env, bq)
    return bqmod.run_query(env, sql, params, env.profile_dataset, bq=bq)


# ---------- profile document ----------

class ValueCount(BaseModel):
    value: str | None
    count: int


class ColumnProfile(BaseModel):
    name: str
    type: str
    null_count: int
    null_pct: float
    blank_count: int = 0
    distinct_count: int
    min: str | None = None
    max: str | None = None
    min_length: int | None = None
    max_length: int | None = None
    top_values: list[ValueCount] = Field(default_factory=list)
    pattern_signatures: list[ValueCount] = Field(
        default_factory=list,
        description="Upper-case runs -> A, lower-case runs -> a, Arabic runs -> ع, each digit -> 9",
    )


class TableProfile(BaseModel):
    name: str
    row_count: int
    columns: dict[str, ColumnProfile]


class Profile(BaseModel):
    dataset: str
    masking_mode: str
    tables: dict[str, TableProfile]

    def entries(self) -> dict[str, Any]:
        """Flat map of profile_ref -> value. These are the only references and figures the drafter may cite."""
        out: dict[str, Any] = {}
        for t in self.tables.values():
            out[t.name] = t.name
            out[f"{t.name}.row_count"] = t.row_count
            for c in t.columns.values():
                base = f"{t.name}.{c.name}"
                out[base] = c.type
                for k, v in c.model_dump(exclude={"name"}).items():
                    out[f"{base}.{k}"] = v
        return out

    def column_types(self) -> dict[str, dict[str, str]]:
        return {t.name: {c.name: c.type for c in t.columns.values()} for t in self.tables.values()}

    def slice(self, tables: list[str]) -> "Profile":
        """A table subset, for table subagents. Reference tables are kept so lookups still resolve."""
        return Profile(dataset=self.dataset, masking_mode=self.masking_mode,
                       tables={k: v for k, v in self.tables.items() if k in tables})

    def to_prompt(self) -> str:
        return json.dumps(self.model_dump(), ensure_ascii=False, separators=(",", ":"))


_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_STRINGISH = {"STRING"}
_ORDERABLE = {"INT64", "INTEGER", "FLOAT64", "FLOAT", "NUMERIC", "BIGNUMERIC", "DATE", "DATETIME", "TIMESTAMP", "TIME"}
_SIG = (r"REGEXP_REPLACE(REGEXP_REPLACE(REGEXP_REPLACE(REGEXP_REPLACE(CAST({c} AS STRING), r'\p{{Arabic}}+', 'ع'), "
        r"r'[A-Z]+', 'A'), r'[a-z]+', 'a'), r'[0-9]', '9')")


def _q(name: str) -> str:
    if not _IDENT.match(name):
        raise ValueError(f"bad identifier {name!r}")
    return f"`{name}`"


def _table_sql(table: str, fields: list[tuple[str, str]]) -> str:
    parts = ["COUNT(*) AS row_count"]
    for i, (name, typ) in enumerate(fields):
        c = _q(name)
        parts += [
            f"COUNTIF({c} IS NULL) AS c{i}_nulls",
            f"COUNT(DISTINCT {c}) AS c{i}_distinct",
            f"APPROX_TOP_COUNT(CAST({c} AS STRING), 10) AS c{i}_top",
            f"APPROX_TOP_COUNT({_SIG.format(c=c)}, 10) AS c{i}_sig",
        ]
        if typ in _STRINGISH:
            parts += [f"COUNTIF({c} IS NOT NULL AND TRIM({c}) = '') AS c{i}_blank",
                      f"MIN(LENGTH({c})) AS c{i}_minlen", f"MAX(LENGTH({c})) AS c{i}_maxlen"]
        if typ in _ORDERABLE:
            parts += [f"CAST(MIN({c}) AS STRING) AS c{i}_min", f"CAST(MAX({c}) AS STRING) AS c{i}_max"]
    return "SELECT\n  " + ",\n  ".join(parts) + f"\nFROM {_q(table)}"


def _vc(items) -> list[ValueCount]:
    return [ValueCount(value=x["value"], count=int(x["count"])) for x in (items or [])]


def profile(env: Env, tables: list[str], bq=None) -> Profile:
    """Step 1: schema, column stats, pattern signatures and samples (top values) for each table."""
    bq = bq or bqmod.client(env)
    out: dict[str, TableProfile] = {}
    for table in tables:
        check_access(env, bq)
        meta = bq.get_table(f"{env.project}.{env.profile_dataset}.{table}")
        fields = [(f.name, f.field_type) for f in meta.schema]
        row = guarded_read(env, _table_sql(table, fields), bq=bq)[0]
        n = int(row["row_count"])
        cols = {}
        for i, (name, typ) in enumerate(fields):
            nulls = int(row[f"c{i}_nulls"])
            cols[name] = ColumnProfile(
                name=name, type="INT64" if typ == "INTEGER" else "FLOAT64" if typ == "FLOAT" else typ,
                null_count=nulls, null_pct=round(100 * nulls / n, 2) if n else 0.0,
                blank_count=int(row.get(f"c{i}_blank") or 0), distinct_count=int(row[f"c{i}_distinct"]),
                min=row.get(f"c{i}_min"), max=row.get(f"c{i}_max"),
                min_length=row.get(f"c{i}_minlen"), max_length=row.get(f"c{i}_maxlen"),
                top_values=_vc(row[f"c{i}_top"]), pattern_signatures=_vc(row[f"c{i}_sig"]),
            )
        out[table] = TableProfile(name=table, row_count=n, columns=cols)
    return Profile(dataset=env.profile_dataset, masking_mode=env.masking_mode, tables=out)


def row_counts(env: Env, tables: list[str], bq=None) -> dict[str, int]:
    sql = " UNION ALL ".join(f"SELECT '{t}' AS t, COUNT(*) AS n FROM {_q(t)}" for t in tables)
    return {r["t"]: int(r["n"]) for r in guarded_read(env, sql, bq=bq)}
