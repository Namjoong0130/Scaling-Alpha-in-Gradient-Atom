"""RQ2: fixed-alpha baseline vs (1) KL-budget calibration, (2) output-magnitude matching regressor,
(3) performance-based regressor.  Leave-one-atom-out evaluation on sweep results.

 gain(a)   = metric(a) - metric(0)   (behavior rate, or accuracy if the atom has one), 'toward' sign
 penalty   = |control(a) - control(0)|   (side effect)
 utility   = gain - LAMBDA * penalty
 method 1  : largest alpha with KL(alpha) <= BUDGET            (no learning, needs KL curve of the atom)
 method 2  : regress log(alpha_match) from atom features, alpha_match = alpha where KL == TARGET
 method 3  : regress log(alpha_best) from atom features, alpha_best = argmax utility
 baseline  : single global alpha maximizing mean utility on the training atoms
Utilities at off-grid alphas are interpolated linearly in log-alpha (final numbers must be re-measured
at the chosen alpha with sweep.py --alphas).
"""
import argparse, json, glob
import numpy as np

LAMBDA = 1.0

def load(dirpath):
    A = []
    for f in sorted(glob.glob(f"{dirpath}/atom_*.json")):
        r = json.load(open(f)); run = r["runs"]["toward"]
        rows = {x["alpha"]: x for x in run["rows"]}
        if 0.0 not in rows or "behavior" not in rows[0.0]:
            continue
        base = rows[0.0]; al = np.array(r["alphas"])
        key = "accuracy" if "accuracy" in base else "behavior"
        gain = np.array([rows[a][key] - base[key] for a in al])
        pen = np.array([abs(rows[a]["control"] - base["control"]) for a in al])
        A.append(dict(idx=r["atom"], name=r["name"], alphas=al, kl=np.array(run["kl"]),
                      util=gain - LAMBDA * pen, gain=gain, metric=key,
                      feat=[np.log(r["norm"]), r["coherence"], np.log1p(r["n_active"]), np.log(r["dim"])]))
    return A

def interp_util(atom, a):
    return float(np.interp(np.log(a), np.log(atom["alphas"]), atom["util"]))

def alpha_at_kl(atom, target):
    la, lk = np.log(atom["alphas"]), np.log(np.maximum(atom["kl"], 1e-12))
    lk = np.maximum.accumulate(lk)                                  # enforce monotone KL
    if target <= np.exp(lk[0]): return atom["alphas"][0]
    if target >= np.exp(lk[-1]): return atom["alphas"][-1]
    return float(np.exp(np.interp(np.log(target), lk, la)))

def ridge_fit_predict(Xtr, ytr, Xte, lam=1.0):
    mu, sd = Xtr.mean(0), Xtr.std(0) + 1e-9
    Z = (Xtr - mu) / sd; Zt = (Xte - mu) / sd
    w = np.linalg.solve(Z.T @ Z + lam * np.eye(Z.shape[1]), Z.T @ (ytr - ytr.mean()))
    return Zt @ w + ytr.mean()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="results")
    ap.add_argument("--budget", type=float, default=0.5, help="KL budget (nats/token), method 1")
    ap.add_argument("--target", type=float, default=0.5, help="matched KL, method 2")
    a = ap.parse_args()
    A = load(a.dir); n = len(A)
    print(f"{n} atoms loaded")
    grid = np.unique(np.concatenate([x["alphas"] for x in A]))
    best_alpha = [x["alphas"][np.argmax(x["util"])] for x in A]
    print("per-atom best alpha:", {x['idx']: f'{b:.1e}' for x, b in zip(A, best_alpha)})
    print(f"best-alpha spread: {max(best_alpha)/min(best_alpha):.0f}x  (RQ1: >>1 means a fixed alpha is not universal)")

    X = np.array([x["feat"] for x in A])
    res = {k: [] for k in ["oracle", "fixed", "kl_budget", "magnitude_reg", "performance_reg"]}
    for i in range(n):
        tr = [j for j in range(n) if j != i]; te = A[i]
        res["oracle"].append(float(te["util"].max()))
        g = max(grid, key=lambda al: np.mean([interp_util(A[j], al) for j in tr]))
        res["fixed"].append(interp_util(te, g))
        res["kl_budget"].append(interp_util(te, alpha_at_kl(te, a.budget)))
        if n >= 4:
            ym = np.array([np.log(alpha_at_kl(A[j], a.target)) for j in tr])
            yp = np.array([np.log(best_alpha[j]) for j in tr])
            res["magnitude_reg"].append(interp_util(te, float(np.exp(ridge_fit_predict(X[tr], ym, X[i:i+1])[0]))))
            res["performance_reg"].append(interp_util(te, float(np.exp(ridge_fit_predict(X[tr], yp, X[i:i+1])[0]))))
    print(f"\n{'method':<18}{'mean utility':>14}{'regret vs oracle':>18}")
    for k, v in res.items():
        if v: print(f"{k:<18}{np.mean(v):>14.3f}{np.mean(res['oracle']) - np.mean(v):>18.3f}")
    json.dump({k: v for k, v in res.items()}, open(f"{a.dir}/compare_summary.json", "w"), indent=1)

if __name__ == "__main__":
    main()
