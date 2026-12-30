"""The entry points must register an async generator, because AgentCore streams only generators."""

import importlib
import inspect

import pytest


@pytest.mark.parametrize("name", ["orchestrator", "business_plan"])
def test_entry_point_is_a_stream(name):
    handler = importlib.import_module(name).app.handlers["main"]
    assert inspect.isasyncgenfunction(handler)
    assert list(inspect.signature(handler).parameters) == ["payload"]
