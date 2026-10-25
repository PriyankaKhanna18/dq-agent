"""Stage 1 step 2: retries and the approval pause, with the drafter, BigQuery and Git faked."""
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from conftest import local_profile
from fixtures import golden_raw, golden_specs

from dq_agent import orchestrator as orch
from dq_agent.drafter import DraftReport
from dq_agent.executor import Result
from dq_agent.preview import Preview
from dq_agent.schema import DraftResult, Rule, Unfit

RULES = [{"rule_id": "R01", "text": "Every customer must have an English full name recorded."},
         {"rule_id": "R08", "text": "Customer risk scores must be between 0 and 100."},
         {"rule_id": "R14", "text": "A transaction must not be dated before the opening date of its account."}]
GOLD = {s.rule_id: s for s in golden_specs()}


class FakeDrafter:
    def __init__(self, bad_rounds=0, bad_rule="R08"):
        self.calls, self.bad_rounds, self.bad_rule = [], bad_rounds, bad_rule

    def __call__(self, rules, profile, memory, flags, *, usage=None, feedback=None, previous=None, models=None):
        self.calls.append({"rules": [r.rule_id for r in rules], "feedback": feedback, "previous": previous})
        specs, unfit = [], []
        for r in rules:
            if r.rule_id == "R14":
                unfit.append(Unfit(rule_id="R14", reason="cross-table"))
                continue
            s = GOLD[r.rule_id]
            if r.rule_id == self.bad_rule and len(self.calls) <= self.bad_rounds:
                s = s.model_copy(update={"columns": ["no_such_column"]})
            specs.append(s)
        return DraftReport(result=DraftResult(specs=specs, unfit=unfit))


def services(fake, executed, committed):
    def preview(env, spec, types):
        return Preview(rule_id=spec.rule_id, evaluated=10, failing=1, excluded_by_filter=0, examples=[],
                       dataset="x", masking_mode="none")

    def execute(env, spec, sql):
        executed.append(spec.rule_id)
        return Result(rule_id=spec.rule_id, dimension=spec.dimension.value, table=spec.table, evaluated=10, failing=1,
                      excluded_by_filter=0, score=0.9)

    return orch.Services(check_access=lambda env: None, profile=lambda env, t: local_profile(), draft=fake,
                         preview=preview, execute=execute, store_results=lambda *a, **k: None, store_exceptions=lambda *a, **k: None,
                         commit_evidence=lambda *a, **k: committed.append(a[1]) or "sha",
                         models={"drafter_model": "fake"})


def start(fake, executed=None, committed=None):
    executed, committed = executed if executed is not None else [], committed if committed is not None else []
    g = orch.build_graph(services(fake, executed, committed), checkpointer=InMemorySaver())
    cfg = {"configurable": {"thread_id": "t"}}
    g.invoke(orch.initial_state("demo_bank", flags={}, rules=RULES), cfg)
    return g, cfg


def approve_all(payload, person="alice"):
    return {rid: {"decision": "approve", "person": person} for rid in payload["pending"]}


def test_happy_path_pauses_then_executes():
    executed, committed = [], []
    fake = FakeDrafter()
    g, cfg = start(fake, executed, committed)
    p = orch.interrupt_payload(g, cfg)
    assert p["pending"] == ["R01", "R08"] and "R14" in p["unfit"]
    assert executed == []                      # nothing runs before approval
    g.invoke(Command(resume=approve_all(p)), cfg)
    st = g.get_state(cfg).values
    assert st["status"] == "done" and executed == ["R01", "R08"] and committed == ["R01", "R08"]
    assert st["decision"]["R01"]["person"] == "alice" and st["decision"]["R01"]["time"]


def test_edit_returns_to_drafter():
    fake = FakeDrafter()
    g, cfg = start(fake)
    p = orch.interrupt_payload(g, cfg)
    g.invoke(Command(resume={"R01": {"decision": "approve", "person": "a"},
                             "R08": {"decision": "edit", "person": "a", "edits": {"severity": "high"}}}), cfg)
    assert len(fake.calls) == 2 and fake.calls[1]["rules"] == ["R08"]
    assert "edited" in fake.calls[1]["feedback"][0]
    p2 = orch.interrupt_payload(g, cfg)
    assert p2["pending"] == ["R08"] and p2["round"] == 2
    assert g.get_state(cfg).values["approval_edits"] == 1


def test_reject_returns_to_drafter():
    fake = FakeDrafter()
    g, cfg = start(fake)
    g.invoke(Command(resume={"R01": {"decision": "reject", "person": "a", "comment": "wrong column"},
                             "R08": {"decision": "approve", "person": "a"}}), cfg)
    assert fake.calls[1]["rules"] == ["R01"] and "wrong column" in fake.calls[1]["feedback"][0]
    assert orch.interrupt_payload(g, cfg)["pending"] == ["R01"]


def test_validation_retry_then_success():
    fake = FakeDrafter(bad_rounds=1)
    g, cfg = start(fake)
    assert len(fake.calls) == 2 and fake.calls[1]["rules"] == ["R08"]
    assert any("no_such_column" in f for f in fake.calls[1]["feedback"])
    assert orch.interrupt_payload(g, cfg)["pending"] == ["R01", "R08"]


def test_failed_validations_stop_with_report():
    fake = FakeDrafter(bad_rounds=99)
    executed = []
    g, cfg = start(fake, executed)
    st = g.get_state(cfg).values
    assert st["status"] == "stopped_validation" and orch.interrupt_payload(g, cfg) is None
    assert len(fake.calls) == 1 + orch.MAX_VALIDATION_RETRIES
    assert "[R08] schema" in st["report"] and executed == []
