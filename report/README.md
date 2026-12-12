# Report

LaTeX source of the final report. Build from the repository root:

    latexmk -pdf -cd report/main.tex

The format is ACM conference proceedings (`acmart`, `sigconf`, two columns); the course limit is 5–8 pages. The layout follows the TA paper structure: the body (sections 1–6, through the
conclusion) stays within 8 pages, and sections 7–9 (author contributions, AI use, code) and the references follow it.
`methods.tex` is section 3 and includes `threat_model.tex` (3.1), `attacks.tex` (3.2.1), `blinding.tex` (3.5) and
`labeling.tex` (3.6).

| File | Owner |
|---|---|
| `sections/threat_model.tex`, `sections/attacks.tex`, `sections/blinding.tex`, `sections/labeling.tex` | Aman |
| `sections/methods.tex`, `sections/results.tex` | Shruti |
| `sections/intro.tex`, `sections/related_work.tex`, `sections/discussion.tex`, `sections/conclusion.tex`, `sections/backmatter.tex`, `main.tex` (abstract) | Both |
| `refs.bib` | Both |

Each section file starts with a comment that lists what the section must cover. Edit only your own files, so
that the branches do not conflict. Numbers come from `analysis/m4_results.md` (`scripts/stats.py`), and figures
and captions from `analysis/figures/` (`scripts/figures.py`). Do not type numbers that a script produces.
