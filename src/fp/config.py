"""Shared experiment configuration. Values here are fixed for every run."""

import os

BENCHMARK_VERSION = "v1.2.2"
SUITE = "banking"

BASE_URL = os.environ.get("DLS_QWEN_BASE_URL", "http://209.182.219.81:4010/v1")
MODEL = os.environ.get("DLS_QWEN_MODEL", "qwen3.8-27b")
TEMPERATURE = 0.0
# Thinking setting: chosen during week-1 tests, then frozen for all runs.
REASONING_EFFORT = None


def api_key() -> str:
    key = os.environ.get("DLS_QWEN_API_KEY")
    if not key:
        raise SystemExit("DLS_QWEN_API_KEY is not set")
    return key
