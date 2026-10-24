"""Live LLM smoke test: a small batch through the drafter, then the deterministic validator.
Costs API calls, so it runs only with RUN_LLM_TESTS=1 and GOOGLE_GEMINI_KEY set."""
import csv
import os

import pytest
from conftest import local_profile
from fixtures import ROOT

from dq_agent import drafter
from dq_agent.schema import Rule
from dq_agent.settings import load_flags
from dq_agent.validator import validate

pytestmark = pytest.mark.llm
if os.environ.get("RUN_LLM_TESTS") != "1" or not os.environ.get("GOOGLE_GEMINI_KEY"):
    pytest.skip("set RUN_LLM_TESTS=1 and GOOGLE_GEMINI_KEY to call the LLM", allow_module_level=True)

SAMPLE = ("R01", "R10", "R14", "R21", "R23")


@pytest.mark.parametrize("all_on", [False, True], ids=["baseline", "all_flags"])
def test_draft_small_batch(all_on):
    rules = [Rule(**r) for r in csv.DictReader(open(ROOT / "data" / "rules_25.csv")) if r["rule_id"] in SAMPLE]
    flags = load_flags(**{k: all_on for k in ("USE_SKILLS", "USE_MEMORY", "USE_SUBAGENTS", "USE_RUBRIC")})
    usage = drafter.Usage()
    report = drafter.draft(rules, local_profile(), drafter.load_memory("demo_bank"), flags, usage=usage)
    errs = validate(report.result, rules, local_profile())
    got = {s.rule_id for s in report.result.specs} | {u.rule_id for u in report.result.unfit}
    print(f"\n{'all' if all_on else 'baseline'}: calls={usage.calls} in={usage.input_tokens} out={usage.output_tokens}",
          "unfit:", [u.rule_id for u in report.result.unfit], "errors:", [(e.rule_id, e.check, e.message) for e in errs])
    assert got == set(SAMPLE)
    assert usage.calls >= 1
