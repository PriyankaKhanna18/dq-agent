r"""LangGraph orchestrator (BUILD_SPEC section 6).

check_access -> profile -> draft -> validate --(errors, retries < 2)--> draft
                                            \--(errors, 2 retries)--> stop with report
                                            \--> compile -> preview -> approve (interrupt)
approve --(edit / reject / suggestion accepted)--> draft (those rules only)
        \--> execute (approved rules) -> END

The drafter is called from the draft node as an ordinary function. State holds only JSON-able
values so the SQLite checkpointer can persist the approval pause across Streamlit reruns.
"""
from __future__ import annotations

import datetime as dt

import operator
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Any, Callable, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from . import compiler, drafter, evidence, executor, preview as preview_mod, profiler
from .profiler import Profile
from .schema import DraftResult, Rule, Spec, Unfit
from .settings import ROOT, Env, load_flags, load_models
from .validator import validate

MAX_VALIDATION_RETRIES = 2
MAX_APPROVAL_ROUNDS = 3
TABLES = ["customers", "accounts", "transactions", "ref_countries"]


def _merge(a: dict, b: dict) -> dict:
    return {**(a or {}), **(b or {})}


class State(TypedDict, total=False):
    run_id: str
    client_id: str
    flags: dict
    rules: list[dict]
    profile: dict
    memory: str | None
    to_draft: list[str]                       # rule_ids the next draft call works on
    feedback: list[str]                       # validator / reviewer feedback for the next draft
    specs: dict                               # rule_id -> spec (json); replaced whole on write
    unfit: dict                               # rule_id -> reason
    validation_errors: list[dict]
    retries: int                              # validator retries in the current drafting cycle
    validator_retries_total: int
    sql: Annotated[dict, _merge]
    preview: Annotated[dict, _merge]
    decision: Annotated[dict, _merge]         # rule_id -> latest decision
    decisions_log: Annotated[list, operator.add]
    approval_rounds: int
    approval_edits: int
    grades: list[dict]
    rubric_revisions: int
    scores: dict
    results: Annotated[dict, _merge]
    usage: dict
    status: str
    report: str


@dataclass
class Services:
    """External effects, injectable for tests."""
    env: Env = field(default_factory=Env)
    check_access: Callable[[Env], None] = profiler.check_access
    profile: Callable[[Env, list[str]], Profile] = profiler.profile
    draft: Callable[..., drafter.DraftReport] = drafter.draft
    preview: Callable[..., preview_mod.Preview] = preview_mod.preview
    execute: Callable[..., executor.Result] = executor.execute
    store_results: Callable[..., None] = executor.store_results
    store_exceptions: Callable[..., None] = executor.store_exceptions
    commit_evidence: Callable[..., str] = evidence.commit_evidence
    models: dict = field(default_factory=load_models)
    repo: Path = ROOT


def build_graph(svc: Services | None = None, checkpointer=None):
    svc = svc or Services()
    usage = drafter.Usage()

    def _usage() -> dict:
        return usage.as_dict()

    def n_check_access(state: State) -> dict:
        svc.check_access(svc.env)
        return {"status": "access_ok"}

    def n_profile(state: State) -> dict:
        prof = svc.profile(svc.env, TABLES)
        return {"profile": prof.model_dump(mode="json"), "to_draft": [r["rule_id"] for r in state["rules"]],
                "retries": 0, "validator_retries_total": 0, "approval_rounds": 0, "approval_edits": 0,
                "feedback": [], "status": "profiled"}

    def n_draft(state: State) -> dict:
        ids = set(state["to_draft"])
        rules = [Rule(**r) for r in state["rules"] if r["rule_id"] in ids]
        prev_specs = [Spec(**state["specs"][i]) for i in ids if i in state.get("specs", {})]
        prev = DraftResult(specs=prev_specs) if prev_specs else None
        rep = svc.draft(rules, Profile(**state["profile"]), state.get("memory"), state["flags"], usage=usage,
                        feedback=state.get("feedback") or None, previous=prev, models=svc.models)
        res = rep.result
        specs = {k: v for k, v in state.get("specs", {}).items() if k not in ids}
        unfit = {k: v for k, v in state.get("unfit", {}).items() if k not in ids}
        # rules the drafter returned nothing for stay missing, so the validator reports them as dropped
        specs.update({s.rule_id: s.model_dump(mode="json") for s in res.specs if s.rule_id in ids})
        unfit.update({u.rule_id: u.reason for u in res.unfit if u.rule_id in ids and u.rule_id not in specs})
        return {"specs": specs, "unfit": unfit, "grades": rep.grades, "rubric_revisions": rep.rubric_revisions,
                "usage": _usage(), "status": "drafted"}

    def n_validate(state: State) -> dict:
        draft_res = DraftResult(
            specs=[Spec(**s) for s in state.get("specs", {}).values()],
            unfit=[Unfit(rule_id=k, reason=v) for k, v in state.get("unfit", {}).items()])
        discarded = {k for k, d in state.get("decision", {}).items() if d.get("decision") == "discard"}
        rules = [Rule(**r) for r in state["rules"] if r["rule_id"] not in discarded]
        draft_res.specs = [s for s in draft_res.specs if s.rule_id not in discarded]
        errs = validate(draft_res, rules, Profile(**state["profile"]))
        if not errs:
            return {"validation_errors": [], "retries": 0, "feedback": [], "status": "valid"}
        bad = sorted({e.rule_id for e in errs if e.rule_id in {r.rule_id for r in rules}})
        return {"validation_errors": [e.model_dump() for e in errs],
                "feedback": [str(e) for e in errs],
                "to_draft": bad or [r.rule_id for r in rules],
                "retries": state.get("retries", 0) + 1,
                "validator_retries_total": state.get("validator_retries_total", 0) + 1,
                "status": "invalid"}

    def route_validate(state: State) -> str:
        if not state.get("validation_errors"):
            return "compile"
        if state.get("retries", 0) > MAX_VALIDATION_RETRIES:
            return "stop"
        return "draft"

    def n_stop(state: State) -> dict:
        lines = [f"Run stopped: the specifications failed validation after {MAX_VALIDATION_RETRIES} retries.",
                 "Remaining errors:"]
        lines += [f"- [{e['rule_id']}] {e['check']}: {e['message']}" for e in state["validation_errors"]]
        return {"status": "stopped_validation", "report": "\n".join(lines), "usage": _usage()}

    def _pending(state: State) -> list[str]:
        dec = state.get("decision", {})
        return sorted(rid for rid in state.get("specs", {})
                      if dec.get(rid, {}).get("decision") not in ("approve", "discard"))

    def n_compile(state: State) -> dict:
        types = Profile(**state["profile"]).column_types()
        return {"sql": {rid: compiler.compile(Spec(**state["specs"][rid]), types) for rid in _pending(state)},
                "status": "compiled"}

    def n_preview(state: State) -> dict:
        types = Profile(**state["profile"]).column_types()
        out = {}
        for rid in _pending(state):
            out[rid] = svc.preview(svc.env, Spec(**state["specs"][rid]), types).model_dump(mode="json")
        return {"preview": out, "status": "previewed"}

    def n_approve(state: State) -> dict:
        pending = _pending(state)
        payload = {"pending": pending,
                   "rules": {r["rule_id"]: r["text"] for r in state["rules"]},
                   "specs": {rid: state["specs"][rid] for rid in pending},
                   "preview": {rid: state["preview"][rid] for rid in pending},
                   "sql": {rid: state["sql"][rid] for rid in pending},
                   "unfit": state.get("unfit", {}),
                   "round": state.get("approval_rounds", 0) + 1}
        answer: dict = interrupt(payload)   # {rule_id: {decision, person, edits, suggestions_accepted, comment}}
        decisions, redraft, feedback, edits = {}, [], [], 0
        new_specs = dict(state["specs"])
        for rid in pending:
            d = dict(answer.get(rid) or {"decision": "pending"})
            d.setdefault("time", evidence.now_iso())
            d.setdefault("edits", {})
            d.setdefault("suggestions_accepted", [])
            kind = d.get("decision")
            spec = dict(state["specs"][rid])
            accepted = [spec["suggested_enhancements"][i] for i in d["suggestions_accepted"]
                        if i < len(spec.get("suggested_enhancements", []))]
            if kind == "approve" and (d["edits"] or accepted):
                kind = d["decision"] = "edit"   # an edited approval goes back through draft/validate/preview
            if kind == "edit":
                edits += 1
                spec.update(d["edits"])
                new_specs[rid] = spec
                redraft.append(rid)
                msg = f"[{rid}] reviewer edited the spec: {d['edits']}. Keep these values exactly." if d["edits"] \
                    else f"[{rid}] reviewer asked for changes."
                if accepted:
                    msg += " Reviewer accepted these suggestions; build them into the check: " + "; ".join(a["text"] for a in accepted)
                if d.get("comment"):
                    msg += f" Reviewer comment: {d['comment']}"
                feedback.append(msg)
            elif kind == "reject":
                edits += 1
                redraft.append(rid)
                feedback.append(f"[{rid}] reviewer rejected the spec. Comment: {d.get('comment') or '(none)'}")
            decisions[rid] = d
        rounds = state.get("approval_rounds", 0) + 1
        if redraft and rounds >= MAX_APPROVAL_ROUNDS:
            for rid in redraft:
                decisions[rid]["decision"] = "unresolved"
            redraft = []
        return {"decision": decisions, "decisions_log": [{"round": rounds, **decisions}], "specs": new_specs,
                "to_draft": redraft, "feedback": feedback, "retries": 0, "approval_rounds": rounds,
                "approval_edits": state.get("approval_edits", 0) + edits, "status": "reviewed"}

    def route_approve(state: State) -> str:
        if state.get("to_draft"):
            return "draft"
        if any(d.get("decision") == "pending" for d in state.get("decision", {}).values()):
            return "approve"
        return "execute"

    def n_execute(state: State) -> dict:
        approved = sorted(rid for rid, d in state.get("decision", {}).items() if d.get("decision") == "approve")
        versions_doc = evidence.versions(svc.models, state["flags"], svc.env.masking_mode)
        types = Profile(**state["profile"]).column_types()
        executed_at = dt.datetime.now(dt.timezone.utc).isoformat()
        results = []
        for rid in approved:
            spec = Spec(**state["specs"][rid])
            r = svc.execute(svc.env, spec, state["sql"][rid])
            results.append(r)
            if r.failing:
                svc.store_exceptions(svc.env, state["run_id"], state["client_id"], spec,
                                     compiler.compile_exceptions(spec, types), executed_at)
            svc.commit_evidence(state["client_id"], rid, spec=state["specs"][rid], sql=state["sql"][rid],
                                preview=state["preview"][rid], decision=state["decision"][rid],
                                versions_doc=versions_doc, result=r.model_dump(), repo=svc.repo)
        svc.store_results(svc.env, state["run_id"], state["client_id"], results, executed_at=executed_at)
        return {"results": {r.rule_id: r.model_dump() for r in results},
                "scores": executor.scorecard(results), "usage": _usage(), "status": "done",
                "report": f"Executed {len(results)} approved rules; {len(state.get('unfit', {}))} rules marked unfit "
                          f"for templates; evidence committed under evidence/{state['client_id']}/."}

    g = StateGraph(State)
    for name, fn in [("check_access", n_check_access), ("profile", n_profile), ("draft", n_draft),
                     ("validate", n_validate), ("stop", n_stop), ("compile", n_compile), ("preview", n_preview),
                     ("approve", n_approve), ("execute", n_execute)]:
        g.add_node(name, fn)
    g.add_edge(START, "check_access")
    g.add_edge("check_access", "profile")
    g.add_edge("profile", "draft")
    g.add_edge("draft", "validate")
    g.add_conditional_edges("validate", route_validate, {"compile": "compile", "draft": "draft", "stop": "stop"})
    g.add_edge("stop", END)
    g.add_edge("compile", "preview")
    g.add_edge("preview", "approve")
    g.add_conditional_edges("approve", route_approve, {"draft": "draft", "approve": "approve", "execute": "execute"})
    g.add_edge("execute", END)
    return g.compile(checkpointer=checkpointer)


def load_rules(path: Path = ROOT / "data" / "rules_25.csv") -> list[dict]:
    import csv
    with open(path, newline="") as fh:
        return [{"rule_id": r["rule_id"], "text": r["text"]} for r in csv.DictReader(fh)]


def initial_state(client_id: str, flags: dict | None = None, rules: list[dict] | None = None) -> State:
    flags = flags or load_flags()
    return State(run_id=uuid.uuid4().hex[:12], client_id=client_id, flags=flags, rules=rules or load_rules(),
                 memory=drafter.load_memory(client_id), specs={}, unfit={}, sql={}, preview={}, decision={},
                 results={})


def sqlite_checkpointer(path: Path = ROOT / "runs" / "checkpoints.sqlite"):
    import sqlite3

    from langgraph.checkpoint.sqlite import SqliteSaver
    path.parent.mkdir(parents=True, exist_ok=True)
    return SqliteSaver(sqlite3.connect(str(path), check_same_thread=False))


def interrupt_payload(graph, config) -> dict | None:
    snap = graph.get_state(config)
    for t in snap.tasks:
        for it in getattr(t, "interrupts", ()) or ():
            return it.value
    return None
