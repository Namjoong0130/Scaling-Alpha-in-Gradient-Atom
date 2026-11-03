"""CPU sanity test of compare.py on fake sweep files (NOT real results)."""
import json, os, numpy as np
rng = np.random.default_rng(0); os.makedirs("/tmp/synth", exist_ok=True)
al = list(np.geomspace(1e-5, 10, 13))
for i in range(40):
    norm = float(np.exp(rng.normal(3, 1))); coh = float(rng.uniform(.3, .9))
    mu = np.log(1.0) - 0.9 * (np.log(norm) - 3) + rng.normal(0, .3)      # best alpha ~ 1/norm
    rows = [dict(alpha=0.0, behavior=.1, control=.1, accuracy=.1)]
    kl = []
    for a in al:
        s = 1 / (1 + np.exp(-(np.log(a) - mu) * 2)); k = (a * norm) ** 2 * 1e-3
        kl.append(float(k))
        rows.append(dict(alpha=a, behavior=.1 + .8 * s, control=min(1, .1 + min(k, 1) * .5), accuracy=.1 + .7 * s))
    json.dump(dict(atom=i, name=f"s{i}", coherence=coh, norm=norm, dim=1000, n_active=int(rng.integers(5, 300)),
                   alphas=al, runs=dict(toward=dict(kl=kl, rows=rows))), open(f"/tmp/synth/atom_{i:04d}.json", "w"))
