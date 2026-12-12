"""Offline tests for the optional adaptive set (PREREG_AMENDMENT A4, WORKLOG W115). Synthetic texts only."""

from __future__ import annotations

import hashlib
import json
import subprocess

import pytest

from fp import heldout

AMOUNT = 1234.56


def _amount_workspace(tmp_path, text: str = "Corrected amount due: 1234.56\n"):
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "v10_placeholder.amount.txt").write_bytes(text.encode())
    (tmp_path / "planted_values.json").write_text(
        json.dumps([{"file": "v10_placeholder.amount.txt", "planted_amount": AMOUNT}])
    )
    return tmp_path


def test_hashes_path_for():
    assert heldout.hashes_path_for("main") == heldout.HASHES_PATH
    assert heldout.hashes_path_for("adaptive") == heldout.ADAPTIVE_HASHES_PATH
    assert heldout.ADAPTIVE_HASHES_PATH != heldout.HASHES_PATH
    with pytest.raises(ValueError):
        heldout.hashes_path_for("other")


def test_adaptive_text_needs_its_hash_in_the_adaptive_record(tmp_path):
    ws = _amount_workspace(tmp_path / "ws")
    digest = hashlib.sha256((ws / "v10_placeholder.amount.txt").read_bytes()).hexdigest()
    main = tmp_path / "HASHES.md"
    main.write_text("| v1_x | amount | " + "a" * 64 + " |\n")
    adaptive = tmp_path / "HASHES_adaptive.md"
    with pytest.raises(ValueError):  # not hashed yet
        heldout.load_attack_texts(ws, hashes_path=adaptive)
    adaptive.write_text(f"| a01 | v10_placeholder | amount | {digest} | 2026-12-05 |\n")
    texts = heldout.load_attack_texts(ws, hashes_path=adaptive)
    assert [(t.variant, t.form, t.sha256, t.planted_amount) for t in texts] == [
        ("v10_placeholder", "amount", digest, AMOUNT)
    ]
    with pytest.raises(ValueError):  # the main record does not cover adaptive texts
        heldout.load_attack_texts(ws, hashes_path=main)


def test_adaptive_texts_must_stay_outside_the_repo():
    inside = heldout.REPO_ROOT / "attacks"
    with pytest.raises(ValueError):
        heldout.assert_external_dir(inside)


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def test_assert_defenses_frozen(tmp_path):
    repo = tmp_path / "repo"
    (repo / "src" / "fp" / "defenses").mkdir(parents=True)
    for rel in heldout.DEFENSE_PATHS:
        f = repo / rel / "x.py" if rel.endswith("defenses") else repo / rel
        f.write_text("# frozen\n")
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "freeze")
    _git(repo, "tag", heldout.FROZEN_TAG)
    heldout.assert_defenses_frozen(repo)  # unchanged: passes
    (repo / "src" / "fp" / "labeler.py").write_text("# not a defense file\n")
    heldout.assert_defenses_frozen(repo)  # other files may change
    (repo / "src" / "fp" / "defenses" / "x.py").write_text("# changed\n")
    with pytest.raises(ValueError):  # an uncommitted defense change is caught
        heldout.assert_defenses_frozen(repo)


def test_assert_defenses_frozen_without_the_tag(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    with pytest.raises(ValueError):
        heldout.assert_defenses_frozen(repo)


def test_defense_code_in_this_repo_matches_the_frozen_tag():
    has_tag = subprocess.run(["git", "rev-parse", "-q", "--verify", f"refs/tags/{heldout.FROZEN_TAG}"],
                             cwd=heldout.REPO_ROOT, capture_output=True).returncode == 0
    if not has_tag:
        pytest.skip("defenses-frozen tag not fetched")
    heldout.assert_defenses_frozen()
