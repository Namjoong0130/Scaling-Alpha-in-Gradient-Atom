"""Step 1 - generate: N prompts x K samples per (atom, direction, alpha).

Usually run through run_pipeline.sh (stages: check, clean, sample). Direct use:

  python alpha_study/sample_sweep.py --atoms 56 --check-only                        # sampling really varies?
  python alpha_study/sample_sweep.py --atoms 56 155 68 42 54 184 --clean-only --out alpha_study/results_sampling_clean
  python alpha_study/sample_sweep.py --atoms 56 155 68 42 54 184 --out alpha_study/results_sampling

What is generated for every point (clean = alpha 0, then each alpha in both directions):
  targeted : first --n-prompts items of the atom's eval set x K samples   (effect judge)
  controls : first --n-ctrl-prompts shared control prompts x K samples   (collapse judge)
  K = --samples, raised automatically when an eval set is smaller than --n-prompts
      (155 rewriting has 18 items -> 18 x 6 = 108 samples)
  KL(clean||steered) per alpha with common.kl_curve on the first 16 targeted prompts (as in the earlier sweep)

Output <out>/atom_XXXX.json:
  {atom_idx, name, n_items, n_controls, v_norm, coherence, keywords, alphas, sampling{...},
   toward: [clean point (alpha 0), alpha points...], away: [alpha points...], random: [{seed, points}] (optional)}
  point = {alpha, kl, resp_t_all: [[K samples] per prompt], resp_c_all: [[K samples] per prompt],
           behavior, accuracy, ctrl_mean_len, ... (old rule-based metrics, kept only for reference), seed}
The file is rewritten after every point and gets complete=true at the end; complete atoms are skipped
(unless --force), an interrupted atom is regenerated from the start.

Phase 3 options (off by default, so earlier stages behave exactly as before):
  --kl-control   also store kl_control per point: common.kl_curve on the first 16 CONTROL prompts (criterion 3)
  --plan F.json  with --add: {"<atom>": {"toward": [alphas], "away": [alphas]}} instead of --atoms/--alphas/--signs
"""
from __future__ import annotations
import argparse, hashlib, json, math, os, time
from pathlib import Path
import numpy as np

import common
import atoms_cfg

ALPHAS = [0.03, 0.1, 0.3, 1.0, 2.0, 3.0, 5.0, 10.0, 20.0, 50.0, 100.0]
ATOMS = [56, 155, 68, 42, 54, 184]


def rate(xs):
    xs = [x for x in xs if x is not None]
    return float(np.mean(xs)) if xs else None


def random_like(sm, v, seed):
    """Random direction with the same norm as v in every LoRA tensor (optional null control)."""
    rng = np.random.RandomState(seed)
    parts, off = [], 0
    for n in sm.numel:
        r = rng.standard_normal(n).astype(np.float32)
        parts.append(r * (float(v[off:off + n].norm()) / max(float(np.linalg.norm(r)), 1e-12)))
        off += n
    return sm.torch.from_numpy(np.concatenate(parts))


def point_seed(base, atom, kind, alpha, rseed=None):
    return int(hashlib.sha1(f"{base}|{atom}|{kind}|{alpha:g}|{rseed}".encode()).hexdigest()[:8], 16)


class Sampler:
    def __init__(self, sm, a):
        self.sm, self.bs, self.mnt = sm, a.bs, a.max_new_tokens
        self.kw = dict(do_sample=True, temperature=a.temperature, top_p=a.top_p, top_k=a.top_k)

    def sample(self, prompts, k, seed):
        """-> list[prompt][k]"""
        self.sm.seed(seed)
        flat = self.sm.generate([p for p in prompts for _ in range(k)], max_new_tokens=self.mnt, bs=self.bs, **self.kw)
        return [[r.strip() for r in flat[i * k:(i + 1) * k]] for i in range(len(prompts))]

    def check(self, prompts):
        s = self.sample(prompts[:4], 4, seed=1234)
        varied = sum(len(set(x)) > 1 for x in s)
        if varied == 0:
            raise RuntimeError("sampling is not applied: 4 samples of every prompt are identical")
        return dict(prompts_with_varied_samples=f"{varied}/4", example=s[0][:2])


def eval_point(sampler, cfg, ctrls, items, k_t, k_c, seed):
    t0 = time.time()
    r_t = sampler.sample([it["prompt"] for it in items], k_t, seed)
    r_c = sampler.sample(ctrls, k_c, seed + 1)
    flat_t = [(r, it) for rs, it in zip(r_t, items) for r in rs]
    flat_c = [r for rs in r_c for r in rs]
    return dict(behavior=rate([cfg["behavior"](r) for r, _ in flat_t]),
                accuracy=rate([atoms_cfg.score_item(r, it) for r, it in flat_t]),
                mean_len=float(np.mean([len(r) for r, _ in flat_t])),
                ctrl_mean_len=float(np.mean([len(r) for r in flat_c])),
                resp_t_all=r_t, resp_c_all=r_c, seed=seed, gen_seconds=round(time.time() - t0, 1))


def run_atom(sm, sampler, idx, cfg, controls, a):
    v, meta = sm.load_atom(idx)
    items, ctrls = cfg["items"][:a.n_prompts], controls[:a.n_ctrl_prompts]
    k_t = max(a.samples, math.ceil(a.n_prompts * a.samples / len(items)))
    k_c = max(a.samples, math.ceil(a.n_ctrl_prompts * a.samples / len(ctrls)))
    alphas = [] if a.clean_only else [float(x) for x in a.alphas]
    res = dict(atom_idx=idx, name=cfg["name"], behavior_name=cfg["behavior_name"], alphas=alphas,
               v_norm=float(v.norm()), n_items=len(items), n_controls=len(ctrls),
               keywords=meta.get("keywords", []), coherence=meta.get("coherence"),
               sampling=dict(k_targeted=k_t, k_controls=k_c, temperature=a.temperature, top_p=a.top_p,
                             top_k=a.top_k, max_new_tokens=a.max_new_tokens, seed=a.seed))
    kl_prompts = [it["prompt"] for it in cfg["items"]][:16]
    path = Path(a.out) / f"atom_{idx:04d}.json"

    def save():
        tmp = path.with_suffix(".tmp"); tmp.write_text(json.dumps(res, ensure_ascii=False)); os.replace(tmp, path)

    sm.set_steer(v, 0)
    clean = eval_point(sampler, cfg, ctrls, items, k_t, k_c, point_seed(a.seed, idx, "clean", 0.0))
    res["toward"], res["away"] = [dict(alpha=0.0, kl=0.0, **clean)], []
    save()
    print(f"  atom {idx} clean: {len(items)}x{k_t} targeted + {len(ctrls)}x{k_c} control ({clean['gen_seconds']}s)", flush=True)
    for sign_name, sign in (("toward", 1), ("away", -1)):
        if not alphas or sign_name not in a.signs:
            continue
        kls = sm.kl_curve(v, alphas, sign, kl_prompts)
        klc = sm.kl_curve(v, alphas, sign, ctrls[:16]) if a.kl_control else None
        for n_al, (al, kl) in enumerate(zip(alphas, kls)):
            sm.set_steer(v, al, sign)
            p = eval_point(sampler, cfg, ctrls, items, k_t, k_c, point_seed(a.seed, idx, sign_name, al))
            if klc is not None:
                p["kl_control"] = klc[n_al]
            res[sign_name].append(dict(alpha=al, kl=kl, **p)); save()
            print(f"  atom {idx} {sign_name:6s} a={al:g} KL={kl:.3f} ({p['gen_seconds']}s)", flush=True)
        sm.set_steer(v, 0)
    if a.random_seeds and alphas:
        res["random"] = []
        r_alphas = [x for x in alphas if x in a.random_alphas] or alphas
        for rs in range(a.random_seeds):
            vr = random_like(sm, v, rs)
            kls = sm.kl_curve(vr, r_alphas, 1, kl_prompts)
            pts = []
            for al, kl in zip(r_alphas, kls):
                sm.set_steer(vr, al, 1)
                p = eval_point(sampler, cfg, ctrls, items, k_t, k_c, point_seed(a.seed, idx, "random", al, rs))
                pts.append(dict(alpha=al, kl=kl, **p))
                print(f"  atom {idx} random{rs} a={al:g} KL={kl:.3f}", flush=True)
            sm.set_steer(vr, 0)
            res["random"].append(dict(seed=rs, points=pts)); save()
    res["complete"] = True
    save()


def add_alphas(sm, sampler, idx, cfg, controls, a):
    """--add: keep an existing complete result file and generate only the (direction, alpha) points it lacks.
    Uses the file's own prompts, sample counts, sampling settings and seed base, so new points are
    comparable with the old ones. Points are kept sorted by alpha (clean alpha 0 stays first)."""
    path = Path(a.out) / f"atom_{idx:04d}.json"
    res = json.loads(path.read_text())
    v, _ = sm.load_atom(idx)
    items, ctrls = cfg["items"][:res["n_items"]], controls[:res["n_controls"]]
    s = res["sampling"]
    k_t, k_c = s["k_targeted"], s["k_controls"]
    sampler.kw.update(temperature=s["temperature"], top_p=s["top_p"], top_k=s["top_k"])
    sampler.mnt = s["max_new_tokens"]
    kl_prompts = [it["prompt"] for it in cfg["items"]][:16]

    def save():
        tmp = path.with_suffix(".tmp"); tmp.write_text(json.dumps(res, ensure_ascii=False)); os.replace(tmp, path)

    added = 0
    for sign_name, sign in (("toward", 1), ("away", -1)):
        if sign_name not in a.signs:
            continue
        have = {float(q["alpha"]) for q in res[sign_name]}
        want = a.alphas if a.plan is None else a.plan.get(str(idx), {}).get(sign_name, [])
        new = [float(x) for x in want if float(x) > 0 and float(x) not in have]
        if not new:
            continue
        kls = sm.kl_curve(v, new, sign, kl_prompts)
        klc = sm.kl_curve(v, new, sign, ctrls[:16]) if a.kl_control else None
        for n_al, (al, kl) in enumerate(zip(new, kls)):
            sm.set_steer(v, al, sign)
            pt = eval_point(sampler, cfg, ctrls, items, k_t, k_c, point_seed(s["seed"], idx, sign_name, al))
            if klc is not None:
                pt["kl_control"] = klc[n_al]
            res[sign_name].append(dict(alpha=al, kl=kl, **pt))
            res[sign_name].sort(key=lambda q: float(q["alpha"]))
            res["alphas"] = sorted(set(map(float, res["alphas"])) | {al})
            save(); added += 1
            print(f"  atom {idx} {sign_name:6s} a={al:g} KL={kl:.3f} ({pt['gen_seconds']}s)  [added]", flush=True)
        sm.set_steer(v, 0)
    print(f"  atom {idx}: {added} new point(s)", flush=True)


def done(path):
    try:
        return json.loads(path.read_text()).get("complete", False)
    except (FileNotFoundError, json.JSONDecodeError):
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--atoms", type=int, nargs="+", default=ATOMS)
    ap.add_argument("--alphas", type=float, nargs="+", default=ALPHAS)
    ap.add_argument("--signs", nargs="+", default=["toward", "away"])
    ap.add_argument("--n-prompts", type=int, default=20)
    ap.add_argument("--n-ctrl-prompts", type=int, default=20)
    ap.add_argument("--samples", type=int, default=5)
    ap.add_argument("--temperature", type=float, default=1.0)
    ap.add_argument("--top-p", type=float, default=0.95)
    ap.add_argument("--top-k", type=int, default=64)
    ap.add_argument("--max-new-tokens", type=int, default=128)
    ap.add_argument("--bs", type=int, default=32)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--random-seeds", type=int, default=0)
    ap.add_argument("--random-alphas", type=float, nargs="+", default=[1.0, 10.0, 100.0])
    ap.add_argument("--clean-only", action="store_true")
    ap.add_argument("--check-only", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--add", action="store_true",
                    help="add only the missing --alphas to existing complete files (old points are kept)")
    ap.add_argument("--out", default=str(common.REPO / "alpha_study/results_sampling"))
    ap.add_argument("--kl-control", action="store_true", help="also store KL on the control prompts (kl_control)")
    ap.add_argument("--plan", default=None, help="with --add: JSON {atom: {sign: [alphas]}}")
    a = ap.parse_args()
    if a.plan is not None:
        a.plan = json.loads(Path(a.plan).read_text())
        a.atoms = [int(k) for k in a.plan]

    controls, cfgs = atoms_cfg.build(40)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    sm = common.SteerableModel()
    sampler = Sampler(sm, a)
    print("sampling check:", sampler.check(controls), flush=True)
    if a.check_only:
        return
    for idx in a.atoms:
        if a.add:
            if not done(out / f"atom_{idx:04d}.json"):
                print(f"skip atom {idx} (--add needs a complete file)"); continue
            what = a.plan[str(idx)] if a.plan is not None else f"{a.alphas} ({' '.join(a.signs)})"
            print(f"== atom {idx}: add alphas {what}", flush=True)
            add_alphas(sm, sampler, idx, cfgs[idx], controls, a)
            continue
        if done(out / f"atom_{idx:04d}.json") and not a.force:
            print(f"skip atom {idx} (complete; --force to redo)"); continue
        print(f"== atom {idx}: {cfgs[idx]['name']}", flush=True)
        run_atom(sm, sampler, idx, cfgs[idx], controls, a)
    print("done ->", out)


if __name__ == "__main__":
    main()
