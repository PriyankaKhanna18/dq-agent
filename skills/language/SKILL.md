---
name: language
description: Script rules - names or text must be written in Arabic script or in Latin (English) script.
---
# language (script)

Wording: "must be written in Arabic script", "Arabic names must be in Arabic", "English names must be in Latin script".
Parameters: `{"expected_script": "Arabic" | "Latin"}`.
The check fails Arabic-expected values that contain any Latin letter, and Latin-expected values that contain any
Arabic character. Missing values never fail; add a filter `is_not_null` on the checked column so the evaluated count
is the rows that have a name to check.
Pick the column whose name says the language (`*_ar` = Arabic, `*_en` = English/Latin).

## Examples
Rule X1: "Arabic product names must be written in Arabic script."
```json
{"rule_id":"X1","dimension":"language","table":"products","columns":["name_ar"],
 "filter":[{"column":"name_ar","op":"is_not_null","value":null}],
 "parameters":{"expected_script":"Arabic"},"severity":"medium","owner":"Product Data",
 "description":"Arabic product names must use Arabic letters only, with no English letters mixed in.",
 "profile_refs":["products.name_ar","products.name_ar.pattern_signatures"],"suggested_enhancements":[]}
```
Rule X2: "English branch names must be in Latin script." -> name_en, expected_script Latin, filter name_en is_not_null.
