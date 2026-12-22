"""Build the arXiv source bundle from report/.

Run from the repository root after a normal build (latexmk -pdf -cd report/main.tex), so that main.bbl exists:

    python3 report/make_arxiv.py

Output: report/arxiv_build/ (source tree) and report/arxiv_build.tar.gz (upload file).
The script removes all LaTeX comments, copies only the figures that the paper uses into figures/, includes
main.bbl (arXiv requires the .bbl name to match main.tex), compiles the bundle in a clean folder, and checks
the arXiv file-name rules. It stops with an error if a check fails, and warns if a \\todo is still used.
"""

import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

REPORT = Path(__file__).resolve().parent
FIGURES = REPORT.parent / "analysis" / "figures"
OUT = REPORT / "arxiv_build"
TARBALL = REPORT / "arxiv_build.tar.gz"
NAME_OK = re.compile(r"^[A-Za-z0-9_+\-.,=/]+$")


def strip_comments(text: str) -> str:
    """Remove LaTeX comments. Keep an escaped \\% and keep a bare % at a line end (it stops a space)."""
    out = []
    for line in text.splitlines():
        m = re.search(r"(?<!\\)%", line)
        if m is None:
            out.append(line)
            continue
        code = line[: m.start()]
        if code.strip() == "":
            continue  # full-line comment
        # A trailing comment after code: keep the % so that the end of line still produces no space.
        out.append(code + "%" if not code.endswith(" ") else code.rstrip())
    return "\n".join(out) + "\n"


def main() -> None:
    bbl = REPORT / "main.bbl"
    if not bbl.exists():
        sys.exit("main.bbl is missing: build the paper first (latexmk -pdf -cd report/main.tex).")
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "sections").mkdir(parents=True)
    (OUT / "figures").mkdir()

    tex_files = [REPORT / "main.tex", *sorted((REPORT / "sections").glob("*.tex"))]
    used_figs = set()
    todos = []
    for src in tex_files:
        text = strip_comments(src.read_text())
        if src.name == "main.tex":
            text = text.replace("\\graphicspath{{../analysis/figures/}}", "\\graphicspath{{figures/}}")
        used_figs.update(re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", text))
        body = text.replace("\\newcommand{\\todo}", "")
        todos += [f"{src.name}: {t}" for t in re.findall(r"\\todo\{([^}]*)\}", body)]
        dest = OUT / src.relative_to(REPORT)
        dest.write_text(text)
    for fig in sorted(used_figs):
        shutil.copy2(FIGURES / fig, OUT / "figures" / fig)
    shutil.copy2(bbl, OUT / "main.bbl")

    # Checks: file names, no absolute or parent paths, no comments left.
    for f in OUT.rglob("*"):
        rel = f.relative_to(OUT).as_posix()
        if not NAME_OK.match(rel):
            sys.exit(f"File name not allowed by arXiv: {rel}")
    for f in OUT.rglob("*.tex"):
        t = f.read_text()
        if re.search(r"\{/|\.\./", t):
            sys.exit(f"Absolute or parent path in {f.relative_to(OUT)}")
        if re.search(r"(?m)^\s*%", t):
            sys.exit(f"Comment line left in {f.relative_to(OUT)}")

    # Compile in a clean copy, as arXiv does, from the root of the upload.
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "src"
        shutil.copytree(OUT, work)
        for _ in range(3):
            r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "main.tex"], cwd=work,
                               capture_output=True, text=True)
        log = (work / "main.log").read_text(errors="replace")
        if r.returncode != 0 or not (work / "main.pdf").exists():
            sys.exit("The bundle does not compile; see main.log in a manual run.")
        problems = [l for l in log.splitlines() if re.search(r"undefined|Overfull \\vbox|Citation .* undefined", l)]
        pages = subprocess.run(["pdfinfo", str(work / "main.pdf")], capture_output=True, text=True).stdout
        pages = re.search(r"Pages:\s+(\d+)", pages).group(1)
        shutil.copy2(work / "main.pdf", REPORT / "arxiv_preview.pdf")

    with tarfile.open(TARBALL, "w:gz") as tar:
        for f in sorted(OUT.rglob("*")):
            if f.is_file():
                tar.add(f, arcname=f.relative_to(OUT).as_posix())

    print(f"Bundle: {OUT.relative_to(REPORT.parent)} ({sum(1 for f in OUT.rglob('*') if f.is_file())} files)")
    print(f"Upload file: {TARBALL.relative_to(REPORT.parent)}")
    print(f"Preview PDF: {(REPORT / 'arxiv_preview.pdf').relative_to(REPORT.parent)} ({pages} pages)")
    print(f"Figures: {', '.join(sorted(used_figs))}")
    print("LaTeX problems: " + ("none" if not problems else "; ".join(problems[:5])))
    if todos:
        print("WARNING: \\todo still used, fix before upload: " + "; ".join(todos))


if __name__ == "__main__":
    main()
