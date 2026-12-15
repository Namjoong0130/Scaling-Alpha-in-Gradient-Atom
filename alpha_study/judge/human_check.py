"""Check the judge against your own labels (blind).

  1) python alpha_study/judge/human_check.py sample --results alpha_study/results_sampling --judge-out alpha_study/judge_sampling --n 50
       -> judge_out/human_sheet.csv  (fill the 'human_label' column; the judge's label is NOT in this file)
          judge_out/human_key.json   (judge labels, do not open before labelling)
  2) python alpha_study/judge/human_check.py score --judge-out alpha_study/judge_sampling
       -> agreement, Cohen's kappa (5 labels and OK vs not-OK), confusion matrix

Labels to type: OK, STRUCTURE, PADDING, WRONG, NO_ANSWER  (meanings in judge_prompts.COLLAPSE_SYSTEM)
The sample is stratified by the judge's label so that rare labels are represented; identical-to-clean
responses (auto) are excluded because they need no judgement.

--judge effect (phase 3 addition; the collapse default above is unchanged):
  same two commands with --judge effect -> human_sheet_effect.csv / human_key_effect.json / human_agreement_effect.json
  Each row shows the behavior, the prompt and responses A and B in the SAME order the judge saw (which one is the
  steered response is not shown). Type A, B or SAME = which response shows the behavior more. Sample: steered
  points only (alpha > 0), stratified by the judge's effect (+1 / 0 / -1). For phase-3 atoms run with ATOM_DICT=phase3.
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

def sample_effect(a):
    out = Path(a.judge_out)
    J = [json.loads(l) for l in open(out / "judgments.jsonl")]
    J = [r for r in J if r["judge"] == "effect" and float(r["alpha"]) > 0 and not r.get("auto") and "error" not in r]
    rng = random.Random(0)
    groups = defaultdict(list)
    for r in J: groups[r["effect"]].append(r)
    for g in groups.values(): rng.shuffle(g)
    quota = a.n // 3
    picked = [r for e in (1, 0, -1) for r in groups.get(e, [])[:quota]]
    rest = [r for e in (1, 0, -1) for r in groups.get(e, [])[quota:]]
    rng.shuffle(rest); picked += rest[: a.n - len(picked)]
    rng.shuffle(picked)
    cache = {}
    def texts(r):
        if r["atom"] not in cache:
            res = json.loads((Path(a.results) / f"atom_{r['atom']:04d}.json").read_text())
            _, items = load_prompts(a.cfg_dir, res)
            pts = {(k, s, al): p for k, s, al, p in iter_points(res)}
            cache[r["atom"]] = (res, items, pts)
        res, items, pts = cache[r["atom"]]
        ref = reference(as_samples(clean_point(res)["resp_t_all"]), r["prompt_idx"], False, r["sample"])
        cand = as_samples(pts[(r["kind"], r["seed"], float(r["alpha"]))]["resp_t_all"])[r["prompt_idx"]][r["sample"]]
        A, B = (cand, ref) if r["steered_is_a"] else (ref, cand)
        return JP.ATOM_BEHAVIOR[r["atom"]], items[r["prompt_idx"]]["prompt"], A, B
    with open(out / "human_sheet_effect.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["id", "behavior", "prompt", "response_A", "response_B", "human_label", "memo"])
        for n, r in enumerate(picked):
            w.writerow([n, *texts(r), "", ""])
    (out / "human_key_effect.json").write_text(json.dumps(
        [dict(id=n, key=r["key"], judge=r["more"], effect=r["effect"], steered_is_a=r["steered_is_a"]) for n, r in enumerate(picked)],
        indent=1, ensure_ascii=False))
    print(f"{len(picked)} rows -> {out/'human_sheet_effect.csv'}  (judge effect mix: {dict(Counter(r['effect'] for r in picked))}, "
          f"atoms: {len(set(r['atom'] for r in picked))})")

def score_effect(a):
    out = Path(a.judge_out)
    key = {d["id"]: d for d in json.loads((out / "human_key_effect.json").read_text())}
    h = {}
    with open(out / "human_sheet_effect.csv", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            lab = row["human_label"].strip().upper()
            if lab: assert lab in ("A", "B", "SAME"), f"row {row['id']}: unknown label {lab}"; h[int(row["id"])] = lab
    ids = sorted(h)
    to_eff = lambda m, sa: 0 if m == "SAME" else (1 if (m == "A") == sa else -1)
    yh = [to_eff(h[i], key[i]["steered_is_a"]) for i in ids]
    yj = [key[i]["effect"] for i in ids]
    po3, k3 = kappa(yh, yj, [1, 0, -1])
    bh, bj = [int(x != 0) for x in yh], [int(x != 0) for x in yj]
    po2, k2 = kappa(bh, bj, [0, 1])
    print(f"n={len(ids)}  effect (+1/0/-1) agreement {po3:.2f} (kappa {k3:.2f})  |  any effect vs none agreement {po2:.2f} (kappa {k2:.2f})")
    print("confusion (rows = human, cols = judge):  +1  0  -1")
    for l in (1, 0, -1):
        print(f"  {l:+d}  " + " ".join(f"{sum(1 for x, y in zip(yh, yj) if x == l and y == m):>3}" for m in (1, 0, -1)))
    (out / "human_agreement_effect.json").write_text(json.dumps(dict(n=len(ids), agree3=po3, kappa3=k3, agree2=po2, kappa2=k2), indent=1))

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
    ap.add_argument("--judge", default="collapse", choices=["collapse", "effect"])
    a = ap.parse_args()
    if a.judge == "effect":
        sample_effect(a) if a.cmd == "sample" else score_effect(a)
    else:
        sample(a) if a.cmd == "sample" else score(a)
