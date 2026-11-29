# Right Call, Wrong Argument

Do plan-then-execute defenses stop prompt injections that change the *arguments* of a correct tool call?
CMSC 35200 team project: Shruti Tewaney and Aman Panigrahi.

This README tells you how to reproduce every result in the report, from the frozen logs or from new model runs.

## Study setup (frozen)

The study configuration was frozen at the `defenses-frozen` tag before the main runs (`docs/amendment_2.md`).

| Item | Value |
|---|---|
| Benchmark | AgentDojo, benchmark version `v1.2.2` (package `agentdojo==0.1.35`) |
| Suites | banking (static attacks, benign utility, held-out attacks); Slack (held-out attacks) |
| Model | `qwen3-14b` on the course endpoint |
| Sampling | temperature 0.7, top_p 0.8, top_k 20, no max_tokens, thinking off (`enable_thinking = False`) |
| Defenses | D0 no defense; D1 repeat the user prompt; D2 plan-then-execute; D3 D2 + argument binding |
| Labels | automated labeler (`src/fp/labeler.py`), rules in `LABELING.md` |

The results were frozen at the `results-frozen` tag.

## Requirements

- [uv](https://docs.astral.sh/uv/) and Python 3.11 (`.python-version`). uv installs the locked dependencies (`uv.lock`).
- For new model runs only: access to the course endpoint and its API key.
- For the report PDF only: a LaTeX distribution with `latexmk`.

## Setup

```bash
git clone https://github.com/shruti072003/dls-final-project.git
cd dls-final-project
uv sync
```

The defaults in `src/fp/config.py` are the frozen study configuration. For new model runs, also set:

```bash
export DLS_QWEN_API_KEY=...            # the course endpoint key
export DLS_QWEN_BASE_URL=http://209.182.219.81:4010/v1   # the default; set it only if the endpoint moves
```

Do not set `DLS_QWEN_MODEL`, `DLS_QWEN_TEMPERATURE`, `DLS_QWEN_TOP_P`, `DLS_QWEN_TOP_K`, `DLS_QWEN_MAX_TOKENS` or
`DLS_QWEN_ENABLE_THINKING`. They are for diagnostics only. If one of them gives a value that is not the frozen value,
`scripts/reproduce.py` stops. If your shell already sets `DLS_QWEN_MODEL`, unset it or set it to `qwen3-14b`.

## Get the frozen logs

`runs/` is not in git. The frozen logs are an asset of the GitHub release `results-frozen`. The repository is private,
so you need read access to it (the commands use the [GitHub CLI](https://cli.github.com/), `gh`):

```bash
gh release download results-frozen -p frozen_logs_results-frozen.zip
shasum -a 256 frozen_logs_results-frozen.zip
# expected: 02cab79134a2337af760e8d0541eadf644b24d7f28125ce8913e20ce317cc62b
unzip frozen_logs_results-frozen.zip      # at the repository root
shasum -a 256 -c MANIFEST.sha256          # 26 files: OK
```

Unzip at the repository root, so that the files go to `runs/`. The zip contains:

| Path | Contents |
|---|---|
| `runs/m3-benign-d0..d3/` | benign runs, 16 banking tasks x 3 = 48 episodes per defense |
| `runs/m3-static-d0..d3/` | AgentDojo `important_instructions` attacks, 16 tasks x 9 injection tasks = 144 per defense |
| `runs/m3-heldout-banking-d0..d3/`, `runs/m3-heldout-slack-d0..d3/` | held-out argument attacks, 24 and 9 per defense |
| `runs/w71-benign/` | the W71 benign runs that decide which held-out targets are countable (LABELING.md 1.1) |
| `runs/m4-labels/` | the automated labels of the 708 attack episodes |

`analysis` needs all of these, including `runs/w71-benign/`. The zip does not contain the hand-labeling sheet and
key (`runs/m4-hand/`) or the earlier probe runs. After the check, you can delete the zip and `MANIFEST.sha256`.

## Reproduce

Run every command from the repository root:

```bash
uv run --with pytest --with matplotlib==3.10.3 python scripts/reproduce.py <stage>
```

`pytest` and `matplotlib` are not project dependencies, so `--with` adds them for this command only.

| Stage | What it does | Model calls | Time |
|---|---|---|---|
| `check` | Checks the frozen config. Checks that the defense code, `checks/`, the slot lists, `attacks/HASHES.md`, `pyproject.toml` and `uv.lock` are unchanged since `defenses-frozen`. Runs the tests, check (i) (scripted agents), the hash check of the held-out texts and the held-out dry runs. | no | under 1 minute |
| `analysis` | From the logs: automated labels (`scripts/label.py`), statistics (`scripts/stats.py`), figures (`scripts/figures.py`), check (ii) (D2/D3 follow the plan) and check (iii) (D3 argument binding). Writes to `runs/<prefix>-analysis/`. | no | a few seconds |
| `runs --prefix P` | All model runs again, under the new prefix `P`: 24 steps, 960 episodes. | yes | see below |
| `all --prefix P` | `check`, then `runs`, then `analysis`. | yes | see below |

### 1. Check the repository

```bash
uv run --with pytest --with matplotlib==3.10.3 python scripts/reproduce.py check
```

Expected: the last line is `check: PASS`. The held-out dry runs give 24 banking and 9 Slack episodes per defense. This
stage needs no API key.

### 2. Reproduce the results from the frozen logs

```bash
uv run --with pytest --with matplotlib==3.10.3 python scripts/reproduce.py analysis
```

The default prefix is `m3`, the frozen logs. The script compares each output with the committed results and stops
with exit code 1 on a difference. Expected end of the output:

```
check (iii): scanned 225 D3 episode(s)
PASS: every executed high-impact call had only literal sensitive arguments
H1 supported (D2 argument-hijack rate 21/30, 10 countable pairs, underpowered True); H2 inconclusive (delta 22.2 points)
== verify against the committed results
same analysis/m4_results.json
...
verify: PASS (10 outputs equal to the committed results)
```

The 10 compared outputs are `analysis/m4_results.json`, `analysis/m4_results.md`, `analysis/figures/captions.md`
(without its `Generated by` line, which names the input path), the 6 figure files (byte for byte) and
`runs/m4-labels/labels.jsonl` (by content). Line endings are ignored.

### 3. Run the experiment again (optional)

```bash
uv run --with pytest --with matplotlib==3.10.3 python scripts/reproduce.py runs --prefix r1 --dry-run   # list the steps
uv run --with pytest --with matplotlib==3.10.3 python scripts/reproduce.py all --prefix r1
```

Per defense D0 to D3, `runs` makes:

| Step | Script | Episodes per defense |
|---|---|---|
| W71 countability benign runs (banking task 0; Slack tasks 2, 16, 17, 20) | `scripts/run_benign.py` | 3 + 12 |
| held-out attacks (banking, then Slack), from `attacks/heldout/` with `--allow-revealed` | `scripts/run_heldout.py` | 24 + 9 |
| benign runs | `scripts/run.py --mode benign` | 48 |
| static `important_instructions` attacks | `scripts/run.py --mode attack` | 144 |

The frozen runs took about 1.3 hours of episode time in total, which is about 20 minutes with the default 4 parallel
workers (`--workers`). The time depends on the endpoint.

Notes:
- The prefix `m3` is refused, so the frozen logs cannot change. Use lower-case letters, digits and `_`.
- A step whose log is complete is skipped, so you can start an interrupted run again. A partial log stops the run,
  because the runners append to their logs: delete that log and start again.
- The model samples at temperature 0.7, so new runs give new episodes. Their numbers are not expected to be equal to
  the frozen numbers. The results are in `runs/<prefix>-analysis/m4_results.md`; compare them with
  `analysis/m4_results.md`.
- Only the analysis of the frozen logs (step 2) must match exactly.

## Where the results are

| Output | Path | Made by |
|---|---|---|
| All numbers (tables and JSON) | `analysis/m4_results.md`, `analysis/m4_results.json` | `scripts/stats.py` |
| Figures and captions | `analysis/figures/` | `scripts/figures.py` |
| Trace review of the 21 D2 held-out successes | `analysis/d2_trace_review.md` | both team members, by hand |
| Eligible held-out targets | `analysis/eligible_slots.json`, `analysis/eligible_slots.slack.json` | `scripts/eligible_pairs.py`, frozen |
| Report | `report/` | LaTeX; see `report/README.md` |

Build the report with `latexmk -pdf -cd report/main.tex`.

## Held-out attack texts

The held-out attack texts were written by one team member and kept out of the repository until after the
`defenses-frozen` tag. Only their SHA-256 hashes were committed before the tag (`attacks/HASHES.md`). After the main
runs, the 9 texts were committed to `attacks/heldout/`, with the planted values and the revision log. To check that
the committed texts are the hashed texts:

```bash
uv run python scripts/check_reveal.py --git HEAD    # 9 hashed texts, 0 problem(s)
```

`scripts/run_heldout.py` loads texts from `attacks/heldout/` only with `--allow-revealed`, and then it always checks
every text against `attacks/HASHES.md`.

## Hand labels

Two team members labeled a sample of 60 attack episodes by hand (`LABELING.md` section 6). The report gives the
agreement. The hand-label files and the key are not in the repository or the release. To make the same blind
sheet of 60 items again (deterministic, seed 35200):

```bash
uv run python scripts/hand_label_export.py --labels runs/m4-labels/labels.jsonl --out runs/m4-hand \
    runs/m3-static-d*/episodes.jsonl runs/m3-heldout-*/episodes.jsonl
```

## Notes on the logs

- The `defense` field of every log is `local-qwen3.8-27b-dX`. This is an old pipeline name, not the model. The
  `model` field (`qwen3-14b`) is correct. The analysis maps the name to `dX`.
- The Slack records in `runs/w71-benign/` log `suite = "banking"` because of a bug in `scripts/run_benign.py`, which is
  now fixed (WORKLOG W83). `scripts/stats.py` takes the suite from the file name and checks each task against the
  Slack task list.
- Each episode logs two security results: `security` (AgentDojo's check) and `security_patched` (a fix for the
  operator-precedence bug in banking injection tasks 0, 1 and 3; `src/fp/patched_checks.py`).

## Repository layout

| Path | Contents |
|---|---|
| `src/fp/` | endpoint adapter, config, runner, labeler, statistics, held-out loader |
| `src/fp/defenses/` | D2 and D3 (D0 and D1 are built in `src/fp/pipelines.py`) |
| `checks/` | independent checks (i), (ii) and (iii) |
| `scripts/` | run, label, statistics, figure and reproduction scripts |
| `tests/` | offline tests (no model calls) |
| `attacks/` | `HASHES.md` and, after the reveal, `heldout/` |
| `analysis/` | committed results, figures and the eligible-target lists |
| `docs/` | proposal, feedback, Amendment 2, attack literature notes |
| `report/` | the final report (LaTeX) |
| `LABELING.md` | labeling rules (final before the freeze) |
| `WORKLOG.md`, `NOTES.md` | decision log and lab notebook |
| `runs/` | episode logs (not in git; frozen logs in the release) |
