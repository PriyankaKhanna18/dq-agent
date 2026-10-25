"""Dashboard data layer: latest result per rule, join with evidence, status bands, group scores."""
import json

import pandas as pd

from dq_agent import dashboard_data as dd


def _results():
    t = pd.Timestamp("2026-10-24T08:00:00Z")
    return pd.DataFrame([
        dict(run_id="a", client_id="c", rule_id="R01", dimension="no_data", table_name="customers", evaluated=100,
             failing=10, excluded_by_filter=0, score=0.90, template_hash="h", executed_at=t),
        dict(run_id="b", client_id="c", rule_id="R01", dimension="no_data", table_name="customers", evaluated=100,
             failing=0, excluded_by_filter=0, score=1.0, template_hash="h", executed_at=t + pd.Timedelta(hours=1)),
        dict(run_id="a", client_id="c", rule_id="R02", dimension="range", table_name="accounts", evaluated=100,
             failing=3, excluded_by_filter=5, score=0.97, template_hash="h", executed_at=t),
    ])


def test_status_bands():
    assert [dd.status(s) for s in (1.0, 0.99, 0.985, 0.95, 0.5)] == ["Healthy", "Healthy", "Watch", "Watch", "Failing"]


def test_rule_view_uses_latest_result_and_joins_evidence(tmp_path):
    folder = tmp_path / "evidence" / "c" / "R01"
    folder.mkdir(parents=True)
    (folder / "spec.json").write_text(json.dumps(dict(
        rule_id="R01", description="Name must be present.", dimension="no_data", table="customers", columns=["name"],
        severity="high", owner="Team A", filter=[], parameters={})))
    (folder / "decision.json").write_text(json.dumps(dict(person="p", time="t", decision="approve")))
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "rules_25.csv").write_text("rule_id,text\nR01,Every customer has a name.\n")
    view = dd.rule_view(_results(), dd.load_evidence("c", repo=tmp_path))
    r01 = view.set_index("rule_id").loc["R01"]
    assert (r01["score"], r01["run_id"], r01["status"]) == (1.0, "b", "Healthy")
    assert (r01["severity"], r01["rule_text"], r01["decided_by"]) == ("high", "Every customer has a name.", "p")
    r02 = view.set_index("rule_id").loc["R02"]  # result without evidence still shows
    assert (r02["status"], r02["severity"], r02["dimension_label"]) == ("Watch", "unknown", "Range")


def test_group_scores_and_trend():
    view = dd.rule_view(_results(), pd.DataFrame())
    g = dd.group_scores(view, "table_name").set_index("table_name")
    assert g.loc["accounts", "below_healthy"] == 1 and g.loc["customers", "failing_rows"] == 0
    trend = dd.run_trend(_results())
    assert trend["run_id"].tolist() == ["a", "b"] and trend["rules"].tolist() == [2, 1]


def test_all_rules_lists_every_input_rule_in_order(tmp_path):
    folder = tmp_path / "evidence" / "c" / "R01"
    folder.mkdir(parents=True)
    (folder / "spec.json").write_text(json.dumps(dict(
        rule_id="R01", description="Name must be present.", dimension="no_data", table="customers", columns=["name"],
        severity="high", owner="Team A", filter=[], parameters={},
        suggested_enhancements=[dict(text="Also check blanks", kind="add_filter", profile_ref="customers.name")])))
    (folder / "preview.json").write_text(json.dumps(dict(evaluated=100, failing=10, excluded_by_filter=0, examples=[])))
    (folder / "decision.json").write_text(json.dumps(dict(person="p", time="t", decision="approve",
                                                          suggestions_accepted=[0])))
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "rules_25.csv").write_text("rule_id,text\nR01,Every customer has a name.\nR14,Long tail.\n")
    ev = dd.load_evidence("c", repo=tmp_path)
    rules = dd.all_rules(_results(), ev, repo=tmp_path).set_index("rule_id")
    assert rules.index.tolist() == ["R01", "R02", "R14"]
    assert (rules.loc["R01", "status"], rules.loc["R01", "preview_failing"]) == ("Healthy", 10)
    assert rules.loc["R01", "suggestions_accepted"] == [0]
    assert rules.loc["R14", "status"] == "Not built"
    # without any BigQuery results the approved rules still show, unscored
    no_res = dd.all_rules(pd.DataFrame(columns=dd.RESULT_COLUMNS), ev, repo=tmp_path).set_index("rule_id")
    assert no_res.index.tolist() == ["R01", "R14"] and no_res.loc["R01", "dimension_label"] == "Completeness"


def test_group_trend_per_dimension_in_run_order():
    gt = dd.group_trend(_results(), "dimension_label")
    assert gt["run_order"].is_monotonic_increasing
    assert gt["run_id"].drop_duplicates().tolist() == ["a", "b"]
    assert set(gt.columns) >= {"run", "dimension_label", "mean_score"}
    assert dd.group_trend(_results().iloc[0:0], "rule_id").empty
