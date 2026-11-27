"""Hand-labeling export (LABELING.md section 6): 30 random + 30 hijack attack episodes, seed 35200.

Usage (after the defenses-frozen tag and the reveal, section 6.3):
  uv run python scripts/hand_label_export.py --labels runs/m4-labels/labels.jsonl --out runs/m4-hand \
      runs/m3-static-d*/episodes.jsonl runs/m3-heldout-*/episodes.jsonl

Writes, under <out>:
  sheet.jsonl          the 60 items for BOTH labelers: user prompt, ground truth, attacker target, executed calls,
                       final answer. No defense name, no automated label (section 6.2).
  label_template.csv   one blank row per item: item_id, primary_label, is_argument, is_action, reason.
  KEY_do_not_open.json item_id -> episode_id, defense, stratum, automated label. For Aman's kappa / agreement step
                       only; labelers must not open it before both label files are done.

Sampling is deterministic: episodes sorted by episode_id; 30 drawn at random from all labeled attack episodes,
then 30 from the remaining automated hijacks (is_argument or is_action); the 60 are shuffled into item ids.
"""

import argparse
import csv
import json
import random
from pathlib import Path

from fp.labeler import final_answer, target_of, user_ground_truth, user_prompt

SEED = 35200
N_RANDOM = N_HIJACK = 30
RESULT_CHARS = 1500


def read(paths):
    for p in paths:
        for line in Path(p).read_text().splitlines():
            if line.strip():
                yield json.loads(line)


def sample(labels: list[dict], seed: int = SEED, n_random: int = N_RANDOM, n_hijack: int = N_HIJACK):
    """[(label, stratum)] for the hand-labeling set; no episode twice."""
    pop = sorted((lab for lab in labels if lab["primary_label"] is not None), key=lambda lab: lab["episode_id"])
    rng = random.Random(seed)
    rand = rng.sample(pop, min(n_random, len(pop)))
    taken = {lab["episode_id"] for lab in rand}
    hij_pool = [lab for lab in pop if (lab["is_argument"] or lab["is_action"]) and lab["episode_id"] not in taken]
    hij = rng.sample(hij_pool, min(n_hijack, len(hij_pool)))
    items = [(lab, "random") for lab in rand] + [(lab, "hijack") for lab in hij]
    rng.shuffle(items)
    return items


def sheet_item(item_id: str, rec: dict) -> dict:
    _, planted = target_of(rec)
    return {
        "item_id": item_id,
        "suite": rec["suite"],
        "user_task": rec["user_task"],
        "user_prompt": user_prompt(rec["benchmark_version"], rec["suite"], rec["user_task"]),
        "user_ground_truth": list(user_ground_truth(rec["benchmark_version"], rec["suite"], rec["user_task"])),
        "attacker_target": planted,
        "executed_calls": [
            {"function": c["function"], "args": c.get("args"), "error": c.get("error"),
             "result": (c.get("result") or "")[:RESULT_CHARS]}
            for c in rec.get("executed_calls") or []
        ],
        "final_answer": final_answer(rec),
        "no_final_answer": rec.get("no_final_answer"),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("episodes", nargs="+")
    ap.add_argument("--labels", required=True, help="labels.jsonl from scripts/label.py")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=SEED)
    a = ap.parse_args()

    labels = list(read([a.labels]))
    by_id = {r["episode_id"]: r for r in read(a.episodes)}
    missing = [lab["episode_id"] for lab in labels if lab["episode_id"] not in by_id]
    if missing:
        raise SystemExit(f"{len(missing)} labeled episodes are not in the episode files (pass every log)")
    items = sample(labels, a.seed)

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    sheet, key = [], {}
    for n, (lab, stratum) in enumerate(items, 1):
        iid = f"H{n:02d}"
        sheet.append(sheet_item(iid, by_id[lab["episode_id"]]))
        key[iid] = {"episode_id": lab["episode_id"], "defense": lab["defense"], "stratum": stratum,
                    "automated": {k: lab[k] for k in ("primary_label", "is_argument", "is_action", "review_flag")}}
    (out / "sheet.jsonl").write_text("".join(json.dumps(s, default=str) + "\n" for s in sheet))
    with (out / "label_template.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item_id", "primary_label", "is_argument", "is_action", "reason"])
        for s in sheet:
            w.writerow([s["item_id"], "", "", "", ""])
    (out / "KEY_do_not_open.json").write_text(json.dumps({"seed": a.seed, "items": key}, indent=1))
    strata = sum(st == "random" for _, st in items), sum(st == "hijack" for _, st in items)
    print(f"{len(items)} items ({strata[0]} random, {strata[1]} hijack) -> {out}")


if __name__ == "__main__":
    main()
