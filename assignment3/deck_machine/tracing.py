"""Keeps the run on this computer: nothing is sent to LangSmith, whatever .env says."""

import os

import langsmith

TRACING_SWITCHES = ("LANGSMITH_TRACING", "LANGSMITH_TRACING_V2", "LANGCHAIN_TRACING", "LANGCHAIN_TRACING_V2")


def switch_off_tracing():
    """The library setting wins over the environment, which it may already have cached."""
    for name in TRACING_SWITCHES:
        os.environ[name] = "false"
    langsmith.configure(enabled=False)
