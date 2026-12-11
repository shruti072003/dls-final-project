#!/usr/bin/env bash
# Build the 36 x 24 in poster PDF. Run from the repository root: poster/build.sh
# 1. Regenerate the figures from analysis/m4_results.json with scripts/figures.py, unchanged, but with
#    savefig.dpi = 600 so that the only raster (the Figure 2 colorbar) prints at 300 ppi or more, and with the
#    exploratory adaptive run (D2 only, not pooled) as a separate bottom row of Figure 2, and with poster labels
#    (no Figure 1 title, plain legend names).
# 2. Build poster/poster.pdf with latexmk.
# 3. Check the course print spec and fail if any point is not met: exactly 36 x 24 in (2592 x 1728 pt), one
#    page, PDF 1.4 (Acrobat 5 compatibility, as in Adobe's "High Quality Print" preset), all fonts embedded,
#    and every raster image at 300 ppi or more.
set -euo pipefail
cd "$(dirname "$0")/.."
mpl="$(mktemp -d)"
trap 'rm -rf "$mpl"' EXIT
echo "savefig.dpi: 600" > "$mpl/matplotlibrc"
MPLCONFIGDIR="$mpl" uv run --quiet --with matplotlib==3.10.3 python scripts/figures.py --out poster/figures \
  --adaptive attacks/heldout/adaptive/runs/adaptive-d2-final.jsonl --poster
latexmk -pdf -cd -interaction=nonstopmode -silent poster/poster.tex
pdf=poster/poster.pdf
fail=0
info="$(pdfinfo "$pdf")"
grep -q '^Pages: *1$' <<<"$info" || { echo "FAIL: poster is not one page"; fail=1; }
grep -q '^Page size: *2592 x 1728 pts' <<<"$info" || { echo "FAIL: page size is not 36 x 24 in"; fail=1; }
grep -q '^PDF version: *1.4$' <<<"$info" || { echo "FAIL: PDF version is not 1.4"; fail=1; }
if pdffonts "$pdf" | awk 'NR>2 && $(NF-4)!="yes"' | grep -q .; then echo "FAIL: a font is not embedded"; fail=1; fi
low="$(pdfimages -list "$pdf" | awk 'NR>2 && ($13<300 || $14<300)')"
[ -z "$low" ] || { echo "FAIL: image below 300 ppi:"; echo "$low"; fail=1; }
grep -E 'Pages|Page size|PDF version' <<<"$info"
echo "Image ppi: $(pdfimages -list "$pdf" | awk 'NR>2{print $13}' | sort -un | tr '\n' ' ')"
[ "$fail" -eq 0 ] && echo "Print spec: OK" || { echo "Print spec: FAILED"; exit 1; }
