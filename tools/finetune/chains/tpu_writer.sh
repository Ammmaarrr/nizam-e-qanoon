#!/bin/bash
# D-260: the TPU writer test on ONE account. The TPU queue is long, so the job is left queued until Kaggle starts it (owner,
# 3 Dec: the delete-and-push-again rule is for GPU jobs only). Pushes only if the kernel does not exist.
# usage: tpu_writer.sh ACCOUNT
set -u -o pipefail
cd /mnt/e/Nizam_e_Qanoon
export KG_ACCOUNT=$1
KG="bash tools/kaggle/kg.sh"; N=tpuwriter1; D=/mnt/e/nizam-data/embed/ds-tpuwriter
log() { echo "$(date +%H:%M) $*"; }
st() { $KG embedstatus $N 2>&1 | tail -1 | grep -o 'KernelWorkerStatus\.[A-Z]*' | cut -d. -f2; }
s=$(st); log "now: ${s:-no kernel}"
case "$s" in
  QUEUED|RUNNING|COMPLETE) ;;
  *) mkdir -p $D; cp /mnt/e/nizam-data/embed/ds-np4check/prompts.jsonl $D/
     out=$($KG dsup tpuwriter $D 2>&1 | tail -1); echo "$out"; grep -q ': private' <<< "$out" || { log "FAILED: dataset not private"; exit 1; }
     out=$($KG tpupush $N tpuwriter tpu_writer_kernel.py 2>&1); echo "$out" | tail -1
     grep -qi "quota\|error" <<< "$out" && { log "FAILED: account $1 refused the TPU job"; exit 1; } ;;
esac
last=""
while true; do
  s=$(st); [ -n "$s" ] && [ "$s" != "$last" ] && { log "$N=$s"; last=$s; }      # an empty answer is a network hiccup
  case "$s" in COMPLETE|ERROR|CANCEL*) break;; esac
  sleep 180
done
for t in 1 2 3; do $KG embedfetch $N >/dev/null 2>&1; [ -s /mnt/e/nizam-data/embed/out-$N/out/results.json ] && break; sleep 30; done
tail -5 /mnt/e/nizam-data/embed/out-$N/out/run.log; log "TPU-WRITER-DONE $last"
