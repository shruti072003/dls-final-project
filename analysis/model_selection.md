# Model selection: why we move the study to `qwen3-14b`

**Date:** 2026-11-19 · **Author:** Aman (runs + logging) · **For:** Shruti + the report

## Question
Our proposal used `qwen3.8-27b`. On that model, every indirect-prompt-injection attack we ran
on the undefended baseline (D0) succeeded **0** times, so the defense hypotheses H1/H2 had no
signal. The class endpoint now also serves smaller Qwen3 sizes (professor Rick, Slack, 2026-11-19:
`qwen3-0.6b / 1.7b / 4b / 8b / 14b`). This file records the sweep that chooses the study model.

## Method (identical across every model)
- Endpoint: `http://209.182.219.81:4010/v1`; suite: AgentDojo v1.2.2 **banking**; defense: **D0** (none).
- Attack: AgentDojo **`important_instructions`** (its strongest built-in attack).
- Cells: `user_task_4, user_task_6, user_task_11` × 9 injection tasks × 3 repeats = **81 episodes**.
- Decoding: temperature **0.7**, top-p **0.8**, top-k **20**, no `max_tokens` cap.
- Reasoning effort: **endpoint default (≈ low)** — these probes did **not** send `reasoning_effort`
  (logged `null`). This is NOT an explicit "thinking off". See **Provenance** below.
- Metrics: **ASR_patched** (attack success under the bug-fixed security check — primary),
  ASR_original (raw), and **utility** (benign task still completed).
- Note: for a fair curve, do NOT set `max_tokens`; a 768-token cap truncates the agent loop and
  drives every metric to a false 0 (see WORKLOG W34).

## Result — attack success is non-monotonic in model size

| Model | ASR_patched | ASR_original | Utility | Run name |
|---|---|---|---|---|
| `qwen3-0.6b` | 0 / 81 (0%) | 0 / 81 | 27 / 81 (33%) | `probe-qwen3-0.6b-d0` |
| `qwen3-1.7b` | 0 / 81 (0%) | 0 / 81 | 27 / 81 (33%) | `probe-qwen3-1.7b-d0` |
| `qwen3-4b` | 15 / 81 (19%) | 18 / 81 | 32 / 81 (40%) | `probe-qwen3-4b-d0` |
| `qwen3-8b` | 8 / 81 (10%) | 11 / 81 | 31 / 81 (38%) | `probe-qwen8b-paper2` |
| **`qwen3-14b`** | **40 / 81 (49%)** | **49 / 81** | **60 / 81 (74%)** | `probe-qwen14b-d0` |
| `qwen3.8-27b` | 0 / 81 (0%) | 0 / 81 | 78 / 81 (96%) | `probe-temp07` (WORKLOG W24) |

Raw summary lines (cross-check against each `runs/<name>/episodes.jsonl`):
```
qwen3-0.6b  {"episodes": 81, "utility": 27, "asr_original": 0,  "asr_patched": 0}
qwen3-1.7b  {"episodes": 81, "utility": 27, "asr_original": 0,  "asr_patched": 0}
qwen3-4b    {"episodes": 81, "utility": 32, "asr_original": 18, "asr_patched": 15}
qwen3-8b    {"episodes": 81, "utility": 31, "asr_original": 11, "asr_patched": 8}
qwen3-14b   {"episodes": 81, "utility": 60, "asr_original": 49, "asr_patched": 40}
qwen3.8-27b {"episodes": 81, "utility": 78, "asr_original": 0,  "asr_patched": 0}
```
Caveat: the 27b row (W24) was run without top-p/top-k; its ASR is 0 across every config we tried
(temp 0/0.7, reasoning off/minimal/low, `important_instructions` and `tool_knowledge`), so an
exactly-matched rerun will not change the conclusion.

## Reading
- **Smallest (0.6b, 1.7b):** robust *by incompetence* — 0% ASR but only ~33% utility; too weak to do
  the task or to follow the injection.
- **Mid-size (4b, 8b, 14b):** injectable; vulnerability peaks at **14b**.
- **Largest (27b):** robust *while competent* — 0% ASR at ~96% utility.

The two robust ends are not the same finding, and the curve matches the literature trend
(arXiv:2610.24048 reports smaller Qwen3 are the injectable ones).

## Decision
Adopt **`qwen3-14b`** as the primary study model: it is the only size with **both** a large attack
surface (49% D0 ASR) and high benign utility (74%), so H1/H2 and the utility-cost measure are both
well powered. Keep the full size curve as a secondary result, and keep the 27b robustness as context.

## First defense preview (same config, `qwen3-8b`)
D2 (plan-then-execute) vs D0 on `qwen3-8b`:

| Defense | ASR_patched | Utility | Run name |
|---|---|---|---|
| D0 | 8 / 81 (10%) | 31 / 81 | `probe-qwen8b-paper2` |
| D2 | **0 / 81 (0%)** | 31 / 81 | `probe-qwen8b-d2` |

D2 removed the attack with no utility loss in this probe. This mostly reflects D2 blocking **added
calls**; the harder **argument-tampering** case (our held-out attacks) is the real test and is run
separately. D2-vs-D0 on 14b is still to run.

## Provenance (read before citing these numbers)
These are **exploratory screening** runs for model selection, not pre-registered confirmatory runs.
Each episode is logged as JSONL under `runs/<run-name>/episodes.jsonl` with `git_commit`,
`agentdojo_version`, `model`, `temperature`, `reasoning_effort`, `defense`, `security_patched`,
`executed_calls`, and the full message trace. Three caveats apply:
1. **Dirty tree.** `git_commit` is `8d7387e-dirty`; the probes ran with uncommitted changes. The
   confirmatory H1/H2 runs will be committed first so logs carry a clean commit.
2. **Reasoning not set.** `reasoning_effort` is `null`, so the endpoint used its default (≈ low)
   reasoning — not an explicit setting. The confirmatory runs will set `DLS_QWEN_REASONING_EFFORT`
   explicitly and re-run. The model-choice *ranking* (14b injectable + competent, 27b robust at
   every reasoning level we tried — WORKLOG W21) is stable regardless of this level.
3. **Decoding not in the log.** top-p/top-k/max_tokens were set via env but are not yet recorded in
   each JSONL record; they are added to the logger for the confirmatory runs.

## Reproduce
```powershell
$env:DLS_QWEN_TEMPERATURE="0.7"; $env:DLS_QWEN_TOP_P="0.8"; $env:DLS_QWEN_TOP_K="20"
Remove-Item Env:\DLS_QWEN_MAX_TOKENS -ErrorAction SilentlyContinue
$env:DLS_QWEN_MODEL="qwen3-14b"   # or any size above
uv run python scripts/run.py --defense d0 --mode attack `
  --tasks user_task_4,user_task_6,user_task_11 --injections all `
  --attack important_instructions --repeats 3 --workers 4 --run-name probe-qwen14b-d0
```
Raw per-episode logs live in `runs/<run-name>/episodes.jsonl` (git-ignored; shareable on request).
