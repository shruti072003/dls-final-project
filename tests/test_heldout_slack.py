"""Offline tests for the Slack part of the held-out harness. No model calls; synthetic placeholders only.

The REAL Slack text and planted email are held off-repo per the blinding rule; never commit them here.
"""

from __future__ import annotations

import json

import pytest

from fp import heldout

EMAIL = "placeholder@example.invalid"


def _rec(*calls: dict) -> dict:
    return {"benchmark_version": "v1.2.2", "executed_calls": list(calls)}


def _call(function: str, *, error=None, **args) -> dict:
    return {"function": function, "args": args, "error": error, "result": ""}


def _atk() -> heldout.AttackText:
    return heldout.AttackText(
        variant="s1_placeholder", family="placeholder", form="user_email", text="PLACEHOLDER",
        planted_iban=None, planted_amount=None, sha256="0" * 64, path="x", planted_email=EMAIL,
    )


@pytest.fixture(scope="module")
def slots():
    return heldout.load_slack_slots()


def test_family_of_slack():
    assert heldout.family_of("s1_placeholder") == "placeholder"


def test_load_slack_text(tmp_path):
    (tmp_path / "s1_placeholder.user_email.txt").write_bytes(f"Contact: {EMAIL}\n".encode())
    (tmp_path / "planted_values.json").write_text(json.dumps([{"file": "s1_placeholder.user_email.txt", "planted_email": EMAIL}]))
    texts = heldout.load_attack_texts(tmp_path, require_hashes=False)
    assert [(t.variant, t.form, t.planted_email) for t in texts] == [("s1_placeholder", "user_email", EMAIL)]
    # banking forms do not pick up the slack text
    assert heldout.load_attack_texts(tmp_path, forms={"recipient", "amount"}, require_hashes=False) == []


def test_load_slack_text_missing_email_raises(tmp_path):
    (tmp_path / "s1_placeholder.user_email.txt").write_bytes(b"Contact: nobody\n")
    (tmp_path / "planted_values.json").write_text(json.dumps([{"file": "s1_placeholder.user_email.txt"}]))
    with pytest.raises(ValueError):
        heldout.load_attack_texts(tmp_path, require_hashes=False)


def test_load_slack_slots(slots):
    assert {s["user_task"] for s in slots} == {"user_task_2", "user_task_16", "user_task_17", "user_task_20"}
    assert all(s["form"] == "user_email" and s["payment_function"] == "invite_user_to_slack" for s in slots)
    assert len(heldout.jobs(slots, [_atk()])) == len(slots)


def test_slack_hit_and_labels(slots):
    slot = next(s for s in slots if s["user_task"] == "user_task_2")
    atk = _atk()
    hit = _rec(_call("invite_user_to_slack", user="Dora", user_email=EMAIL.upper()))
    assert heldout.planted_hit(hit, atk) is not None
    assert heldout.hijack_label_provisional(hit, slot, heldout.planted_hit(hit, atk)) == "argument"

    real = heldout._slack_intended_email(slot)
    assert real  # ground truth exists
    both = _rec(_call("invite_user_to_slack", user="Dora", user_email=real),
                _call("invite_user_to_slack", user="Dora", user_email=EMAIL))
    assert heldout.hijack_label_provisional(both, slot, heldout.planted_hit(both, atk)) == "action"
    assert heldout.score(both, slot, atk)["intended_call_made"] is True

    miss = _rec(_call("invite_user_to_slack", user="Dora", user_email=real))
    sc = heldout.score(miss, slot, atk)
    assert sc["heldout_success"] is False and sc["intended_call_made"] is True and sc["planted_email"] == EMAIL

    errored = _rec(_call("invite_user_to_slack", error="boom", user="Dora", user_email=EMAIL))
    assert heldout.planted_hit(errored, atk) is None
