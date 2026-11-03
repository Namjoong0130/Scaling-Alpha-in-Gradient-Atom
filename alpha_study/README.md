# alpha_study — per-atom steering scale (untested on GPU)

STATUS: written without a GPU. common/tasks/sweep/judge are syntax-checked and the atom-definition parser
and Accuracy checkers were run; the model-dependent code (SteerableModel, kl_curve, sweep.py) has NOT been
executed. compare.py was run only on synthetic data (synthetic_test.py) to check the plumbing; those numbers mean nothing.

## Blocker: Phase 1 artifacts
The repo ships no adapter / EKFAC factors / atoms. Needed first:
 1. experiments/upstream/train_clean.py   -> experiments/upstream/output/clean_5000   (LoRA)
 2. experiments/upstream/compute_ekfac.py -> EKFAC factors
 3. experiments/extract_gradients.py, learn_atoms.py -> results/atoms.pt, steering_vectors/atom_XXXX.pt
Steps 3 and the steer script still hard-code ~/infusion paths (INFUSION_ROOT, experiments_infusion_uk/
train/output_v4/clean_5000, attribute/results_v4/...). Either recreate that layout with symlinks or patch the paths.
Single GPU: accelerate launch --num_processes 1 (effective batch changes), lower FACTOR_BATCH_SIZE if OOM.

## Run order (after atoms exist)
 python sweep.py --atoms 415 64 161 469 299 --acc 415=yesno      # RQ1 (add an arithmetic atom: --acc <idx>=arith)
 python judge_bsr.py --atoms 415 --examples ...                  # BSR (optional; regex rate is the proxy)
 python compare.py --dir results --budget 0.5 --target 0.5       # RQ2 (needs >= ~30 atoms to mean anything)

## Notes
 * Only 5 atoms are defined in the authors' script; RQ2 regressors need many more -> define more atoms
   (name + prompts + checker) or use label proxies.
 * Method 2 (match output magnitude) with a fixed KL target is the same alpha as method 1 with that budget;
   it differs only by predicting it from atom features instead of measuring it. Decide how to separate them.
 * compare.py interpolates metrics between sweep grid points; re-measure at the chosen alpha for final numbers.
