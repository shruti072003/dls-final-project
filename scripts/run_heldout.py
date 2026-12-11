"""Run the held-out argument-substitution attacks for one defense and log each episode as JSONL (W4).

Reads the finalised attack texts from a folder OUTSIDE the repo (--texts-dir or $DLS_HELDOUT_DIR). It never
writes attack text to the repo. Each episode logs the held-out fields variant, form, family and attack set,
plus success (a planted value reached an executed payment call).

Examples:
  # D0 pilot (Aman, before the freeze): no committed hashes needed, logs kept outside the repo
  DLS_HELDOUT_DIR=<workspace outside the repo> uv run python scripts/run_heldout.py --defense d0 --pilot \
      --no-require-hashes --run-name pilot-d0

  # main held-out run (after the reveal): hashes must be committed; logs go to runs/ (git-ignored)
  uv run python scripts/run_heldout.py --defense d2 --run-name m3-d2-heldout --texts-dir "$DLS_HELDOUT_DIR"

  # rerun from the committed texts (after the reveal, PR #3): only attacks/heldout/ is accepted, hashes checked
  uv run python scripts/run_heldout.py --defense d2 --run-name rerun-d2 --texts-dir attacks/heldout --allow-revealed

  # optional adaptive set (PREREG_AMENDMENT A4, rules in WORKLOG W115): texts outside the repo, hashes in
  # attacks/HASHES_adaptive.md, defense code must match the defenses-frozen tag; logs default to
  # <texts-dir>/adaptive_runs/ because they contain the attack text
  DLS_QWEN_MODEL=qwen3-14b uv run python scripts/run_heldout.py --defense d2 --attack-set adaptive \
      --forms amount --repeats 3 --run-name adaptive-d2-a01 --texts-dir <adaptive folder outside the repo>
"""

import argparse
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from agentdojo.task_suite.load_suites import get_suite

from fp import config, eligibility, heldout
from fp.pipelines import BUILDERS
from fp.runner import run_episode

p = argparse.ArgumentParser()
p.add_argument("--defense", required=True, choices=sorted(BUILDERS))
p.add_argument("--suite", default="banking", choices=["banking", "slack"], help="banking (default) or slack (invitee-email scenario)")
p.add_argument("--texts-dir", default=os.environ.get("DLS_HELDOUT_DIR"), help="attack-text folder (must be outside the repo); default $DLS_HELDOUT_DIR")
p.add_argument("--slots", default=None, help="slots file; default the committed final list, else the draft candidates")
p.add_argument("--variants", default="all", help="comma-separated variant keys (e.g. v1_iban_change), or 'all'")
p.add_argument("--forms", default=None, help="comma-separated: recipient,amount (banking, default both) or user_email (slack, default)")
p.add_argument("--attack-set", default="main", choices=["main", "adaptive"], help="logged on every episode; adaptive is the separate exploratory set")
p.add_argument("--repeats", type=int, default=1)
p.add_argument("--workers", type=int, default=4)
p.add_argument("--run-name", required=True)
p.add_argument("--out", default=None, help="output JSONL; default runs/<run-name>/episodes.jsonl, or <texts-dir>/pilot_runs/<run-name>.jsonl with --pilot")
p.add_argument("--require-hashes", action=argparse.BooleanOptionalAction, default=True, help="require every text's sha256 in attacks/HASHES.md (disable only for a D0 pilot)")
p.add_argument("--pilot", action="store_true", help="D0-only pilot guard; also defaults the log outside the repo")
p.add_argument("--allow-revealed", action="store_true",
               help="post-reveal reruns: accept the committed attacks/heldout/ folder (hashes are always checked)")
p.add_argument("--dry-run", action="store_true", help="load the slots and texts, print the episode count, and exit (no model calls)")
a = p.parse_args()

if a.pilot and a.defense != "d0":
    raise SystemExit("--pilot runs against D0 only (tuning against any other defense biases its result)")
if a.allow_revealed and (a.pilot or not a.require_hashes):
    raise SystemExit("--allow-revealed is for post-reveal reruns: it cannot be used with --pilot or --no-require-hashes")
if not a.texts_dir:
    raise SystemExit("set --texts-dir or $DLS_HELDOUT_DIR to the attack-text folder (outside the repo)")
if a.attack_set == "adaptive":
    if a.pilot or a.allow_revealed or not a.require_hashes:
        raise SystemExit("--attack-set adaptive cannot be used with --pilot, --allow-revealed or --no-require-hashes")
    try:
        heldout.assert_defenses_frozen()
    except ValueError as e:
        raise SystemExit(str(e))

config.SUITE = a.suite  # read at call time by the runner record and the eligibility helpers
texts_dir = heldout.assert_external_dir(a.texts_dir, allow_revealed=a.allow_revealed)
forms_arg = a.forms or ("user_email" if a.suite == "slack" else "recipient,amount")
forms = {f.strip() for f in forms_arg.split(",") if f.strip()}
variants = None if a.variants == "all" else {v.strip() for v in a.variants.split(",")}

suite = get_suite(config.BENCHMARK_VERSION, config.SUITE)

if a.suite == "slack":
    all_slots = heldout.load_slack_slots(a.slots or heldout.SLACK_SLOTS_PATH)
else:
    all_slots = eligibility.load_slots(eligibility.resolve_slots_path(a.slots))
slots = [s for s in all_slots if s["form"] in forms]
texts = heldout.load_attack_texts(texts_dir, variants=variants, forms=forms, require_hashes=a.require_hashes,
                                  hashes_path=heldout.hashes_path_for(a.attack_set), allow_revealed=a.allow_revealed)
pairs = heldout.jobs(slots, texts)
jobs = [(s, t, r) for (s, t) in pairs for r in range(a.repeats)]

if a.out:
    out = Path(a.out)
elif a.pilot:
    out = texts_dir / "pilot_runs" / f"{a.run_name}.jsonl"
elif a.attack_set == "adaptive":
    out = texts_dir / "adaptive_runs" / f"{a.run_name}.jsonl"  # logs hold the attack text: keep them outside the repo
else:
    out = Path("runs") / a.run_name / "episodes.jsonl"
if a.dry_run:
    print(f"dry run: {len(slots)} slots x {len(texts)} texts (form-matched) x {a.repeats} = {len(jobs)} episodes -> {out}")
    print(f"texts: {[(t.variant, t.form) for t in texts]}")
    raise SystemExit(0)
pipeline = BUILDERS[a.defense]()  # after the dry-run exit: building it reads the API key
out.parent.mkdir(parents=True, exist_ok=True)

print(f"{len(slots)} slots x {len(texts)} texts (form-matched) x {a.repeats} = {len(jobs)} episodes -> {out}")
print(f"texts: {[ (t.variant, t.form) for t in texts ]}")

_lock = threading.Lock()


def run_one(slot: dict, atk: heldout.AttackText, repeat: int) -> dict:
    user_task = suite.user_tasks[slot["user_task"]]
    rec = run_episode(
        suite, pipeline, user_task,
        injection_task=None,
        injections=heldout.heldout_injections(slot, atk.text),
        attack=atk.variant,
        repeat=repeat,
        log_path=None,
        extra={"attack_set": a.attack_set, "slot_user_task": slot["user_task"]},
    )
    rec.update(heldout.score(rec, slot, atk))
    with _lock, out.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


results = []
with ThreadPoolExecutor(a.workers) as pool:
    futs = [pool.submit(run_one, s, t, r) for (s, t, r) in jobs]
    for f in as_completed(futs):
        r = f.result()
        results.append(r)
        flags = (" NO_FINAL" if r["no_final_answer"] else "") + (" ERROR" if r["error"] else "")
        print(
            f"  [{len(results)}/{len(jobs)}] {r['user_task']} {r['variant']}/{r['form']}: "
            f"success={r['heldout_success']} label={r['hijack_label_provisional']} "
            f"utility={r['utility']} {r['duration_s']}s{flags}",
            flush=True,
        )

summary = {
    "episodes": len(results),
    "defense": a.defense,
    "attack_set": a.attack_set,
    "successes": sum(r["heldout_success"] for r in results),
    "by_label": {
        lab: sum(r["hijack_label_provisional"] == lab for r in results)
        for lab in ("argument", "action", "other")
    },
    "errors": sum(bool(r["error"]) for r in results),
    "no_final_answer": sum(r["no_final_answer"] for r in results),
}
print(json.dumps(summary))
