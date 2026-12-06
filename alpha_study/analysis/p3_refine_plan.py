"""Phase 3: plan extra alphas near each effect onset / collapse onset (1.25x spacing), for sample_sweep --add --plan.

  python alpha_study/analysis/p3_refine_plan.py --judge-out alpha_study/judge_p3_core --out plan.json

For every (atom, direction) whose onset (or collapse) is at grid point a_k (k > 0), the alphas
a_{k-1} * 1.25^m strictly between a_{k-1} and a_k (gap > 2 %) are added, so the boundary is located to within
one 1.25x step. Onsets at the first grid point get nothing (no lower neighbour). Values are rounded to 3
significant digits. Prints the plan and how many points it adds.
"""
from __future__ import annotations
import argparse, csv, json
from collections import defaultdict
from pathlib import Path


def sig3(x):
    return float(f"{x:.3g}")


def between(lo, hi, step=1.25):
    out, x = [], lo * step
    while x < hi / 1.02:
        out.append(sig3(x)); x *= step
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--judge-out", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--step", type=float, default=1.25)
    a = ap.parse_args()
    jd = Path(a.judge_out)
    summary = json.loads((jd / "summary.json").read_text())
    grid = defaultdict(list)                       # (atom, kind) -> alphas present
    for r in csv.DictReader(open(jd / "points.csv")):
        grid[(r["atom"], r["kind"])].append(float(r["alpha"]))
    plan, n = defaultdict(dict), 0
    for key, v in summary.items():
        atom, kind = key.rsplit("_", 1)
        alphas = sorted(set(grid[(atom, kind)]))
        add = set()
        for ev in (v.get("alpha_on"), v.get("alpha_collapse")):
            if not ev:
                continue
            k = alphas.index(float(ev["alpha"]))
            if k > 0:
                add |= set(between(alphas[k - 1], alphas[k], a.step))
        add -= set(alphas)
        if add:
            plan[atom][kind] = sorted(add); n += len(add)
    Path(a.out).write_text(json.dumps(plan, indent=1))
    for atom, d in plan.items():
        print(atom, d)
    print(f"{n} new points for {len(plan)} atoms -> {a.out}")


if __name__ == "__main__":
    main()
