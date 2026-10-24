"""Preview (BUILD_SPEC step 6): counts and up to 5 failing examples, read only through the guarded profile path."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from pydantic import BaseModel, Field

from . import compiler
from .profiler import guarded_read
from .schema import Spec
from .settings import Env


class Preview(BaseModel):
    rule_id: str
    evaluated: int
    failing: int
    excluded_by_filter: int
    examples: list[dict[str, str | None]] = Field(default_factory=list)
    dataset: str
    masking_mode: str


def _s(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, (dt.date, dt.datetime, Decimal)):
        return str(v)
    return str(v)


def preview(env: Env, spec: Spec, column_types: dict, bq=None) -> Preview:
    p = compiler.params(spec)
    counts = guarded_read(env, compiler.compile(spec, column_types), p, bq=bq)[0]
    rows = guarded_read(env, compiler.compile_examples(spec, column_types), p, bq=bq)
    return Preview(rule_id=spec.rule_id, evaluated=int(counts["evaluated"]), failing=int(counts["failing"]),
                   excluded_by_filter=int(counts["excluded_by_filter"]),
                   examples=[{k: _s(v) for k, v in r.items()} for r in rows],
                   dataset=env.profile_dataset, masking_mode=env.masking_mode)
