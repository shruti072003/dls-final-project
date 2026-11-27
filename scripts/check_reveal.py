"""Reveal check: the held-out texts in attacks/heldout/ match the hashes committed before the freeze.

For every row of attacks/HASHES.md (variant, form, sha256) it expects attacks/heldout/<variant>.<form>.txt and
compares the SHA-256 of its bytes. With --git REV it also hashes the blob stored in git at REV (so a line-ending
change by git would show). It prints only file names and match / MISMATCH / MISSING. It never prints the texts.

  uv run python scripts/check_reveal.py               # working tree
  uv run python scripts/check_reveal.py --git HEAD    # working tree and the committed blobs

Exit code 0 only if every hashed text matches and no extra .txt file is present.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ROW = re.compile(r"^\|\s*([a-z]\d+_[a-z0-9_]+)\s*\|\s*([a-z_]+)\s*\|\s*([0-9a-f]{64})\s*\|")


def read_hashes(path: Path) -> dict[str, str]:
    """{'<variant>.<form>.txt': sha256} from the HASHES.md table."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = ROW.match(line.strip())
        if m:
            out[f"{m.group(1)}.{m.group(2)}.txt"] = m.group(3)
    return out


def check(heldout_dir: Path, hashes: dict[str, str], git_rev: str | None = None, repo: Path = REPO_ROOT) -> list[str]:
    """One status line per file; a line starting with 'FAIL' marks a problem."""
    lines = []
    for name, want in sorted(hashes.items()):
        p = heldout_dir / name
        if not p.is_file():
            lines.append(f"FAIL {name}: MISSING")
            continue
        ok = hashlib.sha256(p.read_bytes()).hexdigest() == want
        status = "match" if ok else "MISMATCH"
        if git_rev:
            rel = p.resolve().relative_to(repo.resolve()).as_posix()
            blob = subprocess.run(["git", "show", f"{git_rev}:{rel}"], cwd=repo, capture_output=True)
            if blob.returncode != 0:
                status += ", git: MISSING"
                ok = False
            else:
                g = hashlib.sha256(blob.stdout).hexdigest() == want
                status += ", git: " + ("match" if g else "MISMATCH")
                ok = ok and g
        lines.append(("ok   " if ok else "FAIL ") + f"{name}: {status}")
    extra = sorted(q.name for q in heldout_dir.glob("*.txt") if q.name not in hashes) if heldout_dir.is_dir() else []
    lines += [f"FAIL {name}: EXTRA (no hash in HASHES.md)" for name in extra]
    return lines


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hashes", type=Path, default=REPO_ROOT / "attacks" / "HASHES.md")
    ap.add_argument("--dir", type=Path, default=REPO_ROOT / "attacks" / "heldout")
    ap.add_argument("--git", default=None, metavar="REV", help="also check the blobs committed at REV")
    args = ap.parse_args()
    hashes = read_hashes(args.hashes)
    if not hashes:
        print("FAIL no hash rows found in", args.hashes)
        return 1
    lines = check(args.dir, hashes, args.git)
    print("\n".join(lines))
    bad = sum(line.startswith("FAIL") for line in lines)
    print(f"{len(hashes)} hashed texts, {bad} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
