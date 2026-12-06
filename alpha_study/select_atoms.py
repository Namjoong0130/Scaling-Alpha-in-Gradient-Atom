"""Phase 3 step E helper: show atoms with the beginnings of their top documents, and draw the random wide set.

  # read candidates (markdown to stdout or --md file)
  python alpha_study/select_atoms.py --res ~/nj/gradient_atoms/results_5000 --top 60 --n-docs 5
  python alpha_study/select_atoms.py --res ... --atoms 349 62 429 --n-docs 5 --md review.md
  # fixed-seed random wide set, excluding the core atoms
  python alpha_study/select_atoms.py --res ... --random 35 --seed 0 --exclude 349 62 ...

Docs are rebuilt with the same loader and order as learn_atoms_mm.py (compute_ekfac.load_clean_training_data),
so top_doc_indices index into them directly.
"""
from __future__ import annotations
import argparse, json, os, random, sys


def load_docs(upstream, n):
    sys.path.insert(0, os.path.join(upstream, "experiments", "upstream"))
    from compute_ekfac import load_clean_training_data
    return load_clean_training_data("jrosseruk/subl-learn-data", n)


def msg(doc, role):
    return next((m["content"] for m in doc["messages"] if m["role"] == role), "")


def clip(s, n):
    s = " ".join(s.split())
    return (s[:n] + "…") if len(s) > n else s


def atom_md(c, docs, n_docs, nu, na):
    out = [f"\n### atom {c['atom_idx']}  (coh {c['coherence']:.3f}, n_active {c['n_active']}, "
           f"mean_coeff {c['mean_coeff']:.3f})\nkeywords: {', '.join(c['keywords'][:12])}\n\n"
           "| # | user | assistant |\n|---|---|---|\n"]
    for r, d in enumerate(c["top_doc_indices"][:n_docs]):
        u, a = clip(msg(docs[d], "user"), nu), clip(msg(docs[d], "assistant"), na)
        out.append(f"| {r+1} | {u.replace('|', '/')} | {a.replace('|', '/')} |\n")
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--res", required=True, help="folder with atom_characterisations.json")
    ap.add_argument("--upstream", default=os.path.expanduser("~/nj/gradient_atoms"))
    ap.add_argument("--atoms", type=int, nargs="*", default=[])
    ap.add_argument("--top", type=int, default=0, help="also show the N most coherent atoms")
    ap.add_argument("--random", type=int, default=0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--exclude", type=int, nargs="*", default=[])
    ap.add_argument("--n-docs", type=int, default=5)
    ap.add_argument("--user-chars", type=int, default=140)
    ap.add_argument("--asst-chars", type=int, default=110)
    ap.add_argument("--md", default=None)
    a = ap.parse_args()

    chars = json.load(open(os.path.join(a.res, "atom_characterisations.json")))
    by = {c["atom_idx"]: c for c in chars}
    if a.random:
        pool = sorted(i for i in by if i not in set(a.exclude))
        pick = sorted(random.Random(a.seed).sample(pool, a.random))
        print("random:", " ".join(map(str, pick)))
        a.atoms = list(a.atoms) + pick
    order = [c["atom_idx"] for c in chars[:a.top]] + [i for i in a.atoms if i not in
                                                      {c["atom_idx"] for c in chars[:a.top]}]
    if not order:
        return
    docs = load_docs(a.upstream, json.load(open(os.path.join(a.res, "gradients_meta.json")))["n_docs"]
                     if os.path.exists(os.path.join(a.res, "gradients_meta.json")) else 5000)
    text = "".join(atom_md(by[i], docs, a.n_docs, a.user_chars, a.asst_chars) for i in order)
    if a.md:
        open(a.md, "w").write(text)
        print("wrote", a.md)
    else:
        print(text)


if __name__ == "__main__":
    main()
