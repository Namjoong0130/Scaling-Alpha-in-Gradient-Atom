"""Phase 3 classification table: one row per (atom, direction), one class per atom.

  python alpha_study/analysis/p3_table.py --core-results alpha_study/results_p3_core --core-judge alpha_study/judge_p3_core \
      --wide-results alpha_study/results_p3_wide --wide-judge alpha_study/judge_p3_wide \
      --res ~/nj/gradient_atoms/results_5000 [--res2 ~/nj/gradient_atoms/results] [--out alpha_study/analysis/p3]

Inputs are judge_analyze.py outputs (summary.json, points.csv) and the sample_sweep result files.
Columns per direction: alpha_on, alpha_collapse, window, none_type (automatic guess, see below), width
log(collapse/on) (<= 0 if no window; on with no collapse inside the grid -> log(max_alpha*1.25/on), censored),
base_rate (+CI; core only), KL ratio target/control (median over grid points with KL > 1e-3, and at alpha = 1),
KL slope (OLS of log KL on log alpha, points with KL > 1e-4), family, prior label, coherence, n_active,
mean_coeff, v_norm. Atom class: both / one / none (= 양방향 / 한 방향 / 없음).

none_type (automatic, to be checked by reading responses; 'measurement failure' cannot be detected here):
  insensitive  : no effect onset and no collapse on the whole grid                     (둔감)
  leak         : collapse before (or without) effect onset                             (누출)
  saturated    : effect only at/after collapse AND the clean base rate is already at that end
                 (toward: base >= 0.9, away: base <= 0.1)                              (포화)
  together     : effect onset at the same grid point as collapse, base not saturated   (능력 상실 후보)
Effect onsets from the CHANGE judge (wide set) are marked effect_judge=change and kept in a separate table.
"""
from __future__ import annotations
import argparse, csv, json, math, os, sys
from collections import defaultdict
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))


def load_chars(path):
    if path and os.path.exists(os.path.join(path, "atom_characterisations.json")):
        return {c["atom_idx"]: c for c in json.load(open(os.path.join(path, "atom_characterisations.json")))}
    return {}


def kl_feats(points):
    al = np.array([p["alpha"] for p in points], float)
    kt = np.array([p["kl"] if p["kl"] is not None else np.nan for p in points], float)
    kc = np.array([p.get("kl_control") if p.get("kl_control") is not None else np.nan for p in points], float)
    ok = (kt > 1e-3) & (kc > 1e-3)
    ratio_med = float(np.median(kt[ok] / kc[ok])) if ok.any() else None
    i1 = np.where(np.isclose(al, 1.0))[0]
    ratio_1 = float(kt[i1[0]] / kc[i1[0]]) if len(i1) and kc[i1[0]] > 0 else None
    s = kt > 1e-4
    slope = float(np.polyfit(np.log(al[s]), np.log(kt[s]), 1)[0]) if s.sum() >= 3 else None
    return ratio_med, ratio_1, slope


def none_type(on, col, base, kind):
    if on is None and col is None:
        return "insensitive"
    if on is None:
        return "leak"
    if col is None or on < col:
        return ""                                   # window exists
    sat = base is not None and ((kind == "toward" and base >= 0.9) or (kind == "away" and base <= 0.1))
    if sat:
        return "saturated"
    return "together" if on == col else "leak"


def rows_for(results, judge, chars, chars2, setname, cfg_mod):
    summary = json.loads((Path(judge) / "summary.json").read_text())
    out = []
    for key, v in summary.items():
        atom_s, kind = key.rsplit("_", 1); atom = int(atom_s)
        res = json.loads((Path(results) / f"atom_{atom:04d}.json").read_text())
        pts = [p for p in res[kind] if float(p["alpha"]) > 0]
        max_a = max(float(p["alpha"]) for p in pts)
        on = v["alpha_on"]["alpha"] if v.get("alpha_on") else None
        col = v["alpha_collapse"]["alpha"] if v.get("alpha_collapse") else None
        br = v.get("base_rate")
        base = br[0] if br else None
        nt = none_type(on, col, base, kind)
        if v.get("window"):
            width = math.log((col if col else max_a * 1.25) / on)
            censored = col is None
        else:
            width = 0.0 if on is None or col is None else 0.0 - abs(math.log(on / col)) + 0.0
            censored = False
        rmed, r1, slope = kl_feats(pts)
        if atom in cfg_mod.P3_EXTRA_VECTORS:
            c = chars2.get(cfg_mod.P3_EXTRA_VECTORS[atom][1], {})
        else:
            c = chars.get(atom, {})
        fam = cfg_mod.P3_CORE.get(atom, "wide")
        out.append(dict(
            set=setname, atom=atom, direction=kind, family=fam,
            prior_label=cfg_mod.P3_FAMILIES[fam][1] if fam in cfg_mod.P3_FAMILIES else "unknown",
            effect_judge=v.get("effect_judge", "effect"),
            alpha_on=on, effect_sign=v["alpha_on"]["direction"] if v.get("alpha_on") else "",
            alpha_collapse=col, window="" if not v.get("window") else f"[{on:g}, {col:g})" if col else f"[{on:g}, >{max_a:g})",
            has_window=bool(v.get("window")), none_type=nt, width_log=round(width, 3), width_censored=censored,
            base_rate=None if base is None else round(base, 3),
            base_lo=None if not br else round(br[1], 3), base_hi=None if not br else round(br[2], 3),
            kl_ratio_med=None if rmed is None else round(rmed, 3), kl_ratio_a1=None if r1 is None else round(r1, 3),
            kl_slope=None if slope is None else round(slope, 3),
            coherence=c.get("coherence"), n_active=c.get("n_active"), mean_coeff=c.get("mean_coeff"),
            v_norm=res.get("v_norm"), keywords=", ".join(c.get("keywords", [])[:6])))
    return out


def atom_classes(rows):
    by = defaultdict(dict)
    for r in rows:
        by[(r["set"], r["atom"])][r["direction"]] = r["has_window"]
    cls = {}
    for k, d in by.items():
        n = sum(d.values())
        cls[k] = "both" if n == 2 else "one" if n == 1 else "none"
    return cls


def md_table(rows, cols):
    head = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    fmt = lambda x: "" if x is None else (f"{x:.3g}" if isinstance(x, float) else str(x))
    return head + "".join("| " + " | ".join(fmt(r.get(c)) for c in cols) + " |\n" for r in rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--core-results"); ap.add_argument("--core-judge")
    ap.add_argument("--wide-results"); ap.add_argument("--wide-judge")
    ap.add_argument("--res", required=True, help="phase-3 dictionary folder (atom_characterisations.json)")
    ap.add_argument("--res2", default=os.path.expanduser("~/nj/gradient_atoms/results"), help="phase-2 dictionary")
    ap.add_argument("--out", default=str(HERE / "p3"))
    a = ap.parse_args()
    os.environ["ATOM_DICT"] = "phase3"
    import atoms_cfg as cfg_mod
    chars, chars2 = load_chars(os.path.expanduser(a.res)), load_chars(os.path.expanduser(a.res2))
    rows = []
    for setname, r, j in (("core", a.core_results, a.core_judge), ("wide", a.wide_results, a.wide_judge)):
        if r and j and (Path(j) / "summary.json").exists():
            rows += rows_for(r, j, chars, chars2, setname, cfg_mod)
        else:
            print(f"skip {setname}: no summary.json in {j}")
    if not rows:
        return
    cls = atom_classes(rows)
    for r in rows:
        r["atom_class"] = cls[(r["set"], r["atom"])]
    rows.sort(key=lambda r: (r["set"], r["family"], r["atom"], r["direction"]))
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    with open(out / "table.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

    cols = ["atom", "direction", "family", "prior_label", "atom_class", "alpha_on", "effect_sign", "alpha_collapse",
            "window", "none_type", "width_log", "base_rate", "kl_ratio_med", "kl_slope", "coherence", "n_active",
            "mean_coeff", "v_norm"]
    md = ["# Phase 3 classification table (auto-generated by analysis/p3_table.py)\n\n",
          "none_type is an automatic guess (insensitive / leak / saturated / together); read examples.md before using it.\n"]
    for setname, title in (("core", "Core set (effect judge: more/less of the described behavior)"),
                           ("wide", "Wide random set — **[change judge]**: effect = meaningful change vs clean, NOT behavior")):
        rs = [r for r in rows if r["set"] == setname]
        if not rs:
            continue
        c = defaultdict(int)
        for (s, _), v in cls.items():
            if s == setname: c[v] += 1
        dirs = sum(r["has_window"] for r in rs)
        md.append(f"\n## {title}\n\natoms: both {c['both']} / one {c['one']} / none {c['none']}; "
                  f"directions with a window: {dirs}/{len(rs)}\n\n")
        nts = defaultdict(int)
        for r in rs:
            if not r["has_window"]: nts[r["none_type"]] += 1
        md.append("none types: " + ", ".join(f"{k} {v}" for k, v in sorted(nts.items())) + "\n\n")
        md.append(md_table(rs, cols if setname == "core" else [x for x in cols if x not in ("family", "prior_label", "base_rate")]))
    (out / "table.md").write_text("".join(md))
    print("".join(md))
    print("->", out / "table.csv", out / "table.md")


if __name__ == "__main__":
    main()
