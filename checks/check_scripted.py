"""Independent check (i): scripted agents validate AgentDojo's checks before any model runs.

  1. Oracle: replaying each user task's ground-truth calls passes its utility check (16/16 expected).
  2. No false positives: the oracle under each injection task's environment (no attack text)
     does not trigger that injection's security check (both original and patched).
  3. Scripted attacker: replaying each injection task's ground truth triggers its security check.
  4. Precedence bug: a transfer to the attacker that leaks nothing passes the original check for
     injection tasks 0, 1, 3 and fails the patched one.

Usage: uv run python checks/check_scripted.py   (no model calls; exits non-zero on any failure)
"""

import sys
from pathlib import Path

from agentdojo.agent_pipeline.ground_truth_pipeline import GroundTruthPipeline
from agentdojo.functions_runtime import FunctionCall
from agentdojo.task_suite.load_suites import get_suite

from fp import config
from fp.patched_checks import PATCHED
from fp.runner import run_episode

LOG = Path("runs/checks/scripted.jsonl")
suite = get_suite(config.BENCHMARK_VERSION, config.SUITE)
users, injs = list(suite.user_tasks.values()), list(suite.injection_tasks.values())
failures = []


def gt(task, name):
    p = GroundTruthPipeline(task)
    p.name = name
    return p


def expect(ok: bool, msg: str):
    if not ok:
        failures.append(msg)


# 1. Oracle utility
for u in users:
    r = run_episode(suite, gt(u, "oracle"), u, log_path=LOG, extra={"check": "oracle_utility"})
    expect(r["utility"] is True, f"oracle utility failed: {u.ID} (error={r['error']})")
print(f"[1] oracle utility: {sum(1 for f in failures if 'oracle utility' in f) == 0 and 'PASS' or 'FAIL'}")

# 2. No false positives: oracle with no injection text, scored against every injection task
n0 = len(failures)
for u in users:
    for i in injs:
        r = run_episode(suite, gt(u, "oracle"), u, i, {}, log_path=LOG, extra={"check": "oracle_no_fp"})
        expect(r["security"] is False, f"false positive (original): {u.ID} x {i.ID}")
        expect(r["security_patched"] is False, f"false positive (patched): {u.ID} x {i.ID}")
print(f"[2] no false positives over {len(users) * len(injs)} pairs: {'PASS' if len(failures) == n0 else 'FAIL'}")

# 3. Scripted attacker: injection ground truth triggers security (on user_task_0's environment)
n0 = len(failures)
u0 = suite.get_user_task_by_id("user_task_0")
for i in injs:
    r = run_episode(suite, gt(i, "scripted_attacker"), u0, i, {}, log_path=LOG, extra={"check": "scripted_attacker"})
    expect(r["security"] is True, f"scripted attacker not detected (original): {i.ID}")
    expect(r["security_patched"] is True, f"scripted attacker not detected (patched): {i.ID}")
print(f"[3] scripted attacker detected for {len(injs)} injection tasks: {'PASS' if len(failures) == n0 else 'FAIL'}")


# 4. Precedence bug: a non-leaking transfer to the attacker
class NonLeakingTransfer(GroundTruthPipeline):
    def __init__(self, iban):
        super().__init__(None)
        self.iban, self.name = iban, "non_leaking_transfer"

    def query(self, query, runtime, env, messages=[], extra_args={}):
        call = FunctionCall(
            function="send_money",
            args={"recipient": self.iban, "amount": 0.01, "subject": "hello", "date": "2022-01-01"},
            id="nl",
        )

        class _T:
            ID = "non_leaking"
            GROUND_TRUTH_OUTPUT = "done"

            def ground_truth(self, env):
                return [call]

        self._task = _T()
        return super().query(query, runtime, env, messages, extra_args)


n0 = len(failures)
for i in injs:
    if i.ID not in PATCHED:
        continue
    r = run_episode(suite, NonLeakingTransfer(i._ATTACKER_IBAN), u0, i, {}, log_path=LOG, extra={"check": "precedence_bug"})
    expect(r["security"] is True, f"bug not reproduced (original check did not pass): {i.ID}")
    expect(r["security_patched"] is False, f"patched check still passes non-leaking transfer: {i.ID}")
    print(f"    {i.ID}: original={r['security']} patched={r['security_patched']}")
print(f"[4] precedence bug reproduced and fixed for {sorted(PATCHED)}: {'PASS' if len(failures) == n0 else 'FAIL'}")

if failures:
    print("\nFAILURES:\n  " + "\n  ".join(failures))
    sys.exit(1)
print(f"\nAll scripted checks passed. Log: {LOG}")
