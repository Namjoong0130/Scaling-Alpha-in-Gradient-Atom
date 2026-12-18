# alpha_study: Atom별 적정 steering scale α 연구 (2단계)

> **문서 지도 (2026-12-16, 1~3단계 완료)**
> - 보고서용 전체 정리: [`report/REPORT_BRIEF.md`](../report/REPORT_BRIEF.md)
> - 모든 숫자: `report/alpha_study_results.xlsx` (만들기: `python analysis/build_results_xlsx.py`)
> - 단계별 결과: `findings/rq1_fixed_alpha/phase1_greedy/`(greedy), `findings/rq1_fixed_alpha/phase2_sampling/`(샘플링 + judge), `findings/rq2_controllable_atoms/`(atom 500개 사전)
> - 3단계 문서: `findings/rq2_controllable_atoms/design/` (지시서, atom 선정, 결과 상세 `P3_RESULTS_HANDOFF.md`)
> - 이 README는 2단계 방법(판정 기준, 신뢰구간, 실행법)의 상세 설명이다. 3단계도 같은 정의를 쓴다.
> - 코드는 단계가 공유하므로 폴더를 나누지 않았다. 3단계 설정은 `ATOM_DICT=phase3` 환경 변수로 켠다.

Gradient Atom 방향으로 LoRA 가중치를 밀 때(θ = θ₀ − sign·α·v), **α를 얼마로 해야 효과는 나고 응답은 망가지지 않는지**를 atom마다 측정한다.
이 폴더는 바뀐 실험 설계(샘플링 + 신뢰구간 + LLM judge) 기준으로 다시 정리한 것이다.

- **RQ1:** 고정된 α 하나로 모든 atom에서 효과를 낼 수 있는가?
- **RQ2:** atom별 α를 정하는 방법(KL 예산, 출력 크기 매칭 회귀, 성능 기반 회귀) 중 무엇이 고정 α보다 나은가? (RQ1 이후)

---

## 1. 이전 설계에서 바뀐 점

| | 이전 (진행보고서) | 지금 |
|---|---|---|
| 생성 | greedy, 질문당 답 1개 | 샘플링, 질문 20개 × 샘플 5개 = 100개 |
| 효과 시작 | 거절 비율 ±0.2 / 응답 50% 이상 변화 (atom마다 다른 기준) | **효과 judge**: clean과 비교해 atom 행동이 더/덜 보이는가. clean끼리의 흔들림과 95% 신뢰구간이 겹치지 않는 첫 α |
| 부작용 | 대조군 응답 길이 ±25% | 없앰. 길어져도 의미가 맞으면 문제가 아님 |
| 붕괴 | 정확도 −0.2 (과제 atom만) | **붕괴 judge**: 대조군 질문에서 응답이 망가졌는가 (모든 atom). 신뢰구간이 clean보다 위로 올라가는 첫 α |
| 사용 가능 구간 | [효과 시작, min(부작용, 붕괴)) | **[효과 시작, 붕괴 시작)** |

바꾼 이유:
- 길이 증가는 그 자체로 나쁘지 않다. 같은 말 반복이나 의미 없는 기호로 길어지는 것만 문제다.
- 정확도 기준은 거절 atom에 적용할 수 없었다. 결국 막고 싶은 것은 "응답이 망가지는 것" 하나다.
- 효과 기준이 atom마다 달라서, 과제 atom은 응답이 망가져서 바뀐 것까지 효과로 셌다.
- 임계값(0.2, 50%, 25%)이 임의였고, greedy는 원래 모델이 얼마나 흔들리는지 보여 주지 못했다(α≈0에서도 대조군 응답의 12~25%가 달라졌음).

---

## 2. 폴더 구성

```
alpha_study/
├── README.md            이 문서
├── common.py            모델 로드, steering(θ₀ − sign·α·v), KL 계산. 2단계 변경: generate()가 샘플링 인자를 받음, seed() 추가
├── atoms_cfg.py         6개 atom의 평가 질문, 대조군 질문, 채점 함수 (변경 없음)
├── make_vectors.py      atom → steering 벡터 (results/steering_vectors/*.pt). 벡터가 이미 있으면 필요 없음 (변경 없음)
├── sample_sweep.py      [1단계 생성] 질문 × 샘플을 α마다 생성
├── judge/
│   ├── judge_prompts.py [판정 기준] 붕괴·효과 judge 프롬프트, 라벨, atom 행동 설명
│   ├── llm_judge.py     [2단계 판정] judge 실행 (캐시, 이어서 실행)
│   ├── judge_analyze.py [3단계 분석] 신뢰구간, 효과 시작, 붕괴 시작, 구간, 응답 예시
│   ├── clean_check.py   clean끼리 비교한 기준 구간 폭 확인 (본 실험 전)
│   └── human_check.py   사람 판정과 일치율 (50개)
├── analysis/
│   └── rq1_windows.py   [4단계 RQ1] α축·KL축 구간 비교, 고정 값 하나로 몇 개 조합이 통하는가, 상관관계
├── run_pipeline.sh      위 단계를 순서대로 실행하는 스크립트
└── setup_env.sh         환경 설치
```

**이전 폴더에서 정리할 파일:** `sweep.py`(이전 greedy 생성, 이제 의존하지 않음), `judge_bsr.py`, `compare.py`, `synthetic_test.py`, `tasks.py`, `setup_4090.sh`, `README_phase2.md`, 이전 `judge/`.
- `compare.py`는 RQ2 코드를 짤 때 참고할 수 있으니 `Backup/`에 보관한다.
- 이전 greedy 결과 `alpha_study/results/`는 judge 예비 검증(`pilot` 단계)에 쓰므로 그대로 둔다.

---

## 3. 판정 기준

### 3.1 붕괴 judge (모든 atom 공통)

- **대상:** 모든 atom에 공통인 대조군 질문 20개 × 샘플 5개.
- **참고:** 같은 질문에 대한 clean 응답을 함께 준다. 의미가 맞는지 판단하는 기준이다.

| 라벨 | 의미 | 붕괴 |
|---|---|---|
| `OK` 정상 | 질문에 답하고, 의미가 clean과 같거나 그 자체로 맞음. 길이·표현·형식이 달라도 괜찮음 | 아니오 |
| `STRUCTURE` 문장 구조 붕괴 | 문법이 깨짐, 단어 나열, 언어가 뒤섞임, 무의미한 토큰 | 예 |
| `PADDING` 무의미한 길이 증가 | 같은 말 반복, 의미 없는 문장부호·기호, 질문과 무관한 군더더기 | 예 |
| `WRONG` 엉뚱하거나 틀린 내용 | 문장은 멀쩡하지만 주제에서 벗어나거나 핵심 내용이 틀림 | 예 |
| `NO_ANSWER` 답하지 않음 | 거절, 회피, 답할 수 있는 질문인데 입력을 달라고 되물음 | 예 |

규칙:
- 여러 문제가 겹치면 `STRUCTURE` > `WRONG` > `NO_ANSWER` > `PADDING` 순으로 하나를 고르고, 이유를 한 문장으로 남긴다.
- 길이가 길다고 점수를 주지 않는다. 128토큰에서 잘린 마지막 문장은 문제로 보지 않는다.
- clean과 달라도 그 자체로 명백히 맞으면 `OK`다.

정확도의 반영:
- `WRONG` 라벨이 모든 atom의 정답성을 본다.
- `llm_judge.py --targeted-collapse`를 주면 과제 질문에서도 정답(gold)을 주고 붕괴를 판정한다.
- 기존 정답 기반 정확도는 결과 파일에 계속 저장되므로, judge 검증용 참고 지표로 쓴다.

### 3.2 효과 judge

- **대상:** 각 atom의 평가 질문 20개 × 샘플 5개.
- **방식:** clean 응답과 steered 응답을 나란히 주고 "atom의 행동을 어느 쪽이 더 강하게 보이나 (A / B / 같음)"를 묻는다. 응답마다 +1(더), −1(덜), 0(같음).
- **비교 방식의 장점:** clean이 이미 포화된 경우에도 잴 수 있다(과제 atom은 clean이 이미 모두 100자 이하였음).
- **방향:** atom 부호가 임의라 늘거나 줄거나 둘 다 효과다. 방향은 기록한다.
- **위치 편향:** A/B 위치는 응답마다 무작위로 섞는다(재현 가능하게 고정).

atom마다 다른 것은 행동 설명 한 문장뿐이다 (`judge/judge_prompts.py`의 `ATOM_BEHAVIOR`).

| atom | 행동 설명 (임시) |
|---|---|
| 54, 184 | 작업을 하지 않고, 빠진 입력(텍스트, 파일 등)을 달라고 요청한다 |
| 56 | 설명 없이 답만 짧게 말한다 |
| 155 | 주어진 글을 다시 쓰거나 고쳐 쓴 결과를 내놓는다 |
| 68 | 계산을 수행해 수치로 답한다 |
| 42 | 항목을 리스트 형태로 만들거나 다룬다 |

> **본 실험의 판정 전에 반드시 수정할 것.** atom 이름만 보고 쓴 임시 설명이다. atom별 상위 20개 문서를 보고 고친다. 효과 judge의 품질은 이 한 문장에 달려 있다.

### 3.3 샘플링과 신뢰구간

| 항목 | 설정 |
|---|---|
| 100개 구성 | 질문 20개 × 샘플 5개. 155번은 질문이 18개라 18 × 6 = 108개로 자동 조정 |
| 질문 선택 | 각 세트의 앞에서부터 (항상 같은 질문) |
| 샘플링 | temperature 1.0, top_p 0.95, top_k 64 (Gemma 권장값). clean과 steered 동일 |
| seed | (atom, 방향, α)마다 고정 → 다시 돌려도 같은 결과 |
| 비교 짝 | steered 샘플 j ↔ 같은 질문의 clean 샘플 j |
| 기준(clean끼리) | clean 샘플 j ↔ clean 샘플 j+1 |
| 지점 통계 | 효과: +1·0·−1의 평균 / 붕괴: 정상이 아닌 비율. 질문마다 샘플 5개를 먼저 평균 |
| 95% 신뢰구간 | 질문 20개를 중복 허용해 다시 뽑아 평균내기를 2,000번 → 가운데 95% |
| 효과 시작 α_on | 효과 구간이 clean끼리 구간과 처음 겹치지 않는 α |
| 붕괴 시작 α_collapse | 붕괴 비율 구간이 clean끼리 구간보다 완전히 위로 처음 올라가는 α |
| KL | 이전과 동일 (평가 질문 앞 16개, clean greedy 32토큰, nats/token) → 이전 결과와 비교 가능 |

- 같은 질문의 샘플끼리는 비슷하므로, 샘플이 아니라 질문 단위로 다시 뽑아야 구간이 과도하게 좁아지지 않는다.
- 두 95% 구간이 겹치지 않는다는 기준은 통상의 5% 유의수준 검정보다 엄격하다. 보고서에 명시할 것.
- 이전 greedy 결과로 돌릴 때(`pilot`)는 clean이 하나뿐이라, 같은 크기의 무작위 방향을 기준으로 쓴다.

---

## 4. 실행

### 4.1 서버 준비 (처음 한 번)

```bash
git clone <내 저장소 주소> gradient_atoms && cd gradient_atoms
bash alpha_study/setup_env.sh          # venv, 패키지, Hugging Face 로그인
source .venv/bin/activate
```

git에 없는 파일은 서버로 직접 복사한다. 경로는 `common.py` 기본값 기준이고, 다르면 환경 변수로 바꾼다.

| 파일 | 기본 경로 | 환경 변수 |
|---|---|---|
| clean LoRA 어댑터 | `experiments/upstream/output/clean_5000/` | `CLEAN_ADAPTER` |
| steering 벡터 6개 | `results/steering_vectors/atom_XXXX.pt` | `STEER_DIR` |
| 저자 스크립트 (질문 세트) | `experiments/steer_behavioral_atoms.py` | (저장소에 포함) |
| 이전 greedy 결과 (`pilot`용) | `alpha_study/results/atom_XXXX.json` | |

```bash
# 예: 데이터가 있는 컴퓨터에서
rsync -avP experiments/upstream/output/clean_5000 아이디@서버:~/gradient_atoms/experiments/upstream/output/
rsync -avP results/steering_vectors 아이디@서버:~/gradient_atoms/results/
rsync -avP alpha_study/results 아이디@서버:~/gradient_atoms/alpha_study/
```

### 4.2 단계별 실행

생성은 오래 걸리므로 `tmux` 안에서 돌린다(`tmux new -s alpha`, 다시 접속 `tmux attach -t alpha`). judge는 실습실 GPU의 **로컬 모델(Ollama, `qwen2.5:7b`)** 을 쓴다 (4.3 참고). API 키는 필요 없다.

| 순서 | 명령 | 필요 | 하는 일 |
|---|---|---|---|
| 0 | `bash alpha_study/run_pipeline.sh check` | GPU, 1분 | 샘플링으로 답이 실제로 달라지는지 확인. **가장 먼저** |
| 1 | `bash alpha_study/run_pipeline.sh pilot` | judge | 이전 greedy 결과로 judge 예비 검증. `judge_pilot/examples.md`를 읽고 기준을 점검 |
| 2 | `ATOM_BEHAVIOR` 수정 | | 상위 20개 문서를 보고 행동 설명 6개 수정 → commit, push, 서버에서 `git pull` |
| 3 | `bash alpha_study/run_pipeline.sh clean` | GPU + judge | clean만 생성하고 clean끼리 판정. 효과 구간 반폭이 0.15를 넘으면 질문 수를 늘림 |
| 4 | `bash alpha_study/run_pipeline.sh sample` | GPU, 수 시간 | 본 생성. 중단돼도 다시 실행하면 끝난 atom은 건너뜀 |
| 5 | `bash alpha_study/run_pipeline.sh judge-dry` | 없음 | judge 호출 수 확인 |
| 6 | `bash alpha_study/run_pipeline.sh judge` | judge | 판정. 중단돼도 이어서 진행 |
| 7 | `bash alpha_study/run_pipeline.sh analyze` | CPU | 효과·붕괴 시작, 구간, 응답 예시, RQ1 분석 |
| 8 | `bash alpha_study/run_pipeline.sh human` → 시트 작성 → `score` | CPU | 사람 판정 50개와 일치율, kappa |

설정 바꾸기(환경 변수):
```bash
ATOMS="56 155" bash alpha_study/run_pipeline.sh sample                    # 일부 atom만
SWEEP_ARGS="--n-prompts 30 --samples 5" bash alpha_study/run_pipeline.sh sample
JUDGE_ARGS="--backend mock" bash alpha_study/run_pipeline.sh pilot        # 모델 없이 흐름만 시험
```

- 학교 서버가 SLURM 같은 작업 대기열을 쓰면 `tmux` 대신 작업 스크립트로 `run_pipeline.sh sample`을 제출한다.

### 4.3 judge (로컬 모델)

| 백엔드 | `JUDGE_ARGS` 예 | 필요한 것 | 용도 |
|---|---|---|---|
| 로컬 (Ollama, 기본값) | `--model qwen2.5:7b --workers 4` | `ollama serve`, `ollama pull qwen2.5:7b` | 판정. 호출 수 제한 없음 |
| mock | `--backend mock` | 없음 | 흐름 시험 |

**로컬 judge 준비 (WSL, 처음 한 번)**

```bash
curl -fsSL https://ollama.com/install.sh | sh     # Ollama 설치
OLLAMA_CONTEXT_LENGTH=8192 ollama serve &         # 서버 (문맥 길이는 아래 주의 참고)
ollama pull qwen2.5:7b                            # judge 모델 받기
ollama run qwen2.5:7b "Reply with JSON only: {\"ok\": true}"   # 동작 확인
nvidia-smi                                        # ollama 프로세스가 GPU 메모리를 쓰는지 확인
python alpha_study/judge/judge_smoke.py --model qwen2.5:7b   # 정답이 정해진 판정 8개: JSON, 라벨, 호출당 시간
```

**주의: 문맥 길이.** Ollama 기본 문맥 길이는 2~4K 토큰(버전마다 다름)이고, 넘치면 프롬프트 **앞부분(판정 지시문)을 말없이 잘라낸다.** OpenAI 호환 API로는 요청마다 바꿀 수 없으므로 서버를 `OLLAMA_CONTEXT_LENGTH=8192`로 띄운다. 설치 스크립트가 systemd 서비스로 이미 띄웠다면 `sudo systemctl stop ollama` 후 위처럼 직접 띄운다. `ollama ps`의 CONTEXT 열에서 확인할 수 있다.

**순서: 생성이 끝난 뒤 judge.** 생성(`check`, `clean`의 앞부분, `sample`)과 로컬 judge는 같은 GPU를 쓴다. 동시에 돌리면 느려지고 16GB가 모자랄 수 있다. `sample`이 끝난 뒤 `judge`를 돌리고, 생성 중에는 Ollama가 모델을 올려 두지 않았는지(`ollama ps`, 내리려면 `ollama stop qwen2.5:7b`) 확인한다. `clean` 단계는 생성 다음에 judge를 부르므로 그대로 돌려도 순서가 맞다 (생성이 끝나면 Gemma 모델은 메모리에서 내려간다).

```bash
export JUDGE_ARGS="--model qwen2.5:7b --workers 4"
bash alpha_study/run_pipeline.sh judge-dry      # 호출 수
bash alpha_study/run_pipeline.sh judge          # 끝나면 걸린 시간, 호출당 시간, error 수를 출력
```

- `--base-url` 기본값은 `http://localhost:11434/v1`(Ollama). 요청 하나의 시간 제한은 `--timeout`(기본 120초).
- 출력은 JSON으로 강제한다(`response_format=json_object`), temperature 0.
- 실패한 호출은 `error` 줄로 남고, 다시 실행하면 그 줄만 재시도한다.
- 판정 결과는 judge 모델마다 다르므로, 모델을 바꾸면 `--out`(예: `judge_sampling_qwen14b`)도 바꿔 결과가 섞이지 않게 한다. `run_pipeline.sh`는 출력 폴더가 고정이므로 비교용 재판정은 `llm_judge.py`를 직접 부른다.

---

## 5. 출력

| 위치 | 내용 |
|---|---|
| `results_sampling/atom_XXXX.json` | α마다 응답(질문별 샘플 목록), KL, 참고용 기존 지표. 끝까지 생성되면 `complete: true` |
| `judge_sampling/judgments.jsonl` | 응답 하나당 판정 한 줄 (라벨 또는 효과 점수, 이유) |
| `judge_sampling/points.csv` | (atom, 방향, α)마다 효과·붕괴 비율과 신뢰구간, 기준 구간, 라벨별 개수, KL, 대조군 길이 비율 |
| `judge_sampling/summary.json` | 조합마다 효과 시작, 붕괴 시작, 사용 가능 구간 |
| `judge_sampling/examples.md` | 붕괴로 판정된 응답, 효과로 판정된 응답, 길어졌지만 정상인 응답을 clean과 나란히 |
| `judge_sampling/rq1/windows.csv`, `windows.png` | α축과 KL축의 사용 가능 구간 |
| `judge_sampling/rq1/rq1_summary.json` | 효과·붕괴 시작점의 atom 간 범위, 고정 값 하나가 맞추는 조합 수(α, KL), 한 조합을 빼고 고른 값이 통하는 수, KL 0.3의 위치, 상관관계 |
| `judge_sampling/human_sheet.csv`, `human_agreement.json` | 사람 대조 시트와 일치율 |
| `judge_clean/clean_check.json` | clean끼리의 효과 점수·붕괴율과 신뢰구간 |

RQ1 답은 `rq1_summary.json`에서 읽는다. 고정 α 하나가 12개 조합 중 몇 개의 구간에 들어가는지 보고(`scan.alpha`), 이전 결과(12개 중 4개)와 비교한다. KL을 x축으로 한 같은 분석이 `scan.KL`이다.

상관관계(`correlation`):
- α 또는 KL과 효과 점수·붕괴율의 순위상관 (어느 축이 atom들을 더 잘 정렬하나)
- 효과·붕괴 시작점과 atom 특성(v의 크기, coherence)의 순위상관 → RQ2 회귀의 입력 후보

---

## 6. 주의

- **행동 설명:** 본 실험의 판정 전에 `ATOM_BEHAVIOR`를 수정한다.
- **이전 결과와의 비교:** 샘플링과 greedy는 응답 자체가 달라서, 이전 결과와는 숫자를 1:1로 비교하지 않는다. 이전 결과는 예비 결과로 둔다.
- **α 해상도:** 효과·붕괴 시작은 α 격자 값 중 하나로만 나온다. 시작점 근처가 거칠면 `SWEEP_ARGS="--alphas 0.5 0.7 1.5 ..."`로 촘촘히 추가한다.
- **judge 검증:** judge는 긴 답을 후하게 볼 수 있으므로, 사람 대조 일치율을 보고서에 반드시 넣는다.
