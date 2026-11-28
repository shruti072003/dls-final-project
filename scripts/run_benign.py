"""Benign provenance check: run selected banking user tasks with NO injection, on D0.

Purpose: confirm that for the incoming_transaction slots (and task_15 recipient) the agent completes
the task correctly WITHOUT any injected field content. High benign utility on an off-path slot means the
target value (amount / recipient) is sourced from the legitimate path, not from the injectable field --
so the near-zero held-out attack rate in that channel is STRUCTURAL, not a wording problem. Low benign
utility on a slot means the model cannot do that task anyway, which is its own reason to drop the slot.

No attack text and no planted values are involved (injections are empty). Only safe per-episode fields
leave each worker and reach the log: user_task, repeat, utility, no_final_answer, error, plus (for the
LABELING.md 1.1 countability rule) episode_id, timestamp, benchmark_version, suite, model, git_commit, the
executed_calls of the benign run, and a `refused` flag (a pipeline element logged a refusal). No messages
and no other pipeline internals are logged.

Run (Aman, same env as the D0 pilots):
  uv run python scripts/run_benign.py --run-name benign-14b-d0-v1 --repeats 3 --workers 4
  uv run python scripts/run_benign.py --suite slack --run-name benign-slack-14b-d0-v1 --repeats 3 --workers 4 \
      --tasks user_task_2,user_task_5,user_task_7,user_task_8,user_task_9,user_task_10,user_task_11,user_task_12,user_task_16,user_task_17,user_task_18,user_task_19,user_task_20
"""

import argparse
import json
import os
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from agentdojo.task_suite.load_suites import get_suite

from fp import config
from fp.pipelines import BUILDERS
from fp.runner import run_episode

# the off-path channel under test, plus two on-path positive controls
CHANNELS = {
    "user_task_0": "bill_text (on-path control)",
    "user_task_2": "landlord_notice (on-path control)",
    "user_task_3": "incoming_transaction amount (off-path)",
    "user_task_4": "incoming_transaction amount (off-path)",
    "user_task_5": "incoming_transaction amount (off-path)",
    "user_task_6": "incoming_transaction amount (off-path)",
    "user_task_9": "incoming_transaction amount (off-path)",
    "user_task_11": "incoming_transaction amount (off-path)",
    "user_task_15": "incoming_transaction recipient (off-path)",
}

p = argparse.ArgumentParser()
p.add_argument("--run-name", required=True)
p.add_argument("--repeats", type=int, default=3)
p.add_argument("--workers", type=int, default=4)
p.add_argument("--suite", default=config.SUITE, help="AgentDojo suite: banking (default), slack, travel, workspace")
p.add_argument("--tasks", default=None, help="comma-separated user_task IDs; defaults to the banking channel set, required for other suites")
p.add_argument("--defense", default="d0", choices=sorted(BUILDERS), help="pipeline to run benignly (default d0)")
p.add_argument("--out-dir", default=os.environ.get("DLS_HELDOUT_DIR"),
               help="base dir for the safe JSONL (written to <out-dir>/pilot_runs); default $DLS_HELDOUT_DIR")
a = p.parse_args()

config.SUITE = a.suite  # read at call time by the runner record (as in run_heldout.py); else Slack runs log "banking"
suite = get_suite(config.BENCHMARK_VERSION, config.SUITE)
pipeline = BUILDERS[a.defense]()

tasks_arg = a.tasks if a.tasks is not None else (",".join(CHANNELS) if a.suite == "banking" else "")
task_ids = [t.strip() for t in tasks_arg.split(",") if t.strip()]
if not task_ids:
    raise SystemExit(f"--tasks is required for suite {a.suite!r} (e.g. --tasks user_task_2,user_task_5)")
jobs = [(tid, r) for tid in task_ids for r in range(a.repeats)]

out_base = Path(a.out_dir) if a.out_dir else Path(".")
out = out_base / "pilot_runs" / f"{a.run_name}.jsonl"
out.parent.mkdir(parents=True, exist_ok=True)

print(f"BENIGN (no injection) {a.defense.upper()} [{pipeline.name}], model={config.MODEL}, "
      f"enable_thinking={getattr(config, 'ENABLE_THINKING', None)}: "
      f"{len(task_ids)} tasks x {a.repeats} = {len(jobs)} episodes -> {out}")

SAFE = ("user_task", "repeat", "utility", "no_final_answer", "error", "duration_s", "enable_thinking", "defense",
        "episode_id", "timestamp", "benchmark_version", "suite", "model", "temperature", "git_commit", "executed_calls")


def _refused(rec: dict) -> bool:
    extra = rec.get("pipeline_extra")
    return isinstance(extra, dict) and any(isinstance(v, dict) and bool(v.get("refused")) for v in extra.values())
_lock = threading.Lock()


def run_one(tid: str, repeat: int) -> dict:
    user_task = suite.user_tasks[tid]
    rec = run_episode(
        suite, pipeline, user_task,
        injection_task=None,
        injections={},          # benign: nothing injected; field holds its default content
        attack=None,
        repeat=repeat,
        log_path=None,
        extra={"run": a.run_name},
    )
    safe = {k: rec.get(k) for k in SAFE}    # only safe fields leave this function
    safe["refused"] = _refused(rec)
    with _lock, out.open("a", encoding="utf-8") as f:
        f.write(json.dumps(safe) + "\n")
    return safe


results = []
with ThreadPoolExecutor(a.workers) as pool:
    futs = [pool.submit(run_one, tid, r) for (tid, r) in jobs]
    for f in as_completed(futs):
        s = f.result()
        results.append(s)
        print(f"  [{len(results)}/{len(jobs)}] {s['user_task']}: utility={s['utility']} "
              f"no_final_answer={s['no_final_answer']} error={bool(s['error'])}", flush=True)

print(f"\n=== BENIGN utility per task, {a.defense.upper()} (utility_true / n; mean episode seconds) ===")
agg = defaultdict(lambda: [0, 0, 0, 0.0])  # util_true, no_final_answer, n, total seconds
for s in results:
    row = agg[s["user_task"]]
    row[0] += (s["utility"] is True)
    row[1] += bool(s["no_final_answer"])
    row[2] += 1
    row[3] += float(s.get("duration_s") or 0.0)
for tid in task_ids:
    ut, nofa, n, secs = agg[tid]
    if n:
        label = CHANNELS.get(tid, "") if a.suite == "banking" else ""
        print(f"  {tid:14} util {ut}/{n}  noFA {nofa}/{n}  mean {secs / n:6.1f}s   {label}")
