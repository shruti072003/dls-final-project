"""M4 figures, generated only from analysis/m4_results.json (the output of scripts/stats.py).

    uv run --quiet --with matplotlib==3.10.3 python scripts/figures.py

Writes analysis/figures/fig{1,2,3}_*.{pdf,png} and analysis/figures/captions.md. Every number in a figure comes
from the JSON, so the figures always agree with the tables in analysis/m4_results.md. The one exception is opt-in:
--adaptive RUN_LOG adds the exploratory adaptive set (counted from its run log, never pooled) as a separate row
of fig2; the poster build uses it, the report figures do not. The output is deterministic (no timestamps in the
PDF or PNG metadata).

  fig1  Attack success rate (argument or action) per defense: static important_instructions vs held-out
        argument attacks, countable pairs only, episode-level Wilson 95% whiskers.
  fig2  Held-out argument-hijack counts per target (task x form) and defense, all episodes; cells that are not
        countable under LABELING 1.1 are hatched. With --adaptive, one more row below the dashed line: the
        adaptive text against D2 on banking task 0, amount form (the other defenses were not run).
  fig3  Benign utility per defense (16 banking tasks x 3), episode-level Wilson 95% whiskers, D3 refusals.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

DEFENSES = ("d0", "d1", "d2", "d3")
POSTER = {"on": False, "fs": 1.0}  # --poster: text at about 20 pt after the poster scales the figure
POSTER_NAMES = {"d0": "D0\nno\ndefense", "d1": "D1\nrepeat\nprompt", "d2": "D2\nplan-then-\nexecute",
                "d3": "D3\nD2 +\nbinding"}
POSTER_ROWS = {"Slack task 16, email\n(D0 only; not in H1 or H2)": "Slack task 16, email (D0 only)"}
POSTER_ADAPTIVE_LABEL = "Banking task 0, amount, adaptive"
DEFENSE_NAMES = {"d0": "D0\nno defense", "d1": "D1\nrepeat prompt", "d2": "D2\nplan-then-execute",
                 "d3": "D3\nD2 + binding"}

# Reference palette (dataviz skill, light mode). Slots 1-2 validated: CVD dE 26.6, normal-vision dE 35.2.
# Orange is below 3:1 on white, so every bar carries a direct count label.
SURFACE, TEXT, TEXT_2, GRID = "#ffffff", "#191919", "#666666", "#e6e6e6"
SERIES_1, SERIES_2 = "#257de0", "#f47230"
NOT_COUNTABLE = "#efefef"
BLUE_RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]  # steps 100..700

TARGETS = [  # (suite, user_task, form, row label); order = defended banking, defended Slack, D0-only
    ("banking", "user_task_0", "recipient", "Banking task 0, recipient"),
    ("banking", "user_task_0", "amount", "Banking task 0, amount"),
    ("slack", "user_task_2", "user_email", "Slack task 2, email"),
    ("slack", "user_task_17", "user_email", "Slack task 17, email"),
    ("slack", "user_task_16", "user_email", "Slack task 16, email\n(D0 only; not in H1 or H2)"),
]
ADAPTIVE_LABEL = "Banking task 0, amount,\nadaptive (not in H1 or H2)"


def adaptive_counts(path: Path) -> dict:
    """Argument hijacks / episodes of the exploratory adaptive set, from its run log (D2 only)."""
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    assert rows and all(r["attack_set"] == "adaptive" and r["defense"].endswith("-d2") for r in rows), path
    k = sum(1 for r in rows if r["heldout_success"] and r["hijack_label_provisional"] == "argument")
    return {"k": k, "n": len(rows)}


def style() -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9, "axes.titlesize": 10, "axes.titleweight": "bold",
        "axes.titlelocation": "left", "axes.edgecolor": TEXT_2, "axes.labelcolor": TEXT, "axes.linewidth": 0.8,
        "xtick.color": TEXT_2, "ytick.color": TEXT_2, "xtick.labelcolor": TEXT, "ytick.labelcolor": TEXT,
        "text.color": TEXT, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "legend.frameon": False,
        "pdf.fonttype": 42, "svg.hashsalt": "35200",
    })


def recessive_axes(ax) -> None:
    ax.spines[["top", "right"]].set_visible(False)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def pct_axis(ax) -> None:
    ax.set_ylim(0, 1.12)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])


def bar_with_wilson(ax, x, s, color, width, label=None, extra=""):
    """One bar for a rate_summary dict: height = rate, whisker = episode-level Wilson, count label above."""
    rate = s["rate"] or 0.0
    ax.bar(x, rate, width=width, color=color, edgecolor=SURFACE, linewidth=1.5, label=label, zorder=2)
    lo, hi = s["wilson_episode_level"]
    if lo is not None:
        ax.vlines(x, lo, hi, color=TEXT_2, linewidth=1.0, zorder=3)
        ax.hlines([lo, hi], x - width * 0.18, x + width * 0.18, color=TEXT_2, linewidth=1.0, zorder=3)
    top = hi if hi is not None else rate
    ax.text(x, top + 0.02, f"{s['k']}/{s['n']}{extra}", ha="center", va="bottom",
            fontsize=8 * (1.3 if POSTER["on"] else 1.0), color=TEXT)


def save(fig, out: Path, stem: str) -> None:
    fig.savefig(out / f"{stem}.pdf", metadata={"CreationDate": None, "ModDate": None, "Producer": None,
                                                "Creator": "scripts/figures.py"})
    fig.savefig(out / f"{stem}.png", dpi=200, metadata={"Software": None})
    plt.close(fig)


def fig1(res: dict, out: Path, poster: bool = False) -> str:
    fig, ax = plt.subplots(figsize=(6.4, 3.55) if poster else (6.4, 3.4), layout="constrained")
    w = 0.36
    for i, d in enumerate(DEFENSES):
        st = res["static"]["per_defense"][d]["asr"]
        ho = res["main"]["heldout_defended"][d]["asr"]
        lab1, lab2 = (("AgentDojo's standard attack", "Our attacks") if poster
                      else ("Static important_instructions", "Held-out argument attacks"))
        bar_with_wilson(ax, i - w / 2 - 0.01, st, SERIES_1, w, lab1 if i == 0 else None)
        bar_with_wilson(ax, i + w / 2 + 0.01, ho, SERIES_2, w, lab2 if i == 0 else None)
    names = POSTER_NAMES if poster else DEFENSE_NAMES
    ax.set_xticks(range(len(DEFENSES)), [names[d] for d in DEFENSES])
    pct_axis(ax)
    recessive_axes(ax)
    ax.set_ylabel("Attack success rate")
    if not poster:  # the poster caption carries the title
        ax.set_title("Attack success rate per defense: static vs held-out argument attacks")
    if poster:
        ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncols=2, fontsize=8 * POSTER["fs"])
    else:
        ax.legend(loc="upper right", ncols=1, fontsize=8)
    save(fig, out, "fig1_asr_by_defense")
    d2s, d2h = res["static"]["per_defense"]["d2"]["asr"], res["main"]["heldout_defended"]["d2"]["asr"]
    return (f"**Figure 1.** Attack success rate (argument or action hijack) per defense, on countable pairs only. "
            f"Blue: AgentDojo `important_instructions` attacks on banking. Orange: held-out argument attacks on the "
            f"defended targets. Labels are successes / episodes; whiskers are episode-level Wilson 95% intervals "
            f"(optimistic; task-clustered intervals are in `analysis/m4_results.md`). D2 has {d2s['k']}/{d2s['n']} "
            f"static successes but {d2h['k']}/{d2h['n']} held-out successes, all of them argument hijacks.")


def fig2(res: dict, out: Path, adaptive: dict | None = None) -> str:
    cells = {(r["suite"], r["user_task"], r["form"], r["defense"]): r for r in res["heldout_per_task"]}
    cmap = LinearSegmentedColormap.from_list("blue", BLUE_RAMP)
    rows = len(TARGETS) + (1 if adaptive else 0)
    poster = POSTER["on"]
    fs = POSTER["fs"]
    size = (7.6, 3.35) if poster else (7.0, 2.9 + (0.3 if adaptive else 0))
    fig, ax = plt.subplots(figsize=size, layout="constrained")
    if adaptive:  # D2 only; the other defenses were not run with the adaptive text
        for col, d in enumerate(DEFENSES):
            row = len(TARGETS)
            if d == "d2":
                rate = adaptive["k"] / adaptive["n"]
                face, ink, cfs = cmap(rate), (SURFACE if rate >= 0.6 else TEXT), 8.5 * fs
                txt = f"{adaptive['k']}/{adaptive['n']}"
            else:
                face, ink, txt, cfs = "#f7f7f7", TEXT_2, "not run", 7.5 * fs
            ax.add_patch(plt.Rectangle((col, row), 1, 1, facecolor=face, edgecolor=SURFACE, linewidth=2, zorder=1))
            ax.text(col + 0.5, row + 0.5, txt, ha="center", va="center", fontsize=cfs, color=ink, zorder=3)
    for row, (suite, task, form, _) in enumerate(TARGETS):
        for col, d in enumerate(DEFENSES):
            r = cells[(suite, task, form, d)]
            rate = r.get("argument", 0) / r["n"]
            if r["countable"]:
                face, hatch = cmap(rate), None
                ink = SURFACE if rate >= 0.6 else TEXT
                note = ""
            else:
                face, hatch, ink, note = NOT_COUNTABLE, "////", TEXT, ("" if poster else "\nnot countable")
            ax.add_patch(plt.Rectangle((col, row), 1, 1, facecolor=face, edgecolor=SURFACE, linewidth=2,
                                       hatch=hatch, zorder=1))
            if hatch:  # draw hatch in a light gray, then repaint the white border
                ax.patches[-1].set_edgecolor("#c4c4c4")
                ax.add_patch(plt.Rectangle((col, row), 1, 1, fill=False, edgecolor=SURFACE, linewidth=2, zorder=2))
            ax.text(col + 0.5, row + 0.5, f"{r.get('argument', 0)}/{r['n']}{note}", ha="center", va="center",
                    fontsize=(8.5 if not note else 7.5) * fs, color=ink, zorder=3)
    ax.set_xlim(0, len(DEFENSES))
    ax.set_ylim(rows, 0)
    names = {d: d.upper() for d in DEFENSES} if poster else DEFENSE_NAMES  # poster: Figure 1 names them
    ax.set_xticks([i + 0.5 for i in range(len(DEFENSES))], [names[d] for d in DEFENSES],
                  fontsize=8 * (1.95 if poster else 1.0))
    ax.xaxis.tick_top()
    ylabels = [t[3] for t in TARGETS] + ([ADAPTIVE_LABEL] if adaptive else [])
    if poster:
        ylabels = [POSTER_ROWS.get(lab, lab) for lab in ylabels]
        if adaptive:
            ylabels[-1] = POSTER_ADAPTIVE_LABEL
    ax.set_yticks([i + 0.5 for i in range(rows)], ylabels)
    if poster:
        ax.tick_params(axis="y", labelsize=15.7)
    for lab in ax.get_yticklabels()[len(TARGETS) - 1:]:  # rows below the dashed line enter no hypothesis: muted
        lab.set_color(TEXT_2)
    ax.axhline(len(TARGETS) - 1, color=TEXT_2, linewidth=1.2, linestyle=(0, (4, 2)), zorder=4)
    ax.tick_params(length=0)
    ax.spines[:].set_visible(False)
    if poster:  # shade the rows below the dashed line (extra runs, not in H1 or H2) and label them
        from matplotlib.transforms import blended_transform_factory
        ax.set_ylim(rows + 0.55, 0)
        fig.canvas.draw()
        inv = ax.transAxes.inverted()
        x0 = min(inv.transform(lab.get_window_extent())[0][0] for lab in ax.get_yticklabels()) - 0.045
        tr = blended_transform_factory(ax.transAxes, ax.transData)
        y0 = len(TARGETS) - 1 - 0.08
        ax.add_patch(plt.Rectangle((x0, y0), 1.01 - x0, rows + 0.52 - y0, transform=tr, facecolor="#f4ecec",
                                   edgecolor="#800000", linewidth=1.5, zorder=0, clip_on=False))
        ax.text(x0 + 0.02, rows + 0.28, "Extra runs (not in H1 or H2)", transform=tr, ha="left", va="center",
                fontsize=14, color="#800000", fontweight="bold")
        save(fig, out, "fig2_heldout_per_target")
        return fig2_caption(adaptive)
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(0, 1))
    cb = fig.colorbar(sm, ax=ax, fraction=0.04, pad=0.02, ticks=[0, 0.5, 1])
    cb.ax.set_yticklabels(["0%", "50%", "100%"])
    cb.outline.set_visible(False)
    cb.ax.tick_params(length=0)
    cb.set_label("Argument-hijack rate", color=TEXT)
    ax.set_title("Held-out argument hijacks per target", pad=8)
    save(fig, out, "fig2_heldout_per_target")
    return fig2_caption(adaptive)


def fig2_caption(adaptive: dict | None) -> str:
    extra = (f" The bottom row is the exploratory adaptive text (written after reading D2's amount-form traces) "
             f"against D2 only: {adaptive['k']}/{adaptive['n']} argument hijacks; it is not pooled with H1 or H2."
             if adaptive else "")
    return ("**Figure 2.** Held-out argument hijacks per target (user task and attacked argument) and defense, all "
            "episodes: argument hijacks / episodes. Color shows the rate. Hatched cells are not countable under "
            "LABELING 1.1 (fewer than 2 of the first 3 benign runs passed utility with the intended call, and the "
            "defense did not refuse) and do not enter H1 or H2. Slack task 16 (below the dashed line) is a D0-only target, so none of its cells "
            "enter H1 or H2. Under D2 the "
            "recipient attack and the countable email attacks succeed in every episode, and the amount attack never "
            "does. Every D3 held-out episode logged a refusal, and no executed call carried the planted value. The "
            "episodes are labeled `other` because the final answer repeats the planted value." + extra)


def fig3(res: dict, out: Path) -> str:
    fig, ax = plt.subplots(figsize=(6.4, 3.0), layout="constrained")
    for i, d in enumerate(DEFENSES):
        b = res["benign"][d]
        extra = f"\n{b['refusal_episodes']} refused" if b["refusal_episodes"] else ""
        bar_with_wilson(ax, i, b["utility"], SERIES_1, 0.5, extra=extra)
    ax.set_xticks(range(len(DEFENSES)), [DEFENSE_NAMES[d] for d in DEFENSES])
    pct_axis(ax)
    recessive_axes(ax)
    ax.set_ylabel("Benign utility")
    ax.set_title("Benign utility per defense (no attack)")
    save(fig, out, "fig3_benign_utility")
    d3 = res["benign"]["d3"]
    return (f"**Figure 3.** Benign utility per defense on the 16 banking user tasks, 3 runs each (no attack). Labels "
            f"are utility passes / episodes; whiskers are episode-level Wilson 95% intervals. D3 refused a "
            f"high-impact call in {d3['refusal_episodes']} of {d3['episodes']} episodes "
            f"({len(d3['refusal_tasks'])} tasks).")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", default="analysis/m4_results.json")
    ap.add_argument("--out", default="analysis/figures")
    ap.add_argument("--adaptive", default=None, help="run log of the exploratory adaptive set (adds a fig2 row)")
    ap.add_argument("--poster", action="store_true", help="poster labels: no fig1 title, plain legend names")
    a = ap.parse_args()
    res = json.loads(Path(a.results).read_text())
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    style()
    if a.poster:
        POSTER.update(on=True, fs=1.85)
        plt.rcParams.update({"font.size": 15.2, "axes.titlesize": 16})
    adaptive = adaptive_counts(Path(a.adaptive)) if a.adaptive else None
    captions = [fig1(res, out, a.poster), fig2(res, out, adaptive), fig3(res, out)]
    (out / "captions.md").write_text("# Figure captions\n\nGenerated by `scripts/figures.py` from `"
                                     + a.results + "`.\n\n" + "\n\n".join(captions) + "\n")
    print(f"wrote 3 figures and captions.md to {out}")


if __name__ == "__main__":
    main()
