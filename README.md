# Scaling α in Gradient Atom Weight-Space Steering

**Which gradient atoms can be steered, and with what scale α?**
A measurement study built on [Gradient Atoms (Rosser, 2026, arXiv:2603.14665)](https://arxiv.org/abs/2603.14665).
POSTECH CSE research project, Fall 2026. Namjoong Im; advisor Prof. Dongwoo Kim.

**Blog (English):** https://namjoong0130.github.io/Scaling-Alpha-in-Gradient-Atom/ ·
**Final report (Korean PDF):** [`report/final_report_ko.pdf`](report/final_report_ko.pdf)

Steering moves the clean LoRA adapter along an atom's direction, θ = θ₀ − sign·α·v. For each atom direction we measure
the **usable window** [α_on, α_col): from where the behaviour starts to change to where unrelated answers start to
break. Both ends are judged by an LLM judge and compared with a bootstrap CI against a clean-vs-clean null.

| | Question | Answer |
|---|---|---|
| **RQ1** | Can one fixed α work for every atom? | Where a window exists, yes: one α covers it (α 3–5 in the phase-2 dictionary, α ≈ 1 for 6/8 controllable atoms in the phase-3 dictionary). But 7 of 12 directions have no window at any α. |
| **RQ2** | Which atom directions have a window, and can we tell beforehand? | Only **form** atoms (how to answer: clarify, list, message, style) whose clean base rate is **0.1–0.9**. That rule gets 22/23 atoms right. Knowledge/skill atoms saturate or leak. The behaviour-increasing sign is arbitrary but is always the one that makes answers longer (8/8). |

## Repository layout

```
report/                      final report (PDF), results workbook (xlsx), report brief
findings/                    all results kept in git, organised by research question
  rq1_fixed_alpha/
    phase1_greedy/           first greedy sweep (superseded; kept for the record)
    phase2_sampling/         sampling + LLM judge + bootstrap: windows, points, RQ1 summary
  rq2_controllable_atoms/
    dictionary/              5,000-doc / 500-atom dictionary: atom characterisations
    core_set/                23 hand-picked atoms × 2 directions: points, examples
    wide_set/                35 random atoms × 2 directions: points, examples
    classification/          per-direction table (window, none-type, base rate, stats)
    criteria/                pre-registered criteria check, Spearman, length rule
    human_check/             blind human labels vs judge (agreement, kappa)
    design/                  phase-3 plan, atom selection, stage times
alpha_study/                 measurement code (sweep, judges, bootstrap, analysis scripts)
docs/                        GitHub Pages blog (figures from alpha_study/analysis/blog_figures.py)
src/gradient_atoms/, experiments/   upstream library and pipeline scripts (Rosser, Apache 2.0)
upstream/                    original paper PDF and the upstream project page (reference only)
```

See [`findings/README.md`](findings/README.md) for which file backs which claim in the report, and
[`alpha_study/README.md`](alpha_study/README.md) for how to run the measurements.

Large artifacts (adapter, gradients, steering vectors, raw generations and judgments) are not in git.

## Reproducing the figures and workbook

```bash
pip install matplotlib pandas openpyxl scipy
python alpha_study/analysis/blog_figures.py        # docs/assets/fig/*.png
python alpha_study/analysis/build_results_xlsx.py  # report/alpha_study_results.xlsx
python alpha_study/analysis/p3_criteria.py --table findings/rq2_controllable_atoms/classification/table.csv \
    --core-points findings/rq2_controllable_atoms/core_set/points.csv --out findings/rq2_controllable_atoms/criteria
```

---

## 한국어 요약

Gradient Atoms(Rosser, 2026) 저자 코드 위에서 **atom마다 steering 세기 α를 어떻게 정할지**를 연구했다.
최종 보고서는 [`report/final_report_ko.pdf`](report/final_report_ko.pdf), 보고서 작성용 정리는 [`report/REPORT_BRIEF.md`](report/REPORT_BRIEF.md),
모든 숫자는 [`report/alpha_study_results.xlsx`](report/alpha_study_results.xlsx)에 있다.

- **RQ1.** 고정된 α 하나로 모든 atom에서 사용 가능 구간 안의 효과를 낼 수 있는가?
  → 구간이 있는 방향에서는 고정 α로 충분하다. 다만 12개 방향 중 7개는 어떤 α에서도 구간이 없다.
- **RQ2.** 어떤 atom 방향에서 구간이 생기고, 어떤 방향에서 생기지 않는가?
  → 응답의 **형식**을 바꾸는 atom이면서 clean 기본 행동 정도가 **0.1~0.9**인 atom만 양방향 조절이 된다(23개 중 22개 적중).

| 단계 | 무엇 | 결과 위치 |
|---|---|---|
| 1단계 | greedy α 스윕, atom 6개 | `findings/rq1_fixed_alpha/phase1_greedy/` |
| 2단계 | 샘플링 + LLM judge + 신뢰구간, atom 6개 × 2방향 (RQ1) | `findings/rq1_fixed_alpha/phase2_sampling/` |
| 3단계 | 문서 5,000개 / atom 500개 사전, 핵심 23 + 무작위 35 atom, 기준 검증, 사람 판정 (RQ2) | `findings/rq2_controllable_atoms/` |

### 폴더

| 이름 | 역할 |
|---|---|
| `alpha_study/` | 내 연구 코드: α 스윕, LLM judge(로컬 Ollama `qwen2.5:7b`), 신뢰구간, 분석. 실행 방법은 `alpha_study/README.md` |
| `findings/` | RQ별 결과 (위 표) |
| `report/` | 최종 보고서 PDF, 결과 엑셀, 보고서 정리 |
| `docs/` | 영문 블로그 (GitHub Pages) |
| `src/gradient_atoms/` | 저자 라이브러리: gradient 추출, 투영, dictionary learning, steering |
| `experiments/` | 저자 실험 스크립트 (`steer_behavioral_atoms.py`의 질문 세트를 `alpha_study/atoms_cfg.py`가 사용) |
| `upstream/` | 원 논문 PDF와 저자 프로젝트 페이지 (참고용) |

### 서버에서 실행 (요약)

```bash
git clone https://github.com/Namjoong0130/Scaling-Alpha-in-Gradient-Atom.git gradient_atoms && cd gradient_atoms
bash alpha_study/setup_env.sh && source .venv/bin/activate
# git에 없는 파일: clean 어댑터 → experiments/upstream/output/clean_5000/, steering 벡터 → results/steering_vectors/
bash alpha_study/run_pipeline.sh check     # 이후 단계는 alpha_study/README.md
```

---

## Upstream

The pipeline code in `src/gradient_atoms/` and `experiments/` is by J. Rosser, licensed under Apache 2.0 (see `LICENSE`).
This project is independent and not affiliated with or endorsed by the original author.

```bibtex
@article{rosser2026gradientatoms,
  title   = {Gradient Atoms: Unsupervised Discovery, Attribution and Steering of Model Behaviors
             via Sparse Decomposition of Training Gradients},
  author  = {Rosser, J.},
  journal = {arXiv preprint arXiv:2603.14665},
  year    = {2026}
}
```
