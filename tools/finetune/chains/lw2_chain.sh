#!/bin/bash
# D-257: the 800 further definition questions (finetune/lw2) up to their reranker scores, on ONE account, while a corpus
# refresh may still run: question vectors (8B, Kaggle) -> slates and pairs (local) -> NF4 reranker (Kaggle).
# It stops there ON PURPOSE. No import while a replay or its refresh runs (D-253): the slates are rebuilt on the quiet
# corpus and only new pairs scored (topup.py), then build_prompts.py --gpu --need-seed-unit.
# Restart-safe: a step whose output exists is skipped. usage: lw2_chain.sh ACCOUNT
set -u -o pipefail
cd /mnt/e/Nizam_e_Qanoon
export KG_ACCOUNT=$1
F=/mnt/e/nizam-data/finetune; W=$F/lw2-gpu-work; KG="bash tools/kaggle/kg.sh"; PY=.venv/bin/python
log() { echo "$(date +%H:%M) $*"; }
st() { $KG $1 $2 2>&1 | tail -1 | grep -o 'KernelWorkerStatus\.[A-Z]*' | cut -d. -f2; }
run_job() {   # $1 push command, $2 kernel, $3 status verb, $4 delete verb: one job; QUEUED -> delete, wait a minute, push again
  out=$(eval "$1" 2>&1); echo "$out" | tail -1
  grep -qi "quota\|push error" <<< "$out" && { log "PUSH FAILED $2"; return 1; }
  for i in $(seq 1 90); do
    sleep 60; s=$(st $3 $2); log "$2=$s"
    case "$s" in RUNNING|COMPLETE) break;; ERROR|CANCEL*) log "FAILED $2"; return 1;;
      QUEUED) $KG $4 $2 2>&1 | tail -1; sleep 60; eval "$1" 2>&1 | tail -1;; esac
  done
  while true; do s=$(st $3 $2); case "$s" in COMPLETE) log "$2 COMPLETE"; return 0;; ERROR|CANCEL*) log "FAILED $2 $s"; return 1;; esac; sleep 180; done
}
[ -f $W/items.jsonl ] || $PY tools/finetune/gpu_import.py template $F/lw2 $W 2>&1 | grep -v DataFusion | tail -1
if [ ! -f $W/q/q.npy ]; then
  $KG dsup q8-lw2 $W/q-kaggle 2>&1 | tail -1
  run_job "KG_REV=1d8ad4ca9b3dd8059ad90a75d4983776a23d44af $KG q8push q8lw2 q8-lw2" q8lw2 embedstatus embeddelete || exit 1
  O=/mnt/e/nizam-data/embed/out-q8lw2/out
  for t in 1 2 3; do $KG embedfetch q8lw2 >/dev/null 2>&1; [ -s $O/q.npy ] && break; sleep 30; done   # a first fetch can be empty
  mkdir -p $W/q && cp $O/q.npy $O/dev_q.npy $W/q/ || { log "FAILED: no vectors"; exit 1; }
  cp $W/q-kaggle/questions.json $W/q/questions.json
fi
if [ ! -s $W/rr-kaggle/pairs.jsonl ]; then
  $PY tools/finetune/gpu_import.py pairs $W 2>&1 | grep -v DataFusion | tail -1
  [ -s $W/rr-kaggle/pairs.jsonl ] || { log "FAILED: no pairs"; exit 1; }
fi
if [ ! -f $W/scores-1.npy ]; then
  $KG dsup rr-lw2 $W/rr-kaggle 2>&1 | tail -1
  run_job "KG_QUANT=nf4 $KG rrpush rrlw2 rr-lw2 qwen3-8b" rrlw2 rrstatus rrdelete || exit 1
  SC=/mnt/e/nizam-data/rerank/out-rrlw2/out/scores-qwen3-8b.npy
  for t in 1 2 3; do $KG rrfetch rrlw2 >/dev/null 2>&1; [ -s $SC ] && break; sleep 30; done
  cp $SC $W/scores-1.npy || { log "FAILED: no scores"; exit 1; }
  cp $W/rr-kaggle/pairs.jsonl $W/pairs-1.jsonl
fi
log "LW2-SCORED (import waits for a quiet corpus)"
