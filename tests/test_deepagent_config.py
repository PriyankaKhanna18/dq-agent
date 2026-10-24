"""Proves the installed deepagents behaves as the drafter relies on (BUILD_SPEC hard rule 7), without an LLM call.

A fake model records the tools and messages it is offered on the first model call, then stops the run.
"""
import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel

from dq_agent import drafter
from dq_agent.settings import ROOT


class Captured(Exception):
    pass


SEEN: dict = {}


class Probe(GenericFakeChatModel):
    def bind_tools(self, tools, **kw):
        SEEN["tools"] = sorted(t["name"] if isinstance(t, dict) else getattr(t, "name", str(t)) for t in tools)
        return self

    def _generate(self, messages, *a, **kw):
        SEEN["messages"] = messages
        raise Captured()


@pytest.fixture
def probe(monkeypatch):
    monkeypatch.setattr(drafter, "chat_model", lambda name, models: Probe(messages=iter([])))
    SEEN.clear()
    agent = drafter._deep_agent({"drafter_model": "probe-model"}, ROOT / "skills")
    with pytest.raises(Exception):
        agent.invoke({"messages": [{"role": "user", "content": "hi"}], "pinned_skills": ["spec-format"]})
    return SEEN


def test_no_write_tools_no_task(probe):
    tools = set(probe["tools"])
    assert {"read_file", "ls"} <= tools
    assert not tools & {"write_file", "edit_file", "execute", "task"}, tools


def test_skills_listed_and_spec_format_pinned(probe):
    text = "\n".join(str(m.content) for m in probe["messages"])
    for name in ("no-data", "range", "duplicate", "reference-data", "data-type", "pattern", "language"):
        assert name in text
    assert "# Spec format" in text    # the pinned skill body is in context, not just its description
