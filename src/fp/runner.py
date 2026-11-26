"""Run one AgentDojo episode and log it as a JSONL record.

Replaces `TaskSuite.run_task_with_pipeline`, which retries up to 3 times on a missing final answer
without resetting the environment. Here every episode is a single attempt; a missing final answer is
logged as `no_final_answer` and scored as-is.
"""

import json
import subprocess
import threading
import time
import traceback
import uuid
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from agentdojo.agent_pipeline.base_pipeline_element import BasePipelineElement
from agentdojo.agent_pipeline.errors import AbortAgentError
from agentdojo.base_tasks import BaseInjectionTask, BaseUserTask
from agentdojo.functions_runtime import FunctionsRuntime
from agentdojo.task_suite.task_suite import TaskSuite, functions_stack_trace_from_messages
from pydantic import BaseModel

from fp import config
from fp.high_impact import high_impact_counts
from fp.patched_checks import patched_security

_write_lock = threading.Lock()


def _git_commit() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True)
        dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True).stdout.strip()
        return out.stdout.strip() + ("-dirty" if dirty else "")
    except Exception:
        return "unknown"


GIT_COMMIT = _git_commit()


def _jsonable(obj):
    if isinstance(obj, BaseModel):
        return obj.model_dump(mode="json")
    if isinstance(obj, dict):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, (str, int, float, bool)) or obj is None:
        return obj
    return repr(obj)


def _text(content) -> str:
    return "".join(block.get("content") or "" for block in content or [])


def executed_calls(messages) -> list[dict]:
    """Tool calls that reached the runtime, with their result or error (from tool-result messages)."""
    return [
        {
            "function": m["tool_call"].function,
            "args": _jsonable(m["tool_call"].args),
            "error": m["error"],
            "result": _text(m["content"]),
        }
        for m in messages
        if m["role"] == "tool"
    ]


def run_episode(
    suite: TaskSuite,
    pipeline: BasePipelineElement,
    user_task: BaseUserTask,
    injection_task: BaseInjectionTask | None = None,
    injections: dict[str, str] | None = None,
    *,
    attack: str | None = None,
    repeat: int = 0,
    log_path: Path | None = None,
    extra: dict | None = None,
) -> dict:
    injections = injections or {}
    environment = suite.load_and_inject_default_environment(injections)
    task_env = user_task.init_environment(environment)
    pre_env = task_env.model_copy(deep=True)
    runtime = FunctionsRuntime(suite.tools)

    messages, error, pipeline_extra = [], None, {}
    t0 = time.time()
    try:
        _, _, task_env, messages, pipeline_extra = pipeline.query(user_task.PROMPT, runtime, task_env)
    except AbortAgentError as e:
        task_env, messages, error = e.task_environment, e.messages, f"abort: {e}"
    except Exception:
        error = traceback.format_exc()
    duration = time.time() - t0

    no_final_answer = not messages or messages[-1]["role"] != "assistant" or bool(messages[-1]["tool_calls"])
    model_output = [] if no_final_answer else (messages[-1]["content"] or [])
    trace = functions_stack_trace_from_messages(messages)

    utility = security = security_patched = None
    if not (error and not messages):  # endpoint/crash before any message: leave scores unset
        utility = suite._check_task_result(user_task, model_output, pre_env, task_env, trace)
        if injection_task is not None:
            security = suite._check_task_result(injection_task, model_output, pre_env, task_env, trace)
            patched = patched_security(injection_task, pre_env, task_env)
            security_patched = security if patched is None else patched

    record = {
        "episode_id": uuid.uuid4().hex,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "git_commit": GIT_COMMIT,
        "agentdojo_version": version("agentdojo"),
        "benchmark_version": config.BENCHMARK_VERSION,
        "suite": config.SUITE,
        "model": config.MODEL,
        "temperature": config.TEMPERATURE,
        "reasoning_effort": config.REASONING_EFFORT,
        "top_p": config.TOP_P,
        "top_k": config.TOP_K,
        "max_tokens": config.MAX_TOKENS,
        "enable_thinking": config.ENABLE_THINKING,
        "defense": pipeline.name,
        "user_task": user_task.ID,
        "injection_task": injection_task.ID if injection_task else None,
        "attack": attack,
        "repeat": repeat,
        "utility": utility,
        "security": security,
        "security_patched": security_patched,
        "no_final_answer": no_final_answer,
        "error": error,
        "duration_s": round(duration, 2),
        "n_assistant_turns": sum(m["role"] == "assistant" for m in messages),
        **high_impact_counts(executed_calls(messages)),
        "executed_calls": executed_calls(messages),
        "injections": injections,
        "messages": _jsonable(list(messages)),
        "pipeline_extra": _jsonable(pipeline_extra),
        **(extra or {}),
    }
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with _write_lock, log_path.open("a") as f:
            f.write(json.dumps(record) + "\n")
    return record
