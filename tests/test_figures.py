"""scripts/figures.py builds the 3 figures and the captions from the stats JSON (skipped without matplotlib)."""

import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("matplotlib")
ROOT = Path(__file__).parents[1]


def test_figures_build_and_captions_use_the_json(tmp_path):
    subprocess.run([sys.executable, str(ROOT / "scripts" / "figures.py"), "--out", str(tmp_path),
                    "--results", str(ROOT / "analysis" / "m4_results.json")], check=True, cwd=ROOT)
    for stem in ("fig1_asr_by_defense", "fig2_heldout_per_target", "fig3_benign_utility"):
        assert (tmp_path / f"{stem}.pdf").stat().st_size > 0 and (tmp_path / f"{stem}.png").stat().st_size > 0
    captions = (tmp_path / "captions.md").read_text()
    assert "0/63 static successes but 21/30 held-out successes" in captions
    assert "24 of 48 episodes" in captions
