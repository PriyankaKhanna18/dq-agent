"""Ablation runner (BUILD_SPEC section 12, step 7).

Runs the 25 rules through draft -> validate (up to 2 retries) -> compile for each configuration and
writes a results table. Approval is simulated against ground truth: a rule needs an approval edit when
  - it is a template rule and its compiled counts on dq_raw differ from expected_results.csv, or
    its owner or severity differ from golden_specs.json, or it was wrongly marked unfit;
  - it is a long-tail rule (R14, R25) that the drafter forced into a template.

Usage:
  .venv/bin/python evals/run_ablation.py                     # baseline + each flag alone + all on
  .venv/bin/python evals/run_ablation.py --configs baseline USE_SKILLS --repeats 2
This calls the LLM provider (costs money) and runs small BigQuery queries (free tier).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dq_agent import compiler, drafter, executor  # noqa: E402
from dq_agent.orchestrator import MAX_VALIDATION_RETRIES, TABLES, load_rules  # noqa: E402
from dq_agent.profiler import MASKING_DEFERRED_NOTE, Profile, profile  # noqa: E402
from dq_agent.schema import Rule  # noqa: E402
from dq_agent.settings import FLAG_NAMES, Env, load_models  # noqa: E402
from dq_agent.validator import validate  # noqa: E402

OUT = ROOT / "evals" / "results"
CACHE = ROOT / "runs" / "profile.json"


def configs(names: list[str] | None) -> dict[str, dict]:
    off = {f: False for f in FLAG_NAMES}
    allc = {"baseline": off, **{f: {**off, f: True} for f in FLAG_NAMES}, "all_on": {f: True for f in FLAG_NAMES}}
    return {k: v for k, v in allc.items() if not names or k in names}


def get_profile(env: Env, refresh: bool) -> Profile:
    if CACHE.exists() and not refresh:
        return Profile.model_validate_json(CACHE.read_text())
    p = profile(env, TABLES)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(p.model_dump_json())   # runs/ is git-ignored
    return p


def run_config(name: str, flags: dict, rules: list[Rule], prof: Profile, memory: str | None, env: Env, models: dict,
               golden: dict, expected: dict) -> dict:
    usage = drafter.Usage()
    t0 = time.time()
    rep = drafter.draft(rules, prof, memory, flags, usage=usage, models=models)
    result, retries = rep.result, 0
    errs = validate(result, rules, prof)
    while errs and retries < MAX_VALIDATION_RETRIES:
        retries += 1
        bad = {e.rule_id for e in errs}
        sub = [r for r in rules if r.rule_id in bad] or rules
        prev = type(result)(specs=[s for s in result.specs if s.rule_id in bad],
                            unfit=[u for u in result.unfit if u.rule_id in bad])
        fix = drafter.draft(sub, prof, memory, flags, usage=usage, models=models, feedback=[str(e) for e in errs],
                            previous=prev).result
        ids = {r.rule_id for r in sub}
        result = type(result)(specs=[s for s in result.specs if s.rule_id not in ids] + [s for s in fix.specs if s.rule_id in ids],
                              unfit=[u for u in result.unfit if u.rule_id not in ids] + [u for u in fix.unfit if u.rule_id in ids])
        errs = validate(result, rules, prof)

    bad_ids = {e.rule_id for e in errs}
    types = prof.column_types()
    per_rule, fit, edits = [], 0, 0
    spec_by_id = {s.rule_id: s for s in result.specs}
    unfit_ids = {u.rule_id for u in result.unfit}
    for r in rules:
        g = golden.get(r.rule_id)
        row = {"rule_id": r.rule_id, "status": "", "needs_edit": False, "why": ""}
        s = spec_by_id.get(r.rule_id)
        if r.rule_id in bad_ids:
            row.update(status="invalid", needs_edit=True, why="; ".join(str(e) for e in errs if e.rule_id == r.rule_id))
        elif s is None:
            row["status"] = "unfit"
            if g and g.get("fits_template"):
                row.update(needs_edit=True, why="template rule marked unfit")
        else:
            fit += 1
            row["status"] = "compiled"
            if not (g and g.get("fits_template")):
                row.update(needs_edit=True, why="long-tail rule forced into a template")
            else:
                got = executor.execute(env, s, compiler.compile(s, types))
                e = expected[r.rule_id]
                want = (int(e["evaluated"]), int(e["failing"]), int(e["excluded_by_filter"]))
                have = (got.evaluated, got.failing, got.excluded_by_filter)
                row["counts"] = have
                whys = []
                if have != want:
                    whys.append(f"counts {have} != expected {want}")
                if s.owner != g["owner"]:
                    whys.append(f"owner {s.owner!r} != {g['owner']!r}")
                if s.severity.value != g["severity"]:
                    whys.append(f"severity {s.severity.value} != {g['severity']}")
                row.update(needs_edit=bool(whys), why="; ".join(whys), spec=s.model_dump(mode="json"))
        edits += row["needs_edit"]
        per_rule.append(row)

    u = usage.as_dict()
    return {"config": name, "flags": flags, "fit_rate": round(fit / len(rules), 3), "fit": fit,
            "unfit_marked": len(unfit_ids), "validator_retries": retries, "invalid_after_retries": len(bad_ids),
            "approval_edits": edits, "approval_edits_per_rule": round(edits / len(rules), 3),
            "rubric_revisions": rep.rubric_revisions, "llm_calls": u["llm_calls"], "tokens": u["total_tokens"],
            "input_tokens": u["input_tokens"], "output_tokens": u["output_tokens"],
            "seconds": round(time.time() - t0, 1), "rules": per_rule}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--configs", nargs="*", help="baseline, USE_SKILLS, USE_MEMORY, USE_SUBAGENTS, USE_RUBRIC, all_on")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--refresh-profile", action="store_true")
    a = ap.parse_args()

    env, models = Env(), load_models()
    rules = [Rule(**r) for r in load_rules()]
    golden = {g["rule_id"]: g for g in json.loads((ROOT / "evals" / "golden_specs.json").read_text())}
    expected = {r["rule_id"]: r for r in csv.DictReader(open(ROOT / "evals" / "expected_results.csv"))}
    memory = drafter.load_memory(env.client_id)
    prof = get_profile(env, a.refresh_profile)

    stamp = dt.datetime.now().strftime("%Y%m%dT%H%M%S")
    (OUT / "raw").mkdir(parents=True, exist_ok=True)
    runs = []
    for name, flags in configs(a.configs).items():
        for i in range(a.repeats):
            print(f"running {name} #{i + 1} ...", flush=True)
            try:
                res = run_config(name, flags, rules, prof, memory, env, models, golden, expected)
            except Exception as exc:  # keep going; record the failure
                res = {"config": name, "flags": flags, "error": f"{type(exc).__name__}: {exc}"}
            res["repeat"] = i + 1
            runs.append(res)
            (OUT / "raw" / f"{stamp}_{name}_{i + 1}.json").write_text(json.dumps(res, indent=2, default=str))
            print({k: res.get(k) for k in ("fit_rate", "validator_retries", "approval_edits", "llm_calls", "tokens", "error")})

    cols = ["config", "repeat", "fit_rate", "validator_retries", "invalid_after_retries", "approval_edits_per_rule",
            "rubric_revisions", "llm_calls", "tokens", "seconds", "error"]
    lines = [f"# Ablation results ({stamp})", "",
             f"Models: drafter `{models['drafter_model']}`, grader `{models['grader_model']}`, router `{models.get('router_model')}`. "
             f"25 rules; 23 fit templates (target fit rate about 0.92). Approval edits are simulated against "
             f"golden_specs.json and expected_results.csv.", "", f"> {MASKING_DEFERRED_NOTE}", "",
             "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in runs:
        lines.append("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
    lines += ["", "## Rules needing an approval edit", ""]
    for r in runs:
        for row in r.get("rules", []):
            if row["needs_edit"]:
                lines.append(f"- {r['config']} #{r['repeat']} {row['rule_id']} ({row['status']}): {row['why']}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "ablation.md").write_text("\n".join(lines) + "\n")
    with open(OUT / "ablation.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(runs)
    print(f"wrote {OUT / 'ablation.md'}")


if __name__ == "__main__":
    main()
