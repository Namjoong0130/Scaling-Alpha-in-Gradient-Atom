# Gradient Atom 기반 Weight-Space Steering의 Atom별 적정 Scale 연구

POSTECH 컴퓨터공학과 과제연구 (임남중, 지도교수 김동우 교수님).
저자 코드 [Gradient Atoms (Rosser, 2026, arXiv:2603.14665)](Gradient_Atoms.pdf) 위에서, **atom마다 steering 세기 α를 얼마로 해야 하는지**를 연구한다.

- **RQ1:** 고정된 α 하나로 모든 atom에서 효과를 낼 수 있는가?
- **RQ2:** atom별 α를 정하는 방법(KL 예산, 출력 크기 매칭 회귀, 성능 기반 회귀) 중 무엇이 고정 α보다 나은가?

> **현재 상태 (2026-12-16): 1~3단계 완료.** RQ1의 답("구간이 있으면 고정 α로 충분하고, 문제는 구간의 유무")에 따라 연구 질문을 **"어떤 atom 방향에서 사용 가능 구간이 생기는가"**로 바꿨다. RQ2는 하지 않았다.
> 아래 1~4절은 2단계 시점의 설명이다(문서 2,000개 / atom 200개). 3단계는 문서 5,000개 / atom 500개 사전을 쓴다.
>
> | 단계 | 무엇 | 문서 | 결과 |
> |---|---|---|---|
> | 1단계 | greedy α 스윕, atom 6개, 임의 기준 | (이 README 1절 표, `alpha_study/README.md` 1절) | `alpha_study/reports/phase1/` |
> | 2단계 | 샘플링 + LLM judge + 신뢰구간, atom 6개 × 2방향 | `alpha_study/README.md` | `alpha_study/reports/phase2/` |
> | 3단계 | atom 500개 사전, 핵심 23 + 무작위 35 atom, 기준 검증, 사람 판정 | `alpha_study/docs/phase3/` | `alpha_study/reports/phase3/` |
> | 종합 | 1~3단계 모든 숫자 엑셀, 보고서 작성용 정리 | `alpha_study/REPORT_BRIEF.md` | `alpha_study/reports/alpha_study_results.xlsx` |

---

## 1. 한눈에 보는 전체 파이프라인

```
[A. 저자 파이프라인 재현 — 완료]                         [B. 내 연구 — alpha_study/]

 Gemma-3 4B ──① LoRA SFT──▶ clean LoRA 어댑터(θ₀)
                │                  │
                ②EK-FAC            │
                ▼                  ▼
 학습 문서 2,000개 ──③ 문서별 gradient──▶ ④ 분해(atom 200개) ──⑤ unproject──▶ steering 벡터 v
                                                                                │
                                                     θ = θ₀ − sign·α·v ◀───────┘
                                                           │
                                  ⑥ α를 바꿔 가며 생성 (질문 20개 × 샘플 5개)
                                  ⑦ LLM judge: 효과가 났나 / 응답이 망가졌나
                                  ⑧ 신뢰구간 → 효과 시작, 붕괴 시작, 사용 가능 구간
                                  ⑨ RQ1: 고정 α(또는 고정 KL) 하나가 모든 구간에 들어가나
                                  ⑩ RQ2: atom별 α 결정 방법 비교 (예정)
```

| 단계 | 하는 일 | 코드 | 결과물 | 상태 |
|---|---|---|---|---|
| ① | Gemma-3 4B를 학습 문서로 LoRA 미세조정 | `experiments/upstream/train_clean.py` | clean LoRA 어댑터 `clean_5000/` | 완료 |
| ② | 어댑터의 EK-FAC 계산 (곡률 정보) | `experiments/upstream/compute_ekfac.py` | EK-FAC factors | 완료 |
| ③ | 문서마다 gradient 추출 | `experiments/extract_gradients.py` | 문서별 gradient | 완료 (문서 2,000개로 축소) |
| ④ | gradient를 EK-FAC로 투영 → 희소 dictionary learning → atom 특성 정리 | `experiments/learn_atoms.py` | `atoms.pt`, `atom_characterisations.json` | 완료 (atom 200개) |
| ⑤ | atom을 LoRA 가중치 공간 방향으로 복원 | `alpha_study/make_vectors.py` | `steering_vectors/atom_XXXX.pt` | 완료 (6개 atom) |
| ⑥~⑨ | α 스윕, judge, 신뢰구간, RQ1 | `alpha_study/` | `alpha_study/results_sampling/`, `judge_sampling/` | **지금 할 일** |
| ⑩ | RQ2 방법 비교 | (작성 예정, `Backup/`의 이전 `compare.py` 참고) | | 예정 |

**연구에 쓰는 atom 6개:** 56 짧은 사실형 QA · 155 문장 재작성 · 68 금액 계산 · 42 리스트 조작 · 54, 184 입력 요청형 거절. 각각 toward(+)와 away(−) 두 방향, 총 12개 조합.

---

## 2. 폴더와 파일

### 2.1 최상위

| 이름 | 무엇 | 역할 |
|---|---|---|
| `alpha_study/` | **내 연구 코드** | α 스윕, LLM judge, RQ1 분석. 자세한 설명은 `alpha_study/README.md` |
| `src/gradient_atoms/` | 저자 라이브러리 | gradient 추출, 투영, dictionary learning, steering의 핵심 함수 |
| `experiments/` | 저자 실험 스크립트 | 위 라이브러리로 ①~④ 단계를 실제로 실행 |
| `Backup/` | 보관 | 저자 파이프라인 결과물(어댑터, atom 결과)과 이전 코드 |
| `docs/` | 저자 문서 | 참고용 |
| `Gradient_Atoms.pdf` | 원 논문 | Rosser (2026) |
| `pyproject.toml` | 패키지 설정 | `pip install -e .`로 `src/gradient_atoms` 설치 |
| `LICENSE` | Apache 2.0 | 저자 코드의 라이선스 |

### 2.2 `src/gradient_atoms/` (저자 라이브러리)

| 파일 | 역할 |
|---|---|
| `extract.py` | 문서별 gradient 추출 |
| `projection.py` | gradient를 EK-FAC 고유벡터로 투영(차원 축소, 스케일 조정), atom을 원래 공간으로 복원(`unproject_atom`). `make_vectors.py`가 사용 |
| `dictionary.py` | 희소 dictionary learning (gradient → atom) |
| `steering.py` | steering된 어댑터 만들기 (θ₀ − sign·α·v) |
| `plotting.py` | 그림 그리기 |

### 2.3 `experiments/` (저자 실험 스크립트)

| 파일 | 역할 | 내 연구에서 |
|---|---|---|
| `upstream/train_clean.py` | ① LoRA SFT로 clean 어댑터 학습 | 재실행 불필요 |
| `upstream/compute_ekfac.py` | ② EK-FAC factors 계산 | 재실행 불필요 |
| `upstream/config.py` | upstream 설정 (모델, 데이터, 경로) | |
| `extract_gradients.py` | ③ 문서별 gradient 추출 (저자 설정: GPU 8개) | 재실행 불필요 |
| `learn_atoms.py` | ④ 투영 → dictionary learning → atom 특성 정리 | 재실행 불필요 |
| `steer_behavioral_atoms.py` | 저자의 steering 평가. 안의 `ATOM_DEFS`에 atom별 질문 세트가 있음 | **필요.** `alpha_study/atoms_cfg.py`가 여기서 거절 질문과 대조군 질문을 읽어 옴 (실행하지는 않음) |
| `steer_atom.py` | atom 하나 steering | 참고용 |
| `plot_atoms.py`, `plot_behavioral_steering.py`, `visualize.py` | 저자 그림 | 참고용 |
| `run.sh` | 저자 파이프라인 일괄 실행 | 참고용 |

### 2.4 `alpha_study/` (내 연구 코드)

| 파일 | 역할 |
|---|---|
| `common.py` | 모델과 clean 어댑터를 한 번 불러와 LoRA 가중치를 θ₀ − sign·α·v로 바꿔 끼움, 생성(greedy/샘플링), KL 계산 |
| `atoms_cfg.py` | 6개 atom의 평가 질문, 대조군 질문, 채점 함수 |
| `make_vectors.py` | ⑤ atom → steering 벡터 |
| `sample_sweep.py` | ⑥ α마다 질문 20개 × 샘플 5개 생성 |
| `judge/` | ⑦⑧ LLM judge(효과, 붕괴), 신뢰구간, 효과 시작·붕괴 시작·구간, 응답 예시, 사람 대조 |
| `analysis/rq1_windows.py` | ⑨ α축·KL축 구간 비교, 고정 값 하나가 맞추는 조합 수, 상관관계 |
| `run_pipeline.sh` | ⑥~⑨를 단계 이름으로 실행 |
| `setup_env.sh` | 서버 환경 설치 |
| `README.md` | 판정 기준, 신뢰구간, 실행 방법의 상세 설명 |
| `select_atoms.py`, `extract_gradients_mm.py`, `learn_atoms_mm.py` | 3단계: atom 선정, 문서 5,000개 기울기 memmap 추출, atom 500개 사전 학습 |
| `analysis/p3_*.py`, `analysis/build_results_xlsx.py` | 3단계 분류표·경계 보강·기준 검증·대표 응답, 1~3단계 결과 엑셀 |
| `run_p3_all.sh`, `watch_p3.sh` | 3단계 전체 실행과 진행 확인 (`ATOM_DICT=phase3`) |
| `docs/phase3/` | 3단계 지시서, atom 선정(승인됨), 결과 정리 |
| `reports/` | 단계별 결과(`phase1/`, `phase2/`, `phase3/`)와 엑셀 |
| `REPORT_BRIEF.md` | 최종 보고서 작성용 정리 |

### 2.5 `Backup/` (보관)

| 위치 | 내용 | 비고 |
|---|---|---|
| `Pipeline_Backup/Finetuned Model/clean_5000/` | ① clean LoRA 어댑터 | 실행 전에 제자리로 복사 필요 (3절) |
| `Pipeline_Backup/Atom results/steering_vectors/` | ⑤ steering 벡터 | 실행 전에 제자리로 복사 필요 (3절) |
| `Pipeline_Backup/Atom results/atom_characterisations.json` | ④ atom별 키워드, coherence, 상위 문서 | `make_vectors.py`와 atom 행동 설명 작성에 사용 |
| `Pipeline_Backup/Atom results/atom_classification` | atom 분류표 (엑셀) | atom 선정 시 참고 |
| `alpha_study_old/` (옮길 예정) | 이전 greedy 실험 코드와 결과 | `results/`는 judge 예비 검증에 사용, `compare.py`는 RQ2 참고 |

---

## 3. 실행 전 정리 (한 번만) — 완료

### 3.1 폴더 이름 정리 — 완료

```bash
cd gradient_atoms
mv alpha_study_old Backup/alpha_study_old          # 이전 코드 보관
mv alpha_study_new alpha_study                     # 새 코드를 alpha_study로 (common.py 기본 경로가 이 이름 기준)
cp -r Backup/alpha_study_old/results alpha_study/results   # 이전 greedy 결과 → pilot 단계용
```

`alpha_study_old`에는 `results/`가 없어 마지막 줄(pilot용 복사)은 생략함.

### 3.2 파이프라인 결과물을 코드가 찾는 위치로 — 완료

`common.py`는 아래 경로에서 파일을 찾는다. 지금은 `Backup/` 안에 있으므로 복사한다(폴더 이름에 공백이 있어 따옴표 필요).

| 필요한 것 | 코드가 찾는 위치 | 지금 위치 |
|---|---|---|
| clean LoRA 어댑터 | `experiments/upstream/output/clean_5000/` | `Backup/Pipeline_Backup/Finetuned Model/clean_5000/` |
| steering 벡터 | `results/steering_vectors/` | `Backup/Pipeline_Backup/Atom results/steering_vectors/` |
| atom 특성 | `results/atom_characterisations.json` | `Backup/Pipeline_Backup/Atom results/` |

```bash
mkdir -p experiments/upstream/output results
cp -r "Backup/Pipeline_Backup/Finetuned Model/clean_5000" experiments/upstream/output/
cp -r "Backup/Pipeline_Backup/Atom results/steering_vectors" results/
cp "Backup/Pipeline_Backup/Atom results/atom_characterisations.json" results/
```

복사하지 않으려면 실행할 때 환경 변수로 경로를 알려 줘도 된다.
```bash
export CLEAN_ADAPTER="$PWD/Backup/Pipeline_Backup/Finetuned Model/clean_5000"
export STEER_DIR="$PWD/Backup/Pipeline_Backup/Atom results/steering_vectors"
```

`make_vectors.py`(벡터를 다시 만들 때만)는 추가로 `results/atoms.pt`와 EK-FAC factors가 필요하다. 벡터 6개가 이미 있으므로 지금은 필요 없다.

### 3.3 git에 올리지 않을 것 — 완료

어댑터, 벡터, 결과 파일은 크기가 커서 GitHub에 올리지 않고 서버로 직접 복사한다. 최상위 `.gitignore`에 아래를 넣는다.

```
Backup/
results/
experiments/upstream/output/
experiments/upstream/results/
*.pt
*.safetensors
*.bin
__pycache__/
.venv/
.env
```

`alpha_study/.gitignore`가 `alpha_study` 안의 결과 폴더(`results*/`, `judge_*/`)를 따로 제외한다.

---

## 4. 서버에서 실행

```bash
# 1) 코드 받기, 환경 설치
git clone <내 저장소 주소> gradient_atoms && cd gradient_atoms
bash alpha_study/setup_env.sh && source .venv/bin/activate

# 2) git에 없는 파일 복사 (데이터가 있는 컴퓨터에서 실행)
rsync -avP experiments/upstream/output/clean_5000 아이디@서버:~/gradient_atoms/experiments/upstream/output/
rsync -avP results/steering_vectors results/atom_characterisations.json 아이디@서버:~/gradient_atoms/results/
rsync -avP alpha_study/results 아이디@서버:~/gradient_atoms/alpha_study/

# 3) 단계별 실행 (자세한 내용은 alpha_study/README.md)
bash alpha_study/run_pipeline.sh check      # 샘플링 확인 (1분, 가장 먼저)
bash alpha_study/run_pipeline.sh pilot      # 이전 결과로 judge 예비 검증
bash alpha_study/run_pipeline.sh clean      # clean 기준 구간 확인
bash alpha_study/run_pipeline.sh sample     # 본 생성 (수 시간, tmux 안에서)
bash alpha_study/run_pipeline.sh judge-dry && bash alpha_study/run_pipeline.sh judge
bash alpha_study/run_pipeline.sh analyze    # 효과·붕괴 시작, 구간, 응답 예시, RQ1
bash alpha_study/run_pipeline.sh human      # 사람 대조 50개 → score
```

judge는 로컬 모델(Ollama, `qwen2.5:7b`)을 쓴다: `export JUDGE_ARGS="--model qwen2.5:7b --workers 4"`. API 키는 필요 없다. 생성(`sample`)과 같은 GPU를 쓰므로 생성이 끝난 뒤 돌린다. Ollama 설치와 모델 받기는 `alpha_study/README.md` 4.3절.

---

## 5. 연구 진행 상황

| 시점 | 내용 |
|---|---|
| 1단계 | 저자 파이프라인 축소 재현 (문서 2,000개, atom 200개, RTX 4080), atom 6개 선정 |
| 11/6, 11/16 | 1차 α 스윕 (greedy, 임계값 기반) → 진행보고서, 중간발표. 예비 결론: 고정 α는 12개 조합 중 4개에서만 통함 |
| 11/24~ | 피드백 반영 2차 실험 설계: 샘플링 + 95% 신뢰구간 + LLM judge, 부작용·붕괴 통합 |
| 12월 | 2차 실험으로 RQ1 재검증, KL 축 비교, RQ2 방법 비교 |
| 12/16, 12/18 | 최종 보고서, 최종 발표 |

---

## 저자 원 코드 (참고)

저자 파이프라인 전체를 처음부터 다시 돌릴 때의 원래 명령:

```bash
uv sync
torchrun --nproc_per_node=8 experiments/extract_gradients.py --n_docs 5000   # Step 1: 문서별 gradient
python experiments/learn_atoms.py                                            # Step 2-4: 투영, 분해, atom 특성
python experiments/steer_behavioral_atoms.py                                 # Step 5: steering 평가
```
Phase 1 결과물(LoRA 어댑터, EK-FAC factors)이 필요하다 (`experiments/upstream/`).

```bibtex
@inproceedings{gradient-atoms-2026,
  title     = {Gradient Atoms: Unsupervised Discovery of Model Behaviors
               via Sparse Decomposition of Training Gradients},
  year      = {2026},
  author    = {J Rosser}
}
```

License: Apache 2.0 (저자 코드)
