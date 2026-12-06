"""Unproject selected atoms (from results/atoms.pt) to full-LoRA steering vectors.

  PYTHONPATH=$PWD/src python alpha_study/make_vectors.py --atoms 68 42 54 184
Writes results/steering_vectors/atom_XXXX.pt (same format as the authors'). Prints norm per atom.
Phase 3: --res points at another dictionary (e.g. ~/nj/gradient_atoms/results_5000) and STEER_DIR at a new folder:
  STEER_DIR=~/nj/gradient_atoms/results_5000/steering_vectors python alpha_study/make_vectors.py       --res ~/nj/gradient_atoms/results_5000 --factors <EK-FAC factors dir> --atoms 349 62 ...
"""
import argparse, json, os
from pathlib import Path
import torch
from gradient_atoms.projection import load_ekfac_eigen, unproject_atom
import common

FACTORS = str(common.REPO / "experiments/upstream/results/infusion_uk_ekfac/factors_infusion_uk_factors")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--atoms", type=int, nargs="*", default=[])
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--factors", default=FACTORS)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--res", default=str(common.REPO / "results"), help="folder with atoms.pt + atom_characterisations.json")
    a = ap.parse_args()

    res = Path(a.res).expanduser()
    data = torch.load(res / "atoms.pt", weights_only=False)
    D = data["dictionary"].numpy()
    module_info = data["module_info"]
    d_total = sum(m["n_params"] for m in module_info)
    idxs = list(range(D.shape[0])) if a.all else a.atoms
    os.makedirs(common.STEER_DIR, exist_ok=True)
    todo = [i for i in idxs if a.force or not os.path.exists(os.path.join(common.STEER_DIR, f"atom_{i:04d}.pt"))]
    print("to generate:", todo, "| already exist:", [i for i in idxs if i not in todo], flush=True)
    if not todo:
        return
    char = {c["atom_idx"]: c for c in json.load(open(res / "atom_characterisations.json"))}
    eig = load_ekfac_eigen(a.factors)
    for i in todo:
        sv = unproject_atom(D[i], module_info, eig, d_total)
        c = char.get(i, {})
        torch.save(dict(v_flat=sv, atom_idx=i, coherence=c.get("coherence", 0), n_active=c.get("n_active", 0),
                        keywords=c.get("keywords", [])), os.path.join(common.STEER_DIR, f"atom_{i:04d}.pt"))
        print(f"atom {i}: norm={sv.norm():.3f} dim={sv.numel()}", flush=True)


if __name__ == "__main__":
    main()
