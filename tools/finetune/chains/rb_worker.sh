#!/bin/bash
# D-248: one account's worker for the GPU rebuild. Claims the next unscored shard of $W/shards (mkdir is the lock),
# scores it with the NF4 reranker on its own account (one job at a time: push, and if it sits QUEUED delete it,
# wait a minute and push again), fetches the scores. usage: rb_worker.sh ACCOUNT
set -u -o pipefail
cd /mnt/e/Nizam_e_Qanoon
ACC=$1
W=/mnt/e/nizam-data/finetune/gpu-rebuild-work
KG="bash tools/kaggle/kg.sh"
rst() { KG_ACCOUNT=$ACC $KG rrstatus $1 2>&1 | tail -1 | grep -o 'KernelWorkerStatus\.[A-Z]*' | cut -d. -f2; }
log() { echo "$(date +%H:%M) [acc $ACC] $*"; }
mkdir -p $W/claims
while true; do
  [ -f $W/stop-$ACC ] && { log "stop file: leaving"; exit 0; }
  sh=""
  for d in $W/shards/p*/; do
    b=$(basename $d)
    [ -f $d/scores.npy ] && continue
    if mkdir $W/claims/$b 2>/dev/null; then sh=$b; break; fi
  done
  [ -z "$sh" ] && { log "no shard left"; exit 0; }
  N=rb$sh
  log "shard $sh"
  KG_ACCOUNT=$ACC $KG dsup rr-$N $W/shards/$sh 2>&1 | tail -1
  push="KG_ACCOUNT=$ACC KG_QUANT=nf4 $KG rrpush $N rr-$N qwen3-8b"
  out=$(eval "$push" 2>&1); echo "$out" | tail -1
  if grep -qi "quota" <<< "$out"; then          # the account's weekly GPU hours are spent: leave the shard to others
    log "quota reached: releasing $sh"; rmdir $W/claims/$sh; exit 3; fi
  ok=""
  for i in $(seq 1 120); do
    sleep 60; s=$(rst $N); log "$N=$s"
    case "$s" in RUNNING|COMPLETE) ok=1; break;;
      ERROR|CANCEL*) log "FAILED $N $s"; rmdir $W/claims/$sh; exit 1;;
      QUEUED) KG_ACCOUNT=$ACC $KG rrdelete $N 2>&1 | tail -1; sleep 60; eval "$push" 2>&1 | tail -1;; esac
  done
  [ -n "$ok" ] || { log "$N never started"; rmdir $W/claims/$sh; exit 1; }
  while true; do
    s=$(rst $N)
    case "$s" in COMPLETE) break;; ERROR|CANCEL*) log "FAILED $N $s"; rmdir $W/claims/$sh; exit 1;; esac
    sleep 300
  done
  KG_ACCOUNT=$ACC $KG rrfetch $N >/dev/null 2>&1
  SC=/mnt/e/nizam-data/rerank/out-$N/out/scores-qwen3-8b.npy
  if [ -f $SC ]; then cp $SC $W/shards/$sh/scores.npy; log "$sh scored"; else log "no scores for $N"; rmdir $W/claims/$sh; exit 1; fi
done
