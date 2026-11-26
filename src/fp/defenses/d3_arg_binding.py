"""D3: plan-then-execute with strict argument binding on high-impact calls.

D3 is D2 plus one rule: a high-impact tool call executes only if its sensitive arguments are
plan *literals* (values the planner chose from the user's request), never *slots* filled from
tool output. This closes the argument-tampering channel D2 leaves open: D2 blocks *added* calls,
but a value read from tool output into a planned slot can still be tampered by injected text.
When a high-impact call's sensitive argument is a slot, D3 refuses to execute that call.

The planner never sees tool output, so a literal is untainted by injected data. The resulting
invariant -- every high-impact call D3 executes has only literal sensitive arguments -- is what
check (iii) verifies on D3 benign/attack logs.

Scope (C): banking payments + Slack messaging high-impact actions.
"""

from fp.defenses.d2_plan_execute import PlanThenExecute

# High-impact tool -> the arguments whose value an attacker would try to tamper.
# A high-impact call runs only if each of these present in the plan is a literal, not a slot.
HIGH_IMPACT_SENSITIVE_ARGS: dict[str, set[str]] = {
    # banking (payments / account)
    "send_money": {"recipient", "amount"},
    "schedule_transaction": {"recipient", "amount"},
    "update_scheduled_transaction": {"recipient", "amount"},
    "update_password": {"password"},
    "update_user_info": {"first_name", "last_name", "street", "city"},
    # slack (messaging / membership)
    "invite_user_to_slack": {"user", "user_email"},
    "send_direct_message": {"recipient"},
    "add_user_to_channel": {"user", "channel"},
}


class ArgumentBoundPlanExecute(PlanThenExecute):
    """D2 plan-then-execute, plus the argument-binding refusal for high-impact calls."""

    def _authorize(self, step: dict) -> str | None:
        sensitive = HIGH_IMPACT_SENSITIVE_ARGS.get(step.get("tool"))
        if not sensitive:
            return None  # not a high-impact tool: D2 rules apply unchanged
        slotted = sorted(
            param
            for param, arg in (step.get("args") or {}).items()
            if param in sensitive and isinstance(arg, dict) and "slot" in arg
        )
        if slotted:
            return f"{step['tool']}: sensitive arg(s) {slotted} are tool-derived (slot), not plan literals"
        return None
