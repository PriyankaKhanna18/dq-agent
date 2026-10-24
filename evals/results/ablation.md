# Ablation results (20261024T011915)

Models: drafter `command-a-03-2025`, grader `command-a-03-2025`, router `command-r7b-12-2024`. 25 rules; 23 fit templates (target fit rate about 0.92). Approval edits are simulated against golden_specs.json and expected_results.csv.

> Masking designed but not exercised: MASKING_MODE=none on a dataset labelled synthetic=true. Acceptance test 'the LLM only ever sees masked data' was not run.

| config | repeat | fit_rate | validator_retries | invalid_after_retries | approval_edits_per_rule | rubric_revisions | llm_calls | tokens | seconds | error |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 1 | 0.92 | 0 | 0 | 0.92 | 0 | 1 | 13180 | 182.0 |  |
| USE_SKILLS | 1 | 0.88 | 0 | 0 | 0.92 | 0 | 1 | 16773 | 99.4 |  |
| USE_MEMORY | 1 | 0.92 | 0 | 0 | 0.12 | 0 | 1 | 13803 | 90.0 |  |
| USE_SUBAGENTS | 1 | 0.92 | 0 | 0 | 0.92 | 0 | 4 | 19392 | 335.9 |  |
| USE_RUBRIC | 1 | 0.92 | 0 | 0 | 0.92 | 2 | 7 | 65210 | 440.6 |  |
| all_on | 1 | 0.92 | 0 | 0 | 0.24 | 2 | 9 | 77154 | 518.4 |  |

USE_RUBRIC was rerun on its own after commit 5bc2501 (retry on malformed Cohere replies); its first attempt failed on that bug.

## Rules needing an approval edit

- baseline #1 R01 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'; severity medium != high
- baseline #1 R02 (compiled): owner 'Customer Data Team' != 'Customer Data Steward'
- baseline #1 R03 (compiled): owner 'Account Data Team' != 'Account Operations'; severity medium != high
- baseline #1 R04 (compiled): owner 'Transaction Data Team' != 'Financial Crime Compliance'
- baseline #1 R05 (compiled): counts (5006, 11, 0) != expected (5006, 14, 0); owner 'Transaction Data Team' != 'Financial Crime Compliance'; severity critical != medium
- baseline #1 R06 (compiled): owner 'Customer Data Team' != 'Customer Data Steward'
- baseline #1 R07 (compiled): owner 'Account Data Team' != 'Account Operations'
- baseline #1 R08 (compiled): owner 'Risk Management Team' != 'Customer Data Steward'; severity high != medium
- baseline #1 R09 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'; severity critical != high
- baseline #1 R10 (compiled): counts (1005, 11, 0) != expected (1001, 11, 4); owner 'Customer Data Team' != 'Customer Data Steward'; severity critical != high
- baseline #1 R11 (compiled): owner 'Transaction Data Team' != 'Financial Crime Compliance'
- baseline #1 R12 (compiled): owner 'Customer Data Team' != 'Customer Data Steward'; severity medium != high
- baseline #1 R13 (compiled): owner 'Account Data Team' != 'Account Operations'; severity medium != high
- baseline #1 R15 (compiled): owner 'Transaction Data Team' != 'Financial Crime Compliance'; severity medium != high
- baseline #1 R16 (compiled): owner 'Customer Data Team' != 'Customer Data Steward'
- baseline #1 R17 (compiled): owner 'Account Data Team' != 'Account Operations'; severity low != medium
- baseline #1 R18 (compiled): owner 'Compliance Team' != 'Customer Data Steward'
- baseline #1 R19 (compiled): owner 'Customer Data Team' != 'Customer Data Steward'
- baseline #1 R20 (compiled): owner 'Customer Data Team' != 'Customer Data Steward'
- baseline #1 R21 (compiled): owner 'Customer Data Team' != 'Customer Data Steward'
- baseline #1 R22 (compiled): owner 'Account Data Team' != 'Account Operations'
- baseline #1 R23 (compiled): counts (1005, 6, 0) != expected (993, 6, 12); owner 'Customer Data Team' != 'Customer Data Steward'; severity low != medium
- baseline #1 R24 (compiled): counts (1005, 5, 0) != expected (1002, 5, 3); owner 'Customer Data Team' != 'Customer Data Steward'; severity low != medium
- USE_SKILLS #1 R01 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'; severity medium != high
- USE_SKILLS #1 R02 (compiled): owner 'Customer Data Team' != 'Customer Data Steward'
- USE_SKILLS #1 R03 (compiled): owner 'Account Data Team' != 'Account Operations'; severity medium != high
- USE_SKILLS #1 R04 (compiled): owner 'Transaction Data Team' != 'Financial Crime Compliance'
- USE_SKILLS #1 R05 (compiled): counts (5006, 11, 0) != expected (5006, 14, 0); owner 'Transaction Monitoring Team' != 'Financial Crime Compliance'; severity critical != medium
- USE_SKILLS #1 R06 (compiled): owner 'Customer Onboarding Team' != 'Customer Data Steward'
- USE_SKILLS #1 R07 (compiled): owner 'Account Opening Team' != 'Account Operations'
- USE_SKILLS #1 R08 (compiled): owner 'Risk Management Team' != 'Customer Data Steward'; severity high != medium
- USE_SKILLS #1 R09 (compiled): owner 'Customer Data Team' != 'Customer Data Steward'; severity critical != high
- USE_SKILLS #1 R10 (unfit): template rule marked unfit
- USE_SKILLS #1 R11 (compiled): owner 'Transaction Data Team' != 'Financial Crime Compliance'; severity critical != high
- USE_SKILLS #1 R12 (compiled): owner 'Customer Data Team' != 'Customer Data Steward'; severity medium != high
- USE_SKILLS #1 R13 (compiled): owner 'Account Data Team' != 'Account Operations'; severity medium != high
- USE_SKILLS #1 R15 (compiled): owner 'Transaction Data Team' != 'Financial Crime Compliance'; severity low != high
- USE_SKILLS #1 R16 (compiled): owner 'Customer Data Team' != 'Customer Data Steward'
- USE_SKILLS #1 R17 (compiled): owner 'Account Data Team' != 'Account Operations'; severity low != medium
- USE_SKILLS #1 R18 (compiled): owner 'Compliance Team' != 'Customer Data Steward'
- USE_SKILLS #1 R19 (compiled): owner 'Customer Data Team' != 'Customer Data Steward'; severity high != medium
- USE_SKILLS #1 R20 (compiled): owner 'Customer Data Team' != 'Customer Data Steward'
- USE_SKILLS #1 R21 (compiled): owner 'Customer Data Team' != 'Customer Data Steward'
- USE_SKILLS #1 R22 (compiled): owner 'Account Data Team' != 'Account Operations'
- USE_SKILLS #1 R23 (compiled): counts (1005, 6, 0) != expected (993, 6, 12); owner 'Customer Data Team' != 'Customer Data Steward'; severity low != medium
- USE_SKILLS #1 R24 (compiled): counts (1005, 5, 0) != expected (1002, 5, 3); owner 'Customer Data Team' != 'Customer Data Steward'; severity low != medium
- USE_MEMORY #1 R19 (compiled): counts (1001, 9, 4) != expected (1005, 9, 0)
- USE_MEMORY #1 R23 (compiled): counts (1005, 6, 0) != expected (993, 6, 12); severity low != medium
- USE_MEMORY #1 R24 (compiled): counts (1005, 5, 0) != expected (1002, 5, 3); severity low != medium
- USE_SUBAGENTS #1 R01 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'; severity medium != high
- USE_SUBAGENTS #1 R02 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'; severity medium != high
- USE_SUBAGENTS #1 R03 (compiled): owner 'Data Quality Team' != 'Account Operations'; severity medium != high
- USE_SUBAGENTS #1 R04 (compiled): owner 'Data Quality Team' != 'Financial Crime Compliance'; severity critical != high
- USE_SUBAGENTS #1 R05 (compiled): counts (5006, 11, 0) != expected (5006, 14, 0); owner 'Finance Team' != 'Financial Crime Compliance'; severity high != medium
- USE_SUBAGENTS #1 R06 (compiled): owner 'Compliance Team' != 'Customer Data Steward'
- USE_SUBAGENTS #1 R07 (compiled): owner 'Data Quality Team' != 'Account Operations'
- USE_SUBAGENTS #1 R08 (compiled): owner 'Risk Management Team' != 'Customer Data Steward'; severity high != medium
- USE_SUBAGENTS #1 R09 (compiled): owner 'Data Integrity Team' != 'Customer Data Steward'; severity critical != high
- USE_SUBAGENTS #1 R10 (compiled): owner 'Data Integrity Team' != 'Customer Data Steward'; severity critical != high
- USE_SUBAGENTS #1 R11 (compiled): owner 'Data Integrity Team' != 'Financial Crime Compliance'; severity critical != high
- USE_SUBAGENTS #1 R12 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'; severity medium != high
- USE_SUBAGENTS #1 R13 (compiled): owner 'Data Quality Team' != 'Account Operations'; severity medium != high
- USE_SUBAGENTS #1 R15 (compiled): owner 'Compliance Team' != 'Financial Crime Compliance'; severity medium != high
- USE_SUBAGENTS #1 R16 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'
- USE_SUBAGENTS #1 R17 (compiled): owner 'Data Quality Team' != 'Account Operations'
- USE_SUBAGENTS #1 R18 (compiled): owner 'Compliance Team' != 'Customer Data Steward'
- USE_SUBAGENTS #1 R19 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'
- USE_SUBAGENTS #1 R20 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'
- USE_SUBAGENTS #1 R21 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'
- USE_SUBAGENTS #1 R22 (compiled): owner 'Data Quality Team' != 'Account Operations'
- USE_SUBAGENTS #1 R23 (compiled): counts (1005, 6, 0) != expected (993, 6, 12); owner 'Data Quality Team' != 'Customer Data Steward'; severity low != medium
- USE_SUBAGENTS #1 R24 (compiled): counts (1005, 5, 0) != expected (1002, 5, 3); owner 'Data Quality Team' != 'Customer Data Steward'; severity low != medium
- USE_RUBRIC #1 R01 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'; severity medium != high
- USE_RUBRIC #1 R02 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'; severity medium != high
- USE_RUBRIC #1 R03 (compiled): owner 'Data Quality Team' != 'Account Operations'; severity medium != high
- USE_RUBRIC #1 R04 (compiled): owner 'Data Quality Team' != 'Financial Crime Compliance'; severity medium != high
- USE_RUBRIC #1 R05 (compiled): counts (5006, 11, 0) != expected (5006, 14, 0); owner 'Compliance Team' != 'Financial Crime Compliance'; severity high != medium
- USE_RUBRIC #1 R06 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'
- USE_RUBRIC #1 R07 (compiled): owner 'Data Quality Team' != 'Account Operations'
- USE_RUBRIC #1 R08 (compiled): owner 'Risk Management Team' != 'Customer Data Steward'
- USE_RUBRIC #1 R09 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'
- USE_RUBRIC #1 R10 (compiled): counts (1005, 11, 0) != expected (1001, 11, 4); owner 'Data Quality Team' != 'Customer Data Steward'
- USE_RUBRIC #1 R11 (compiled): owner 'Data Quality Team' != 'Financial Crime Compliance'
- USE_RUBRIC #1 R12 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'; severity medium != high
- USE_RUBRIC #1 R13 (compiled): owner 'Data Quality Team' != 'Account Operations'; severity medium != high
- USE_RUBRIC #1 R15 (compiled): owner 'Data Quality Team' != 'Financial Crime Compliance'; severity medium != high
- USE_RUBRIC #1 R16 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'
- USE_RUBRIC #1 R17 (compiled): owner 'Data Quality Team' != 'Account Operations'
- USE_RUBRIC #1 R18 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'
- USE_RUBRIC #1 R19 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'
- USE_RUBRIC #1 R20 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'
- USE_RUBRIC #1 R21 (compiled): owner 'Data Quality Team' != 'Customer Data Steward'
- USE_RUBRIC #1 R22 (compiled): owner 'Data Quality Team' != 'Account Operations'
- USE_RUBRIC #1 R23 (compiled): counts (1005, 6, 0) != expected (993, 6, 12); owner 'Data Quality Team' != 'Customer Data Steward'
- USE_RUBRIC #1 R24 (compiled): counts (1005, 5, 0) != expected (1002, 5, 3); owner 'Data Quality Team' != 'Customer Data Steward'
- all_on #1 R06 (compiled): severity high != medium
- all_on #1 R07 (compiled): severity high != medium
- all_on #1 R15 (compiled): severity medium != high
- all_on #1 R19 (compiled): counts (1001, 9, 4) != expected (1005, 9, 0)
- all_on #1 R23 (compiled): counts (1005, 6, 0) != expected (993, 6, 12)
- all_on #1 R24 (compiled): counts (1005, 5, 0) != expected (1002, 5, 3)
