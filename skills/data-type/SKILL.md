---
name: data-type
description: Type validity rules - a value must be a valid date, a number, numeric, an integer, a timestamp or a boolean.
---
# data_type

Wording: "must be a valid date", "must be numeric", "must be a whole number", "must be a valid timestamp".
Parameters: `{"expected_type": "DATE" | "INT64" | "FLOAT64" | "TIMESTAMP" | "BOOL" | "STRING"}`.
The check fails a present value that cannot be converted to the type. Missing values never fail.
These rules matter on STRING columns (check `type` in the profile); a column already typed DATE cannot fail a DATE check.
- "numeric" for codes and identifiers made of digits (branch codes, zip codes) -> INT64.
- "numeric" for amounts or measures with decimals -> FLOAT64.
- "valid date" -> DATE (ISO YYYY-MM-DD is what converts).

## Examples
Rule X1: "Employee hire date must be a valid date."
```json
{"rule_id":"X1","dimension":"data_type","table":"employees","columns":["hire_date"],"filter":[],
 "parameters":{"expected_type":"DATE"},"severity":"medium","owner":"HR Data",
 "description":"Each employee's hire date must be a real calendar date.",
 "profile_refs":["employees.hire_date","employees.hire_date.type","employees.hire_date.pattern_signatures"],
 "suggested_enhancements":[]}
```
Rule X2: "Store codes must be numeric." -> INT64.
Rule X3: "Unit weight must be a number." -> FLOAT64.
