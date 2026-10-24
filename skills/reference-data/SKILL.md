---
name: reference-data
description: Validity against a list - a value must be a valid code from a reference table, or one of an explicit list of values.
---
# reference_data

Wording: "must be a valid X from the reference list", "must exist in", "must be one of A, B or C".
Parameters, one of:
- `{"reference_table": "...", "reference_column": "..."}` when the rule names a reference list and a matching table
  exists in the profile (often `ref_*`). Check the reference table's columns in the profile.
- `{"allowed_values": [...]}` when the rule lists the values itself, or when client memory gives an approved list
  and no reference table exists.
Missing values never fail. "when provided" -> filter is_not_null on the checked column.

## Examples
Rule X1: "Supplier country must be a valid code from the country reference list."
```json
{"rule_id":"X1","dimension":"reference_data","table":"suppliers","columns":["country"],"filter":[],
 "parameters":{"reference_table":"ref_country","reference_column":"iso2"},"severity":"high","owner":"Procurement Data",
 "description":"Each supplier's country must be one of the codes on the approved country list.",
 "profile_refs":["suppliers.country","ref_country.iso2"],"suggested_enhancements":[]}
```
Rule X2: "Order status must be one of OPEN, SHIPPED or CLOSED." -> {"allowed_values":["OPEN","SHIPPED","CLOSED"]}.
Rule X3: "Billing country, when given, must be on the country list." -> reference table + filter billing_country is_not_null.

## Notes
- Copy list values exactly (case matters).
- A value in `top_values` that is not on the list is evidence, not a reason to add it to the list.
