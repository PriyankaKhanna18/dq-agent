"""Typed specification contract (BUILD_SPEC section 5).

One model is used for structured output, validation, preview, approval and compilation.
"""
from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Dimension(str, Enum):
    no_data = "no_data"
    range = "range"
    duplicate = "duplicate"
    reference_data = "reference_data"
    data_type = "data_type"
    pattern = "pattern"
    language = "language"


class Severity(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


FILTER_OPS = ("=", "!=", "<", "<=", ">", ">=", "in", "is_null", "is_not_null")


class Filter(BaseModel):
    # restricted grammar; never free SQL
    column: str
    op: str = Field(description="one of: =, !=, <, <=, >, >=, in, is_null, is_not_null")
    value: str | list[str] | None = None


class Enhancement(BaseModel):
    text: str
    kind: str = Field(description='e.g. "tighter_range", "add_filter", "new_rule"')
    profile_ref: str = Field(description="pointer into the profile document, e.g. customers.risk_score.max")


class Spec(BaseModel):
    rule_id: str = Field(description="must match exactly one input rule")
    dimension: Dimension
    table: str
    columns: list[str]
    filter: list[Filter] = Field(default_factory=list, description="ANDed")
    parameters: dict[str, Any] = Field(description="per dimension, see the spec-format rules")
    severity: Severity
    owner: str
    description: str = Field(description="plain-English restatement")
    profile_refs: list[str]
    suggested_enhancements: list[Enhancement] = Field(default_factory=list)


class Unfit(BaseModel):
    """A rule that fits no template (cross-table, conditional, derived). Stage 2 fallback handles these."""

    rule_id: str
    reason: str


class DraftResult(BaseModel):
    """What the drafter returns for a batch: a spec per template rule, and the rules that do not fit."""

    specs: list[Spec] = Field(default_factory=list)
    unfit: list[Unfit] = Field(default_factory=list)


class Rule(BaseModel):
    rule_id: str
    text: str


class ValidationError_(BaseModel):
    rule_id: str
    check: str
    message: str

    def __str__(self) -> str:
        return f"[{self.rule_id}] {self.check}: {self.message}"


# Expected parameter keys per dimension (section 5 table).
DATA_TYPES = ("STRING", "INT64", "FLOAT64", "DATE", "TIMESTAMP", "BOOL")
SCRIPTS = ("Latin", "Arabic")
