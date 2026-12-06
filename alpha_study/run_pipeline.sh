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
# Phase 3 (5,000-doc / 500-atom dictionary; atoms and question sets in atoms_cfg.py P3_*; ATOM_DICT=phase3):
#   p3-vectors        CPU/GPU : steering vectors of core + wide atoms -> $P3_STEER (+ link to phase-2 atom 68)
#   p3-core-sample    GPU     : core set, 17-alpha grid, 20 prompts x 5 samples, kl_control  -> results_p3_core
#   p3-core-judge     judge   : collapse + effect + base-rate                               -> judge_p3_core
#   p3-core-analyze   CPU     : onset / collapse / windows (+ base_rate, kl_control)
#   p3-wide-sample    GPU     : wide random set, 11 alphas, 20 common prompts x 2 samples  -> results_p3_wide
#   p3-wide-judge     judge   : collapse + CHANGE judge (no behavior descriptions)          -> judge_p3_wide
#   p3-wide-analyze   CPU     : same analysis with --effect-judge change
#   p3-refine         all     : extra alphas at 1.25x near core onsets/collapses (--add --plan), judge, analyze
#   p3-table          CPU     : classification table of all atom directions (analysis/p3_table.py)
#   p3-all            all     : every p3 stage above in order (resumable; GPU stages stop the Ollama model first)
#   P3_RES=~/nj/gradient_atoms/results_5000  P3_FACTORS=<EK-FAC factors>  P3_STEER=$P3_RES/steering_vectors
#   P3_OLLAMA=127.0.0.1:11435   if the models live in ~/.ollama and the system service (user ollama) has none:
#       OLLAMA_HOST=127.0.0.1:11435 OLLAMA_MODELS=~/.ollama/models ollama serve &
#
# Settings (environment variables, optional):
#   ATOMS="56 155 68 42 54 184"   SWEEP_ARGS="--n-prompts 20 --samples 5"
#   JUDGE_ARGS="--model qwen2.5:7b --workers 4"   local judge (Ollama); run it after generation, same GPU
#   JUDGE_ARGS="--backend mock"                    no model, pipeline test only
set -euo pipefail
A="$(cd "$(dirname "$0")" && pwd)"          # .../alpha_study
cd "$A/.."                                   # repo root
export PYTHONPATH="$PWD/src:$A${PYTHONPATH:+:$PYTHONPATH}"
ATOMS="${ATOMS:-56 155 68 42 54 184}"
SWEEP_ARGS="${SWEEP_ARGS:-}"
JUDGE_ARGS="${JUDGE_ARGS:-}"
PY="${PYTHON:-python}"

# ---------------------------------------------------------------- phase 3
P3_RES="${P3_RES:-$HOME/nj/gradient_atoms/results_5000}"
P3_FACTORS="${P3_FACTORS:-$HOME/nj/gradient_atoms/experiments/upstream/results/infusion_uk_ekfac/factors_infusion_uk_factors}"
P3_STEER="${P3_STEER:-$P3_RES/steering_vectors}"
P2_STEER="${P2_STEER:-$HOME/nj/gradient_atoms/results/steering_vectors}"
P3_ALPHAS="${P3_ALPHAS:-0.1 0.2 0.3 0.5 0.75 1 1.5 2 3 5 7.5 10 15 20 30 50 100}"
P3_OLLAMA="${P3_OLLAMA:-127.0.0.1:11434}"     # host:port of the Ollama server that has qwen2.5:7b
P3_JUDGE_ARGS="${P3_JUDGE_ARGS:---workers 4 --base-url http://$P3_OLLAMA/v1}"
p3list() { ATOM_DICT=phase3 $PY -c "import atoms_cfg as c; print(*(list(c.P3_CORE) if '$1' == 'core' else c.P3_WIDE))"; }
gpu_free() { command -v ollama >/dev/null && OLLAMA_HOST="$P3_OLLAMA" ollama stop qwen2.5:7b 2>/dev/null || true; }
stamp() { echo "[$(date '+%F %T')] $*"; }
p3() {
  export ATOM_DICT=phase3 STEER_DIR="$P3_STEER"
  local CORE WIDE; CORE="$(p3list core)"; WIDE="$(p3list wide)"
  case "$1" in
    p3-vectors)
      local REAL; REAL="$(echo $CORE $WIDE | tr ' ' '
' | awk '$1 < 10000' | tr '
' ' ')"
      $PY "$A/make_vectors.py" --res "$P3_RES" --factors "$P3_FACTORS" --atoms $REAL
      [ -e "$P3_STEER/atom_10068.pt" ] || ln -s "$P2_STEER/atom_0068.pt" "$P3_STEER/atom_10068.pt" ;;
    p3-core-sample)
      gpu_free
      $PY "$A/sample_sweep.py" --atoms $CORE --alphas $P3_ALPHAS --n-prompts 20 --samples 5 --n-ctrl-prompts 20           --kl-control --out "$A/results_p3_core" 2>&1 | tee -a "$A/results_p3_core.log" ;;
    p3-core-judge)
      $PY "$A/judge/llm_judge.py" --atoms $CORE --judge collapse effect base --results "$A/results_p3_core"           --out "$A/judge_p3_core" $P3_JUDGE_ARGS ;;
    p3-core-analyze)
      $PY "$A/judge/judge_analyze.py" --atoms $CORE --results "$A/results_p3_core" --judge-out "$A/judge_p3_core" ;;
    p3-wide-sample)
      gpu_free
      $PY "$A/sample_sweep.py" --atoms $WIDE --n-prompts 20 --samples 2 --n-ctrl-prompts 20           --kl-control --out "$A/results_p3_wide" 2>&1 | tee -a "$A/results_p3_wide.log" ;;
    p3-wide-judge)
      $PY "$A/judge/llm_judge.py" --atoms $WIDE --judge collapse change --results "$A/results_p3_wide"           --out "$A/judge_p3_wide" $P3_JUDGE_ARGS ;;
    p3-wide-analyze)
      $PY "$A/judge/judge_analyze.py" --atoms $WIDE --effect-judge change --results "$A/results_p3_wide"           --judge-out "$A/judge_p3_wide" ;;
    p3-refine)
      $PY "$A/analysis/p3_refine_plan.py" --judge-out "$A/judge_p3_core" --out "$A/judge_p3_core/refine_plan.json"
      gpu_free
      $PY "$A/sample_sweep.py" --add --plan "$A/judge_p3_core/refine_plan.json" --kl-control           --out "$A/results_p3_core" 2>&1 | tee -a "$A/results_p3_core.log"
      p3 p3-core-judge; p3 p3-core-analyze ;;
    p3-table)
      $PY "$A/analysis/p3_table.py" --core-results "$A/results_p3_core" --core-judge "$A/judge_p3_core"           --wide-results "$A/results_p3_wide" --wide-judge "$A/judge_p3_wide" --res "$P3_RES" ;;
    p3-all)
      for st in p3-vectors p3-core-sample p3-core-judge p3-core-analyze p3-wide-sample p3-wide-judge                 p3-wide-analyze p3-refine p3-table; do
        stamp "== $st start"; p3 "$st"; stamp "== $st done"
      done ;;
    *) echo "unknown stage $1"; exit 1 ;;
  esac
}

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
  p3-*)
    p3 "$1" ;;
  *)
    sed -n '2,32p' "$0"; exit 1 ;;
esac
