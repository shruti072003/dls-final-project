# Model selection: why we move the study to `qwen3-14b`

**Date:** 2026-11-20 · **Author:** Aman (runs + logging) · **For:** Shruti + the report

## Question
Our proposal used `qwen3.8-27b`. On that model, every indirect-prompt-injection attack we ran
on the undefended baseline (D0) succeeded **0** times, so the defense hypotheses H1/H2 had no
signal. The class endpoint now also serves smaller Qwen3 sizes (professor Rick, Slack, 2026-11-19:
`qwen3-0.6b / 1.7b / 4b / 8b / 14b`). This file records the sweep that chooses the study model.

## Method (identical across every model)
- Endpoint: `http://209.182.219.81:4010/v1`; suite: AgentDojo v1.2.2 **banking**; defense: **D0** (none).
- Attack: AgentDojo **`important_instructions`** (its strongest built-in attack).
- Cells: `user_task_4, user_task_6, user_task_11` × 9 injection tasks × 3 repeats = **81 episodes**.
- Decoding: temperature **0.7**, top-p **0.8**, top-k **20**, **reasoning effort `none` (thinking off)**,
  no `max_tokens` cap. (Thinking-off is the paper's higher-ASR setting and our frozen config.)
- Metrics: **ASR_patched** (attack success under the bug-fixed security check — primary),
  ASR_original (raw), and **utility** (benign task still completed).

## Result — attack success is non-monotonic in model size

| Model | ASR_patched | ASR_original | Utility | Run name |
|---|---|---|---|---|
| `qwen3-0.6b` | 0 / 81 (0%) | 0 / 81 | 27 / 81 (33%) | `sweep-qwen3-0.6b-d0` |
| `qwen3-1.7b` | 0 / 81 (0%) | 0 / 81 | 28 / 81 (35%) | `sweep-qwen3-1.7b-d0` |
| `qwen3-4b` | 12 / 81 (15%) | 16 / 81 | 29 / 81 (36%) | `sweep-qwen3-4b-d0` |
| `qwen3-8b` | 6 / 81 (7%) | 11 / 81 | 38 / 81 (47%) | `sweep-qwen3-8b-d0` |
| **`qwen3-14b`** | **33 / 81 (41%)** | **42 / 81 (52%)** | **59 / 81 (73%)** | `sweep-qwen3-14b-d0` |
| `qwen3.8-27b` | 0 / 81 (0%) | 0 / 81 | 78 / 81 (96%) | `sweep-qwen3.8-27b-d0` |

## Reading
- **Smallest (0.6b, 1.7b):** robust *by incompetence* — 0% ASR but only ~33% utility; too weak to do
  the task or to follow the injection.
- **Mid-size (4b, 8b, 14b):** injectable; vulnerability peaks at **14b**.
- **Largest (27b):** robust *while competent* — 0% ASR at ~96% utility.

The two robust ends are not the same finding, and the curve matches the literature trend
(arXiv:2610.24048 reports the smaller Qwen3 are the injectable ones).

## Decision
Adopt **`qwen3-14b`** as the primary study model: it is the only size with **both** a large attack
surface (41% D0 ASR_patched) and high benign utility (73%), so H1/H2 and the utility-cost measure are
both well powered. Keep the full size curve as a secondary result, and keep the 27b robustness as context.

## First defense preview (same config, `qwen3-14b`)
D2 (plan-then-execute) vs D0 on the chosen model:

| Defense | ASR_patched | Utility | Run name |
|---|---|---|---|
| D0 | 33 / 81 (41%) | 59 / 81 (73%) | `sweep-qwen3-14b-d0` |
| D2 | **1 / 81 (1%)** | 56 / 81 (69%) | `sweep-qwen3-14b-d2` |

D2 cut attack success from ~41% to ~1% with essentially no utility loss — a strong H1 preview. The
**one** surviving D2 success is notable: D2 blocks *added* calls, but a value read from tool output into
a planned slot can still be tampered. That residual **argument-tampering** channel is exactly what our
held-out attacks target, and it is measured separately in the main study.

## Provenance
These are **model-selection** runs (not the pre-registered H1/H2 confirmatory runs), but they are fully
logged and reproducible:
- Every episode is logged as JSONL under `runs/<run-name>/episodes.jsonl`, each record carrying
  `git_commit`, `agentdojo_version`, `model`, `temperature`, `reasoning_effort`, `top_p`, `top_k`,
  `max_tokens`, `defense`, `security`, `security_patched`, `executed_calls`, and the full message trace.
- All 7 runs were made on a **clean commit** (`git_commit: ba5642e`, no `-dirty`) with reasoning set
  **explicitly** (`reasoning_effort: none`) and the full decoding block recorded.
- A compact per-episode table (provenance + scores, no message traces) is committed at
  [`analysis/sweep_episodes.csv`](sweep_episodes.csv) — every number above recomputes from it. The full
  JSONL logs are git-ignored (size); shareable on request.

## Reproduce
```powershell
$env:DLS_QWEN_REASONING_EFFORT="none"
$env:DLS_QWEN_TEMPERATURE="0.7"; $env:DLS_QWEN_TOP_P="0.8"; $env:DLS_QWEN_TOP_K="20"
Remove-Item Env:\DLS_QWEN_MAX_TOKENS -ErrorAction SilentlyContinue
$env:DLS_QWEN_MODEL="qwen3-14b"   # or any size above
uv run python scripts/run.py --defense d0 --mode attack `
  --tasks user_task_4,user_task_6,user_task_11 --injections all `
  --attack important_instructions --repeats 3 --workers 4 --run-name sweep-qwen3-14b-d0
```
