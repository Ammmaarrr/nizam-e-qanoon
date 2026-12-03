#!/bin/bash
# D-261: training answers, one chunk after another on ONE Kaggle account (2x T4, the writer four at once).
# One private dataset and one kernel per chunk, named after the export (TAG) and the chunk, so two accounts or two exports
# never share a name. A GPU job still queued after a minute is deleted and pushed again (owner's rule).
# Restart-safe: a chunk whose candidates are already in EXPORT/replies/ is skipped, a kernel already running is waited for.
# A refused push (no GPU hours left) or a failed job stops this account; the other chunks stay for the next one.
# usage: gen_chain.sh ACCOUNT EXPORT TAG CHUNK [CHUNK ...]          e.g. gen_chain.sh 5 /mnt/e/nizam-data/finetune/full1 f1 00 01
set -u -o pipefail
cd /mnt/e/Nizam_e_Qanoon
export KG_ACCOUNT=$1; X=$2; TAG=$3; shift 3
KG="bash tools/kaggle/kg.sh"; mkdir -p $X/replies
log() { echo "$(date +%d_%H:%M) acc $KG_ACCOUNT $*"; }
st() { $KG embedstatus $1 2>&1 | tail -1 | grep -o 'KernelWorkerStatus\.[A-Z]*' | cut -d. -f2; }
for C in "$@"; do
  N=gen${TAG}c$C; R=$X/replies/chunk-$C.jsonl; O=/mnt/e/nizam-data/embed/out-$N/out
  [ -s $R ] && { log "chunk $C already fetched"; continue; }
  s=$(st $N)
  if [ "$s" != RUNNING ] && [ "$s" != COMPLETE ] && [ "$s" != QUEUED ]; then
    out=$($KG dsup gen$TAG-$C $X/chunk-$C 2>&1 | tail -1); echo "$out"
    grep -q ': private' <<< "$out" || { log "FAILED: the dataset of chunk $C is not confirmed private"; exit 1; }
    out=$($KG smokepush $N gen$TAG-$C gen_smoke_kernel.py 2>&1); echo "$out" | tail -1
    grep -qi "quota\|push error" <<< "$out" && { log "STOP: push of chunk $C refused"; exit 2; }
  fi
  for i in $(seq 1 120); do
    sleep 60; s=$(st $N); log "$N=$s"
    case "$s" in RUNNING|COMPLETE) break;; ERROR|CANCEL*) break;;
      QUEUED) $KG embeddelete $N 2>&1 | tail -1; sleep 60
              out=$($KG smokepush $N gen$TAG-$C gen_smoke_kernel.py 2>&1); echo "$out" | tail -1
              grep -qi "quota\|push error" <<< "$out" && { log "STOP: push of chunk $C refused"; exit 2; } ;;
    esac
  done
  while true; do s=$(st $N); case "$s" in COMPLETE|ERROR|CANCEL*) break;; esac; sleep 300; done
  for t in 1 2 3; do $KG embedfetch $N >/dev/null 2>&1; [ -s $O/candidates.jsonl ] && break; sleep 30; done
  [ -s $O/candidates.jsonl ] || { log "FAILED chunk $C ($s): no candidates"; exit 1; }
  cp $O/candidates.jsonl $R
  log "chunk $C $s: $(wc -l < $R) replies, $(grep -c '"failure": "' $R) failed"
done
log "GEN-CHAIN-DONE $*"
