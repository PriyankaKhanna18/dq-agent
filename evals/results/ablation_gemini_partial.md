# Ablation results (20261024T002035)

Models: drafter `gemini-3.5-flash`, grader `gemini-3.5-flash`, router `gemini-3.1-flash-lite`. 25 rules; 23 fit templates (target fit rate about 0.92). Approval edits are simulated against golden_specs.json and expected_results.csv.

> Masking designed but not exercised: MASKING_MODE=none on a dataset labelled synthetic=true. Acceptance test 'the LLM only ever sees masked data' was not run.

| config | repeat | fit_rate | validator_retries | invalid_after_retries | approval_edits_per_rule | rubric_revisions | llm_calls | tokens | seconds | error |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 1 | 0.96 | 1 | 0 | 0.84 | 0 | 2 | 27313 | 66.2 |  |
| USE_SKILLS | 1 | 0.92 | 0 | 0 | 0.8 | 0 | 2 | 43219 | 107.3 |  |
| USE_MEMORY | 1 | 0.96 | 0 | 0 | 0.16 | 0 | 1 | 17712 | 72.9 |  |
| USE_SUBAGENTS | 1 |  |  |  |  |  |  |  |  | GoogleRateLimitError: Error calling model 'gemini-3.5-flash' (RESOURCE_EXHAUSTED): 429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://ai.google.dev/gemini-api/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 20, model: gemini-3.6-flash\nPlease retry in 23h34m32.62435534s.', 'status': 'RESOURCE_EXHAUSTED', 'details': [{'@type': 'type.googleapis.com/google.rpc.Help', 'links': [{'description': 'Learn more about Gemini API quotas', 'url': 'https://ai.google.dev/gemini-api/docs/rate-limits'}]}, {'@type': 'type.googleapis.com/google.rpc.QuotaFailure', 'violations': [{'quotaMetric': 'generativelanguage.googleapis.com/generate_content_free_tier_requests', 'quotaId': 'GenerateRequestsPerDayPerProjectPerModel-FreeTier', 'quotaDimensions': {'model': 'gemini-3.6-flash', 'location': 'global'}, 'quotaValue': '20'}]}, {'@type': 'type.googleapis.com/google.rpc.RetryInfo', 'retryDelay': '84872s'}]}} |
| USE_RUBRIC | 1 |  |  |  |  |  |  |  |  | GoogleRateLimitError: Error calling model 'gemini-3.5-flash' (RESOURCE_EXHAUSTED): 429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://ai.google.dev/gemini-api/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 20, model: gemini-3.6-flash\nPlease retry in 23h34m27.72871774s.', 'status': 'RESOURCE_EXHAUSTED', 'details': [{'@type': 'type.googleapis.com/google.rpc.Help', 'links': [{'description': 'Learn more about Gemini API quotas', 'url': 'https://ai.google.dev/gemini-api/docs/rate-limits'}]}, {'@type': 'type.googleapis.com/google.rpc.QuotaFailure', 'violations': [{'quotaMetric': 'generativelanguage.googleapis.com/generate_content_free_tier_requests', 'quotaId': 'GenerateRequestsPerDayPerProjectPerModel-FreeTier', 'quotaDimensions': {'location': 'global', 'model': 'gemini-3.6-flash'}, 'quotaValue': '20'}]}, {'@type': 'type.googleapis.com/google.rpc.RetryInfo', 'retryDelay': '84867s'}]}} |
| all_on | 1 |  |  |  |  |  |  |  |  | GoogleRateLimitError: Error calling model 'gemini-3.5-flash' (RESOURCE_EXHAUSTED): 429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota, please check your plan and billing details. For more information on this error, head to: https://ai.google.dev/gemini-api/docs/rate-limits. To monitor your current usage, head to: https://ai.dev/rate-limit. \n* Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 20, model: gemini-3.6-flash, description: Generate content requests per day limit exceeded on Free Tier. See https://ai.google.dev/gemini-api/docs/rate-limits.\nPlease retry in 23h34m21.717784235s.', 'status': 'RESOURCE_EXHAUSTED', 'details': [{'@type': 'type.googleapis.com/google.rpc.Help', 'links': [{'description': 'Learn more about Gemini API quotas', 'url': 'https://ai.google.dev/gemini-api/docs/rate-limits'}]}, {'@type': 'type.googleapis.com/google.rpc.QuotaFailure', 'violations': [{'description': 'Generate content requests per day limit exceeded on Free Tier. See https://ai.google.dev/gemini-api/docs/rate-limits.', 'quotaMetric': 'generativelanguage.googleapis.com/generate_content_free_tier_requests', 'quotaId': 'GenerateRequestsPerDayPerProjectPerModel-FreeTier', 'quotaDimensions': {'location': 'global', 'model': 'gemini-3.6-flash'}, 'quotaValue': '20'}]}, {'@type': 'type.googleapis.com/google.rpc.RetryInfo', 'retryDelay': '84861s'}]}} |

## Rules needing an approval edit

- baseline #1 R01 (compiled): owner 'Customer Data Governance' != 'Customer Data Steward'
- baseline #1 R02 (compiled): owner 'Customer Data Governance' != 'Customer Data Steward'
- baseline #1 R03 (compiled): severity critical != high
- baseline #1 R04 (compiled): owner 'Transaction Processing' != 'Financial Crime Compliance'; severity critical != high
- baseline #1 R05 (compiled): counts (5006, 11, 0) != expected (5006, 14, 0); owner 'Transaction Processing' != 'Financial Crime Compliance'; severity high != medium
- baseline #1 R06 (compiled): owner 'Customer Data Governance' != 'Customer Data Steward'
- baseline #1 R08 (compiled): owner 'Risk Compliance' != 'Customer Data Steward'; severity high != medium
- baseline #1 R09 (compiled): owner 'Customer Data Governance' != 'Customer Data Steward'; severity critical != high
- baseline #1 R10 (compiled): counts (1005, 11, 0) != expected (1001, 11, 4); owner 'Customer Data Governance' != 'Customer Data Steward'; severity critical != high
- baseline #1 R11 (compiled): owner 'Transaction Processing' != 'Financial Crime Compliance'; severity critical != high
- baseline #1 R12 (compiled): owner 'Customer Data Governance' != 'Customer Data Steward'; severity medium != high
- baseline #1 R15 (compiled): owner 'Transaction Processing' != 'Financial Crime Compliance'; severity medium != high
- baseline #1 R16 (compiled): owner 'Customer Data Governance' != 'Customer Data Steward'; severity high != medium
- baseline #1 R18 (compiled): owner 'Risk Compliance' != 'Customer Data Steward'; severity high != medium
- baseline #1 R19 (compiled): owner 'Customer Data Governance' != 'Customer Data Steward'; severity critical != medium
- baseline #1 R20 (compiled): owner 'Customer Data Governance' != 'Customer Data Steward'
- baseline #1 R21 (compiled): owner 'Customer Data Governance' != 'Customer Data Steward'
- baseline #1 R22 (compiled): severity critical != medium
- baseline #1 R23 (compiled): counts (1005, 6, 0) != expected (993, 6, 12); owner 'Customer Data Governance' != 'Customer Data Steward'
- baseline #1 R24 (compiled): counts (1005, 5, 0) != expected (1002, 5, 3); owner 'Customer Data Governance' != 'Customer Data Steward'
- baseline #1 R25 (compiled): long-tail rule forced into a template
- USE_SKILLS #1 R01 (compiled): owner 'Customer Data' != 'Customer Data Steward'
- USE_SKILLS #1 R02 (compiled): owner 'Customer Data' != 'Customer Data Steward'
- USE_SKILLS #1 R04 (compiled): owner 'Transaction Operations' != 'Financial Crime Compliance'; severity critical != high
- USE_SKILLS #1 R05 (compiled): owner 'Transaction Operations' != 'Financial Crime Compliance'; severity critical != medium
- USE_SKILLS #1 R06 (compiled): owner 'Customer Data' != 'Customer Data Steward'
- USE_SKILLS #1 R08 (compiled): owner 'Risk & Compliance' != 'Customer Data Steward'; severity high != medium
- USE_SKILLS #1 R09 (compiled): owner 'Customer Data' != 'Customer Data Steward'; severity critical != high
- USE_SKILLS #1 R10 (compiled): owner 'Customer Data' != 'Customer Data Steward'
- USE_SKILLS #1 R11 (compiled): owner 'Transaction Operations' != 'Financial Crime Compliance'; severity critical != high
- USE_SKILLS #1 R12 (compiled): owner 'Customer Data' != 'Customer Data Steward'; severity medium != high
- USE_SKILLS #1 R13 (compiled): severity medium != high
- USE_SKILLS #1 R15 (compiled): owner 'Transaction Operations' != 'Financial Crime Compliance'; severity medium != high
- USE_SKILLS #1 R16 (compiled): owner 'Customer Data' != 'Customer Data Steward'; severity high != medium
- USE_SKILLS #1 R18 (compiled): owner 'Risk & Compliance' != 'Customer Data Steward'; severity high != medium
- USE_SKILLS #1 R19 (compiled): owner 'Customer Data' != 'Customer Data Steward'; severity high != medium
- USE_SKILLS #1 R20 (compiled): owner 'Customer Data' != 'Customer Data Steward'
- USE_SKILLS #1 R21 (compiled): owner 'Customer Data' != 'Customer Data Steward'
- USE_SKILLS #1 R22 (compiled): severity high != medium
- USE_SKILLS #1 R23 (compiled): owner 'Customer Data' != 'Customer Data Steward'
- USE_SKILLS #1 R24 (compiled): owner 'Customer Data' != 'Customer Data Steward'
- USE_MEMORY #1 R10 (compiled): counts (1005, 11, 0) != expected (1001, 11, 4)
- USE_MEMORY #1 R23 (compiled): counts (1005, 6, 0) != expected (993, 6, 12)
- USE_MEMORY #1 R24 (compiled): counts (1005, 5, 0) != expected (1002, 5, 3)
- USE_MEMORY #1 R25 (compiled): long-tail rule forced into a template
