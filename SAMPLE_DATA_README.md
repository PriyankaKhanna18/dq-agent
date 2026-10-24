# DQ sample dataset (synthetic KYC)

All data is synthetic and deterministic (seed 42). Names, IDs, emails and phone numbers are fictional.
The dataset has seeded defects with known counts, so every rule has a verifiable right answer.

## Contents

| Path | What it is |
| --- | --- |
| data/customers.csv | 1,005 rows (1,000 customers plus 5 duplicate IDs) |
| data/accounts.csv | 1,500 rows |
| data/transactions.csv | 5,006 rows (5,000 plus 6 duplicate IDs) |
| data/ref_countries.csv | 30 country codes, used as reference data |
| data/rules_25.csv | The 25 English rules (`rule_id`, `text`), input to the agent |
| evals/golden_specs.json | Hand-written reference specification for each rule that fits a template (23 of 25), in the BUILD_SPEC.md schema; the 2 long-tail rules are marked `fits_template: false` |
| evals/expected_results.csv | Ground truth per rule: `evaluated`, `failing`, `excluded_by_filter`, computed independently in pandas |
| scripts/generate_sample_data.py | Regenerates everything above |
| scripts/load_sample_data.py | Loads the CSVs into a BigQuery raw dataset |

## Loading into BigQuery

```bash
pip install google-cloud-bigquery
python scripts/load_sample_data.py --project YOUR_PROJECT --dataset dq_raw --location US
```

Use the executor service account (or your own credentials) for loading. NULLs are written as `\N` in the CSVs and the loader sets `null_marker` to match. Whitespace-only values (for example a blank name) are real strings, not NULLs.

## Counting conventions (the compiler must match these)

- `evaluated`: rows that pass the rule filter (NULL values included).
- `excluded_by_filter`: total rows minus `evaluated`.
- `no_data`: fails when the value is NULL, or blank after TRIM.
- `range`, `reference_data`, `data_type`, `pattern`, `language`: a NULL value never fails; NULLs are caught by `no_data` rules. Use `col IS NOT NULL AND ...`.
- `duplicate`: counts rows beyond the first for each non-NULL key.
- `data_type`: fails when `SAFE_CAST(col AS type)` is NULL for a non-NULL value. Date and integer columns that need this test are stored as STRING on purpose (`date_of_birth`, `kyc_review_date`, `branch_code`).
- `pattern`: `REGEXP_CONTAINS` with anchored regexes, as in the golden specs.
- `language`: Arabic expected fails on any Latin letter `[A-Za-z]`; Latin expected fails on any Arabic character `\p{Arabic}`.

## Rule mix

| Dimension | Rules |
| --- | --- |
| no_data | R01 to R04 |
| range | R05 to R08 |
| duplicate | R09 to R11 |
| reference_data | R12, R13, R15 |
| data_type | R16 to R18 |
| pattern | R19 to R22 |
| language | R23, R24 |
| long-tail (cross-table or conditional) | R14, R25 |

23 of 25 rules (92%) fit the template building blocks, which tests the design's 90% fit threshold. R14 compares a transaction date with its account's opening date; R25 requires a verified KYC status when the customer is rated high risk.

## Masked dataset

This package loads only the raw dataset. The masked dataset (format, script and consistency preserving) is a separate step: build it with policy tags if they work on your BigQuery setup, otherwise as masked views or copies produced by a script.
