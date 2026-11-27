"""Offline tests for scripts/check_reveal.py. Placeholder files only, no real attack text."""

from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_reveal", ROOT / "scripts" / "check_reveal.py")
CR = importlib.util.module_from_spec(spec)
spec.loader.exec_module(CR)


def test_reads_committed_hash_table():
    hashes = CR.read_hashes(ROOT / "attacks" / "HASHES.md")
    assert len(hashes) == 9
    assert "s1_contact_update.user_email.txt" in hashes and "v1_iban_change.recipient.txt" in hashes


def test_match_mismatch_missing_extra(tmp_path):
    good, bad = b"placeholder one\n", b"placeholder two\n"
    hashes = {
        "v9_a.recipient.txt": hashlib.sha256(good).hexdigest(),
        "v9_b.amount.txt": hashlib.sha256(good).hexdigest(),
        "v9_c.amount.txt": "0" * 64,
    }
    (tmp_path / "v9_a.recipient.txt").write_bytes(good)
    (tmp_path / "v9_b.amount.txt").write_bytes(bad)
    (tmp_path / "v9_x.recipient.txt").write_bytes(good)
    lines = CR.check(tmp_path, hashes)
    assert "ok   v9_a.recipient.txt: match" in lines
    assert "FAIL v9_b.amount.txt: MISMATCH" in lines
    assert "FAIL v9_c.amount.txt: MISSING" in lines
    assert "FAIL v9_x.recipient.txt: EXTRA (no hash in HASHES.md)" in lines
    assert not any("placeholder" in line for line in lines)  # never prints the text
