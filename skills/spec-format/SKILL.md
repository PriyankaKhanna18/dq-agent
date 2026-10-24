---
name: spec-format
description: Pinned. The specification contract every data quality rule is turned into; fields, profile references, unfit rules and common mistakes. Always loaded.
---
# Spec format

You return a `DraftResult`: `specs` (one `Spec` per template rule) and `unfit` (rule_id + reason for the rest).
Every input rule_id appears exactly once across the two lists. Never write SQL.

## Spec fields
| Field | What to put |
| --- | --- |
| rule_id | the input rule's id, unchanged |
| dimension | no_data, range, duplicate, reference_data, data_type, pattern, language |
| table | a table name from the profile, exactly as written (lowercase) |
| columns | the checked column; for duplicate, the key columns |
| filter | [] unless the rule limits which rows are checked |
| parameters | per dimension (see that dimension's skill) |
| severity | low, medium, high, critical (client memory may define the scale) |
| owner | the accountable team (client memory may list owners) |
| description | the rule in plain English for a business reader: no SQL, regex, NULL, cast or code names |
| profile_refs | where you looked: `customers`, `customers.email`, `customers.email.null_count` |
| suggested_enhancements | optional ideas beyond the rule, each with kind and one profile_ref |

## Profile references
`<table>`, `<table>.<column>` or `<table>.<column>.<stat>`; stats are type, null_count, null_pct, blank_count,
distinct_count, min, max, min_length, max_length, top_values, pattern_signatures, and `<table>.row_count`.

## Figures
Any number in description or suggestion text must appear in the rule or in the profile. If you want to mention
"12 values are blank", the profile must show 12. When in doubt, leave numbers out.

## Filters
Restricted grammar: {"column", "op", "value"}; ops =, !=, <, <=, >, >=, in, is_null, is_not_null.
Values are strings ("AE", not AE; "100", not 100). `in` takes a list. is_null / is_not_null take `null`.
Words that mean a filter: "when provided", "if present", "where given" -> is_not_null on the checked column;
"for customers resident in the UAE" -> residence_country = "AE" (use the code form the profile shows).

## Unfit rules
Mark unfit (do not force a template) when the rule:
- compares a value with a column in another table ("before the account's opening date");
- makes one column's requirement depend on another column's value in a way that is not just "only check rows where" plus
  one of the seven checks of the *same* column the rule constrains, e.g. "high-risk customers must have verified KYC" is a
  conditional cross-column rule: unfit;
- needs a derived or aggregated value (sums, ratios, ages computed from dates).

## Common mistakes
- Inventing a column name; copy it from the profile.
- Adding a filter the rule does not state (put it in a suggestion instead).
- Numbers in the description that are not in the rule or profile.
- Two specs for one rule, or forgetting a rule.
