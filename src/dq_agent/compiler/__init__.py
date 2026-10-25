"""Template compiler (BUILD_SPEC step 5).

`compile(spec, column_types)` is a pure function: the same spec and schema give byte-identical SQL.
SQL is produced only here, from an approved specification. Identifiers are quoted and validated;
values are bound as query parameters (`params(spec)`), never concatenated into the SQL text.
Table names are unqualified; the caller sets the job's default dataset (raw, masked, ...).
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from ..schema import Dimension, Spec
from .dialect_bigquery import SCRIPT_FAIL_REGEX, BigQueryDialect

TEMPLATE_DIR = Path(__file__).parent / "templates"
_env = Environment(loader=FileSystemLoader(TEMPLATE_DIR), undefined=StrictUndefined, autoescape=False,
                   keep_trailing_newline=True)

NAMED_PATTERNS = {
    "email": r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$",
    "uae_phone": r"^\+971[0-9]{9}$",
    "uae_national_id": r"^784-[0-9]{4}-[0-9]{7}-[0-9]$",
    "iso_date": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
    "digits": r"^[0-9]+$",
    "iso_country": r"^[A-Z]{2}$",
    "iso_currency": r"^[A-Z]{3}$",
}

ColumnTypes = dict[str, dict[str, str]]


def template_hash() -> str:
    h = hashlib.sha256()
    for p in sorted(TEMPLATE_DIR.glob("*.sql.j2")) + [Path(__file__).parent / "dialect_bigquery.py", Path(__file__)]:
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def params(spec: Spec) -> dict[str, str | list[str]]:
    """Query parameters for a spec. All bound as STRING; the SQL casts them to the column type."""
    p = spec.parameters
    out: dict[str, str | list[str]] = {}
    for i, f in enumerate(spec.filter):
        if f.op in ("is_null", "is_not_null"):
            continue
        out[f"f{i}"] = [str(v) for v in f.value] if isinstance(f.value, list) else str(f.value)
    d = spec.dimension
    if d is Dimension.range:
        if p.get("min") is not None:
            out["p_min"] = str(p["min"])
        if p.get("max") is not None:
            out["p_max"] = str(p["max"])
    elif d is Dimension.reference_data and not p.get("reference_table"):
        out["p_allowed"] = [str(v) for v in p["allowed_values"]]
    elif d is Dimension.pattern:
        out["p_regex"] = p.get("regex") or NAMED_PATTERNS[p["named_pattern"]]
    elif d is Dimension.language:
        out["p_script_fail"] = SCRIPT_FAIL_REGEX[p["expected_script"]]
    return out


def _render(spec: Spec, column_types: ColumnTypes, mode: str, dialect=None) -> str:
    q = dialect or BigQueryDialect()
    types = column_types[spec.table]
    col_name = spec.columns[0]
    col_type = types[col_name]
    col = q.ident(col_name)

    where = []
    for i, f in enumerate(spec.filter):
        c, t = q.ident(f.column), types[f.column]
        if f.op == "is_null":
            where.append(f"{c} IS NULL")
        elif f.op == "is_not_null":
            where.append(f"{c} IS NOT NULL")
        elif f.op == "in":
            where.append(f"{q.as_string(c, t)} IN UNNEST(@f{i})")
        else:
            where.append(f"{c} {f.op} {q.param_as(f'f{i}', t)}")

    ctx = dict(spec=spec, q=q.ident, where=" AND ".join(where), mode=mode, col=col,
               col_str=q.as_string(col, col_type))
    p = spec.parameters
    d = spec.dimension
    if d is Dimension.range:
        ctx.update(has_min=p.get("min") is not None, has_max=p.get("max") is not None,
                   p_min=q.param_as("p_min", col_type), p_max=q.param_as("p_max", col_type))
    elif d is Dimension.duplicate:
        ctx["keys"] = [q.ident(k) for k in p["key_columns"]]
    elif d is Dimension.reference_data:
        ref_table = p.get("reference_table")
        ctx["ref_table"] = q.ident(ref_table) if ref_table else None
        if ref_table:
            ref_col = p["reference_column"]
            ref_type = column_types[ref_table][ref_col]
            ctx.update(ref_col=q.ident(ref_col), ref_col_str=q.as_string(q.ident(ref_col), ref_type),
                       col_str_qualified=q.as_string(f"filtered.{col}", col_type))
    elif d is Dimension.data_type:
        ctx["expected_type"] = q.type_name(p["expected_type"])

    if mode in ("examples", "exceptions"):
        first = next(iter(types))
        cols = [first] + [c for c in dict.fromkeys(spec.columns + [f.column for f in spec.filter]) if c != first]
        ctx["example_cols"] = ", ".join(q.ident(c) for c in cols)
    if mode == "exceptions":
        # names are rendered as string literals only after q.ident has validated them as plain identifiers
        q.ident(spec.table)
        ctx.update(table_name=spec.table, key_name=first, col_name=col_name,
                   key_str=q.as_string(q.ident(first), types[first]))
    return _env.get_template(f"{d.value}.sql.j2").render(**ctx).strip() + "\n"


def compile(spec: Spec, column_types: ColumnTypes) -> str:  # noqa: A001 - name fixed by the build spec
    """Counts query: evaluated, failing, excluded_by_filter."""
    return _render(spec, column_types, "counts")


def compile_examples(spec: Spec, column_types: ColumnTypes) -> str:
    """Up to 5 failing rows (the key column plus the rule's columns), read only through the masked path."""
    return _render(spec, column_types, "examples")


def compile_exceptions(spec: Spec, column_types: ColumnTypes) -> str:
    """Every failing row as one exceptions record (key, failing value, the rule's columns as JSON).

    Run-level values are bound as parameters: @dq_run_id, @dq_client_id, @dq_rule_id, @dq_executed_at.
    The executor appends the result to dq_results.rule_exceptions inside BigQuery; rows never reach Python.
    """
    return _render(spec, column_types, "exceptions")
