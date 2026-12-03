#!/bin/bash
# D-260: the TPU writer test on the first account that takes it (owner: any account). One job at a time: QUEUED -> delete,
# wait a minute, push again (owner's queue rule). usage: ACCS="2 3 4" tpu_writer.sh
set -u -o pipefail
cd /mnt/e/Nizam_e_Qanoon
KG="bash tools/kaggle/kg.sh"; N=tpuwriter1; D=/mnt/e/nizam-data/embed/ds-tpuwriter
log() { echo "$(date +%H:%M) $*"; }
st() { $KG embedstatus $N 2>&1 | tail -1 | grep -o 'KernelWorkerStatus\.[A-Z]*' | cut -d. -f2; }
mkdir -p $D; cp /mnt/e/nizam-data/embed/ds-np4check/prompts.jsonl $D/
for a in ${ACCS:-2 3 4}; do
  export KG_ACCOUNT=$a
  out=$($KG dsup tpuwriter $D 2>&1 | tail -1); echo "$out"; grep -q ': private' <<< "$out" || { log "account $a: dataset not private"; continue; }
  out=$($KG tpupush $N tpuwriter tpu_writer_kernel.py 2>&1); echo "$out" | tail -1
  grep -qi "quota\|push error\|error" <<< "$out" && { log "account $a refused the TPU job"; continue; }
  ok=""
  for i in $(seq 1 60); do
    sleep 90; s=$(st); log "acc $a $N=$s"
    case "$s" in RUNNING|COMPLETE) ok=1; break;; ERROR|CANCEL*) break;;
      QUEUED) $KG embeddelete $N 2>&1 | tail -1; sleep 60; $KG tpupush $N tpuwriter tpu_writer_kernel.py 2>&1 | tail -1;; esac
  done
  [ -n "$ok" ] || { log "account $a: never started"; $KG embeddelete $N 2>&1 | tail -1; continue; }
  while true; do s=$(st); case "$s" in COMPLETE|ERROR|CANCEL*) break;; esac; sleep 180; done
  log "acc $a $N $s"
  for t in 1 2 3; do $KG embedfetch $N >/dev/null 2>&1; [ -s /mnt/e/nizam-data/embed/out-$N/out/results.json ] && break; sleep 30; done
  tail -5 /mnt/e/nizam-data/embed/out-$N/out/run.log; log "TPU-WRITER-DONE"; exit 0
done
log "TPU-WRITER-FAILED: no account ran it"; exit 1
