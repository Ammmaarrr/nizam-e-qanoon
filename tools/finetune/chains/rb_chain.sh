#!/bin/bash
# D-248: the GPU rebuild of A (v1), D (lw1) and B's CPU-built situations (v3): encode -> slates/pairs -> shards ->
# NF4 reranker on every free account (rb_worker.sh) -> merged scores. Restart-safe: each step checks its output.
# usage: rb_chain.sh [ENCODE_ACCOUNT=2] [WORKER_ACCOUNTS="2 3"]
set -u -o pipefail
cd /mnt/e/Nizam_e_Qanoon
S=$(cd "$(dirname "$0")" && pwd)    # this folder: rb_worker.sh and renum.py sit beside it
W=/mnt/e/nizam-data/finetune/gpu-rebuild-work
ACC=${1:-2}; WORKERS=${2:-"2 3"}
KG="bash tools/kaggle/kg.sh"
est() { KG_ACCOUNT=$ACC $KG embedstatus $1 2>&1 | tail -1 | grep -o 'KernelWorkerStatus\.[A-Z]*' | cut -d. -f2; }
log() { echo "$(date +%H:%M) $*"; }
# 1. the 8B question vectors (plain and glossed texts)
if [ ! -f $W/q/q.npy ]; then
  KG_ACCOUNT=$ACC $KG dsup q8-rb $W/q-kaggle 2>&1 | tail -1
  cmd="KG_ACCOUNT=$ACC KG_REV=1d8ad4ca9b3dd8059ad90a75d4983776a23d44af $KG q8push q8rb q8-rb"
  eval "$cmd" 2>&1 | tail -1
  for i in $(seq 1 60); do
    sleep 60; s=$(est q8rb); log "q8rb=$s"
    case "$s" in RUNNING|COMPLETE) break;; ERROR|CANCEL*) log "FAILED q8rb"; exit 1;;
      QUEUED) KG_ACCOUNT=$ACC $KG embeddelete q8rb 2>&1 | tail -1; sleep 60; eval "$cmd" 2>&1 | tail -1;; esac
  done
  while true; do s=$(est q8rb); case "$s" in COMPLETE) log "q8rb COMPLETE"; break;; ERROR|CANCEL*) log "FAILED q8rb"; exit 1;; esac; sleep 120; done
  KG_ACCOUNT=$ACC $KG embedfetch q8rb >/dev/null 2>&1
  mkdir -p $W/q && cp /mnt/e/nizam-data/embed/out-q8rb/out/q.npy /mnt/e/nizam-data/embed/out-q8rb/out/dev_q.npy $W/q/ || { log "no vectors"; exit 1; }
  cp $W/q-kaggle/questions.json $W/q/questions.json
fi
# 2. the slates and the passages to score (space check first)
if [ ! -s $W/rr-kaggle/pairs.jsonl ]; then
  .venv/bin/python tools/finetune/gpu_import.py pairs $W 2>&1 | tail -2
  [ -s $W/rr-kaggle/pairs.jsonl ] || { log "no pairs"; exit 1; }
fi
# 3. shards of about 35,000 pairs (~3 hours of the NF4 reranker on a T4 each)
if [ ! -d $W/shards ]; then
  mkdir -p $W/shards
  n=$(wc -l < $W/rr-kaggle/pairs.jsonl)
  k=$(( (n + 34999) / 35000 ))
  per=$(( (n + k - 1) / k ))
  split -l $per -d -a 2 --additional-suffix=.jsonl $W/rr-kaggle/pairs.jsonl $W/shards/p
  for f in $W/shards/p*.jsonl; do b=$(basename $f .jsonl); mkdir -p $W/shards/$b; mv $f $W/shards/$b/pairs.jsonl; done
  .venv/bin/python $S/renum.py           # the rerank kernel needs pids 0..n-1 in each dataset
  log "pairs $n in $(ls $W/shards | wc -l) shards of $per"
fi
# 4. the workers (one per account; bash rb_worker.sh ACC adds another any time)
for a in $WORKERS; do nohup bash $S/rb_worker.sh $a >> $W/worker-$a.log 2>&1 < /dev/null & sleep 5; done
wait
log "workers finished"
# 5. merge in shard order
.venv/bin/python - <<'EOF'
import glob, numpy as np, os
W = "/mnt/e/nizam-data/finetune/gpu-rebuild-work"
shards = sorted(glob.glob(W + "/shards/p*/"))
parts = []
for d in shards:
    sc = d + "scores.npy"
    n = sum(1 for _ in open(d + "pairs.jsonl", encoding="utf-8"))
    if not os.path.exists(sc):
        raise SystemExit(f"missing scores for {d}")
    a = np.load(sc)
    assert len(a) == n, (d, len(a), n)
    parts.append(a)
np.save(W + "/scores.npy", np.concatenate(parts))
print("merged", sum(len(p) for p in parts))
EOF
log "RB-CHAIN-DONE"
