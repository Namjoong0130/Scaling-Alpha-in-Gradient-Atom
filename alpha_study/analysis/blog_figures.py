"""Figures for the project blog (docs/), drawn only from the CSV/JSON in findings/.

  python alpha_study/analysis/blog_figures.py          # writes docs/assets/fig/*.png

Dark theme to match the blog. Palette: validated dark steps (surface #14161a).
"""
import csv
import json
import math
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402,F401
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
F = ROOT / "findings"
OUT = ROOT / "docs" / "assets" / "fig"

BG = "#14161a"
INK = "#e8e8e8"
INK2 = "#9c9c9c"
GRID = "#2a2d33"
MUTED = "#5f6670"
BLUE = "#338ced"     # form atoms / toward
ORANGE = "#e76624"   # knowledge atoms / away
AQUA, YELLOW, MAGENTA = "#00a888", "#d28e05", "#e24d8b"  # none types
BLUE_SEQ = ["#84b9f3", "#338ced", "#1b64be"]  # one-way < both (ordinal)

NAME = {"refusal": "clarify", "arith": "arithmetic", "classify": "classify", "code": "code",
        "fact": "fact", "grammar": "grammar", "list": "list", "message": "message",
        "rewrite": "rewrite", "style": "style", "units": "units"}
FORM_ORDER = ["refusal", "message", "list", "style", "classify", "code"]
KNOW_ORDER = ["rewrite", "grammar", "fact", "arith", "units"]

plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
    "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.edgecolor": GRID, "font.size": 10.5, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlecolor": INK, "axes.spines.top": False, "axes.spines.right": False,
    "legend.frameon": False, "legend.labelcolor": INK, "font.family": "DejaVu Sans",
})


def rows(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fnum(s):
    return float(s) if s not in ("", None) else math.nan


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, dpi=200, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)
    print("->", OUT / name)


def log_alpha_axis(ax, lo=0.1, hi=100):
    ax.set_xscale("log")
    ax.set_xlim(lo, hi)
    ticks = [t for t in [0.1, 0.3, 1, 3, 10, 30, 100] if lo <= t <= hi]
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{t:g}" for t in ticks])
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("steering scale α (log)")


def window_rows(ax, items, color_of):
    """items: list of dicts with label, on, col, has, note. Draws bars or ○/✕ markers."""
    for i, it in enumerate(items):
        y = len(items) - 1 - i
        if it is None:  # spacer row
            continue
        if it["has"]:
            ax.plot([it["on"], it["col"]], [y, y], color=color_of(it), lw=7,
                    solid_capstyle="round", zorder=3)
        else:
            ax.plot([min(it["on"], it["col"]), max(it["on"], it["col"])], [y, y],
                    color=MUTED, lw=1, ls=":", zorder=2)
            ax.scatter([it["on"]], [y], s=46, facecolor="none", edgecolor=INK2, lw=1.4, zorder=4)
            ax.scatter([it["col"]], [y], s=46, marker="x", color=INK2, lw=1.6, zorder=4)
        if it.get("note"):
            ax.text(1.01, y, it["note"], transform=ax.get_yaxis_transform(), va="center",
                    fontsize=9, color=INK2)
    ax.set_yticks(range(len(items)))
    ax.set_yticklabels([it["label"] if it else "" for it in reversed(items)])
    ax.set_ylim(-0.7, len(items) - 0.3)
    ax.tick_params(axis="y", length=0)


# ---------------------------------------------------------------- RQ1 (phase 2)
def fig_rq1():
    names = {54: "54 clarify", 184: "184 clarify", 42: "42 code", 56: "56 short fact",
             155: "155 rewrite", 68: "68 speed/time"}
    w = {(int(r["atom"]), r["kind"]): r for r in rows(F / "rq1_fixed_alpha/phase2_sampling/windows.csv")}
    items = []
    for a in [54, 184, 42, 56, 155, 68]:
        for k in ["toward", "away"]:
            r = w[(a, k)]
            on, col = float(r["alpha_on"]), float(r["alpha_collapse"])
            has = r["has_window"] == "True"
            items.append(dict(label=f"{names[a]} · {k}", on=on, col=col, has=has,
                              note=f"[{on:g}, {col:g})" if has else f"none ({on:g} / {col:g})"))
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    ax.axvspan(3, 5, color=BLUE, alpha=0.13, lw=0, zorder=1)
    ax.text(3.9, 11.55, "α = 3–5", ha="center", color=BLUE, fontsize=9, fontweight="bold")
    window_rows(ax, items, lambda it: BLUE)
    log_alpha_axis(ax, 0.1, 100)
    ax.legend(handles=[Line2D([], [], color=BLUE, lw=7, label="usable window [α_on, α_col)"),
                       Line2D([], [], marker="o", ls="", mfc="none", mec=INK2, label="effect onset (no window)"),
                       Line2D([], [], marker="x", ls="", color=INK2, label="collapse onset")],
              loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=3, fontsize=9)
    ax.set_title("RQ1 · 6 atoms × 2 directions (phase 2)", loc="left")
    save(fig, "rq1_windows.png")


# ---------------------------------------------------------------- RQ2 core windows
def core_rows():
    return [r for r in rows(F / "rq2_controllable_atoms/classification/table.csv") if r["set"] == "core"]


def fig_core_windows():
    t = core_rows()
    order = {f: i for i, f in enumerate(FORM_ORDER + KNOW_ORDER)}
    t.sort(key=lambda r: (order[r["family"]], int(r["atom"]), r["direction"] != "toward"))
    items = []
    for r in t:
        has = r["has_window"] == "True"
        on, col = float(r["alpha_on"]), float(r["alpha_collapse"])
        note = f"effect {r['effect_sign'].replace('-', '−')}" if has else r["none_type"].replace("together", "simultaneous")
        items.append(dict(label=f"{r['atom']} {NAME[r['family']]} · {r['direction']}", on=on, col=col,
                          has=has, note=note, form=r["prior_label"].startswith("form")))
    n_form = sum(it["form"] for it in items)
    items = items[:n_form] + [None] + items[n_form:]
    fig, ax = plt.subplots(figsize=(8.2, 11.8))
    window_rows(ax, items, lambda it: BLUE if it["form"] else ORANGE)
    y_gap = len(items) - 1 - n_form
    ax.axhline(y_gap + 0.5, color=INK2, lw=0.8, ls="--")
    ax.text(0.105, len(items) - 0.2, "FORM atoms (how to answer)", color=BLUE, fontsize=9.5,
            fontweight="bold", va="bottom")
    ax.text(0.105, y_gap - 0.05, "KNOWLEDGE / SKILL atoms (what to answer)",
            color=ORANGE, fontsize=9.5, fontweight="bold", va="center")
    log_alpha_axis(ax, 0.1, 100)
    ax.set_ylim(-0.7, len(items) + 0.6)
    ax.legend(handles=[Line2D([], [], color=BLUE, lw=7, label="window · form"),
                       Line2D([], [], color=ORANGE, lw=7, label="window · knowledge"),
                       Line2D([], [], marker="o", ls="", mfc="none", mec=INK2, label="effect onset"),
                       Line2D([], [], marker="x", ls="", color=INK2, label="collapse onset")],
              loc="upper center", bbox_to_anchor=(0.5, -0.04), ncol=4, fontsize=9)
    ax.set_title("RQ2 core set · usable window of all 46 directions", loc="left")
    save(fig, "rq2_core_windows.png")


# ---------------------------------------------------------------- classes & none types
def fig_classes():
    t = core_rows()
    atoms = {}
    for r in t:
        atoms[r["atom"]] = ("form" if r["prior_label"].startswith("form") else "knowledge", r["atom_class"])
    cnt = Counter(atoms.values())
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.4), gridspec_kw=dict(width_ratios=[1, 1.15], wspace=0.45))

    cls = [("both", "bidirectional", BLUE_SEQ[2]), ("one", "one-way", BLUE_SEQ[0]), ("none", "none", MUTED)]
    groups = [("form", "Form (12)"), ("knowledge", "Knowledge (11)")]
    for gi, (g, glabel) in enumerate(groups):
        left = 0
        y = 1 - gi
        for key, lab, col in cls:
            v = cnt[(g, key)]
            if v:
                a1.barh(y, v, left=left, color=col, height=0.55, edgecolor=BG, lw=2)
                a1.text(left + v / 2, y, f"{lab}\n{v}" if v >= 3 else str(v), ha="center", va="center",
                        fontsize=8.5, color="#ffffff" if key != "one" else "#0c1a2b")
                left += v
    a1.set_yticks([1, 0])
    a1.set_yticklabels([g[1] for g in groups])
    a1.tick_params(axis="y", length=0)
    a1.set_xlabel("atoms")
    a1.set_xlim(0, 12)
    a1.set_title("(a) Atom class by family (core 23)", loc="left")
    a1.legend(handles=[Patch(color=c, label=l) for _, l, c in cls], loc="upper center",
              bbox_to_anchor=(0.5, -0.28), ncol=3, fontsize=9)

    wide = [r for r in rows(F / "rq2_controllable_atoms/classification/table.csv") if r["set"] == "wide"]
    types = [("saturated", "saturated", AQUA), ("leak", "leak", YELLOW), ("together", "simultaneous", MAGENTA)]
    sets = [("Core (46 dirs)", t), ("Random (70 dirs)", wide)]
    for si, (lab, rs) in enumerate(sets):
        y = 1 - si
        n = len(rs)
        c = Counter(r["none_type"] for r in rs if r["has_window"] != "True")
        win = sum(r["has_window"] == "True" for r in rs)
        left = 0
        a2.barh(y, win / n, left=0, color=BLUE, height=0.55, edgecolor=BG, lw=2)
        a2.text(win / n / 2, y, f"window\n{win}", ha="center", va="center", fontsize=8.5, color="#ffffff")
        left = win / n
        for key, tl, col in types:
            v = c[key]
            if v:
                a2.barh(y, v / n, left=left, color=col, height=0.55, edgecolor=BG, lw=2)
                a2.text(left + v / n / 2, y, str(v), ha="center", va="center", fontsize=8.5, color="#111")
                left += v / n
    a2.set_yticks([1, 0])
    a2.set_yticklabels([s[0] for s in sets])
    a2.tick_params(axis="y", length=0)
    a2.set_xlim(0, 1)
    a2.set_xticks([0, 0.25, 0.5, 0.75, 1])
    a2.set_xticklabels(["0", "25%", "50%", "75%", "100%"])
    a2.set_title("(b) What happens to each direction", loc="left")
    a2.legend(handles=[Patch(color=BLUE, label="has window")] + [Patch(color=c, label=l) for _, l, c in types],
              loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=4, fontsize=9)
    a2.text(1.0, -0.62, "random set has no base judge, so 'saturated' cannot be assigned there",
            ha="right", fontsize=8, color=INK2, transform=a2.get_yaxis_transform())
    save(fig, "rq2_classes.png")


# ---------------------------------------------------------------- base rate & spearman
def fig_criteria():
    t = core_rows()
    atoms = {}
    for r in t:
        atoms[r["atom"]] = dict(base=float(r["base_rate"]), cls=r["atom_class"],
                                form=r["prior_label"].startswith("form"))
    crit = json.loads((F / "rq2_controllable_atoms/criteria/criteria.json").read_text(encoding="utf-8"))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 3.8), gridspec_kw=dict(width_ratios=[1.2, 1], wspace=0.55))

    ylev = {"both": 2, "one": 1, "none": 0}
    a1.axvspan(0.1, 0.9, color=BLUE, alpha=0.10, lw=0)
    a1.text(0.5, 2.55, "headroom 0.1 < base < 0.9", ha="center", color=BLUE, fontsize=9)
    total = Counter((d["cls"], round(d["base"], 1)) for d in atoms.values())
    jitter = Counter()
    for a, d in sorted(atoms.items(), key=lambda kv: kv[1]["base"]):
        key = (d["cls"], round(d["base"], 1))
        k = jitter[key]
        jitter[key] += 1
        y = ylev[d["cls"]] + (k - (total[key] - 1) / 2) * 0.14
        a1.scatter(d["base"], y, s=60, color=BLUE if d["form"] else ORANGE, edgecolor=BG, lw=1.5, zorder=3)
    a1.set_yticks([2, 1, 0])
    a1.set_yticklabels(["bidirectional", "one-way", "none"])
    a1.set_ylim(-0.6, 2.8)
    a1.set_xlim(-0.05, 1.05)
    a1.set_xlabel("clean base rate of the behaviour")
    a1.grid(axis="x", color=GRID)
    a1.tick_params(axis="y", length=0)
    a1.set_title("(a) Base rate vs atom class", loc="left")
    a1.legend(handles=[Line2D([], [], marker="o", ls="", color=BLUE, label="form"),
                       Line2D([], [], marker="o", ls="", color=ORANGE, label="knowledge")],
              loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, fontsize=9)

    labels = {"coherence": "coherence", "base_rate": "base rate", "mean_coeff": "mean coeff.",
              "kl_slope": "KL slope", "n_active": "# active docs", "v_norm": "‖v‖",
              "kl_ratio_med": "KL selectivity"}
    sp = crit["spearman_direction_level"]
    vals = sorted(((labels[m], sp[f"core | all | {m}"]) for m in labels), key=lambda kv: kv[1]["rho"])
    ys = list(range(len(vals)))[::-1]
    for y, (lab, d) in zip(ys, vals):
        sig = d["p"] < 0.05
        a2.barh(y, d["rho"], color=BLUE if sig else MUTED, height=0.6)
        a2.text(d["rho"] + (-0.02 if d["rho"] < 0 else 0.02), y, f"{d['rho']:+.2f}",
                ha="right" if d["rho"] < 0 else "left", va="center", fontsize=8.5, color=INK)
    a2.axvline(0, color=INK2, lw=0.8)
    a2.set_yticks(ys)
    a2.set_yticklabels([v[0] for v in vals])
    a2.set_xlim(-0.6, 0.35)
    a2.tick_params(axis="y", length=0)
    a2.set_xlabel("Spearman ρ with window width (46 dirs)")
    a2.set_title("(b) Dictionary statistics vs width", loc="left")
    a2.legend(handles=[Patch(color=BLUE, label="p < 0.05"), Patch(color=MUTED, label="n.s.")],
              loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, fontsize=9)
    save(fig, "rq2_criteria.png")


# ---------------------------------------------------------------- length rule
def fig_length():
    crit = json.loads((F / "rq2_controllable_atoms/criteria/criteria.json").read_text(encoding="utf-8"))
    rs = [r for r in crit["length_direction"]["rows"] if r["more_behavior_dir"]]
    rs.sort(key=lambda r: r["len_away"] / r["len_toward"])
    fig, ax = plt.subplots(figsize=(7.6, 3.9))
    for y, r in enumerate(rs):
        ax.plot([r["len_toward"], r["len_away"]], [y, y], color=GRID, lw=2, zorder=1)
        for d, col in (("toward", BLUE), ("away", ORANGE)):
            x = r[f"len_{d}"]
            ring = d == r["more_behavior_dir"]
            ax.scatter(x, y, s=95 if ring else 70, color=col, zorder=3,
                       edgecolor=INK if ring else BG, lw=2 if ring else 1.5)
    ax.axvline(1, color=INK2, lw=1, ls="--")
    ax.text(1.0, len(rs) - 0.35, "same length as clean", color=INK2, fontsize=8.5, ha="center")
    ax.set_xscale("log")
    ticks = [0.5, 0.75, 1, 1.5, 2, 3]
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{t:g}×" for t in ticks])
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xlim(0.45, 3.2)
    ax.set_yticks(range(len(rs)))
    ax.set_yticklabels([f"{r['atom']} {NAME.get(r['family'], r['family'])}" for r in rs])
    ax.set_ylim(-0.6, len(rs) - 0.1)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color=GRID)
    ax.set_axisbelow(True)
    ax.set_xlabel("steered length / clean length (median over α = 0.5, 1, 2)")
    ax.legend(handles=[Line2D([], [], marker="o", ls="", color=BLUE, label="toward"),
                       Line2D([], [], marker="o", ls="", color=ORANGE, label="away"),
                       Line2D([], [], marker="o", ls="", mfc="none", mec=INK, mew=2,
                              label="direction that increases the behaviour")],
              loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=3, fontsize=9)
    ax.set_title("Length rule · the behaviour grows on the longer side (8 / 8)", loc="left")
    save(fig, "rq2_length.png")


if __name__ == "__main__":
    fig_rq1()
    fig_core_windows()
    fig_classes()
    fig_criteria()
    fig_length()
