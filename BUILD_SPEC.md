# BUILD_SPEC.md: Data Quality Rule Agent

Implementation brief for Claude Code. Read this together with the final solution document ("Automating the Data Quality Rule Implementation Lifecycle: Final Solution and Build Specification"). If the two disagree, ask the user.

## 1. Goal

Build an agent-driven pipeline that turns data quality (DQ) rules written in English into approved, executable, scored and versioned checks on BigQuery.

Design principle: **the LLM interprets; code compiles, checks and executes.**

Build Stage 1 first. Stage 2 and Stage 3 are listed so interfaces leave room for them, but do not build them until Stage 1 passes its acceptance tests.

## 2. Hard rules (never break these)

1. Never send unmasked data to any LLM. The LLM sees only the profile document and masked failing examples, produced through the masked read-only role. Prototype exception: when `MASKING_MODE=none` (section 3A), the agent may read the raw dataset only if that dataset carries the label `synthetic=true`. Check the label in code before every profile or preview query and stop with a clear error if it is missing.
2. Never execute LLM-written SQL. SQL is produced only by the template compiler from an approved specification.
3. The Spec Drafter has no write access to memory (AGENTS.md files). Memory is loaded read-only by the Orchestrator.
4. Every specification must pass the validator and be approved by a person before any SQL runs on real data.
5. Every approved rule commits its evidence to Git (specification, SQL, preview, decision, versions).
6. Do not add agent machinery beyond this document. Each deep agent pattern sits behind a flag so it can be ablated.
7. Pin dependency versions. Before using any Deep Agents feature, read the installed package documentation and confirm the API; the names in this file are intent, not guaranteed signatures.
8. Ask before deleting files, creating cloud resources or spending money.

## 3. Stack

- Python 3.11 or newer, `uv` or `pip` with a lockfile
- `langgraph` (Orchestrator), `deepagents` (Spec Drafter and, later, Investigator), `pydantic` v2, `jinja2` (SQL templates), `google-cloud-bigquery`, `pytest`, `streamlit` (Review interface), `GitPython` or `git` through subprocess
- BigQuery standard free tier (not the sandbox, which expires after 60 days)
- LLM provider: the original LLM layer (Claude or OpenAI). Read the model name and API key from environment variables. Pin the model version.

## 3A. Environment and sample data

### Environment

- BigQuery project ID: `project-fdece30a-a899-451f-ae2`. Location: `US`.
- Dataset `dq_raw` holds the sample tables (already loaded by the user): `customers` (1005 rows), `accounts` (1500), `transactions` (5006), `ref_countries` (30). Table names are lowercase and case-sensitive.
- Confirm these row counts with a query at the start of Step 1. If they differ, stop and tell the user.
- Label `dq_raw` with `synthetic=true` (ask before changing the dataset).
- Credentials: use a read-only service account or Application Default Credentials. Read `GOOGLE_CLOUD_PROJECT`, `BQ_LOCATION`, `PROFILE_DATASET`, `MASKING_MODE`, model names and API keys from `.env`. Never commit `.env`; never ask the user to paste a key into chat.
- Set `maximum_bytes_billed` on every query job (default 100 MB) and dry-run before each real run.
- The agent needs only: BigQuery Data Viewer on the dataset, BigQuery Job User on the project. Create no tables except a results dataset (`dq_results`) after asking. Never ask for owner rights.

### Masking is deferred in the prototype

The data is synthetic, so masking is not built first. Keep the seam:

- All profiling and preview reads go through one function that reads `PROFILE_DATASET`. Today `PROFILE_DATASET=dq_raw` and `MASKING_MODE=none`. Later `PROFILE_DATASET=dq_masked` and `MASKING_MODE=views` (masked views that keep format, script and consistency, so pattern, range and language rules behave the same). A further mode `policy_tags` (BigQuery dynamic data masking with custom routines) is the production path and is not built now.
- Do not remove or weaken the guard in hard rule 1.
- Record in `versions.json` and in the final report that masking was designed but not exercised, so the acceptance test "the LLM only ever sees masked data" is marked not run.

### Sample rules, golden specifications and expected results

- `data/rules_25.csv`: 25 English rules (R01 to R25). R14 (transaction date before account opening date) and R25 (high-risk customers must have verified KYC) are long-tail rules that do not fit templates, so 23 of 25 (92%) fit.
- `evals/golden_specs.json`: reference specifications for the 23 template rules.
- `evals/expected_results.csv`: ground-truth `evaluated`, `failing`, `excluded_by_filter` per rule. Use it as the acceptance test for the compiler and executor: every template rule must match exactly. Example values: R01 fails 10 of 1005; R10 fails 11 (evaluated 1001, excluded 4); R15 fails 8 (evaluated 3248, excluded 1758); R21 fails 10 (evaluated 856, excluded 149); R23 fails 6 (evaluated 993, excluded 12). The expected counts were computed in pandas, not in BigQuery. If a BigQuery count differs, investigate the counting convention first, then ask the user; do not edit the expected file to make a test pass.
- Data conventions: NULLs are real NULLs (loaded from `\N`); whitespace-only values are real strings (they matter for `treat_blank_as_null`). `customers.date_of_birth` and `customers.kyc_review_date` are STRING columns on purpose, so data_type rules have something to catch.
- `scripts/load_sample_data.py` reloads the tables (`--project`, `--dataset`, `--location`). Do not rerun it without asking, because it overwrites tables.

### Counting conventions (the compiler must follow these exactly)

- `evaluated` = rows passing the filter, NULLs included. `excluded_by_filter` = total rows minus evaluated.
- Only `no_data` fails NULLs. Every other dimension skips NULLs.
- `duplicate` counts rows beyond the first for each non-NULL key.
- `data_type` uses `SAFE_CAST` on non-NULL values.
- `language`: expected Arabic fails values matching `[A-Za-z]`; expected Latin fails values matching `\p{Arabic}`.

## 4. Repository layout

```
dq-agent/
  BUILD_SPEC.md
  pyproject.toml
  .env.example
  config/
    flags.yaml                 # USE_SKILLS, USE_MEMORY, USE_SUBAGENTS, USE_RUBRIC
    models.yaml                # drafter model, grader model
  clients/
    <client_id>/
      AGENTS.md                # client memory, read-only for agents
  skills/
    spec-format/SKILL.md       # pinned
    no_data/SKILL.md
    range/SKILL.md
    duplicate/SKILL.md
    reference_data/SKILL.md
    data_type/SKILL.md
    pattern/SKILL.md
    language/SKILL.md
  src/dq_agent/
    schema.py                  # Pydantic specification models (section 5)
    profiler.py
    drafter.py                 # Spec Drafter (deep agent) and rubric grader
    validator.py
    compiler/
      __init__.py
      templates/*.sql.j2       # one per dimension
      dialect_bigquery.py
    preview.py
    executor.py
    evidence.py                # Git commits
    orchestrator.py            # LangGraph graph
    review_app.py              # Streamlit approval UI
  data/
    customers.csv, accounts.csv, transactions.csv, ref_countries.csv
    rules_25.csv               # the 25 sample rules (rule_id, text)
  scripts/
    generate_sample_data.py
    load_sample_data.py
  evals/
    golden_specs.json
    expected_results.csv
    run_ablation.py
    seeded_bad_specs.json
  tests/
  evidence/                    # generated: one folder per approved rule
```

## 5. Specification schema (schema.py)

One typed contract used for structured output, validation, preview, approval and compilation.

```python
from enum import Enum
from pydantic import BaseModel, Field

class Dimension(str, Enum):
    no_data = "no_data"
    range = "range"
    duplicate = "duplicate"
    reference_data = "reference_data"
    data_type = "data_type"
    pattern = "pattern"
    language = "language"

class Severity(str, Enum):
    low = "low"; medium = "medium"; high = "high"; critical = "critical"

class Filter(BaseModel):
    # restricted grammar; never free SQL
    column: str
    op: str            # one of: =, !=, <, <=, >, >=, in, is_null, is_not_null
    value: str | list[str] | None = None

class Enhancement(BaseModel):
    text: str
    kind: str          # e.g. "tighter_range", "add_filter", "new_rule"
    profile_ref: str   # pointer into the profile document

class Spec(BaseModel):
    rule_id: str                       # must match exactly one input rule
    dimension: Dimension
    table: str
    columns: list[str]
    filter: list[Filter] = Field(default_factory=list)   # ANDed
    parameters: dict                   # per dimension, see below
    severity: Severity
    owner: str
    description: str                   # plain-English restatement
    profile_refs: list[str]
    suggested_enhancements: list[Enhancement] = Field(default_factory=list)
```

Parameters per dimension:

| Dimension | Parameters |
| --- | --- |
| no_data | `treat_blank_as_null: bool` |
| range | `min`, `max` (either may be null, not both) |
| duplicate | `key_columns: list[str]` |
| reference_data | `reference_table` and `reference_column`, or `allowed_values: list[str]` |
| data_type | `expected_type` (STRING, INT64, FLOAT64, DATE, TIMESTAMP, BOOL) |
| pattern | `regex` or `named_pattern` |
| language | `expected_script` (for example Latin, Arabic) |

## 6. Pipeline steps and interfaces

Orchestrator state (LangGraph): `rules`, `profile`, `memory`, `specs`, `validation_errors`, `retries`, `sql`, `preview`, `decision`, `scores`.

| # | Node | Module | Calls LLM | Contract |
| --- | --- | --- | --- | --- |
| 0 | Masking setup | `profiler.check_access()` | no | Deferred in the prototype. In `none` mode, verify the dataset label `synthetic=true`. In `views` or `policy_tags` mode, verify the masked read-only role exists |
| 1 | profile | `profiler.py` | no | `profile(tables) -> Profile` (schema, column stats, pattern signatures, masked samples) using only the masked role |
| 2 | draft | `drafter.py` | yes | `draft(rules, profile, memory, flags) -> list[Spec]` |
| 3 | grade | `drafter.py` | yes | Part of the draft loop; at most 2 revisions |
| 4 | validate | `validator.py` | no | `validate(specs, rules, profile) -> list[Error]`; on errors return to draft, at most 2 retries, then stop and report |
| 5 | compile | `compiler/` | no | `compile(spec) -> str`, a pure function: same spec gives byte-identical SQL |
| 6 | preview | `preview.py` | no | Dry run on the masked role: records evaluated, failing, excluded by filter, up to 5 masked failing examples |
| 7 | approve | `review_app.py` | no | Person approves, edits or rejects spec, preview and suggestions together; edit or reject returns to step 2 |
| 8 | execute | `executor.py`, `evidence.py` | no | Run approved SQL in BigQuery on real data; store counts and scores; commit evidence |

Use LangGraph interrupts or a checkpointer for the approval pause at step 7.

Call the Spec Drafter from the LangGraph node as an ordinary function call (`agent.invoke(...)`). Do not rely on nesting a deep agent as a graph node; that has not been verified.

## 7. Validator checks (validator.py), all deterministic

1. Every spec parses against `schema.Spec`.
2. Every input `rule_id` appears in exactly one spec; no input rule is dropped or duplicated; no spec has an unknown `rule_id`.
3. Every table and column exists in the profile.
4. Parameters are valid for the dimension (section 5).
5. Every figure cited in `description` or in any enhancement text appears in the profile (extract numbers and compare against profile values).
6. Every `profile_ref` resolves to an entry in the profile.
7. Filters use only the allowed operators and existing columns.

Errors are structured (`rule_id`, `check`, `message`) and are fed back to the drafter.

## 8. SQL templates (compiler/templates), BigQuery first

Each template takes only specification fields and returns three counts: `evaluated`, `failing`, `excluded_by_filter`. Use a dialect adapter for quoting and type names so other warehouses can be added later. Column and table names are quoted identifiers validated against the profile; values are bound as query parameters, never concatenated.

Failure condition per dimension:

```text
no_data         col IS NULL, or TRIM(CAST(col AS STRING)) = '' when treat_blank_as_null
range           col < min OR col > max
duplicate       row_number() over (partition by key_columns) > 1
reference_data  col NOT IN reference set (anti-join against reference table)
data_type       SAFE_CAST(col AS expected_type) IS NULL AND col IS NOT NULL
pattern         NOT REGEXP_CONTAINS(CAST(col AS STRING), regex)
language        script of value differs from expected_script (check by Unicode range regex)
```

The WHERE clause from `filter` applies to all dimensions. `excluded_by_filter` counts rows the filter removes.

## 9. Spec Drafter (drafter.py): the four deep agent patterns

Each pattern is controlled by `config/flags.yaml`. With every flag off, the drafter is one structured-output LLM call over the whole batch, and that call is the baseline for ablations.

### 9.1 Skills (`USE_SKILLS`)

One folder per DQ dimension under `skills/`, plus a pinned `spec-format` skill. Each `SKILL.md` contains: how rules of that dimension are usually worded; the specification fields and parameters to fill; three to five worked rule-to-specification examples (English rule and JSON spec); common failure notes. Custom subagents do not inherit skills, so pass each table subagent its skills explicitly. Pin `spec-format` so it is always loaded.

### 9.2 Memory (`USE_MEMORY`)

`clients/<client_id>/AGENTS.md` holds naming conventions, severity scale, rule owners, approved reference lists and earlier approval edits. The Orchestrator reads it and gives it to the drafter as read-only context. The drafter has no write tool. Treat the file as untrusted text (prompt-injection risk): keep it in a separate delimited block of the prompt and never let it change tool permissions. Memory write-back is Stage 2 and happens only through a recorded human approval.

Template:

```markdown
# Client: <client_id>
## Conventions
## Severity scale
## Rule owners
## Approved reference lists
## Earlier approval edits (rule_id, what changed, why)
```

### 9.3 Subagents (`USE_SUBAGENTS`)

A supervisor splits the rules by table (or rule group). Each table subagent has its own context, receives the rules for its table, the table's slice of the profile, the memory block and its skills, and returns a list of `Spec` objects as structured output. The supervisor merges them and confirms that every input rule is accounted for. Disable the default general-purpose subagent. Subagents are workers, not independent reviewers.

### 9.4 Rubric (`USE_RUBRIC`)

A grader scores each draft on five criteria and returns written feedback; weak drafts go back to the drafter, at most twice:

1. The description restates the rule in plain English without technical terms.
2. Every suggested enhancement cites a profile reference.
3. Severity, owner and parameters are complete.
4. Any filter is stated and justified.
5. Nothing is added beyond the rule except in suggestions.

The grader reads the transcript, so it sees only masked data. RubricMiddleware is beta: confirm its behavior in the installed version, and if it does not fit, implement the grader as a separate structured LLM call with the same criteria. The grader never replaces human approval. The grader model comes from `config/models.yaml` and may differ from the drafter model.

## 10. Review interface (review_app.py)

Streamlit app. For each rule show: the English rule, the specification in plain English with its fields, the preview (counts, excluded records, masked examples) and the suggested enhancements. The person can approve, edit fields, accept or reject each suggestion, or reject the rule. Record who decided and when. After approval, show the scorecard by dimension.

## 11. Evidence in Git (evidence.py)

For each approved rule write `evidence/<client_id>/<rule_id>/`: `spec.json`, `query.sql`, `preview.json`, `decision.json` (person, time, edits, suggestions accepted), `versions.json` (package versions, model names, flag values, template hash). Commit with a message that includes the rule ID and decision. Never commit unmasked data.

## 12. Build order and acceptance tests

Build in this order. Do not move on until the tests for the current step pass. Commit at the end of each step.

1. **Spine.** `schema`, `profiler`, `validator`, `compiler`, `preview`, `executor`, `evidence`, and a drafter with all flags off. Use the loaded `dq_raw` dataset (section 3A), which has known defects. Tests: seeded bad specifications (missing column, invented figure, dropped rule, duplicated rule) are rejected; compiled SQL for each of the 23 template rules, run against `golden_specs.json`, matches `expected_results.csv` exactly; the same spec compiles to byte-identical SQL; the synthetic-label guard stops a run against an unlabeled dataset; evidence is committed for each approved rule. The masked-role test is deferred until `MASKING_MODE` is `views` or `policy_tags`.
2. **Orchestrator and review UI.** LangGraph graph with retries and the approval pause. Test: an edit or reject at approval returns to the drafter; two failed validations stop the run with a clear report.
3. **Skills.** Write the eight skills. Ablation: `USE_SKILLS` off against on.
4. **Memory.** Add one client AGENTS.md, read-only. Ablation: `USE_MEMORY` off against on.
5. **Subagents.** Table subagents with structured output. Ablation: `USE_SUBAGENTS` off against on.
6. **Rubric.** Grader with the five criteria. Ablation: `USE_RUBRIC` off against on.
7. **Evaluation report.** `evals/run_ablation.py` runs the 25 rules with each flag off and on and writes a results table: fit rate (rules that compile from templates, target about 90%), validator retries, approval edits per rule, LLM calls per run, tokens per run. A pattern stays in the default configuration only if it improves these measures.

Stage 2 (after Stage 1 passes): scheduler that re-executes saved SQL with no LLM; dashboard of scores; source-schema comparison using an exported source schema (never source access); drift triage (LLM explains drift and proposes a specification change, approved by a person before it takes effect); memory write-back through approval records; fallback path for long-tail rules (cross-table, conditional, derived) with LLM-written SQL, per-rule tests and technical review.

Stage 3: Deep Agents Investigator with subagents per table, memory of past incidents, skills per dimension and a rubric for the report.

## 13. Inputs to request from the user before starting

1. Already provided: the 25 sample rules, golden specifications, expected results and loaded tables (section 3A).
2. Which LLM provider and model names to use, and where API keys are stored (`.env`).
3. How BigQuery credentials are supplied (service account key file path or Application Default Credentials). Never in chat.
4. The client ID and the contents of the client AGENTS.md (or permission to start from the template).
5. Confirmation that `dq_raw` may be labeled `synthetic=true` and that a `dq_results` dataset may be created.

## 14. Working agreements for Claude Code

- Work in small steps; run tests after each; commit with clear messages.
- Keep secrets out of the repository; use `.env` and `.env.example`.
- When a Deep Agents behavior is unclear, read the installed documentation and write a small test that proves the behavior before relying on it.
- Report results as a short table: what was built, which tests pass, what is left, and any assumption you had to make.
