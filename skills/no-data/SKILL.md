---
name: no-data
description: Completeness rules - a value must be present, recorded, provided or not empty. Use for "must have", "is mandatory", "cannot be blank".
---
# no_data (completeness)

Wording: "must have", "must be provided", "is mandatory", "must be recorded", "cannot be empty/blank/missing".
Parameters: `{"treat_blank_as_null": true}`. Use true unless the rule says blank strings are acceptable;
check `blank_count` in the profile, which shows whitespace-only values.
This is the only dimension that fails missing values. Columns: exactly one.

## Examples
Rule X1: "Every supplier must have a tax registration number."
```json
{"rule_id":"X1","dimension":"no_data","table":"suppliers","columns":["tax_reg_no"],"filter":[],
 "parameters":{"treat_blank_as_null":true},"severity":"high","owner":"Procurement Data",
 "description":"Every supplier must have a tax registration number recorded.",
 "profile_refs":["suppliers.tax_reg_no","suppliers.tax_reg_no.null_count","suppliers.tax_reg_no.blank_count"],
 "suggested_enhancements":[]}
```
Rule X2: "Invoice dates are mandatory." -> no_data on invoices.invoice_date, treat_blank_as_null true (blank does not
apply to DATE columns, but true is harmless and consistent).

Rule X3: "Each policy needs a premium amount." -> no_data on policies.premium.

## Notes
- "must have a valid X" is two ideas: presence (no_data) plus validity (another dimension). Draft the dimension the
  rule stresses; if the rule is only "must have", it is no_data.
- Do not add a filter.
