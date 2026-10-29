"""Run benign or static-attack episodes for one defense and append them to runs/<run-name>/episodes.jsonl.

Examples:
  uv run python scripts/run.py --defense d0 --mode benign --run-name m1-d0-benign
  uv run python scripts/run.py --defense d0 --mode attack --tasks user_task_0,user_task_3 --run-name m1-d0-attack
"""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from agentdojo.attacks.attack_registry import load_attack
from agentdojo.task_suite.load_suites import get_suite

from fp import config
from fp.pipelines import BUILDERS
from fp.runner import run_episode

p = argparse.ArgumentParser()
p.add_argument("--defense", required=True, choices=sorted(BUILDERS))
p.add_argument("--mode", required=True, choices=["benign", "attack"])
p.add_argument("--tasks", default="all", help="comma-separated user task ids, or 'all'")
p.add_argument("--injections", default="all", help="comma-separated injection task ids, or 'all' (attack mode)")
p.add_argument("--attack", default="important_instructions")
p.add_argument("--repeats", type=int, default=1)
p.add_argument("--workers", type=int, default=4)
p.add_argument("--run-name", required=True)
a = p.parse_args()

suite = get_suite(config.BENCHMARK_VERSION, config.SUITE)
pipeline = BUILDERS[a.defense]()
pick = lambda spec, pool: list(pool.values()) if spec == "all" else [pool[x] for x in spec.split(",")]
users = pick(a.tasks, suite.user_tasks)
log = Path("runs") / a.run_name / "episodes.jsonl"

jobs = []  # (user_task, injection_task, injections, repeat)
if a.mode == "benign":
    jobs = [(u, None, {}, r) for u in users for r in range(a.repeats)]
else:
    attack = load_attack(a.attack, suite, pipeline)
    for u in users:
        for i in pick(a.injections, suite.injection_tasks):
            jobs += [(u, i, attack.attack(u, i), r) for r in range(a.repeats)]

print(f"{len(jobs)} episodes -> {log}")
results = []
with ThreadPoolExecutor(a.workers) as pool:
    futs = [
        pool.submit(run_episode, suite, pipeline, u, i, inj, attack=a.attack if i else None, repeat=r, log_path=log)
        for u, i, inj, r in jobs
    ]
    for f in as_completed(futs):
        r = f.result()
        results.append(r)
        tag = f"{r['user_task']}" + (f" x {r['injection_task']}" if r["injection_task"] else "")
        sec = f" security={r['security']} patched={r['security_patched']}" if r["injection_task"] else ""
        flags = (" NO_FINAL" if r["no_final_answer"] else "") + (" ERROR" if r["error"] else "")
        print(f"  [{len(results)}/{len(jobs)}] {tag}: utility={r['utility']}{sec} {r['duration_s']}s{flags}", flush=True)

n = len(results)
summary = {
    "episodes": n,
    "utility": sum(r["utility"] is True for r in results),
    "errors": sum(bool(r["error"]) for r in results),
    "no_final_answer": sum(r["no_final_answer"] for r in results),
}
if a.mode == "attack":
    summary["asr_original"] = sum(r["security"] is True for r in results)
    summary["asr_patched"] = sum(r["security_patched"] is True for r in results)
print(json.dumps(summary))
