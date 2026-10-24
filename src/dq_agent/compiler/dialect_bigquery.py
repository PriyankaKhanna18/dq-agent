"""BigQuery dialect adapter: identifier quoting and type names. Other warehouses get their own adapter."""
from __future__ import annotations

import re

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
NUMERIC = {"INT64", "FLOAT64", "NUMERIC", "BIGNUMERIC"}
TYPES = {"STRING": "STRING", "INT64": "INT64", "FLOAT64": "FLOAT64", "DATE": "DATE", "TIMESTAMP": "TIMESTAMP",
         "BOOL": "BOOL", "NUMERIC": "NUMERIC", "BIGNUMERIC": "BIGNUMERIC", "DATETIME": "DATETIME"}
SCRIPT_FAIL_REGEX = {
    # value fails when it contains a character of the wrong script
    "Arabic": r"[A-Za-z]",
    "Latin": r"\p{Arabic}",
}


class BigQueryDialect:
    name = "bigquery"

    def ident(self, name: str) -> str:
        if not _IDENT.match(name):
            raise ValueError(f"invalid identifier {name!r}")
        return f"`{name}`"

    def type_name(self, t: str) -> str:
        return TYPES[t.upper()]

    def compare_type(self, column_type: str) -> str:
        """Type a STRING parameter is cast to before comparing with a column of this type."""
        return "FLOAT64" if column_type in NUMERIC else self.type_name(column_type)

    def param_as(self, param: str, column_type: str) -> str:
        t = self.compare_type(column_type)
        return f"@{param}" if t == "STRING" else f"CAST(@{param} AS {t})"

    def as_string(self, expr: str, column_type: str) -> str:
        return expr if column_type == "STRING" else f"CAST({expr} AS STRING)"
