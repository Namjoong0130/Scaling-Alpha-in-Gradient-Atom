"""Step 4 - RQ1 analysis on the judge results: is one fixed alpha (or one fixed KL) inside every usable window?

  python alpha_study/analysis/rq1_windows.py --judge-out alpha_study/judge_sampling --results alpha_study/results_sampling

Inputs : <judge-out>/summary.json and points.csv (from judge/judge_analyze.py), <results>/atom_XXXX.json (v_norm etc.)
Outputs: <judge-out>/rq1/
  windows.csv        alpha_on / alpha_collapse / window per (atom, direction), on the alpha axis and the KL axis
  rq1_summary.json   spread of onset & collapse across combos, best single alpha / KL (how many windows it hits),
                     leave-one-combo-out check, where KL = 0.3 lands, rank correlations
  windows.png        usable windows on the alpha axis and on the KL axis

Window = [alpha_on, alpha_collapse); no collapse inside the grid -> open to the right.
"""
from __future__ import annotations
import argparse, csv, json, math
from pathlib import Path
import numpy as np

FLOOR = 5e-4          # KL values below this are drawn / logged at this floor


def spearman(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) < 3 or np.std(x) == 0 or np.std(y) == 0:
        return None
    rx, ry = [np.argsort(np.argsort(v)).astype(float) for v in (x, y)]
    return float(np.corrcoef(rx, ry)[0, 1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--judge-out", default="alpha_study/judge_sampling")
    ap.add_argument("--results", default="alpha_study/results_sampling")
    ap.add_argument("--kl-ref", type=float, default=0.3, help="KL value to report explicitly (the report's budget)")
    a = ap.parse_args()
    jo = Path(a.judge_out); out = jo / "rq1"; out.mkdir(exist_ok=True)
    summ = json.loads((jo / "summary.json").read_text())
    pts = list(csv.DictReader(open(jo / "points.csv")))
    meta = {}
    for f in Path(a.results).glob("atom_*.json"):
        r = json.loads(f.read_text()); meta[r["atom_idx"]] = dict(v_norm=r.get("v_norm"), coherence=r.get("coherence"))

    # ---- windows on both axes
    rows, W = [], {}
    for key, s in summ.items():
        atom, kind = key.split("_"); atom = int(atom)
        on, col = s["alpha_on"], s["alpha_collapse"]
        r = dict(atom=atom, kind=kind,
                 alpha_on=on and on["alpha"], kl_on=on and max(on["kl"], FLOOR), direction=on and on["direction"],
                 alpha_collapse=col and col["alpha"], kl_collapse=col and max(col["kl"], FLOOR),
                 has_window=bool(s["window"]))
        rows.append(r)
        if s["window"]:
            W[key] = dict(alpha=(on["alpha"], col["alpha"] if col else math.inf),
                          KL=(max(on["kl"], FLOOR), max(col["kl"], FLOOR) if col else math.inf))
    with open(out / "windows.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

    res = dict(n_combos=len(rows), n_with_window=len(W), spread={}, scan={}, loo={}, kl_ref={}, correlation={})

    # ---- spread of the event points across combos
    for ev in ("on", "collapse"):
        for ax, col in (("alpha", f"alpha_{ev}"), ("KL", f"kl_{ev}")):
            v = [r[col] for r in rows if r[col]]
            if len(v) >= 2:
                res["spread"][f"{ev}_{ax}"] = dict(n=len(v), min=min(v), max=max(v), ratio=max(v) / min(v),
                                                  sd_log10=float(np.std(np.log10(v))))

    # ---- one fixed value for everybody: how many windows contain it?
    def hits(c, ax, keys=None):
        return [k for k, wv in W.items() if (keys is None or k in keys) and wv[ax][0] <= c < wv[ax][1]]
    grids = dict(alpha=np.logspace(-2, 2.3, 3000), KL=np.logspace(-3.3, 1.5, 3000))
    for ax, grid in grids.items():
        cnt = np.array([len(hits(c, ax)) for c in grid])
        if cnt.max() == 0:
            res["scan"][ax] = dict(best_count=0); continue
        sel = grid[cnt == cnt.max()]
        res["scan"][ax] = dict(best_count=int(cnt.max()), of=len(rows), best_range=[float(sel.min()), float(sel.max())],
                               members=hits(float(sel[0]), ax))
        # leave-one-combo-out: pick the best value on the other combos, test on the held-out one
        ok = 0
        for held in summ:
            others = [k for k in summ if k != held]
            c2 = np.array([len(hits(c, ax, others)) for c in grid])
            s2 = grid[c2 == c2.max()]; pick = float(np.sqrt(s2.min() * s2.max()))
            ok += held in W and W[held][ax][0] <= pick < W[held][ax][1]
        res["loo"][ax] = dict(success=int(ok), of=len(summ))
    grid_alphas = sorted({float(p["alpha"]) for p in pts})
    res["scan"]["per_grid_alpha"] = {f"{al:g}": len(hits(al, "alpha")) for al in grid_alphas}
    res["kl_ref"] = dict(value=a.kl_ref, hits=hits(a.kl_ref, "KL"))

    # ---- correlations
    def f(x): return float(x) if x not in ("", None, "nan") else None
    for m in ("effect", "collapse"):
        xa, xk, y = [], [], []
        for p in pts:
            v = f(p[m])
            if v is None or v != v: continue
            xa.append(math.log10(float(p["alpha"]))); xk.append(math.log10(max(f(p["kl"]) or 0, FLOOR)))
            y.append(abs(v) if m == "effect" else v)
        res["correlation"][f"{m}_vs_log_alpha"] = spearman(xa, y)
        res["correlation"][f"{m}_vs_log_KL"] = spearman(xk, y)
    for ev in ("alpha_on", "alpha_collapse"):
        sel = [r for r in rows if r[ev] and meta.get(r["atom"], {}).get("v_norm")]
        res["correlation"][f"log_{ev}_vs_log_v_norm"] = spearman([math.log10(r[ev]) for r in sel],
                                                                 [math.log10(meta[r["atom"]]["v_norm"]) for r in sel])
        sel2 = [r for r in sel if meta[r["atom"]].get("coherence") is not None]
        res["correlation"][f"log_{ev}_vs_coherence"] = spearman([math.log10(r[ev]) for r in sel2],
                                                                [meta[r["atom"]]["coherence"] for r in sel2])
        res["correlation"][f"n_{ev}"] = len(sel)
    (out / "rq1_summary.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str))

    # ---- figure (English labels: no CJK font needed on the server)
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 2, figsize=(12, 0.45 * len(rows) + 1.6), sharey=True)
    order = sorted(rows, key=lambda r: (r["atom"], r["kind"]))[::-1]
    for ax_i, (ax_name, lo_k, hi_k, xlab, xlim) in enumerate((("alpha", "alpha_on", "alpha_collapse", "steering scale alpha", (0.01, 300)),
                                                             ("KL", "kl_on", "kl_collapse", "KL(clean||steered) [nats/token]", (3e-4, 50)))):
        ax = axs[ax_i]
        for y, r in enumerate(order):
            if r["has_window"]:
                ax.plot([r[lo_k], r[hi_k] or xlim[1]], [y, y], lw=7, color="#2a78d6", alpha=0.8, solid_capstyle="butt")
            if r[lo_k]: ax.plot(r[lo_k], y, "o", mfc="white", mec="black", ms=7)
            if r[hi_k]: ax.plot(r[hi_k], y, "X", color="#c0392b", ms=8)
        best = res["scan"].get(ax_name, {})
        if best.get("best_count"):
            ax.axvspan(*best["best_range"], color="#f2a541", alpha=0.3, lw=0)
            ax.set_title(f"{ax_name} axis: best single value hits {best['best_count']}/{len(rows)} windows", fontsize=10, loc="left")
        if ax_name == "KL":
            ax.axvline(a.kl_ref, color="#c60f65", lw=1); ax.text(a.kl_ref * 1.05, len(rows) - 0.6, f"KL {a.kl_ref:g}", color="#c60f65", fontsize=8)
        ax.set_xscale("log"); ax.set_xlim(*xlim); ax.set_xlabel(xlab); ax.grid(True, axis="x", alpha=0.3)
        for s in ("top", "right"): ax.spines[s].set_visible(False)
    axs[0].set_yticks(range(len(order))); axs[0].set_yticklabels([f"atom {r['atom']} {r['kind']}" for r in order], fontsize=9)
    axs[0].set_ylim(-0.7, len(order) - 0.3)
    fig.suptitle("Usable window [effect onset (o), collapse (x)) per atom and direction", x=0.01, ha="left", fontsize=11)
    fig.tight_layout(); fig.savefig(out / "windows.png", dpi=160)

    print(f"windows: {len(W)}/{len(rows)} combos")
    for ax in ("alpha", "KL"):
        s = res["scan"].get(ax, {})
        if s.get("best_count"):
            print(f"best single {ax}: {s['best_range'][0]:.3g}-{s['best_range'][1]:.3g} hits {s['best_count']}/{len(rows)}; "
                  f"leave-one-out {res['loo'][ax]['success']}/{len(rows)}")
    print(f"KL {a.kl_ref:g} hits {len(res['kl_ref']['hits'])}/{len(rows)}")
    print("->", out)


if __name__ == "__main__":
    main()
