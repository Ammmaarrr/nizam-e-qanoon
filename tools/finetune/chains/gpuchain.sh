# The GPU-profile import of rewrite1's 383 refused situations (D-236), on account 3 after pol5ab.
# usage: gpuchain.sh WORK REWRITE_DIR RESULTS IMPORT_DIR NAME ACCOUNT WAIT_FOR
set -u -o pipefail
cd /mnt/e/Nizam_e_Qanoon
W=$1; RW=$2; RES=$3; IMP=$4; N=$5; ACC=$6; WAITFOR=$7
KG="bash tools/kaggle/kg.sh"
est() { KG_ACCOUNT=$ACC $KG embedstatus $1 2>&1 | tail -1 | grep -o 'KernelWorkerStatus\.[A-Z]*' | cut -d. -f2; }
rst() { KG_ACCOUNT=$ACC $KG rrstatus $1 2>&1 | tail -1 | grep -o 'KernelWorkerStatus\.[A-Z]*' | cut -d. -f2; }
log() { echo "$(date +%H:%M) $*"; }
# push $1 (a command) until its kernel $2 is running; $3 = status fn; $4 = "keep": a queued rerank kernel waits
# (kg.sh deletes only embed kernels; it is the account's only job, so waiting keeps the queue rule)
run_job() {
  eval "$1" 2>&1 | tail -1
  for i in $(seq 1 40); do
    sleep 60; s=$($3 $2); log "$2=$s"
    case "$s" in RUNNING|COMPLETE) break;; ERROR|CANCEL*) log "FAILED $2"; exit 1;;
      QUEUED) [ "${4:-}" = keep ] && continue
              KG_ACCOUNT=$ACC $KG embeddelete $2 2>&1 | tail -1; sleep 60; eval "$1" 2>&1 | tail -1;; esac
  done
  while true; do s=$($3 $2); case "$s" in COMPLETE) log "$2 COMPLETE"; return 0;; ERROR|CANCEL*) log "FAILED $2 $s"; exit 1;; esac; sleep 300; done
}
# 0. wait for the account's current job
while true; do s=$(est $WAITFOR); case "$s" in COMPLETE|ERROR|CANCEL*) log "$WAITFOR=$s"; break;; esac; sleep 300; done
# 1. the 8B question vectors
KG_ACCOUNT=$ACC $KG dsup q8-$N $W/q-kaggle 2>&1 | tail -1 || exit 1
run_job "KG_ACCOUNT=$ACC KG_REV=1d8ad4ca9b3dd8059ad90a75d4983776a23d44af $KG q8push q8$N q8-$N" q8$N est
KG_ACCOUNT=$ACC $KG embedfetch q8$N >/dev/null 2>&1
mkdir -p $W/q && cp /mnt/e/nizam-data/embed/out-q8$N/out/q.npy /mnt/e/nizam-data/embed/out-q8$N/out/dev_q.npy $W/q/ || { log "no vectors"; exit 1; }
cp $W/q-kaggle/questions.json $W/q/questions.json
# 2. the GPU slates and the passages to score (space check first)
.venv/bin/python tools/finetune/gpu_import.py pairs $W 2>&1 | tail -2 || exit 1
[ -s $W/rr-kaggle/pairs.jsonl ] || { log "no pairs"; exit 1; }
# 3. the NF4 reranker's scores
KG_ACCOUNT=$ACC $KG dsup rr-$N $W/rr-kaggle 2>&1 | tail -1 || exit 1
run_job "KG_ACCOUNT=$ACC KG_QUANT=nf4 $KG rrpush rr$N rr-$N qwen3-8b" rr$N rst keep
KG_ACCOUNT=$ACC $KG rrfetch rr$N >/dev/null 2>&1
SC=/mnt/e/nizam-data/rerank/out-rr$N/out/scores-qwen3-8b.npy
[ -f $SC ] || { log "no scores"; exit 1; }
# 4. the real retrieve(), both replayed
.venv/bin/python tools/finetune/rewrite_import.py $RW $RES $IMP --gpu $W --rerank-scores $SC 2>&1 | tail -2
.venv/bin/python tools/finetune/difficulty.py $IMP 2>&1 | tail -1
log "GPU-CHAIN-DONE"
