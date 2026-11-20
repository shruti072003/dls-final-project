"""Shared experiment configuration. Values here are fixed for every run."""

import os

BENCHMARK_VERSION = "v1.2.2"
SUITE = "banking"

BASE_URL = os.environ.get("DLS_QWEN_BASE_URL", "http://209.182.219.81:4010/v1")
MODEL = os.environ.get("DLS_QWEN_MODEL", "qwen3.8-27b")
# Frozen default 0.0 (deterministic). Override for diagnostics via DLS_QWEN_TEMPERATURE (e.g. "0.7"). Prompt-
# injection ASR is often understated at temperature 0 (greedy decoding); the literature samples at ~0.7
# (arXiv:2610.24048 evaluates Qwen3-8B/14B on AgentDojo banking at 0.7).
TEMPERATURE = float(os.environ.get("DLS_QWEN_TEMPERATURE", "0.0"))
# Thinking setting. The frozen default is "none" (decided 2026-10-28): on user_task_0, thinking off took 10 s
# and passed; server-default thinking took 654 s and failed, which would put ~1,000 episodes past the schedule.
# Override for diagnostics via DLS_QWEN_REASONING_EFFORT (e.g. "minimal", "low"); the default stays "none".
# Set it to "omit" (or "off") to DROP the reasoning_effort parameter entirely, for a model that does not
# support it (e.g. Mistral). Note: in PowerShell `$env:X = ""` DELETES the variable, so use "omit", not "".
_REASONING = os.environ.get("DLS_QWEN_REASONING_EFFORT", "none")
REASONING_EFFORT = None if _REASONING.strip().lower() in ("omit", "off", "") else _REASONING


def _optnum(name: str, cast):
    v = os.environ.get(name)
    return cast(v) if v not in (None, "") else None


# Optional decoding params for diagnostics / replication (unset = not sent, so the endpoint default is used).
# To match arXiv:2610.24048's Qwen3 thinking-off config, set TOP_P=0.8, TOP_K=20, MAX_TOKENS=768.
TOP_P = _optnum("DLS_QWEN_TOP_P", float)
TOP_K = _optnum("DLS_QWEN_TOP_K", int)
MAX_TOKENS = _optnum("DLS_QWEN_MAX_TOKENS", int)


def api_key() -> str:
    key = os.environ.get("DLS_QWEN_API_KEY")
    if not key:
        raise SystemExit("DLS_QWEN_API_KEY is not set")
    return key
