---
name: pattern
description: Format rules - a value must follow a format, look like an email or phone number, or be letters followed by digits.
---
# pattern (format)

Wording: "must follow the format", "must be in a valid format", "must be letters X followed by N digits", "+CC followed by N digits".
Parameters, exactly one of:
- `{"regex": "^...$"}` anchored at both ends (RE2 syntax; use [0-9] rather than \d).
- `{"named_pattern": "email" | "uae_phone" | "uae_national_id" | "iso_date" | "digits" | "iso_country" | "iso_currency"}`.
Missing values never fail. A rule limited to some rows ("for customers resident in X") gets a filter on that column,
written with the code form the profile shows (check top_values).

Format strings: Y, N, D, C or 9 stand for one digit; letters written literally are literal. "784-YYYY-NNNNNNN-C" ->
`^784-[0-9]{4}-[0-9]{7}-[0-9]$`. Compare with `pattern_signatures` in the profile (A = capitals, a = lowercase, 9 = digit).

## Examples
Rule X1: "Order IDs must be the letters ORD followed by six digits."
```json
{"rule_id":"X1","dimension":"pattern","table":"orders","columns":["order_id"],"filter":[],
 "parameters":{"regex":"^ORD[0-9]{6}$"},"severity":"medium","owner":"Order Management",
 "description":"Each order ID must be the letters ORD followed by six digits.",
 "profile_refs":["orders.order_id","orders.order_id.pattern_signatures"],"suggested_enhancements":[]}
```
Rule X2: "Supplier contact emails must be valid." -> {"regex":"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}$"}.
Rule X3: "Mobile numbers of UK-based employees must be +44 followed by ten digits."
-> regex ^\+44[0-9]{10}$, filter [{"column":"country","op":"=","value":"GB"}].
Rule X4: "Postcodes must be five digits." -> ^[0-9]{5}$.
