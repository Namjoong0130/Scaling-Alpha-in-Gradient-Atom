"""Fixed-alpha sweep (RQ1): for each atom, steer with theta0 - sign*alpha*v over an alpha grid.

Per (atom, sign, alpha) we record: behavior rate on targeted prompts, behavior rate on controls
(leakage), accuracy (gold-based, task atoms only), mean response length, KL(clean||steered), and
sample responses. alpha=0 (clean baseline) is stored first under 'toward'.

  smoke:  python alpha_study/sweep.py --atoms 56 --alphas 1e-3 1e-2 1e-1 --n-targeted 10 --n-controls 8 --out /tmp/smoke
  full:   python alpha_study/sweep.py --atoms 56 155 68 42 54 184
  KL only (any atom): python alpha_study/sweep.py --atoms 3 7 --no-gen   (needs a cfg; uses controls as prompts)
"""
from __future__ import annotations
import argparse, json, time
from pathlib import Path
import numpy as np

import common
import atoms_cfg


def rate(xs):
    xs = [x for x in xs if x is not None]
    return float(np.mean(xs)) if xs else None


def eval_point(sm, cfg, controls, items, gen, max_new_tokens):
    """Generate for the current (already steered) model and score."""
    out = {}
    if not gen:
        return out
    beh = cfg["behavior"]
    r_t = sm.generate([it["prompt"] for it in items], max_new_tokens=max_new_tokens)
    r_c = sm.generate(controls, max_new_tokens=max_new_tokens)
    out["behavior"] = rate([beh(r) for r in r_t])
    out["control"] = rate([beh(r) for r in r_c])
    out["accuracy"] = rate([atoms_cfg.score_item(r, it) for r, it in zip(r_t, items)])
    out["mean_len"] = float(np.mean([len(r) for r in r_t]))
    out["resp_targeted"] = r_t[:8]
    out["resp_control"] = r_c[:4]
    return out


def run_atom(sm, idx, cfg, controls, a):
    v, meta = sm.load_atom(idx)
    items = cfg["items"][:a.n_targeted]
    controls = controls[:a.n_controls]
    alphas = [float(x) for x in a.alphas]
    res = dict(atom_idx=idx, name=cfg["name"], behavior_name=cfg["behavior_name"], alphas=alphas,
               v_norm=float(v.norm()), n_items=len(items), n_controls=len(controls),
               keywords=meta.get("keywords", []), coherence=meta.get("coherence"))
    kl_prompts = [it["prompt"] for it in items][:16]
    for sign_name, sign in (("toward", 1), ("away", -1)):
        if sign_name not in a.signs:
            continue
        pts = []
        t0 = time.time()
        if sign == 1:  # clean baseline, stored once
            sm.set_steer(v, 0)
            p = eval_point(sm, cfg, controls, items, not a.no_gen, a.max_new_tokens)
            pts.append(dict(alpha=0.0, kl=0.0, **p))
        kls = sm.kl_curve(v, alphas, sign, kl_prompts)
        for al, kl in zip(alphas, kls):
            sm.set_steer(v, al, sign)
            p = eval_point(sm, cfg, controls, items, not a.no_gen, a.max_new_tokens)
            pts.append(dict(alpha=al, kl=kl, **p))
            msg = " ".join(f"{k}={p[k]:.2f}" for k in ("behavior", "control", "accuracy")
                           if p.get(k) is not None)
            print(f"  atom {idx} {sign_name:6s} a={al:.1e} KL={kl:.3f} {msg}", flush=True)
        sm.set_steer(v, 0)
        res[sign_name] = pts
        print(f"  atom {idx} {sign_name} done in {time.time() - t0:.0f}s", flush=True)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--atoms", type=int, nargs="+", required=True)
    ap.add_argument("--alphas", type=float, nargs="+", default=list(np.geomspace(1e-5, 10, 13)))
    ap.add_argument("--signs", nargs="+", default=["toward", "away"])
    ap.add_argument("--n-targeted", type=int, default=60)
    ap.add_argument("--n-controls", type=int, default=40)
    ap.add_argument("--max-new-tokens", type=int, default=128)
    ap.add_argument("--no-gen", action="store_true")
    ap.add_argument("--out", default=str(common.OUT_DIR))
    a = ap.parse_args()

    controls, cfgs = atoms_cfg.build(a.n_controls)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    sm = common.SteerableModel()
    for idx in a.atoms:
        cfg = cfgs.get(idx)
        if cfg is None:  # untyped atom: KL only, controls as prompts
            assert a.no_gen, f"atom {idx} has no eval config; use --no-gen for KL only"
            cfg = dict(name=f"atom {idx}", behavior_name="none", behavior=lambda r: None,
                       items=[dict(prompt=c, gold=None) for c in controls])
        print(f"== atom {idx}: {cfg['name']}", flush=True)
        res = run_atom(sm, idx, cfg, controls, a)
        (out / f"atom_{idx:04d}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print("done ->", out)


if __name__ == "__main__":
    main()
