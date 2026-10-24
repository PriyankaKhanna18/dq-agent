"""Load the sample CSVs into a BigQuery raw dataset.

Usage:
  python scripts/load_sample_data.py --project MY_PROJECT --dataset dq_raw --location US

Credentials: Application Default Credentials (gcloud auth application-default login)
or GOOGLE_APPLICATION_CREDENTIALS pointing at the executor service account key.
NULLs are written as \\N in the CSVs, so the load job sets null_marker accordingly.
"""
import argparse
from pathlib import Path
from google.cloud import bigquery

ROOT = Path(__file__).resolve().parent.parent
S, I, F, D = "STRING", "INT64", "FLOAT64", "DATE"
SCHEMAS = {
    "customers": [("customer_id", S), ("full_name_en", S), ("full_name_ar", S), ("date_of_birth", S), ("nationality_code", S),
                  ("residence_country", S), ("national_id", S), ("email", S), ("phone", S), ("risk_score", I),
                  ("risk_rating", S), ("onboarding_date", D), ("kyc_status", S), ("kyc_review_date", S)],
    "accounts": [("account_id", S), ("customer_id", S), ("account_type", S), ("currency", S), ("opening_date", D),
                 ("status", S), ("branch_code", S), ("account_title", S)],
    "transactions": [("txn_id", S), ("account_id", S), ("txn_date", D), ("amount", F), ("currency", S), ("channel", S),
                     ("txn_type", S), ("counterparty_country", S)],
    "ref_countries": [("country_code", S), ("country_name", S)],
}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--dataset", default="dq_raw")
    ap.add_argument("--location", default="US")
    a = ap.parse_args()
    client = bigquery.Client(project=a.project, location=a.location)
    ds = bigquery.Dataset(f"{a.project}.{a.dataset}")
    ds.location = a.location
    client.create_dataset(ds, exists_ok=True)
    for name, cols in SCHEMAS.items():
        cfg = bigquery.LoadJobConfig(
            source_format=bigquery.SourceFormat.CSV, skip_leading_rows=1, null_marker=r"\N",
            schema=[bigquery.SchemaField(n, t) for n, t in cols],
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE, allow_quoted_newlines=True)
        with open(ROOT / "data" / f"{name}.csv", "rb") as fh:
            client.load_table_from_file(fh, f"{a.project}.{a.dataset}.{name}", job_config=cfg).result()
        n = client.get_table(f"{a.project}.{a.dataset}.{name}").num_rows
        print(f"{name}: {n} rows")

if __name__ == "__main__":
    main()
