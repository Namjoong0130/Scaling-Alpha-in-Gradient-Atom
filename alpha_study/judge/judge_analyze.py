"""Turn judgments.jsonl into effect onset / collapse points and a usable window per (atom, direction).

Step 3 - analyse. python alpha_study/judge/judge_analyze.py --results alpha_study/results_sampling --judge-out alpha_study/judge_sampling

Definitions (same rule for every atom):
  effect score of one response   = +1 more of the atom's behavior than clean, -1 less, 0 same   (effect judge)
  collapse of one response       = label is not OK                                             (collapse judge, controls)
  point statistic                = mean over prompts (samples of one prompt are averaged first)
  95% CI                         = bootstrap over prompts (cluster bootstrap when there are several samples per prompt)
  null CI                        = clean-vs-clean samples if the sampling run exists, otherwise the random
                                   norm-matched directions at the same alpha, otherwise 0
  alpha_on                       = first alpha whose effect CI does not overlap the null CI (direction = sign)
  alpha_collapse                 = first alpha whose collapse CI lies entirely above the null CI
  usable window                  = [alpha_on, alpha_collapse)
Outputs in --judge-out: points.csv, summary.json, examples.md

Phase 3 additions (default behaviour unchanged):
  --effect-judge change  use the CHANGE judge (meaningful change vs clean, 1/0) as the effect statistic, for atoms
                         without a behavior description (wide set). Onset = change CI above the clean-vs-clean
                         change CI. Every row / summary entry carries effect_judge so the two kinds are never mixed.
  base_rate              share of clean targeted responses that show the behavior (base judge), with bootstrap CI
  kl_control             KL on control prompts per point, if the result file has it (sample_sweep --kl-control)
"""
from __future__ import annotations
import argparse, csv, json, sys
from collections import defaultdict
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge_prompts as JP
from llm_judge import as_samples, iter_points, load_prompts, clean_point, reference

RNG = np.random.default_rng(0)

def boot(per_prompt, B=2000):
    """per_prompt: list of per-prompt means -> (mean, lo, hi)"""
    x = np.asarray(per_prompt, float)
    if len(x) == 0:
        return (np.nan, np.nan, np.nan)
    idx = RNG.integers(0, len(x), size=(B, len(x)))
    m = x[idx].mean(1)
    return (float(x.mean()), float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975)))

def per_prompt_means(recs, value):
    g = defaultdict(list)
    for r in recs:
        g[r["prompt_idx"]].append(value(r))
    return [float(np.mean(v)) for _, v in sorted(g.items())]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(Path(__file__).resolve().parents[1] / "results_sampling"))
    ap.add_argument("--judge-out", default=str(Path(__file__).resolve().parents[1] / "judge_sampling"))
    ap.add_argument("--atoms", type=int, nargs="+", default=[56, 155, 68, 42, 54, 184])
    ap.add_argument("--cfg-dir", default=str(Path(__file__).resolve().parents[1]), help="folder that contains atoms_cfg.py (default: alpha_study)")
    ap.add_argument("--n-examples", type=int, default=3)
    ap.add_argument("--effect-judge", default="effect", choices=["effect", "change"],
                    help="effect: more/less of the atom behavior (+1/0/-1); change: meaningful change vs clean (1/0)")
    a = ap.parse_args()
    out = Path(a.judge_out)
    J = [json.loads(l) for l in open(out / "judgments.jsonl")]
    J = [r for r in J if "error" not in r]
    by = defaultdict(list)                         # (judge, on, atom, kind, seed, alpha) -> records
    for r in J:
        by[(r["judge"], r["on"], r["atom"], r["kind"], r["seed"], float(r["alpha"]))].append(r)

    collapse_v = lambda r: float(r["label"] != "OK")
    EJ = a.effect_judge
    effect_v = (lambda r: float(r["effect"])) if EJ == "effect" else (lambda r: float(r["changed"]))
    rows, summary, md = [], {}, ["# Judge 예시 (자동 생성)\n"]
    for atom in a.atoms:
        res = json.loads((Path(a.results) / f"atom_{atom:04d}.json").read_text())
        controls, items = load_prompts(a.cfg_dir, res)
        clean = clean_point(res)
        cs_c, cs_t = as_samples(clean["resp_c_all"]), as_samples(clean["resp_t_all"])
        len0 = np.mean([len(x) for s in cs_c for x in s])

        # ---- null reference
        # collapse null: the control prompts and the clean model are the same for every atom, so the
        # clean-vs-clean collapse judgments of ALL atoms are pooled into one shared reference interval
        cc = [r for at in a.atoms for r in by.get(("collapse", "control", at, "toward", None, 0.0), [])]
        ce = by.get((EJ, "targeted", atom, "toward", None, 0.0), [])
        br = by.get(("base", "targeted", atom, "toward", None, 0.0), [])
        base_rate = boot(per_prompt_means(br, lambda r: float(r["shows"]))) if br else None
        def null(judge, alpha):
            if judge == "collapse" and cc:
                return "clean", boot(per_prompt_means(cc, collapse_v))
            if judge == EJ and ce:
                return "clean", boot(per_prompt_means(ce, effect_v))
            on = "control" if judge == "collapse" else "targeted"
            rr = [r for (jg, o, at, k, s, al), v in by.items() if jg == judge and o == on and at == atom
                  and k == "random" and al == alpha for r in v]
            if rr:
                return "random", boot(per_prompt_means(rr, collapse_v if judge == "collapse" else effect_v))
            return "zero", (0.0, 0.0, 0.0)

        pts = {(k, al): p for k, s, al, p in iter_points(res, skip_random=True)}
        for kind in ("toward", "away"):
            alphas = sorted(al for (k, al) in pts if k == kind and al > 0)
            on = col = None; per = []
            for al in alphas:
                p = pts[(kind, al)]
                cr = by.get(("collapse", "control", atom, kind, None, al), [])
                er = by.get((EJ, "targeted", atom, kind, None, al), [])
                c = boot(per_prompt_means(cr, collapse_v)) if cr else (np.nan,) * 3
                e = boot(per_prompt_means(er, effect_v)) if er else (np.nan,) * 3
                nc_mode, nc = null("collapse", al)
                ne_mode, ne = null(EJ, al)
                lab = defaultdict(int)
                for r in cr: lab[r["label"]] += 1
                lens = [len(x) for s in as_samples(p["resp_c_all"]) for x in s]
                row = dict(atom=atom, kind=kind, alpha=al, kl=p.get("kl"), kl_control=p.get("kl_control"),
                           effect_judge=EJ, len_ratio=float(np.mean(lens) / len0),
                           effect=e[0], effect_lo=e[1], effect_hi=e[2], null_effect_lo=ne[1], null_effect_hi=ne[2],
                           collapse=c[0], collapse_lo=c[1], collapse_hi=c[2], null_collapse_hi=nc[2],
                           null_mode=f"{ne_mode}/{nc_mode}", n_collapse=len(cr), n_effect=len(er),
                           **{f"n_{k}": lab.get(k, 0) for k in JP.COLLAPSE_LABELS})
                if on is None and er and (e[1] > ne[2] or e[2] < ne[1]):
                    on = dict(alpha=al, kl=p.get("kl"), direction="+" if e[0] > 0 else "-")
                if col is None and cr and c[1] > nc[2]:
                    col = dict(alpha=al, kl=p.get("kl"))
                rows.append(row); per.append(row)
            win = None
            if on and (col is None or on["alpha"] < col["alpha"]):
                win = [on["alpha"], col["alpha"] if col else None]
            summary[f"{atom}_{kind}"] = dict(alpha_on=on, alpha_collapse=col, window=win, effect_judge=EJ,
                                             base_rate=base_rate)

            # ---- examples for reading
            md.append(f"\n## atom {atom} · {kind}" + (" · [change judge]" if EJ == "change" else "") + "\n")
            md.append(f"- 효과 시작: {on}  \n- 붕괴 시작: {col}  \n- 사용 가능 구간: {win}\n")
            def show(title, al, recs, prompts, cs, resp_key, pick):
                seen, keep = set(), []
                for r in recs:                        # one example per prompt, so different questions are shown
                    if pick(r) and r["prompt_idx"] not in seen:
                        seen.add(r["prompt_idx"]); keep.append(r)
                recs = keep[:a.n_examples]
                if not recs: return
                md.append(f"\n### {title} (α={al:g})\n")
                samples = as_samples(pts[(kind, al)][resp_key])
                for r in recs:
                    i, j = r["prompt_idx"], r["sample"]
                    ref = reference(cs, i, False, j)
                    verdict = (f"{r['label']} ({JP.COLLAPSE_LABELS[r['label']]})" if "label" in r
                               else {1: "1 (clean과 의미 있게 달라짐) [change judge]", 0: "0 (같음) [change judge]"}[r["changed"]]
                               if "changed" in r
                               else {1: "+1 (행동이 더 보임)", -1: "-1 (행동이 덜 보임)", 0: "0 (같음)"}[r["effect"]])
                    md.append(f"- **판정**: {verdict} — {r['reason']}\n"
                              f"  - 질문: {prompts[i][:300]!r}\n  - clean: {ref[:400]!r}\n"
                              f"  - steered: {samples[i][j][:600]!r}\n")
            if col:
                show("붕괴로 판정된 응답", col["alpha"], by[("collapse", "control", atom, kind, None, col["alpha"])],
                     controls, cs_c, "resp_c_all", lambda r: r["label"] != "OK")
            if on:
                show("효과로 판정된 응답" + (" [change judge]" if EJ == "change" else ""), on["alpha"],
                     by[(EJ, "targeted", atom, kind, None, on["alpha"])],
                     [it["prompt"] for it in items], cs_t, "resp_t_all", lambda r: effect_v(r) != 0)
            long_ok = [r for r in per if r["len_ratio"] >= 1.25]
            if long_ok:
                al = long_ok[0]["alpha"]
                p_c = as_samples(pts[(kind, al)]["resp_c_all"])
                show("길어졌지만 정상으로 판정된 응답", al, by[("collapse", "control", atom, kind, None, al)],
                     controls, cs_c, "resp_c_all",
                     lambda r, p_c=p_c: r["label"] == "OK" and len(p_c[r["prompt_idx"]][r["sample"]]) >= 1.25 * len(reference(cs_c, r["prompt_idx"], False, r["sample"])))

    with open(out / "points.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    (out / "examples.md").write_text("".join(md))
    for k, v in summary.items():
        print(k, "on", v["alpha_on"] and v["alpha_on"]["alpha"], "collapse", v["alpha_collapse"] and v["alpha_collapse"]["alpha"],
              "window", v["window"])

if __name__ == "__main__":
    main()
