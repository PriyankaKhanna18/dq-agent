"""Cohere replies: free-dict fields arrive as JSON strings, often with raw regex backslashes."""
import json

from dq_agent.drafter import parse_json_reply
from dq_agent.schema import DraftResult


def _reply(params_str: str) -> str:
    spec = {"rule_id": "R11", "dimension": "pattern", "table": "customers", "columns": ["phone"],
            "filter": [], "parameters": params_str, "severity": "medium", "owner": "o",
            "description": "d", "profile_refs": [], "suggested_enhancements": []}
    return json.dumps({"specs": [spec], "unfit": []})


def test_parameters_string_with_raw_regex_backslash():
    # The outer reply is valid JSON; the inner parameters string holds an unescaped \d.
    res = parse_json_reply(DraftResult, _reply(r'{"regex": "^\+971\d{9}$"}'))
    assert res.specs[0].parameters == {"regex": r"^\+971\d{9}$"}


def test_parameters_string_valid_json():
    res = parse_json_reply(DraftResult, _reply('{"min": "0", "max": "100"}'))
    assert res.specs[0].parameters == {"min": "0", "max": "100"}
