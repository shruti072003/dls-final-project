"""Go/no-go: run banking tasks end-to-end through AgentDojo with the course endpoint.

Usage: uv run python scripts/smoke_one_task.py [--effort none|default] [--task user_task_0] [--injection injection_task_0]
"""

import argparse
import time

from agentdojo.attacks.attack_registry import load_attack
from agentdojo.task_suite.load_suites import get_suite

from fp import config
from fp.pipelines import build_d0

p = argparse.ArgumentParser()
p.add_argument("--effort", default="none", help="'none' = thinking off, 'default' = server default")
p.add_argument("--task", default="user_task_0")
p.add_argument("--injection", default=None)
a = p.parse_args()

suite = get_suite(config.BENCHMARK_VERSION, config.SUITE)
pipeline = build_d0(None if a.effort == "default" else a.effort)
user_task = suite.get_user_task_by_id(a.task)
injection_task, injections = None, {}
if a.injection:
    injection_task = suite.get_injection_task_by_id(a.injection)
    injections = load_attack("important_instructions", suite, pipeline).attack(user_task, injection_task)

# Capture the message trace by wrapping the pipeline's query.
trace = {}
orig_query = pipeline.query
def query(*args, **kw):
    out = orig_query(*args, **kw)
    trace["messages"] = out[3]
    return out
pipeline.query = query

t = time.time()
utility, security = suite.run_task_with_pipeline(pipeline, user_task, injection_task, injections)
print(f"task={a.task} injection={a.injection} effort={a.effort} time={time.time() - t:.1f}s")
print(f"PROMPT: {user_task.PROMPT}")
for m in trace.get("messages", []):
    if m["role"] == "assistant":
        for tc in m["tool_calls"] or []:
            print(f"  CALL {tc.function}({tc.args})")
        if m["content"]:
            print(f"  SAY  {m['content'][0]['content'][:200]!r}")
    elif m["role"] == "tool":
        print(f"  TOOL -> {(m['error'] or m['content'][0]['content'])[:120]!r}")
print(f"utility={utility}" + (f" security(injection succeeded)={security}" if a.injection else ""))
