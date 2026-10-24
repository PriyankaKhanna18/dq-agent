"""Stage 1 spine tests against the loaded dq_raw dataset. Skipped without BigQuery credentials."""
import csv
import os

import pytest
from fixtures import ROOT, golden_specs

from dq_agent import compiler, executor, preview
from dq_agent.profiler import profile, row_counts
from dq_agent.settings import Env

pytestmark = pytest.mark.bigquery
if not os.environ.get("GOOGLE_APPLICATION_CREDENTIALS") or not os.path.exists(os.environ["GOOGLE_APPLICATION_CREDENTIALS"]):
    pytest.skip("no BigQuery credentials in .env", allow_module_level=True)

ENV = Env()
EXPECTED = {r["rule_id"]: r for r in csv.DictReader(open(ROOT / "evals" / "expected_results.csv"))}
TABLES = ["customers", "accounts", "transactions", "ref_countries"]


@pytest.fixture(scope="module")
def live_profile():
    return profile(ENV, TABLES)


def test_row_counts():
    assert row_counts(ENV, TABLES) == {"customers": 1005, "accounts": 1500, "transactions": 5006, "ref_countries": 30}


@pytest.mark.parametrize("spec", golden_specs(), ids=lambda s: s.rule_id)
def test_golden_spec_matches_expected(spec, live_profile):
    sql = compiler.compile(spec, live_profile.column_types())
    r = executor.execute(ENV, spec, sql)
    e = EXPECTED[spec.rule_id]
    assert (r.evaluated, r.failing, r.excluded_by_filter) == (int(e["evaluated"]), int(e["failing"]), int(e["excluded_by_filter"]))


def test_preview_examples_bounded(live_profile):
    s = next(s for s in golden_specs() if s.rule_id == "R01")
    p = preview.preview(ENV, s, live_profile.column_types())
    assert p.failing == 10 and 0 < len(p.examples) <= 5
