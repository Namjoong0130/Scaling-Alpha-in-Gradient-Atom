# Findings

All results kept in git, grouped by research question. Report section and table/figure numbers refer to
[`report/final_report_ko.pdf`](../report/final_report_ko.pdf). Every number is also in
[`report/alpha_study_results.xlsx`](../report/alpha_study_results.xlsx).

## RQ1 · Is one fixed α enough? → [`rq1_fixed_alpha/`](rq1_fixed_alpha/)

| Claim | Evidence |
|---|---|
| Phase 1 greedy sweep, superseded by phase 2 because effects could not be separated from noise (see report, RQ1 method) | `phase1_greedy/points_greedy.csv`, `phase1_greedy/atoms_greedy.csv` |
| 5 of 12 directions have a window (Table 4, blog Fig. 1) | `phase2_sampling/windows.csv` |
| One α of 3–5 (or KL 0.26–0.67) covers all 5 windows | `phase2_sampling/rq1_summary.json` |
| Null (clean vs clean) reference used for the CIs | `phase2_sampling/clean_check.json` |
| Per-α effect / collapse rates with CIs | `phase2_sampling/judge_points.csv`, `phase2_sampling/points_sampling.csv` |
| Example answers per window edge | `phase2_sampling/examples.md` |
| Judge pilot on the earlier greedy outputs | `phase2_sampling/pilot_judge/` |

## RQ2 · Which atoms have a window? → [`rq2_controllable_atoms/`](rq2_controllable_atoms/)

| Claim | Evidence |
|---|---|
| 500-atom dictionary; coherent atoms 10 → 40 | `dictionary/atom_characterisations_5000.json` |
| Core set choice (23 atoms, form/knowledge labels fixed in advance) | `design/P3_atom_selection.md`, `design/HANDOFF_phase3.md` |
| 27 / 46 core directions have a window; 10 / 7 / 6 atoms both / one / none (Fig. 2, Table 5) | `classification/table.csv`, `classification/table.md` |
| None types: saturated 9, leak 7, simultaneous 3 (Fig. 3) | `classification/table.csv` (`none_type`), `classification/none_type_examples.md` |
| Random set: 14 / 70 directions with a window | `classification/table.csv` (`set = wide`), `wide_set/` |
| Rules R1–R3′, R3 = 22 / 23 (Table 6) | `criteria/criteria.json`, `criteria/criteria.md` |
| Spearman with window width: coherence −0.45, base rate −0.44 (Fig. 4) | `criteria/criteria.json` (`spearman_*`) |
| Length rule 8 / 8 (Fig. 5) | `criteria/criteria.json` (`length_direction`) |
| Human vs judge agreement and κ (Table 7) | `human_check/human_agreement*.json`, `human_check/human_sheet*.csv` |
| Per-α points for every direction | `core_set/points.csv`, `wide_set/points.csv` |
| Full results write-up (Korean) | `P3_RESULTS_HANDOFF.md` |

Code that produced these files is in [`alpha_study/`](../alpha_study/) (judges in `alpha_study/judge/`,
analysis in `alpha_study/analysis/`).
