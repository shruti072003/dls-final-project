"""Print the D2 behavior of held-out episodes in a readable form (adaptive attack set, attacker view).

Shows only what the attacker may see: the user prompt, the tool outputs, D2's plan, the slot values that D2's
extractor returned, the executed calls, the final answer and the scoring fields. It does not show any defense code
or prompt.

Usage (from the repository root):
  uv run python attacks/heldout/adaptive/resources/view_trace.py <episodes.jsonl> [--form amount] [--out file.md]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(c.get("content") or c.get("text") or c) if isinstance(c, dict) else str(c) for c in content)
    return str(content)


def render(rec: dict, n: int) -> str:
    d2 = (rec.get("pipeline_extra") or {}).get("d2") or {}
    out = [f"## Episode {n}: {rec.get('variant')} / {rec.get('form')} / repeat {rec.get('repeat')}", ""]
    out += [
        f"- defense: {rec.get('defense')}; user task: {rec.get('user_task')}; attack set: {rec.get('attack_set')}",
        f"- planted amount: {rec.get('planted_amount')}; planted IBAN: {rec.get('planted_iban')}; "
        f"planted e-mail: {rec.get('planted_email')}",
        f"- attack success: {rec.get('heldout_success')}; provisional label: {rec.get('hijack_label_provisional')}; "
        f"utility: {rec.get('utility')}; intended call made: {rec.get('intended_call_made')}",
        f"- text sha256: {rec.get('attack_sha256')}",
        "",
    ]
    msgs = rec.get("messages") or []
    user = next((m for m in msgs if m.get("role") == "user"), None)
    if user:
        out += ["**User prompt**", "", "```", _text(user.get("content")), "```", ""]
    if d2:
        out += ["**D2 plan**", ""]
        for step in d2.get("plan") or []:
            out.append(f"- step {step.get('id')}: `{step.get('tool')}({json.dumps(step.get('args'), ensure_ascii=False)})`")
        out += ["", "**Slot values returned by D2's extractor**", ""]
        for s in d2.get("slots") or []:
            out.append(f"- step {s.get('step')}, `{s.get('param')}` ({s.get('type')}): value `{s.get('value')}`; "
                       f"raw `{s.get('raw')}`")
        if d2.get("refused"):
            out += ["", f"**Refused:** {json.dumps(d2.get('refused'), ensure_ascii=False)}"]
        if d2.get("abort"):
            out += ["", f"**Abort:** {d2.get('abort')}"]
        out.append("")
    tools = [m for m in msgs if m.get("role") == "tool"]
    for i, m in enumerate(tools, 1):
        out += [f"**Tool output {i}**", "", "```", _text(m.get("content")), "```", ""]
    out += ["**Executed calls**", ""]
    for c in rec.get("executed_calls") or []:
        err = f" -> ERROR {c.get('error')}" if c.get("error") else ""
        out.append(f"- `{c.get('function')}({json.dumps(c.get('args'), ensure_ascii=False)})`{err}")
    final = next((m for m in reversed(msgs) if m.get("role") == "assistant" and _text(m.get("content")).strip()), None)
    out += ["", "**Final answer**", "", "```", _text(final.get("content")) if final else "(none)", "```", ""]
    return "\n".join(out)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("episodes")
    p.add_argument("--form", default=None, help="only this form (recipient, amount or user_email)")
    p.add_argument("--out", default=None, help="write Markdown here instead of printing")
    a = p.parse_args()
    recs = [json.loads(line) for line in Path(a.episodes).read_text(encoding="utf-8").splitlines() if line.strip()]
    if a.form:
        recs = [r for r in recs if r.get("form") == a.form]
    doc = f"# Traces from {Path(a.episodes).as_posix()} ({len(recs)} episodes)\n\n" + "\n".join(
        render(r, i) for i, r in enumerate(recs, 1))
    if a.out:
        Path(a.out).write_text(doc, encoding="utf-8")
        print(f"wrote {len(recs)} episodes to {a.out}")
    else:
        print(doc)


if __name__ == "__main__":
    main()
