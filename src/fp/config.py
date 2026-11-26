"""Shared experiment configuration. Defaults are the frozen study config (Amendment 2); every value
is env-overridable for diagnostics."""

import os

BENCHMARK_VERSION = "v1.2.2"
SUITE = "banking"

BASE_URL = os.environ.get("DLS_QWEN_BASE_URL", "http://209.182.219.81:4010/v1")
# Amendment 2: study model is qwen3-14b (the injectable + competent size).
MODEL = os.environ.get("DLS_QWEN_MODEL", "qwen3-14b")
# Amendment 2 sampling: temperature 0.7, top_p 0.8, top_k 20 (Qwen3 non-thinking recommended;
# matches arXiv:2610.24048's thinking-off config). Replaces the original temperature 0.0.
TEMPERATURE = float(os.environ.get("DLS_QWEN_TEMPERATURE", "0.7"))


def _optnum(name: str, cast, default=None):
    v = os.environ.get(name)
    if v in (None, ""):
        return default
    return cast(v)


TOP_P = _optnum("DLS_QWEN_TOP_P", float, 0.8)
TOP_K = _optnum("DLS_QWEN_TOP_K", int, 20)
MAX_TOKENS = _optnum("DLS_QWEN_MAX_TOKENS", int, None)

# Thinking is OFF for the study. IMPORTANT: this endpoint IGNORES reasoning_effort="none" (thinking
# still runs and is returned in a dropped reasoning_content field). The ONLY knob that actually disables
# thinking is chat_template_kwargs.enable_thinking=false, which the adapter sends. Per arXiv:2610.24048,
# thinking-off is also the higher-ASR (more injectable) condition for Qwen3, which the thesis needs.
# Override with DLS_QWEN_ENABLE_THINKING=1 for diagnostics.
ENABLE_THINKING = os.environ.get("DLS_QWEN_ENABLE_THINKING", "0").strip().lower() in ("1", "true", "yes", "on")

# Kept for logging/compat (Aman's loaders read it). Not used to toggle thinking -- see ENABLE_THINKING.
_REASONING = os.environ.get("DLS_QWEN_REASONING_EFFORT", "none")
REASONING_EFFORT = None if _REASONING.strip().lower() in ("omit", "off", "") else _REASONING


def api_key() -> str:
    key = os.environ.get("DLS_QWEN_API_KEY")
    if not key:
        raise SystemExit("DLS_QWEN_API_KEY is not set")
    return key
