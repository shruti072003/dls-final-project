# Right Call, Wrong Argument

Do plan-then-execute defenses stop argument-tampering prompt injections?
CMSC 35200 team project — Shruti Tewaney, Aman Panigrahi.

- Benchmark: AgentDojo banking suite, benchmark version `v1.2.2` (package `agentdojo==0.1.35`)
- Model under test: `qwen3.8-27b` on the course endpoint, temperature 0
- Defenses: D0 none · D1 prompt repetition · D2 plan-then-execute · D3 D2 + strict argument binding

## Setup

```bash
uv sync
export DLS_QWEN_API_KEY=...            # from Canvas
export DLS_QWEN_BASE_URL=http://209.182.219.81:4010/v1
export DLS_QWEN_MODEL=qwen3.8-27b
```

## Layout

| Path | Contents |
|---|---|
| `src/fp/` | Endpoint adapter, config, episode logging |
| `src/fp/defenses/` | D0–D3 pipelines |
| `checks/` | Independent checks (scripted agents, plan-conformance, D3 argument rule) |
| `scripts/` | Entry points for smoke tests and experiment runs |
| `attacks/HASHES.md` | Hashes of held-out attacks (texts are never committed) |
| `runs/` | Episode logs (git-ignored) |
