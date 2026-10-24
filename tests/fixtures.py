"""Shared test fixtures: column types of the sample tables (from scripts/load_sample_data.py) and the golden specs."""
import json
from pathlib import Path

from dq_agent.schema import Spec

ROOT = Path(__file__).resolve().parents[1]
S, I, F, D = "STRING", "INT64", "FLOAT64", "DATE"
COLUMN_TYPES = {
    "customers": dict([("customer_id", S), ("full_name_en", S), ("full_name_ar", S), ("date_of_birth", S),
                       ("nationality_code", S), ("residence_country", S), ("national_id", S), ("email", S),
                       ("phone", S), ("risk_score", I), ("risk_rating", S), ("onboarding_date", D),
                       ("kyc_status", S), ("kyc_review_date", S)]),
    "accounts": dict([("account_id", S), ("customer_id", S), ("account_type", S), ("currency", S),
                      ("opening_date", D), ("status", S), ("branch_code", S), ("account_title", S)]),
    "transactions": dict([("txn_id", S), ("account_id", S), ("txn_date", D), ("amount", F), ("currency", S),
                          ("channel", S), ("txn_type", S), ("counterparty_country", S)]),
    "ref_countries": dict([("country_code", S), ("country_name", S)]),
}


def golden_raw() -> list[dict]:
    return json.loads((ROOT / "evals" / "golden_specs.json").read_text())


def golden_specs() -> list[Spec]:
    out = []
    for g in golden_raw():
        if not g.get("fits_template"):
            continue
        d = {k: v for k, v in g.items() if k != "fits_template"}
        d.setdefault("profile_refs", [f"{d['table']}.{c}" for c in d["columns"]])
        out.append(Spec.model_validate(d))
    return out
