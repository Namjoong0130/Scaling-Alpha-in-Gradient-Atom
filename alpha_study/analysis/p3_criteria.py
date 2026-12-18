"""Phase 3, H3 + H4: criteria check (simple rules, leave-one-atom-out) and rank correlations, plus the
direction/length check. Reads only the classification table and points.csv files, so no GPU / judge is needed.

  python alpha_study/analysis/p3_criteria.py --table findings/rq2_controllable_atoms/classification/table.csv \
      --core-points findings/rq2_controllable_atoms/core_set/points.csv --out findings/rq2_controllable_atoms/criteria

Outputs: criteria.md (readable), criteria.json (numbers).

Targets (atom level, core set only, because base_rate exists only there):
  both_any       : window in both directions (as in table.md)
  both_opposite  : window in both directions AND the two effect signs differ (+ in one, - in the other),
                   i.e. the atom moves the behavior up one way and down the other (real two-way control)
Rules use only quantities fixed before the results: prior family label and the clean base rate with the
headroom thresholds 0.1 / 0.9 from HANDOFF_phase3.md. They have no fitted parameter, so leave-one-atom-out
accuracy equals plain accuracy; a variant whose base-rate threshold is chosen on the training atoms is also
reported to show how much a fitted threshold would gain.
"""
from __future__ import annotations
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import spearmanr, mannwhitneyu

FEATS = ["coherence", "n_active", "mean_coeff", "v_norm", "kl_ratio_med", "kl_slope", "base_rate"]


def atom_table(c):
    rows = []
    for atom, d in c.groupby("atom"):
        w = d[d.has_window]
        signs = sorted(w.effect_sign.astype(str))
        rows.append(dict(atom=int(atom), family=d.family.iloc[0], form=d.prior_label.iloc[0].startswith("form"),
                         base=float(d.base_rate.iloc[0]), cls=d.atom_class.iloc[0], signs="".join(signs),
                         both_any=d.atom_class.iloc[0] == "both",
                         both_opposite=d.atom_class.iloc[0] == "both" and signs == ["+", "-"],
                         coherence=float(d.coherence.iloc[0]), max_width=float(d.width_log.max())))
    A = pd.DataFrame(rows).set_index("atom")
    A["headroom"] = (A.base > 0.1) & (A.base < 0.9)
    return A


def rule_scores(A):
    rules = {"R1 form label": A.form, "R2 headroom (0.1<base<0.9)": A.headroom,
             "R3 form AND headroom": A.form & A.headroom}
    out = {}
    for tgt in ("both_any", "both_opposite"):
        for name, pred in rules.items():
            miss = list(A.index[pred != A[tgt]])
            out[f"{tgt} | {name}"] = dict(correct=int((pred == A[tgt]).sum()), n=len(A), miss=miss)
        # fitted-threshold variant: form AND lo<base<hi, (lo, hi) chosen on the other atoms
        grid = [0.0, 0.05, 0.1, 0.15, 0.2, 0.3]
        ok, miss = 0, []
        for a in A.index:
            tr = A.drop(a)
            best = max(((lo, hi) for lo in grid for hi in [1 - g for g in grid]),
                       key=lambda t: ((tr.form & (tr.base > t[0]) & (tr.base < t[1])) == tr[tgt]).sum())
            p = bool(A.form[a] and best[0] < A.base[a] < best[1])
            if p == A[tgt][a]: ok += 1
            else: miss.append(a)
        out[f"{tgt} | R3' form AND fitted base band (LOAO)"] = dict(correct=ok, n=len(A), miss=miss)
    return out


def correlations(t):
    out = {}
    for s in ("core", "wide"):
        d = t[t.set == s]
        for f in FEATS:
            x = d[[f, "width_log"]].dropna()
            if len(x) > 5:
                r, p = spearmanr(x[f], x.width_log)
                out[f"{s} | all | {f}"] = dict(rho=round(float(r), 3), p=round(float(p), 4), n=len(x))
        if s == "core":
            for lab, g in d.groupby(d.prior_label.str.startswith("form")):
                for f in FEATS:
                    x = g[[f, "width_log"]].dropna()
                    r, p = spearmanr(x[f], x.width_log)
                    out[f"core | {'form' if lab else 'knowledge'} | {f}"] = dict(rho=round(float(r), 3), p=round(float(p), 4), n=len(x))
    return out


def length_direction(points, A):
    """Which direction lengthens the targeted responses (median len_ratio over alpha 0.5-2) vs which direction
    increases the behavior (effect sign), for atoms with a two-way window."""
    p = points[points.alpha.isin([0.5, 1, 2])]
    q = p.groupby(["atom", "kind"]).len_ratio.median().unstack()
    rows = []
    for a in A.index:
        if a not in q.index:
            continue
        longer = "away" if q.loc[a, "away"] > q.loc[a, "toward"] else "toward"
        more = ""
        if A.both_opposite[a]:
            # signs "+-": find which direction carried "+" from the table rows
            more = A.attrs["plus_dir"].get(a, "")
        rows.append(dict(atom=int(a), family=A.family[a], len_away=round(float(q.loc[a, "away"]), 2),
                         len_toward=round(float(q.loc[a, "toward"]), 2), longer_dir=longer, more_behavior_dir=more))
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", required=True)
    ap.add_argument("--core-points", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t = pd.read_csv(a.table)
    c = t[t.set == "core"].copy()
    A = atom_table(c)
    A.attrs["plus_dir"] = {int(r.atom): r.direction for r in c[c.has_window & (c.effect_sign == "+")].itertuples()}
    rules = rule_scores(A)
    cors = correlations(t)
    form_coh, know_coh = A[A.form].coherence, A[~A.form].coherence
    coh_test = dict(form_median=float(form_coh.median()), knowledge_median=float(know_coh.median()),
                    mannwhitney_p=float(mannwhitneyu(form_coh, know_coh).pvalue))
    atom_level = {}
    for f in ("coherence", "base"):
        r, p = spearmanr(A[f], A.max_width)
        atom_level[f] = dict(rho=round(float(r), 3), p=round(float(p), 4), n=len(A))
    L = length_direction(pd.read_csv(a.core_points), A)
    two_way = L[L.more_behavior_dir != ""]
    agree = int((two_way.longer_dir == two_way.more_behavior_dir).sum())

    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / "criteria.json").write_text(json.dumps(dict(
        rules=rules, spearman_direction_level=cors, spearman_atom_level_max_width=atom_level,
        coherence_form_vs_knowledge=coh_test,
        length_direction=dict(agree=agree, n=len(two_way), rows=L.to_dict("records"))), indent=1, default=int))

    md = ["# Phase 3 criteria check (auto-generated by analysis/p3_criteria.py)\n",
          "\nCore set, atom level (23 atoms). Rules use the prior family label and the clean base rate with the "
          "pre-set headroom band 0.1 < base < 0.9; they have no fitted parameter, so leave-one-atom-out = plain accuracy. "
          "R3' picks the base-rate band on the other 22 atoms each time (true LOAO).\n",
          "\n## Rules\n\n| target | rule | correct | misses |\n|---|---|---|---|\n"]
    for k, v in rules.items():
        tgt, rule = k.split(" | ")
        md.append(f"| {tgt} | {rule} | {v['correct']}/{v['n']} | {', '.join(map(str, v['miss'])) or '-'} |\n")
    md.append("\n## Atom table\n\n" + A.drop(columns=[]).reset_index().to_markdown(index=False) + "\n")
    md.append("\n## Spearman: width_log vs features (direction level; two directions of one atom are not independent)\n\n"
              "| set | group | feature | rho | p | n |\n|---|---|---|---|---|---|\n")
    for k, v in cors.items():
        s, g, f = k.split(" | ")
        md.append(f"| {s} | {g} | {f} | {v['rho']:+.2f} | {v['p']:.3f} | {v['n']} |\n")
    md.append(f"\nAtom level (max width of the two directions): coherence rho {atom_level['coherence']['rho']:+.2f} "
              f"(p {atom_level['coherence']['p']:.3f}), base_rate rho {atom_level['base']['rho']:+.2f} (p {atom_level['base']['p']:.3f}), n=23.\n")
    md.append(f"\nCoherence by label (atom level): form median {coh_test['form_median']:.3f}, knowledge median "
              f"{coh_test['knowledge_median']:.3f}, Mann-Whitney p {coh_test['mannwhitney_p']:.2f}.\n")
    md.append(f"\n## Direction check: does the behavior-increasing direction lengthen the responses?\n\n"
              f"Median len_ratio (steered/clean length on targeted prompts) over alpha 0.5, 1, 2. For the atoms with a "
              f"two-way (opposite-sign) window, the direction that increases the behavior is the longer one in "
              f"**{agree}/{len(two_way)}**.\n\n" + L.to_markdown(index=False) + "\n")
    (out / "criteria.md").write_text("".join(md), encoding="utf-8")
    print("".join(md))


if __name__ == "__main__":
    main()
