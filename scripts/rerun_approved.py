"""Re-execute every approved rule from its committed evidence, with no LLM call (Stage 2 scheduler seed).

For each evidence/<client_id>/<rule_id>/ it loads spec.json and query.sql, recompiles the spec and refuses
to run if the SQL no longer matches the approved query byte for byte. Counts go to dq_results.rule_results and
failing records to dq_results.rule_exceptions under a new run ID. Evidence files are not changed.

    .venv/bin/python scripts/rerun_approved.py [--client demo_bank] [--dry-run]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dq_agent import bq as bqmod  # noqa: E402
from dq_agent import compiler, executor, profiler  # noqa: E402
from dq_agent.schema import Spec  # noqa: E402
from dq_agent.settings import ROOT, Env  # noqa: E402


# The tables API reports legacy type names; the compiler (like the profiler) uses standard SQL names.
LEGACY = {"INTEGER": "INT64", "FLOAT": "FLOAT64", "BOOLEAN": "BOOL", "RECORD": "STRUCT"}


def column_types(env: Env, tables: set[str], bq) -> dict[str, dict[str, str]]:
    """Column types from table metadata only; no rows are read."""
    return {t: {f.name: LEGACY.get(f.field_type, f.field_type)
                for f in bq.get_table(f"{env.project}.{env.execute_dataset}.{t}").schema} for t in tables}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--client")
    ap.add_argument("--dry-run", action="store_true", help="check every rule compiles to its approved SQL; run nothing")
    args = ap.parse_args()
    env = Env()
    client_id = args.client or env.client_id
    folders = sorted(p for p in (ROOT / "evidence" / client_id).iterdir() if (p / "spec.json").exists())
    specs = {p.name: Spec(**json.loads((p / "spec.json").read_text())) for p in folders}
    saved = {p.name: (p / "query.sql").read_text() for p in folders}

    bq = bqmod.client(env)
    profiler.check_access(env, bq)
    types = column_types(env, {s.table for s in specs.values()} | {
        s.parameters["reference_table"] for s in specs.values() if s.parameters.get("reference_table")}, bq)
    drift = [rid for rid, s in specs.items() if compiler.compile(s, types) != saved[rid]]
    if drift:
        sys.exit(f"Refusing to run: compiled SQL differs from the approved query.sql for {', '.join(drift)}. "
                 "Re-approve these rules first.")
    print(f"{len(specs)} approved rules compile to their approved SQL.")
    if args.dry_run:
        return

    run_id = "sched-" + uuid.uuid4().hex[:8]
    executed_at = dt.datetime.now(dt.timezone.utc).isoformat()
    results = []
    for rid, spec in specs.items():
        r = executor.execute(env, spec, saved[rid], bq=bq)
        results.append(r)
        if r.failing:
            executor.store_exceptions(env, run_id, client_id, spec, compiler.compile_exceptions(spec, types),
                                      executed_at, bq=bq)
        print(f"{rid:4} {r.dimension:15} evaluated {r.evaluated:5}  failing {r.failing:5}  score {r.score:.4f}")
    executor.store_results(env, run_id, client_id, results, bq=bq, executed_at=executed_at)
    print(f"Run {run_id}: {len(results)} rules stored at {executed_at}.")


if __name__ == "__main__":
    main()
