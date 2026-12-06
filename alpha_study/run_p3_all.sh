#!/bin/bash
# Phase 3, everything in order (resumable: rerun the same command after an interruption).
source ~/miniconda3/etc/profile.d/conda.sh 2>/dev/null; conda activate base 2>/dev/null || true
export P3_OLLAMA=127.0.0.1:11435
if ! curl -s "http://$P3_OLLAMA/api/tags" | grep -q qwen2.5; then   # user-level server that sees ~/.ollama models
  OLLAMA_HOST=$P3_OLLAMA OLLAMA_MODELS=$HOME/.ollama/models nohup ollama serve > /tmp/ollama_user.log 2>&1 &
  sleep 5
fi
bash ~/nj/gradient_atoms_v2/alpha_study/run_pipeline.sh p3-all
