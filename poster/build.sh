#!/usr/bin/env bash
# Build the 36 x 24 in poster PDF. Run from the repository root: poster/build.sh
# 1. Regenerate the figures from analysis/m4_results.json with scripts/figures.py, unchanged, but with
#    savefig.dpi = 600 so that the only raster (the Figure 2 colorbar) prints at 300 ppi or more.
# 2. Build poster/poster.pdf with latexmk and check its page size.
set -euo pipefail
cd "$(dirname "$0")/.."
mpl="$(mktemp -d)"
trap 'rm -rf "$mpl"' EXIT
echo "savefig.dpi: 600" > "$mpl/matplotlibrc"
MPLCONFIGDIR="$mpl" uv run --quiet --with matplotlib==3.10.3 python scripts/figures.py --out poster/figures
latexmk -pdf -cd -interaction=nonstopmode -silent poster/poster.tex
pdfinfo poster/poster.pdf | grep -E "Pages|Page size"
