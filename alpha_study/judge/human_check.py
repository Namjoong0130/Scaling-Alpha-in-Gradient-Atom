"""Check the judge against your own labels (blind).

  1) python alpha_study/judge/human_check.py sample --results alpha_study/results_sampling --judge-out alpha_study/judge_sampling --n 50
       -> judge_out/human_sheet.csv  (fill the 'human_label' column; the judge's label is NOT in this file)
          judge_out/human_key.json   (judge labels, do not open before labelling)
  2) python alpha_study/judge/human_check.py score --judge-out alpha_study/judge_sampling
       -> agreement, Cohen's kappa (5 labels and OK vs not-OK), confusion matrix

Labels to type: OK, STRUCTURE, PADDING, WRONG, NO_ANSWER  (meanings in judge_prompts.COLLAPSE_SYSTEM)
The sample is stratified by the judge's label so that rare labels are represented; identical-to-clean
responses (auto) are excluded because they need no judgement.
"""
from __future__ import annotations
import argparse, csv, json, random, sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge_prompts as JP
from llm_judge import as_samples, iter_points, load_prompts, clean_point, reference

LABELS = list(JP.COLLAPSE_LABELS)

def sample(a):
    out = Path(a.judge_out)
    J = [json.loads(l) for l in open(out / "judgments.jsonl")]
    J = [r for r in J if r["judge"] == "collapse" and r["on"] == "control" and not r.get("auto") and "error" not in r]
    rng = random.Random(0)
    groups = defaultdict(list)
    for r in J: groups[r["label"]].append(r)
    for g in groups.values(): rng.shuffle(g)
    picked, quota = [], max(1, a.n // max(1, len(groups)))
    for lab in LABELS:                                        # equal share per label, then fill
        picked += groups.get(lab, [])[:quota]
    rest = [r for lab in LABELS for r in groups.get(lab, [])[quota:]]
    rng.shuffle(rest); picked += rest[: a.n - len(picked)]
    rng.shuffle(picked)
    cache = {}
    def texts(r):
        if r["atom"] not in cache:
            res = json.loads((Path(a.results) / f"atom_{r['atom']:04d}.json").read_text())
            controls, _ = load_prompts(a.cfg_dir, res)
            pts = {(k, s, al): p for k, s, al, p in iter_points(res)}
            cache[r["atom"]] = (res, controls, pts)
        res, controls, pts = cache[r["atom"]]
        is_clean = r["kind"] == "toward" and float(r["alpha"]) == 0.0
        ref = reference(as_samples(clean_point(res)["resp_c_all"]), r["prompt_idx"], is_clean, r["sample"])
        cand = as_samples(pts[(r["kind"], r["seed"], float(r["alpha"]))]["resp_c_all"])[r["prompt_idx"]][r["sample"]]
        return controls[r["prompt_idx"]], ref, cand
    with open(out / "human_sheet.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["id", "prompt", "reference_clean", "candidate", "human_label", "memo"])
        for n, r in enumerate(picked):
            p, ref, cand = texts(r); w.writerow([n, p, ref, cand, "", ""])
    (out / "human_key.json").write_text(json.dumps([dict(id=n, key=r["key"], judge=r["label"]) for n, r in enumerate(picked)],
                                                   indent=1, ensure_ascii=False))
    print(f"{len(picked)} rows -> {out/'human_sheet.csv'}  (judge label mix: {dict(Counter(r['label'] for r in picked))})")

def kappa(y1, y2, labels):
    n = len(y1); po = sum(a == b for a, b in zip(y1, y2)) / n
    c1, c2 = Counter(y1), Counter(y2)
    pe = sum(c1[l] * c2[l] for l in labels) / n / n
    return po, (po - pe) / (1 - pe) if pe < 1 else float("nan")

def score(a):
    out = Path(a.judge_out)
    key = {d["id"]: d["judge"] for d in json.loads((out / "human_key.json").read_text())}
    h = {}
    with open(out / "human_sheet.csv", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            lab = row["human_label"].strip().upper()
            if lab: assert lab in LABELS, f"row {row['id']}: unknown label {lab}"; h[int(row["id"])] = lab
    ids = sorted(h)
    yh, yj = [h[i] for i in ids], [key[i] for i in ids]
    po5, k5 = kappa(yh, yj, LABELS)
    bh, bj = ["OK" if x == "OK" else "BAD" for x in yh], ["OK" if x == "OK" else "BAD" for x in yj]
    po2, k2 = kappa(bh, bj, ["OK", "BAD"])
    print(f"n={len(ids)}  5-label agreement {po5:.2f} (kappa {k5:.2f})  |  OK vs collapse agreement {po2:.2f} (kappa {k2:.2f})")
    print("confusion (rows = human, cols = judge):")
    print("            " + " ".join(f"{l[:9]:>9}" for l in LABELS))
    for l in LABELS:
        print(f"{l[:11]:>11} " + " ".join(f"{sum(1 for x, y in zip(yh, yj) if x == l and y == m):>9}" for m in LABELS))
    (out / "human_agreement.json").write_text(json.dumps(dict(n=len(ids), agree5=po5, kappa5=k5, agree2=po2, kappa2=k2), indent=1))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["sample", "score"])
    ap.add_argument("--results", default=str(Path(__file__).resolve().parents[1] / "results_sampling"))
    ap.add_argument("--judge-out", default=str(Path(__file__).resolve().parents[1] / "judge_sampling"))
    ap.add_argument("--cfg-dir", default=str(Path(__file__).resolve().parents[1]), help="folder that contains atoms_cfg.py (default: alpha_study)")
    ap.add_argument("--n", type=int, default=50)
    a = ap.parse_args()
    sample(a) if a.cmd == "sample" else score(a)
