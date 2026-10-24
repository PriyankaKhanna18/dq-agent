"""Deterministic validator (BUILD_SPEC section 7). Errors are structured and fed back to the drafter."""
from __future__ import annotations

import re
from collections import Counter
from typing import Any

from pydantic import ValidationError

from .compiler import NAMED_PATTERNS
from .profiler import Profile
from .schema import DATA_TYPES, FILTER_OPS, SCRIPTS, Dimension, DraftResult, Rule, Spec, ValidationError_

Error = ValidationError_

_NUM = re.compile(r"\d{4}-\d{2}-\d{2}|\d+(?:[.,]\d+)*")


def _norm(tok: str) -> str:
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", tok):
        return tok
    tok = tok.replace(",", "")
    try:
        f = float(tok)
    except ValueError:
        return tok
    return str(int(f)) if f == int(f) else repr(f)


def figures(text: str) -> set[str]:
    return {_norm(t) for t in _NUM.findall(text or "")}


def _flatten(v: Any) -> list[str]:
    if isinstance(v, dict):
        return [x for vv in v.values() for x in _flatten(vv)]
    if isinstance(v, (list, tuple)):
        return [x for vv in v for x in _flatten(vv)]
    return [] if v is None else [str(v)]


def profile_figures(profile: Profile) -> set[str]:
    out: set[str] = set()
    for v in profile.entries().values():
        for s in _flatten(v):
            out |= figures(s)
    return out


def _ref_ok(ref: str, entries: dict) -> bool:
    return ref.split("[", 1)[0] in entries


def _check_params(spec: Spec, types: dict[str, dict[str, str]]) -> list[str]:
    p, d, msgs = spec.parameters, spec.dimension, []
    if d is not Dimension.duplicate and len(spec.columns) != 1:
        msgs.append(f"{d.value} takes exactly one column, got {spec.columns}")
    if d is Dimension.no_data:
        if not isinstance(p.get("treat_blank_as_null"), bool):
            msgs.append("no_data needs treat_blank_as_null: bool")
    elif d is Dimension.range:
        if p.get("min") is None and p.get("max") is None:
            msgs.append("range needs min or max (not both null)")
        for k in ("min", "max"):
            v = p.get(k)
            if v is not None and not isinstance(v, (int, float, str)):
                msgs.append(f"range {k} must be a number or ISO date string")
    elif d is Dimension.duplicate:
        keys = p.get("key_columns")
        if not keys or not isinstance(keys, list):
            msgs.append("duplicate needs key_columns: list[str]")
        else:
            missing = [k for k in keys if k not in types.get(spec.table, {})]
            if missing:
                msgs.append(f"key_columns not in table {spec.table}: {missing}")
    elif d is Dimension.reference_data:
        rt, rc, av = p.get("reference_table"), p.get("reference_column"), p.get("allowed_values")
        if rt or rc:
            if not (rt and rc):
                msgs.append("reference_data needs both reference_table and reference_column")
            elif rt not in types or rc not in types[rt]:
                msgs.append(f"reference {rt}.{rc} not in profile")
            if av:
                msgs.append("give reference_table/reference_column or allowed_values, not both")
        elif not (isinstance(av, list) and av):
            msgs.append("reference_data needs reference_table+reference_column or allowed_values")
    elif d is Dimension.data_type:
        if p.get("expected_type") not in DATA_TYPES:
            msgs.append(f"expected_type must be one of {DATA_TYPES}")
    elif d is Dimension.pattern:
        rx, named = p.get("regex"), p.get("named_pattern")
        if bool(rx) == bool(named):
            msgs.append("pattern needs exactly one of regex or named_pattern")
        elif named and named not in NAMED_PATTERNS:
            msgs.append(f"unknown named_pattern {named!r}; known: {sorted(NAMED_PATTERNS)}")
        elif rx:
            try:
                re.compile(rx)
            except re.error as e:
                msgs.append(f"regex does not compile: {e}")
    elif d is Dimension.language:
        if p.get("expected_script") not in SCRIPTS:
            msgs.append(f"expected_script must be one of {SCRIPTS}")
    return msgs


def validate(draft: DraftResult | list[Spec] | list[dict], rules: list[Rule], profile: Profile) -> list[Error]:
    errs: list[Error] = []
    if isinstance(draft, DraftResult):
        raw_specs, unfit = list(draft.specs), list(draft.unfit)
    else:
        raw_specs, unfit = list(draft), []

    # 1. parse
    specs: list[Spec] = []
    for i, s in enumerate(raw_specs):
        if isinstance(s, Spec):
            specs.append(s)
            continue
        try:
            specs.append(Spec.model_validate(s))
        except ValidationError as e:
            rid = s.get("rule_id", f"spec[{i}]") if isinstance(s, dict) else f"spec[{i}]"
            errs.append(Error(rule_id=rid, check="parse", message=str(e).replace("\n", " ")))

    # 2. coverage: each input rule exactly once (as a spec or as unfit), nothing unknown
    rule_text = {r.rule_id: r.text for r in rules}
    seen = Counter([s.rule_id for s in specs] + [u.rule_id for u in unfit])
    for rid in rule_text:
        if seen[rid] == 0:
            errs.append(Error(rule_id=rid, check="coverage", message="input rule dropped: no spec and not marked unfit"))
        elif seen[rid] > 1:
            errs.append(Error(rule_id=rid, check="coverage", message=f"rule appears {seen[rid]} times; expected once"))
    for rid in seen:
        if rid not in rule_text:
            errs.append(Error(rule_id=rid, check="coverage", message="unknown rule_id; not in the input rules"))

    types = profile.column_types()
    entries = profile.entries()
    prof_figs = profile_figures(profile)
    for s in specs:
        rid = s.rule_id
        # 3. tables and columns exist
        if s.table not in types:
            errs.append(Error(rule_id=rid, check="schema", message=f"table {s.table!r} not in profile"))
            continue
        bad = [c for c in s.columns if c not in types[s.table]]
        if bad or not s.columns:
            errs.append(Error(rule_id=rid, check="schema", message=f"columns not in {s.table}: {bad or 'none given'}"))
            continue
        # 4. parameters
        for m in _check_params(s, types):
            errs.append(Error(rule_id=rid, check="parameters", message=m))
        # 5. figures must come from the profile (or the rule's own wording / parameters)
        allowed = prof_figs | figures(rule_text.get(rid, "")) | figures(" ".join(_flatten(s.parameters)))
        for where, text in [("description", s.description)] + [(f"enhancement[{i}]", e.text) for i, e in enumerate(s.suggested_enhancements)]:
            invented = sorted(figures(text) - allowed)
            if invented:
                errs.append(Error(rule_id=rid, check="figures",
                                  message=f"{where} cites figures not in the profile or the rule: {invented}"))
        # 6. profile refs resolve
        refs = list(s.profile_refs) + [e.profile_ref for e in s.suggested_enhancements]
        for ref in refs:
            if not _ref_ok(ref, entries):
                errs.append(Error(rule_id=rid, check="profile_ref", message=f"profile_ref {ref!r} does not resolve"))
        # 7. filters
        for f in s.filter:
            if f.op not in FILTER_OPS:
                errs.append(Error(rule_id=rid, check="filter", message=f"operator {f.op!r} not allowed; use {FILTER_OPS}"))
            if f.column not in types[s.table]:
                errs.append(Error(rule_id=rid, check="filter", message=f"filter column {f.column!r} not in {s.table}"))
            if f.op in ("is_null", "is_not_null") and f.value is not None:
                errs.append(Error(rule_id=rid, check="filter", message=f"{f.op} takes no value"))
            elif f.op == "in" and not isinstance(f.value, list):
                errs.append(Error(rule_id=rid, check="filter", message="'in' needs a list value"))
            elif f.op not in ("is_null", "is_not_null", "in") and not isinstance(f.value, str):
                errs.append(Error(rule_id=rid, check="filter", message=f"{f.op} needs a single string value"))
    return errs
