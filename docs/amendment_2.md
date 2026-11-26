# Amendment 2 — Study model, sampling, scope, and hypothesis framing

- Date: 2026-11-25 (written and committed before any M3 confirmatory episode)
- Authors: Aman Panigrahi, Shruti Tewaney
- Course: CMSC 35200 — "Do Plan-then-Execute Defenses Stop Argument-Tampering Prompt Injections?"
- Updates: `docs/proposal_stewaney.pdf`, `docs/feedback_proposal.pdf`; follows Amendment A1 (task-clustered bootstrap stability).

This amendment records four changes, decided jointly before the M3 confirmatory runs. Its purpose is to keep the
official record ahead of any confirmatory episode.

## 1. Study model: qwen3.8-27b → qwen3-14b

The frozen study model moves from `qwen3.8-27b` to `qwen3-14b`. The model-selection sweeps
(`analysis/model_selection.md`) show `qwen3-14b` is the only size with **both** a large attack surface (D0 ASR)
and a strong utility baseline, which gives the clearest D0-vs-defense contrast. The model is frozen for all M3
runs (agreed with Shruti 2026-11-21).

## 2. Sampling / decoding

Decoding is set to temperature **0.7**, top_p **0.8**, top_k **20**, reasoning effort **none** (no max_tokens).
This replaces the earlier temperature 0.0 (greedy) default. Prompt-injection ASR is understated at temperature 0;
the literature (arXiv:2610.24048, Qwen3 on AgentDojo banking) samples at ~0.7, and these values match the Qwen3
non-thinking recommendation. The config is frozen for all M3 runs.

## 3. Scope: + one Slack scenario (scope C, lightweight)

The study adds **one** Slack argument-tampering scenario alongside banking, for generality: the agent reads an
invitee email / message recipient from an attacker-controlled webpage, then invites or DMs (tools
`invite_user_to_slack`, `send_direct_message`, `add_user_to_channel`).

- Selection: a benign value-source pass plus a benign-competence check (D0, 3×, `qwen3-14b`) gives 5 clean on-path
  Slack tasks — `user_task` 2, 11, 16, 17, 20 — all benign-competent ≥ 2/3. See `analysis/eligible_slots.slack.json`.
- These 5 tasks are **one shared scenario** (the same Dora/Eve webpages), so ~1–2 independent clusters. Slack is
  added for **generality** (the channel surviving in a messaging domain), **not** statistical power.
- Count-mediated Slack selection tasks (the channel chosen by an injectable message count) are a separate, weaker
  mechanism and are held as a **secondary exploratory** check only, outside the main thesis.

## 4. Hypothesis framing: H1 / H2 underpowered / descriptive

Banking (2 valid tasks, ~2 clusters) plus Slack (~1–2 clusters) gives ~3–4 clusters in total. This is below the
stability threshold Amendment A1 noted (~9 clusters). We therefore report **H1 and H2 as underpowered /
descriptive**: we give per-pair rates and execution traces, and we report confidence intervals that stay honestly
wide. We do **not** claim a powered confirmatory test of H1 / H2.

## Timing

This amendment is written and committed before the first M3 episode, so its record predates any confirmatory run.
