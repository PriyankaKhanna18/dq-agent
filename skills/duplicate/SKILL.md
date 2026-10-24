---
name: duplicate
description: Uniqueness rules - a value or combination must be unique, no two records may share it, no duplicates.
---
# duplicate (uniqueness)

Wording: "must be unique", "no two X may share", "no duplicate", "identifies exactly one".
Parameters: `{"key_columns": [...]}`; `columns` lists the same key columns.
The check counts every row beyond the first for each key; rows with a missing key are not counted.
Add a filter `{"column": key, "op": "is_not_null", "value": null}` only when the rule is about a value that is
optional (an ID that some records legitimately lack, such as a national ID, passport or tax number), so the
evaluated count reflects rows that have the value. Primary identifiers (customer_id, order_id) take no filter.

## Examples
Rule X1: "Invoice numbers must be unique."
```json
{"rule_id":"X1","dimension":"duplicate","table":"invoices","columns":["invoice_no"],"filter":[],
 "parameters":{"key_columns":["invoice_no"]},"severity":"high","owner":"Finance Operations",
 "description":"No two invoices may have the same invoice number.","profile_refs":["invoices.invoice_no","invoices.invoice_no.distinct_count","invoices.row_count"],
 "suggested_enhancements":[]}
```
Rule X2: "No two employees may share the same passport number." -> key passport_no, filter passport_no is_not_null.
Rule X3: "Each store and date pair appears once in daily sales." -> key_columns ["store_id","sales_date"].
