"""One-time BigQuery setup, approved by the user on 2026-10-23:
  1. confirm dq_raw row counts (stop if they differ),
  2. label dq_raw with synthetic=true,
  3. create the dq_results dataset and its rule_results table.
Needs a principal allowed to update dataset metadata and create datasets (the read-only agent
service account cannot); run it once with that key in GOOGLE_APPLICATION_CREDENTIALS.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dq_agent import bq as bqmod  # noqa: E402
from dq_agent.executor import ensure_results_dataset  # noqa: E402
from dq_agent.settings import Env  # noqa: E402

EXPECTED = {"customers": 1005, "accounts": 1500, "transactions": 5006, "ref_countries": 30}


def main() -> None:
    env = Env()
    c = bqmod.client(env)
    sql = " UNION ALL ".join(f"SELECT '{t}' AS t, COUNT(*) AS n FROM `{t}`" for t in EXPECTED)
    got = {r["t"]: int(r["n"]) for r in bqmod.run_query(env, sql, {}, "dq_raw", bq=c)}
    print("row counts:", got)
    if got != EXPECTED:
        sys.exit(f"Row counts differ from the build spec {EXPECTED}; stopping without changes.")
    ds = c.get_dataset(f"{env.project}.dq_raw")
    if (ds.labels or {}).get("synthetic") != "true":
        ds.labels = {**(ds.labels or {}), "synthetic": "true"}
        c.update_dataset(ds, ["labels"])
        print("labelled dq_raw synthetic=true")
    else:
        print("dq_raw already labelled synthetic=true")
    ensure_results_dataset(env, c)
    print(f"dataset {env.results_dataset} and table rule_results ready")


if __name__ == "__main__":
    main()
