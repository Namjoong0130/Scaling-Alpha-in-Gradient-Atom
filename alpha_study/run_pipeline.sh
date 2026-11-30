#!/bin/bash
# Phase-2 alpha study, one stage at a time (works from any folder).
#
#   bash alpha_study/run_pipeline.sh check       # GPU  ~1 min   : sampling really varies? (run this first)
#   bash alpha_study/run_pipeline.sh clean       # GPU + judge   : clean samples -> clean-vs-clean interval width
#   bash alpha_study/run_pipeline.sh sample      # GPU  hours    : full sampling sweep (resumable)
#   bash alpha_study/run_pipeline.sh judge-dry   # no cost       : how many judge calls
#   bash alpha_study/run_pipeline.sh judge       # judge API     : effect + collapse judgments (resumable)
#   bash alpha_study/run_pipeline.sh analyze     # CPU           : onset / collapse / windows, examples.md, RQ1 analysis
#   bash alpha_study/run_pipeline.sh human       # CPU           : 50-row sheet for your own labels
#   bash alpha_study/run_pipeline.sh score       # CPU           : agreement with your labels
#   bash alpha_study/run_pipeline.sh pilot       # judge API     : judge the OLD greedy results (alpha_study/results) first
#
# Settings (environment variables, optional):
#   ATOMS="56 155 68 42 54 184"   SWEEP_ARGS="--n-prompts 20 --samples 5"   JUDGE_ARGS="--model gemini-2.5-flash"
#   The judge (Gemini API) needs GEMINI_API_KEY: copy .env.example (repo root) to .env and fill it in —
#   .env is gitignored and auto-loaded by llm_judge.py (python-dotenv).
set -euo pipefail
A="$(cd "$(dirname "$0")" && pwd)"          # .../alpha_study
cd "$A/.."                                   # repo root
export PYTHONPATH="$PWD/src:$A${PYTHONPATH:+:$PYTHONPATH}"
ATOMS="${ATOMS:-56 155 68 42 54 184}"
SWEEP_ARGS="${SWEEP_ARGS:-}"
JUDGE_ARGS="${JUDGE_ARGS:-}"
PY="${PYTHON:-python}"

case "${1:-}" in
  check)
    $PY "$A/sample_sweep.py" --atoms 56 --check-only ;;
  clean)
    $PY "$A/sample_sweep.py" --atoms $ATOMS --clean-only --out "$A/results_sampling_clean" $SWEEP_ARGS
    $PY "$A/judge/llm_judge.py" --atoms $ATOMS --results "$A/results_sampling_clean" --out "$A/judge_clean" $JUDGE_ARGS
    $PY "$A/judge/clean_check.py" --judge-out "$A/judge_clean" ;;
  sample)
    $PY "$A/sample_sweep.py" --atoms $ATOMS --out "$A/results_sampling" $SWEEP_ARGS 2>&1 | tee -a "$A/sample_sweep.log" ;;
  judge-dry)
    $PY "$A/judge/llm_judge.py" --atoms $ATOMS --results "$A/results_sampling" --out "$A/judge_sampling" --dry-run $JUDGE_ARGS ;;
  judge)
    $PY "$A/judge/llm_judge.py" --atoms $ATOMS --results "$A/results_sampling" --out "$A/judge_sampling" $JUDGE_ARGS ;;
  analyze)
    $PY "$A/judge/judge_analyze.py" --atoms $ATOMS --results "$A/results_sampling" --judge-out "$A/judge_sampling"
    $PY "$A/analysis/rq1_windows.py" --judge-out "$A/judge_sampling" --results "$A/results_sampling" ;;
  human)
    $PY "$A/judge/human_check.py" sample --results "$A/results_sampling" --judge-out "$A/judge_sampling" --n 50 ;;
  score)
    $PY "$A/judge/human_check.py" score --judge-out "$A/judge_sampling" ;;
  pilot)
    $PY "$A/judge/llm_judge.py" --atoms $ATOMS --results "$A/results" --out "$A/judge_pilot" $JUDGE_ARGS
    $PY "$A/judge/judge_analyze.py" --atoms $ATOMS --results "$A/results" --judge-out "$A/judge_pilot"
    $PY "$A/analysis/rq1_windows.py" --judge-out "$A/judge_pilot" --results "$A/results" ;;
  *)
    sed -n '2,18p' "$0"; exit 1 ;;
esac
