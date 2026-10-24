---
name: range
description: Range rules - a number or date must be between, at least, at most, greater than or not exceed a bound. Includes "between X and today".
---
# range

Wording: "between", "at least", "no more than", "must not exceed", "greater than zero", "must fall between DATE and today".
Parameters: `{"min": ..., "max": ...}`; at least one is set; both bounds are inclusive. Missing values never fail.
- Numbers: give numbers. "greater than zero" for money: min 0.01 (smallest positive amount in cents); for counts:
  min 1. "not exceed 1,000" -> max 1000.
- Dates: ISO strings "YYYY-MM-DD". "today" means today's date given in the system prompt.
- Columns must be numeric or DATE in the profile (check `type`).

## Examples
Rule X1: "Order quantities must be between 1 and 999."
```json
{"rule_id":"X1","dimension":"range","table":"orders","columns":["quantity"],"filter":[],
 "parameters":{"min":1,"max":999},"severity":"medium","owner":"Order Management",
 "description":"Order quantities must be between 1 and 999.","profile_refs":["orders.quantity","orders.quantity.min","orders.quantity.max"],
 "suggested_enhancements":[]}
```
Rule X2: "Payment amounts must be positive and not exceed 250,000." -> {"min":0.01,"max":250000}.
Rule X3: "Contract start dates must fall between March 1, 2015 and today." -> {"min":"2015-03-01","max":"<today>"}.
Rule X4: "Discount percentages cannot be negative." -> {"min":0,"max":null}.

## Notes
- If the profile min/max show values outside the rule, that is the defect the check will find; do not widen the bounds.
- A tighter bound seen in the profile is a suggestion (kind "tighter_range"), never a change to the check.
