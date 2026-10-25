# dq-agent

Turns data quality rules written in English into approved, executable, scored and versioned BigQuery checks.
**The LLM interprets; code compiles, checks and executes.** Implementation brief: [BUILD_SPEC.md](BUILD_SPEC.md).

## Setup

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.lock && .venv/bin/pip install -e .
cp .env.example .env    # then fill in GOOGLE_GEMINI_KEY; BigQuery uses ADC (gcloud auth application-default login)
.venv/bin/python scripts/setup_bigquery.py   # once: checks row counts, labels dq_raw synthetic=true, creates dq_results
```

## Run

```bash
.venv/bin/python -m pytest -q                       # offline tests + BigQuery tests when credentials are set
.venv/bin/streamlit run src/dq_agent/app.py  # Home, Review rules, Data quality dashboard
.venv/bin/python evals/run_ablation.py              # flag ablation -> evals/results/ablation.md (calls the LLM)
```

## Pipeline

`check_access -> profile -> draft -> validate (max 2 retries, then stop with report) -> compile -> preview -> approve (interrupt) -> execute + evidence`.
Edit, reject or an accepted suggestion at approval sends that rule back to `draft`.

| Module | Role |
| --- | --- |
| `schema.py` | `Spec` contract; `DraftResult` adds `unfit` for long-tail rules |
| `profiler.py` | `check_access` (synthetic-label guard), `guarded_read` (only read path for profile/preview), `profile` |
| `drafter.py` | baseline structured call; skills / memory / subagents / rubric behind `config/flags.yaml` |
| `validator.py` | 7 deterministic checks, structured errors |
| `compiler/` | Jinja templates per dimension + BigQuery dialect; values bound as query parameters |
| `preview.py`, `executor.py` | counts + 5 examples via the guarded path; approved SQL on `EXECUTE_DATASET`, results to `dq_results` |
| `evidence.py` | `evidence/<client>/<rule>/` committed to Git |
| `orchestrator.py` | LangGraph graph, SQLite checkpointer for the approval pause |
| `app.py` | Streamlit entry point: Home, Review rules, Data quality dashboard |
| `review_app.py` | Review rules page (approval UI) |
| `ui/home.py`, `ui/dashboard.py` | Landing page and dashboard (scores from `dq_results`, details from `evidence/`) |
| `dashboard_data.py` | Dashboard data: latest result per rule, status bands, group scores |

## Masking

Designed, not exercised. `MASKING_MODE=none` reads `dq_raw` only because it is labelled `synthetic=true`; the label is
checked before every profile or preview query. `views` and `policy_tags` raise `NotImplementedError`. The acceptance
test "the LLM only ever sees masked data" is **not run**; `versions.json` in each evidence folder records this.

## Exceptions table

Every run appends each failing record to `dq_results.rule_exceptions` (one row per failing record per rule per run:
`run_id`, `client_id`, `rule_id`, `dimension`, `table_name`, `key_column`, `record_key`, `failing_column`,
`failing_value`, `record` as JSON, `executed_at`). The rows are written by a query job inside BigQuery from SQL the
template compiler produces (`compiler.compile_exceptions`), so they never pass through Python, the LLM or Git. The
table is partitioned by day on `executed_at` with a 90-day partition expiry (`EXCEPTIONS_RETENTION_DAYS` in
`executor.py`) and clustered by `rule_id`.

```sql
SELECT record_key, failing_value, record
FROM `dq_results.rule_exceptions`
WHERE rule_id = 'R03' AND run_id = '8027de7ac4e6'
```
