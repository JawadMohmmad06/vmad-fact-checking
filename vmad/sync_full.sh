#!/bin/bash
# Every 3 minutes, copy the full run's results and logs from the pod to vmad/full_run/
# and rebuild full_run/dashboard.html. Stops by itself when both runs reach 448 claims.
cd "$(dirname "$0")"
mkdir -p full_run
while true; do
  scp -q -o ConnectTimeout=20 \
    'runpod:/workspace/Debate-to-Detect/runs/A_full*' 'runpod:/workspace/Debate-to-Detect/runs/V_full*' \
    full_run/ 2>>full_run/sync_errors.log
  ssh -n -o ConnectTimeout=20 runpod 'tail -n 300 /workspace/vllm.log' > full_run/vllm_tail.log 2>/dev/null
  python3 dashboard.py full_run >> full_run/sync.log 2>&1
  nA=$(grep -c . full_run/A_full.jsonl 2>/dev/null || echo 0)
  nV=$(grep -c . full_run/V_full.jsonl 2>/dev/null || echo 0)
  if [ "$nA" -ge 448 ] && [ "$nV" -ge 448 ]; then
    echo "finished" > full_run/status.txt; python3 dashboard.py full_run >> full_run/sync.log 2>&1
    echo "BOTH RUNS COMPLETE $(date)"; exit 0
  fi
  sleep 180
done
