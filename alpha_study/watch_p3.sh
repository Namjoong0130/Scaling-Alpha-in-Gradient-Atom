#!/bin/bash
# Live progress of phase 3 (Ctrl+C closes the window; the job keeps running)
A=~/nj/gradient_atoms_v2/alpha_study
while true; do
  clear
  echo "=== Phase 3 progress  ($(date +%T)) ==="
  echo "--- stages"; grep -E "^\[.*\] ==" $A/p3_all.log | tail -12
  echo; echo "--- latest log lines"
  tr "\r" "\n" < $A/p3_all.log | grep -vE "^$|Loading weights|Parallel|Minibatch" | tail -8 | cut -c1-140
  for d in results_p3_core results_p3_wide; do
    [ -d $A/$d ] && echo "$d: $(grep -l "\"complete\": true" $A/$d/atom_*.json 2>/dev/null | wc -l) atoms complete / $(ls $A/$d/atom_*.json 2>/dev/null | wc -l) started"
  done
  for d in judge_p3_core judge_p3_wide; do
    [ -f $A/$d/judgments.jsonl ] && echo "$d: $(wc -l < $A/$d/judgments.jsonl) judgments"
  done
  echo; nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader
  pgrep -f "run_pipeline.sh p3-all" >/dev/null || echo ">>> pipeline not running"
  sleep 10
done
