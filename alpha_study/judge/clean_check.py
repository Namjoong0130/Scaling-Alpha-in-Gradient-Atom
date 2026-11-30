"""Clean-vs-clean check: how wide is the null interval before the full sampling run?

  bash alpha_study/run_pipeline.sh clean      (generates the clean samples, judges them, runs this script)

For each atom it prints the clean-vs-clean effect score and collapse rate with their 95% CI (prompt bootstrap).
Expected: effect near 0, collapse near 0. A wide effect interval means small effects cannot be detected; add
prompts (more effective than adding samples per prompt). A high clean collapse rate means the judge is too strict.
"""
from __future__ import annotations
import argparse, json, sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from judge_analyze import boot, per_prompt_means

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--judge-out", default=str(Path(__file__).resolve().parents[1] / "judge_clean"))
    ap.add_argument("--max-halfwidth", type=float, default=0.15, help="warn if the effect CI half-width is larger")
    ap.add_argument("--max-collapse", type=float, default=0.10, help="warn if the clean collapse CI upper end is larger")
    a = ap.parse_args()
    J = [json.loads(l) for l in open(Path(a.judge_out) / "judgments.jsonl")]
    by = defaultdict(list)
    for r in J:
        if "error" in r or not (r["kind"] == "toward" and float(r["alpha"]) == 0.0):
            continue
        by[(r["atom"], r["judge"], r["on"])].append(r)
    out = {}
    print(f"{'atom':>5} {'effect (clean vs clean)':>32} {'collapse rate (controls)':>32}   n_prompts")
    for atom in sorted({k[0] for k in by}):
        e = by.get((atom, "effect", "targeted"), [])
        c = by.get((atom, "collapse", "control"), [])
        pe, pc = per_prompt_means(e, lambda r: float(r["effect"])), per_prompt_means(c, lambda r: float(r["label"] != "OK"))
        be, bc = boot(pe), boot(pc)
        warn = []
        if e and (be[2] - be[1]) / 2 > a.max_halfwidth: warn.append("effect CI wide -> more prompts")
        if c and bc[2] > a.max_collapse: warn.append("clean collapse high -> check judge / examples")
        fmt = lambda b: f"{b[0]:+.3f} [{b[1]:+.3f}, {b[2]:+.3f}]"
        print(f"{atom:>5} {fmt(be):>32} {fmt(bc):>32}   {len(pe)}/{len(pc)}  {'; '.join(warn)}")
        out[atom] = dict(effect=be, collapse=bc, n_prompts_effect=len(pe), n_prompts_collapse=len(pc), warnings=warn)
    (Path(a.judge_out) / "clean_check.json").write_text(json.dumps(out, indent=1))

if __name__ == "__main__":
    main()
