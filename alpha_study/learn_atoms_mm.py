"""Phase 3 step 4: EK-FAC projection + dictionary learning on the memmapped gradients.

Same computation as the authors' experiments/learn_atoms.py (project_gradients_ekfac,
run_dictionary_learning, characterise_atoms from gradient_atoms, unchanged), but the
raw gradient matrix is read from the memmap written by extract_gradients_mm.py:
projection runs in chunks of docs, and characterise_atoms reads only the rows of
each atom's top docs (for coherence). Peak RAM ~ one chunk + EK-FAC factors.

Outputs in --output_dir (same keys/format as the authors'):
  atoms.pt, atom_characterisations.json, plus G_proj.pt (projected gradients, so
  --reuse_proj can rerun the dictionary step with other settings without projecting).
Steering vectors are NOT written here: use alpha_study/make_vectors.py (step F).

  cd ~/nj/gradient_atoms
  PYTHONPATH=$PWD/src python ~/nj/gradient_atoms_v2/alpha_study/learn_atoms_mm.py \
      --n_atoms 500 --alpha 0.1 --top_k_eigen 50 --output_dir results_5000
"""
from __future__ import annotations
import argparse, json, os, statistics, sys, time
import numpy as np
import torch

ap = argparse.ArgumentParser()
ap.add_argument("--upstream", default=os.path.expanduser("~/nj/gradient_atoms"))
ap.add_argument("--grad_dir", default=None, help="folder with gradients.f32.mmap (default: --output_dir)")
ap.add_argument("--factors", default=None)
ap.add_argument("--n_atoms", type=int, default=500)
ap.add_argument("--top_k_eigen", type=int, default=50)
ap.add_argument("--alpha", type=float, default=0.1)
ap.add_argument("--max_iter", type=int, default=100)
ap.add_argument("--chunk", type=int, default=250)
ap.add_argument("--reuse_proj", action="store_true")
ap.add_argument("--output_dir", required=True)
args = ap.parse_args()

UP = os.path.join(args.upstream, "experiments", "upstream")
sys.path.insert(0, UP)
sys.path.insert(0, os.path.join(args.upstream, "src"))
from compute_ekfac import load_clean_training_data  # noqa: E402
from gradient_atoms.projection import load_ekfac_eigen, project_gradients_ekfac  # noqa: E402
from gradient_atoms.dictionary import run_dictionary_learning, characterise_atoms  # noqa: E402

FACTORS = args.factors or os.path.join(UP, "results", "infusion_uk_ekfac", "factors_infusion_uk_factors")
DATA_REPO = "jrosseruk/subl-learn-data"


class RowReader:
    """gradients[idx] -> torch tensor of those rows, read from the memmap."""
    def __init__(self, mm):
        self.mm = mm

    def __getitem__(self, idx):
        return torch.from_numpy(np.asarray(self.mm[idx]))


def main():
    os.makedirs(args.output_dir, exist_ok=True)
    gdir = args.grad_dir or args.output_dir
    meta = json.load(open(os.path.join(gdir, "gradients_meta.json")))
    n, d, lora_names = meta["n_docs"], meta["d"], meta["lora_names"]
    done = np.load(os.path.join(gdir, "gradients_done.npy"))
    assert done.all(), f"extraction incomplete: {int(done.sum())}/{n} rows done"
    mm = np.memmap(os.path.join(gdir, "gradients.f32.mmap"), dtype=np.float32, mode="r", shape=(n, d))
    print(f"Gradients: {n} docs x {d} params (memmap)", flush=True)

    docs = load_clean_training_data(DATA_REPO, n)
    proj_path = os.path.join(args.output_dir, "G_proj.pt")

    if args.reuse_proj and os.path.exists(proj_path):
        saved = torch.load(proj_path, weights_only=False)
        assert saved["top_k_eigen"] == args.top_k_eigen
        G_proj, module_info = saved["G_proj"], saved["module_info"]
        print(f"Reusing {proj_path}: {tuple(G_proj.shape)}", flush=True)
    else:
        print("Loading EK-FAC factors...", flush=True)
        ekfac = load_ekfac_eigen(FACTORS)
        t0 = time.time()
        parts, module_info = [], None
        for s in range(0, n, args.chunk):
            e = min(n, s + args.chunk)
            g = torch.from_numpy(np.array(mm[s:e]))
            p, mi = project_gradients_ekfac(g, lora_names, ekfac, args.top_k_eigen)
            parts.append(p)
            module_info = module_info or mi  # depends only on eigenvalues: identical per chunk
            del g
            print(f"  projected docs {e}/{n} ({time.time()-t0:.0f}s)", flush=True)
        G_proj = torch.cat(parts)
        del ekfac
        torch.save({"G_proj": G_proj, "module_info": module_info, "top_k_eigen": args.top_k_eigen}, proj_path)
        print(f"Projection done: {tuple(G_proj.shape)} in {time.time()-t0:.0f}s -> {proj_path}", flush=True)

    print(f"\nDictionary learning ({args.n_atoms} atoms, alpha={args.alpha})...", flush=True)
    t0 = time.time()
    D, A, grad_norms = run_dictionary_learning(G_proj, n_atoms=args.n_atoms, alpha=args.alpha,
                                               max_iter=args.max_iter)
    print(f"  total {time.time()-t0:.0f}s", flush=True)

    print("\nCharacterising atoms...", flush=True)
    info = characterise_atoms(D, A, RowReader(mm), docs, args.n_atoms)
    info.sort(key=lambda x: -x["coherence"])

    torch.save({
        "dictionary": torch.tensor(D, dtype=torch.float32),
        "coefficients": torch.tensor(A, dtype=torch.float32),
        "grad_norms": torch.tensor(grad_norms, dtype=torch.float32),
        "module_info": module_info,
        "lora_names": lora_names,
        "n_atoms": args.n_atoms,
        "top_k_eigen": args.top_k_eigen,
        "alpha": args.alpha,
    }, os.path.join(args.output_dir, "atoms.pt"))
    with open(os.path.join(args.output_dir, "atom_characterisations.json"), "w") as f:
        json.dump(info, f, indent=2)

    coh = [a["coherence"] for a in info]
    act = [a["n_active"] for a in info]
    print(f"\ncoherence median {statistics.median(coh):.4f} | n_active median {statistics.median(act)} "
          f"| dead atoms (n_active<2) {sum(x < 2 for x in act)}", flush=True)
    print(f"{'Rank':>4} {'Atom':>5} {'Coher':>7} {'nActive':>8} {'MeanCoeff':>10}  Keywords")
    for r, a in enumerate(info[:50]):
        print(f"{r+1:>4} {a['atom_idx']:>5} {a['coherence']:>7.3f} {a['n_active']:>8} "
              f"{a['mean_coeff']:>10.4f}  {', '.join(a['keywords'][:8])}")
    print("\nDone!", flush=True)


if __name__ == "__main__":
    main()
