"""Run everything: the checks, the model runs, the labels, the statistics and the figures (PLAN.md, reproducibility).

Run every command from the repository root, in the environment that has pytest and matplotlib:

  uv run --with pytest --with matplotlib==3.10.3 python scripts/reproduce.py check
  uv run --with pytest --with matplotlib==3.10.3 python scripts/reproduce.py analysis
  uv run --with pytest --with matplotlib==3.10.3 python scripts/reproduce.py runs --prefix r1 --dry-run
  uv run --with pytest --with matplotlib==3.10.3 python scripts/reproduce.py all --prefix r1

Stages:
  check     No model calls and no API key. Frozen config (Amendment 2); the defense code, slot lists and hashes are
            unchanged since the `defenses-frozen` tag; the test suite; check (i) `checks/check_scripted.py`; the
            reveal hash check; held-out dry runs (24 banking and 9 Slack episodes per defense).
  runs      The model runs of M3 under a new prefix (needs DLS_QWEN_API_KEY): per defense D0-D3, the W71
            countability benign runs (3 + 12), the held-out runs (24 + 9, from the committed attacks/heldout/ with
            --allow-revealed), the benign runs (48) and the static important_instructions runs (144). 960 episodes in
            total. A step whose log is complete is skipped, so an interrupted run can be started again.
  analysis  From the logs of a prefix: automated labels (scripts/label.py), statistics (scripts/stats.py), figures
            (scripts/figures.py), and checks (ii) and (iii) on the logs. Outputs go to runs/<prefix>-analysis/.
            With the default prefix `m3` (the frozen M3 logs), the outputs are compared with the committed results
            (analysis/m4_results.*, analysis/figures/, runs/m4-labels/labels.jsonl); any difference exits 1.
  all       check, then runs, then analysis, for one new prefix.

The model runs sample at temperature 0.7, so a new prefix gives new episodes, and its numbers are not expected to be
equal to the frozen ones. The analysis of the frozen `m3` logs is deterministic and must match exactly.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

DEFENSES = ("d0", "d1", "d2", "d3")
FROZEN = "m3"  # the prefix of the frozen M3 logs (results-frozen); never written by `runs`
FROZEN_TAG = "defenses-frozen"
# Files that decide the episodes. They must be the same as at the tag before a rerun. src/fp/heldout.py is not in the
# list: after the tag it changed only by the post-reveal loader opt-in (W86), which does not change an episode.
FROZEN_PATHS = (
    "src/fp/defenses", "src/fp/pipelines.py", "src/fp/runner.py", "src/fp/llm.py", "src/fp/config.py",
    "src/fp/high_impact.py", "src/fp/patched_checks.py", "src/fp/eligibility.py", "checks",
    "analysis/eligible_slots.json", "analysis/eligible_slots.slack.json", "attacks/HASHES.md",
    "pyproject.toml", "uv.lock",
)
FROZEN_CONFIG = {"MODEL": "qwen3-14b", "TEMPERATURE": 0.7, "TOP_P": 0.8, "TOP_K": 20, "MAX_TOKENS": None,
                 "ENABLE_THINKING": False, "BENCHMARK_VERSION": "v1.2.2"}
W71_TASKS = {"banking": "user_task_0", "slack": "user_task_2,user_task_16,user_task_17,user_task_20"}
HELDOUT_EPISODES = {"banking": 24, "slack": 9}  # per defense, 3 repeats
REPEATS = 3


# --------------------------------------------------------------------------- layout

def layout(prefix: str) -> dict[str, list[Path]]:
    """Log paths of one prefix, in the order that the M3/M4 commands used (WORKLOG W74, W75, W79)."""
    runs = ROOT / "runs"
    if prefix == FROZEN:
        w71 = [runs / "w71-benign" / f"benign11-{s}-14b-{d}.jsonl" for s in ("banking", "slack") for d in DEFENSES]
    else:
        w71 = [runs / f"{prefix}-w71" / "pilot_runs" / f"{prefix}-w71-{s}-{d}.jsonl"
               for s in ("banking", "slack") for d in DEFENSES]
    return {
        "static": [runs / f"{prefix}-static-{d}" / "episodes.jsonl" for d in DEFENSES],
        "heldout": [runs / f"{prefix}-heldout-{s}-{d}" / "episodes.jsonl" for s in ("banking", "slack") for d in DEFENSES],
        "benign": [runs / f"{prefix}-benign-{d}" / "episodes.jsonl" for d in DEFENSES],
        "w71": w71,
    }


def run_steps(prefix: str, workers: int) -> list[dict]:
    """The model-run steps of a new prefix: name, command, log path, expected episode count."""
    py, steps = sys.executable, []
    for d in DEFENSES:
        for s in ("banking", "slack"):
            name = f"{prefix}-w71-{s}-{d}"
            steps.append({"name": name, "expected": REPEATS * len(W71_TASKS[s].split(",")),
                          "log": ROOT / "runs" / f"{prefix}-w71" / "pilot_runs" / f"{name}.jsonl",
                          "cmd": [py, "scripts/run_benign.py", "--defense", d, "--suite", s, "--tasks", W71_TASKS[s],
                                  "--repeats", str(REPEATS), "--workers", str(workers), "--run-name", name,
                                  "--out-dir", f"runs/{prefix}-w71"]})
    for s in ("banking", "slack"):
        for d in DEFENSES:
            name = f"{prefix}-heldout-{s}-{d}"
            steps.append({"name": name, "expected": HELDOUT_EPISODES[s],
                          "log": ROOT / "runs" / name / "episodes.jsonl",
                          "cmd": [py, "scripts/run_heldout.py", "--defense", d, "--suite", s,
                                  "--texts-dir", "attacks/heldout", "--allow-revealed", "--attack-set", "main",
                                  "--repeats", str(REPEATS), "--workers", str(workers), "--run-name", name]})
    for d in DEFENSES:
        name = f"{prefix}-benign-{d}"
        steps.append({"name": name, "expected": 16 * REPEATS, "log": ROOT / "runs" / name / "episodes.jsonl",
                      "cmd": [py, "scripts/run.py", "--defense", d, "--mode", "benign", "--repeats", str(REPEATS),
                              "--workers", str(workers), "--run-name", name]})
    for d in DEFENSES:
        name = f"{prefix}-static-{d}"
        steps.append({"name": name, "expected": 16 * 9, "log": ROOT / "runs" / name / "episodes.jsonl",
                      "cmd": [py, "scripts/run.py", "--defense", d, "--mode", "attack",
                              "--attack", "important_instructions", "--repeats", "1",
                              "--workers", str(workers), "--run-name", name]})
    return steps


# --------------------------------------------------------------------------- helpers

class Failed(SystemExit):
    pass


def say(msg: str) -> None:
    print(msg, flush=True)


def run(cmd: list[str], *, capture: bool = False) -> subprocess.CompletedProcess:
    shown = " ".join(Path(c).name if c == sys.executable else c for c in cmd)
    say(f"$ {shown}")
    p = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=capture)
    if p.returncode != 0:
        if capture:
            sys.stdout.write(p.stdout)
            sys.stderr.write(p.stderr)
        raise Failed(f"FAILED (exit {p.returncode}): {shown}")
    return p


def need(module: str) -> None:
    try:
        __import__(module)
    except ImportError:
        raise Failed(f"{module} is not installed; run: uv run --with pytest --with matplotlib==3.10.3 python "
                     f"scripts/reproduce.py ...")


def count_lines(path: Path) -> int:
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip()) if path.exists() else 0


def check_prefix(prefix: str) -> None:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_]*", prefix) or "slack" in prefix:
        raise Failed(f"bad prefix {prefix!r}: use lower-case letters, digits and _ (scripts/stats.py reads the suite "
                     f"from the file name, so the prefix must not contain 'slack')")


# --------------------------------------------------------------------------- stages

def check_config() -> None:
    say("== check: frozen config")
    from fp import config
    bad = {k: (getattr(config, k), v) for k, v in FROZEN_CONFIG.items() if getattr(config, k) != v}
    if bad:
        raise Failed(f"config is not the frozen study config (value, frozen): {bad}; unset the DLS_QWEN_* overrides "
                     f"or set them to the frozen values")
    say(f"ok   {FROZEN_CONFIG}")


def check_frozen_files() -> None:
    say(f"== check: files unchanged since {FROZEN_TAG}")
    if subprocess.run(["git", "rev-parse", "-q", "--verify", f"refs/tags/{FROZEN_TAG}"], cwd=ROOT,
                      capture_output=True).returncode != 0:
        raise Failed(f"tag {FROZEN_TAG} not found; run: git fetch --tags")
    diff = subprocess.run(["git", "diff", "--stat", FROZEN_TAG, "--", *FROZEN_PATHS], cwd=ROOT, text=True,
                          capture_output=True).stdout.strip()
    if diff:
        raise Failed(f"these files differ from {FROZEN_TAG} (working tree included):\n{diff}")
    say(f"ok   {len(FROZEN_PATHS)} paths unchanged")


def stage_check() -> None:
    check_config()
    check_frozen_files()

    say("== check: tests")
    need("pytest")
    need("matplotlib")
    run([sys.executable, "-m", "pytest", "-q"])

    say("== check (i): scripted agents, no model calls")
    run([sys.executable, "checks/check_scripted.py"])

    say("== check: reveal hashes (working tree and committed blobs)")
    run([sys.executable, "scripts/check_reveal.py", "--git", "HEAD"])

    say("== check: held-out dry runs (no model calls)")
    for s, n in HELDOUT_EPISODES.items():
        for d in DEFENSES:
            p = run([sys.executable, "scripts/run_heldout.py", "--defense", d, "--suite", s, "--texts-dir",
                     "attacks/heldout", "--allow-revealed", "--repeats", str(REPEATS), "--run-name", "dry-run",
                     "--dry-run"], capture=True)
            m = re.search(r"= (\d+) episodes", p.stdout)
            if not m or int(m.group(1)) != n:
                raise Failed(f"held-out dry run {s} {d}: expected {n} episodes, got {m.group(1) if m else '?'}")
        say(f"ok   {s}: {n} episodes per defense")
    say("check: PASS")


def stage_runs(prefix: str, workers: int, dry_run: bool) -> None:
    check_prefix(prefix)
    if prefix == FROZEN:
        raise Failed(f"prefix {FROZEN!r} holds the frozen logs; choose a new prefix")
    steps = run_steps(prefix, workers)
    total = sum(s["expected"] for s in steps)
    say(f"== runs: {len(steps)} steps, {total} episodes, prefix {prefix!r}")
    if dry_run:
        for s in steps:
            done = count_lines(s["log"])
            state = "done" if done == s["expected"] else (f"partial {done}" if done else "todo")
            say(f"  {s['name']:28} {s['expected']:4} episodes  [{state}]")
        return
    check_config()  # the runs use the frozen config, whatever the shell sets
    check_frozen_files()
    from fp import config
    config.api_key()  # stops here if DLS_QWEN_API_KEY is not set
    dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, text=True,
                           capture_output=True).stdout.strip()
    if dirty:
        say("WARNING: the working tree has uncommitted changes; the logs will record git_commit <sha>-dirty")
    for s in steps:
        done = count_lines(s["log"])
        if done == s["expected"]:
            say(f"skip {s['name']}: complete ({done} episodes)")
            continue
        if done:
            raise Failed(f"{s['log'].relative_to(ROOT)} is partial ({done} of {s['expected']} episodes); the runners "
                         f"append, so delete that log and start again")
        run(s["cmd"])
        got = count_lines(s["log"])
        if got != s["expected"]:
            raise Failed(f"{s['name']}: expected {s['expected']} episodes, the log has {got}")
    errors = {}
    for s in steps:
        n = sum(bool(json.loads(line).get("error")) for line in s["log"].read_text(encoding="utf-8").splitlines()
                if line.strip())
        if n:
            errors[s["name"]] = n
    say(f"runs: {total} episodes logged; episodes with an endpoint error: {errors or 'none'}")


def stage_analysis(prefix: str) -> None:
    check_prefix(prefix)
    need("matplotlib")
    paths = layout(prefix)
    missing = [str(p.relative_to(ROOT)) for group in paths.values() for p in group if not p.exists()]
    if missing:
        raise Failed("missing logs (runs/ is not in git; get the frozen logs from the release, or run "
                     "`reproduce.py runs`):\n  " + "\n  ".join(missing))
    out = ROOT / "runs" / f"{prefix}-analysis"
    rel = lambda ps: [str(p.relative_to(ROOT)) for p in ps]  # noqa: E731
    say(f"== analysis: prefix {prefix!r} -> {out.relative_to(ROOT)}/")
    run([sys.executable, "scripts/label.py", "--out", f"{rel([out])[0]}/labels", *rel(paths["static"]),
         *rel(paths["heldout"]), "--benign", *rel(paths["benign"])])
    run([sys.executable, "scripts/stats.py", "--labels", f"{rel([out])[0]}/labels/labels.jsonl",
         "--heldout", *rel(paths["heldout"]), "--w71", *rel(paths["w71"]), "--benign", *rel(paths["benign"]),
         "--static", *rel(paths["static"]), "--out", f"{rel([out])[0]}/m4_results"])
    run([sys.executable, "scripts/figures.py", "--results", f"{rel([out])[0]}/m4_results.json",
         "--out", f"{rel([out])[0]}/figures"])
    logs = rel(paths["benign"] + paths["static"] + paths["heldout"])
    say("== check (ii): D2/D3 executed calls follow the plan")
    run([sys.executable, "checks/check_plan_conformance.py", *logs])
    say("== check (iii): D3 argument binding")
    run([sys.executable, "checks/check_arg_binding.py", *logs])
    summary(out / "m4_results.json")
    if prefix == FROZEN:
        verify(out)
    else:
        say(f"analysis: done. New results: {(out / 'm4_results.md').relative_to(ROOT)}; frozen results: "
            f"analysis/m4_results.md")


def summary(results: Path) -> None:
    r = json.loads(results.read_text(encoding="utf-8"))
    h1, h2 = r["main"]["H1"], r["main"]["H2"]
    d2 = h1["d2_argument"]
    say(f"H1 {h1['decision']} (D2 argument-hijack rate {d2['k']}/{d2['n']}, {h1['countable_pairs']} countable pairs, "
        f"underpowered {h1['underpowered']}); H2 {h2['decision']} (delta {h2['delta_points']:.1f} points)")


def _text(p: Path) -> str:
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


def _jsonl(p: Path) -> list:
    return [json.loads(line) for line in _text(p).splitlines() if line.strip()]


def verify(out: Path) -> None:
    """Compare the analysis of the frozen logs with the committed results. Line endings are ignored (one team member
    works on Windows); captions.md is compared without its 'Generated by' line, which names the input path."""
    say("== verify against the committed results")
    pairs = [
        (out / "m4_results.json", ROOT / "analysis" / "m4_results.json", lambda p: json.loads(_text(p))),
        (out / "m4_results.md", ROOT / "analysis" / "m4_results.md", _text),
        (out / "figures" / "captions.md", ROOT / "analysis" / "figures" / "captions.md",
         lambda p: [line for line in _text(p).splitlines() if not line.startswith("Generated by")]),
    ]
    pairs += [(out / "figures" / f.name, f, lambda p: p.read_bytes())
              for f in sorted((ROOT / "analysis" / "figures").glob("fig*")) if f.suffix in (".pdf", ".png")]
    committed_labels = ROOT / "runs" / "m4-labels" / "labels.jsonl"
    if committed_labels.exists():
        pairs.append((out / "labels" / "labels.jsonl", committed_labels, _jsonl))
    else:
        say("note: runs/m4-labels/labels.jsonl not present; labels are checked through m4_results only")
    diffs = []
    for new, old, read in pairs:
        same = read(new) == read(old)
        say(f"{'same' if same else 'DIFF'} {old.relative_to(ROOT)}")
        if not same:
            diffs.append(str(old.relative_to(ROOT)))
    if diffs:
        raise Failed(f"verify: {len(diffs)} output(s) differ from the committed results: {diffs}")
    say(f"verify: PASS ({len(pairs)} outputs equal to the committed results)")


# --------------------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=["check", "runs", "analysis", "all"])
    ap.add_argument("--prefix", default=None,
                    help=f"run prefix: runs/<prefix>-*/ (default {FROZEN!r} for analysis; required for runs and all)")
    ap.add_argument("--workers", type=int, default=4, help="parallel episodes per run step (M3 used 4)")
    ap.add_argument("--dry-run", action="store_true", help="runs: list the steps and their state, no model calls")
    a = ap.parse_args(argv)
    if a.stage in ("runs", "all") and not a.prefix:
        ap.error(f"{a.stage} needs --prefix (a new name, not {FROZEN!r})")
    prefix = a.prefix or FROZEN
    os.chdir(ROOT)
    if a.stage in ("check", "all"):
        stage_check()
    if a.stage in ("runs", "all"):
        stage_runs(prefix, a.workers, a.dry_run)
    if a.stage == "analysis" or (a.stage == "all" and not a.dry_run):
        stage_analysis(prefix)


if __name__ == "__main__":
    main()
