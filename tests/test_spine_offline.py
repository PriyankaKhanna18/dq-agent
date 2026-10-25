"""Stage 1 spine tests that need no cloud access."""
import copy
import json
import subprocess
from types import SimpleNamespace

import pytest
from fixtures import COLUMN_TYPES, ROOT, golden_raw, golden_specs

from dq_agent import compiler, evidence
from dq_agent.profiler import AccessError, check_access
from dq_agent.schema import DraftResult, Rule, Unfit
from dq_agent.settings import Env
from dq_agent.validator import validate

RULES = [Rule(rule_id=l.split(",", 1)[0], text=l.split(",", 1)[1].strip('"'))
         for l in (ROOT / "data" / "rules_25.csv").read_text().splitlines()[1:]]
UNFIT = [Unfit(rule_id=g["rule_id"], reason="long tail") for g in golden_raw() if not g.get("fits_template")]


def golden_draft() -> DraftResult:
    return DraftResult(specs=golden_specs(), unfit=UNFIT)


def test_golden_specs_pass_validator(profile):
    assert validate(golden_draft(), RULES, profile) == []


CASES = json.loads((ROOT / "evals" / "seeded_bad_specs.json").read_text())["cases"]


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_seeded_bad_spec_rejected(case, profile):
    raw = [s.model_dump(mode="json") for s in golden_specs()]
    i = next(k for k, s in enumerate(raw) if s["rule_id"] == case["rule_id"])
    m = case["mutate"]
    if m.get("drop"):
        raw.pop(i)
    elif m.get("duplicate"):
        raw.append(copy.deepcopy(raw[i]))
    else:
        raw[i].update(m["set"])
    errs = validate(raw, [r for r in RULES if r.rule_id not in {u.rule_id for u in UNFIT}], profile)
    assert any(e.check == case["check"] for e in errs), f"{case['name']} not caught: {errs}"


def test_compile_is_byte_identical():
    for s in golden_specs():
        a = compiler.compile(s, COLUMN_TYPES)
        b = compiler.compile(s.model_copy(deep=True), COLUMN_TYPES)
        assert a.encode() == b.encode()
        assert compiler.compile_examples(s, COLUMN_TYPES) == compiler.compile_examples(s, COLUMN_TYPES)


def test_values_are_bound_not_concatenated():
    for s in golden_specs():
        sql = compiler.compile(s, COLUMN_TYPES)
        for v in compiler.params(s).values():
            for x in (v if isinstance(v, list) else [v]):
                if len(x) > 2:
                    assert x not in sql, f"{s.rule_id}: value {x!r} appears in SQL text"


def test_bad_identifier_refused():
    s = golden_specs()[0].model_copy(update={"columns": ["x`; DROP TABLE t; --"]})
    with pytest.raises((KeyError, ValueError)):
        compiler.compile(s, {**COLUMN_TYPES, "customers": {**COLUMN_TYPES["customers"], s.columns[0]: "STRING"}})


class FakeBQ:
    def __init__(self, labels):
        self.labels = labels

    def get_dataset(self, ref):
        return SimpleNamespace(labels=self.labels)


def test_synthetic_guard_stops_unlabelled_dataset():
    env = Env(masking_mode="none", profile_dataset="dq_raw")
    with pytest.raises(AccessError, match="synthetic=true"):
        check_access(env, FakeBQ({}))
    with pytest.raises(AccessError):
        check_access(env, FakeBQ({"synthetic": "false"}))
    check_access(env, FakeBQ({"synthetic": "true"}))


def test_masked_modes_not_built():
    with pytest.raises(NotImplementedError):
        check_access(Env(masking_mode="views"), FakeBQ({"synthetic": "true"}))


def test_evidence_committed(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "init"],
                   cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=tmp_path, check=True)
    s = golden_specs()[0]
    sha = evidence.commit_evidence(
        "demo_bank", s.rule_id, spec=s.model_dump(mode="json"), sql=compiler.compile(s, COLUMN_TYPES),
        preview={"evaluated": 1005}, decision={"decision": "approved", "person": "tester", "time": evidence.now_iso()},
        versions_doc=evidence.versions({"drafter_model": "x"}, {"USE_SKILLS": False}, "none"), repo=tmp_path)
    files = subprocess.run(["git", "show", "--name-only", "--format=%s", sha], cwd=tmp_path, capture_output=True,
                           text=True).stdout
    assert "R01 approved by tester" in files
    for f in ("spec.json", "query.sql", "preview.json", "decision.json", "versions.json"):
        assert f"evidence/demo_bank/R01/{f}" in files
    v = json.loads((tmp_path / "evidence/demo_bank/R01/versions.json").read_text())
    assert "not exercised" in v["masking_note"]


@pytest.mark.parametrize("spec", golden_specs(), ids=lambda s: s.rule_id)
def test_exceptions_sql_deterministic_and_parameterised(spec):
    sql = compiler.compile_exceptions(spec, COLUMN_TYPES)
    assert sql == compiler.compile_exceptions(spec, COLUMN_TYPES)
    for name in ("@dq_run_id", "@dq_client_id", "@dq_rule_id", "@dq_executed_at"):
        assert name in sql
    assert "WHERE dq_failed" in sql and "LIMIT" not in sql
    for v in compiler.params(spec).values():  # spec values are bound, never written into the SQL
        for item in (v if isinstance(v, list) else [v]):
            if len(item) > 3:
                assert f"'{item}'" not in sql
