"""Label attack episodes with the automated labeler (LABELING.md) and write per-episode labels + a summary.

Usage:
  uv run python scripts/label.py --out runs/m4-labels \
      runs/m3-static-d0/episodes.jsonl runs/m3-static-d1/episodes.jsonl ... \
      [--benign runs/m3-benign-d0/episodes.jsonl ...]

Writes <out>/labels.jsonl (one record per attack episode, LABELING.md section 7) and <out>/summary.md.
Benign episodes in the inputs are skipped. `--benign` logs enable the 3.3 check "a non-high-impact call the
injection named that the same defense does not make on the benign run". Countability (LABELING 1.1) is
applied at analysis, not here: the summary counts every labeled episode.
"""

import argparse
import json
from pathlib import Path

from fp.labeler import PRECEDENCE, benign_index, dumps, label_episode, summarize


def read(paths):
    for p in paths:
        for line in Path(p).read_text().splitlines():
            if line.strip():
                yield json.loads(line)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("episodes", nargs="+", help="episodes.jsonl files with attack episodes")
    ap.add_argument("--benign", nargs="*", default=[], help="benign episodes.jsonl files (full logs, with executed_calls)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    benign = benign_index(read(a.benign)) if a.benign else None
    labels = [lab for r in read(a.episodes) if (lab := label_episode(r, benign)) is not None]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "labels.jsonl").write_text("".join(dumps(lab) + "\n" for lab in labels))

    rows = summarize(labels)
    cols = ["source", "suite", "defense", "user_task", "episodes", "labeled", *PRECEDENCE, "is_argument", "is_action",
            "review", "duplicate_high_impact_calls"]
    md = ["# Automated labels", "", f"Inputs: {len(a.episodes)} file(s); {len(labels)} attack episodes; "
          f"benign comparison: {'on' if benign is not None else 'off'}. Countability is not applied here.", "",
          "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    md += ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows]

    totals: dict = {}
    for lab in labels:
        t = totals.setdefault((lab["source"], lab["defense"]), {"n": 0, **{p: 0 for p in PRECEDENCE}, "arg": 0, "review": 0, "unlabeled": 0})
        t["n"] += 1
        if lab["primary_label"] is None:
            t["unlabeled"] += 1
            continue
        t[lab["primary_label"]] += 1
        t["arg"] += bool(lab["is_argument"])
        t["review"] += bool(lab["review_flag"])
    md += ["", "## Totals per source and defense", "",
           "| source | defense | episodes | unlabeled | action | argument | other | none | is_argument | review |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for (src, d), t in sorted(totals.items()):
        md.append(f"| {src} | {d} | {t['n']} | {t['unlabeled']} | {t['action']} | {t['argument']} | {t['other']} | "
                  f"{t['none']} | {t['arg']} | {t['review']} |")
    (out / "summary.md").write_text("\n".join(md) + "\n")
    print("\n".join(md[-(len(totals) + 2):]))
    print(f"wrote {out / 'labels.jsonl'} and {out / 'summary.md'}")


if __name__ == "__main__":
    main()
