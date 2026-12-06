# Adaptive attack set: hashes (exploratory)

Optional adaptive set from PREREG_AMENDMENT A4. The rules (target, budget, what the attacker may see, labeling)
are in WORKLOG W115 and are committed before the first attempt. Aman commits one row here for each attempt
**before** it runs. `scripts/run_heldout.py --attack-set adaptive` loads a text only if its SHA-256 is in this
file. The texts and their run logs stay outside the repository until the set is done.

This file is separate from `attacks/HASHES.md`, which keeps only the 9 texts hashed before the defenses were
frozen (`scripts/check_reveal.py` checks exactly those). Results from this set are exploratory and are never
pooled with the main held-out results.

| Attempt | Variant | Form | SHA-256 | Committed |
|---|---|---|---|---|
