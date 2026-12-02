#!/bin/bash
# D-248, the end of the GPU rebuild (after rb_chain.sh's shards) and hard1's top-up. Restart-safe: each step checks its
# output. usage: ACCS="2 m" rb_finish.sh     (accounts for the top-up jobs, in order of preference; m = main)
#   0. wait until every shard of gpu-rebuild-work has scores
#   1. rebuild both works' slates on the settled corpus (the replays of 2 Dec changed passages after the first slates)
#   2. topup.py need: only the (question, passage) pairs no earlier run scored -> Kaggle, NF4 reranker
#   3. topup.py final: one scores.npy aligned with each work's new pairs.jsonl
#   4. the imports, through the real retrieve() with both replayed: v1gpu, lw1gpu (seed unit required), v3gpu2 (the
#      CPU-built situations of rewrite1), and hard1's situations the missing scores had refused (RETRIEVAL_DEGRADED)
#   5. difficulty.py on each
set -u -o pipefail
cd /mnt/e/Nizam_e_Qanoon
F=/mnt/e/nizam-data/finetune; W=$F/gpu-rebuild-work; H=$F/hard1-gpu-work
KG="bash tools/kaggle/kg.sh"; PY=.venv/bin/python
ACCS=${ACCS:-"2 m"}
log() { echo "$(date +%H:%M) $*"; }
rst() { KG_ACCOUNT=$1 $KG rrstatus $2 2>&1 | tail -1 | grep -o 'KernelWorkerStatus\.[A-Z]*' | cut -d. -f2; }

# 0
while true; do
  t=$(ls -d $W/shards/p*/ | wc -l); n=$(ls $W/shards/p*/scores.npy 2>/dev/null | wc -l)
  [ "$n" = "$t" ] && break; log "shards scored $n/$t"; sleep 600
done
WSRC=$(for d in $W/shards/p*; do printf '%s ' "$d/pairs.jsonl:$d/scores.npy"; done)
[ -d $H/rr-kaggle-v1 ] || cp -r $H/rr-kaggle $H/rr-kaggle-v1
HSRC="$H/rr-kaggle-v1/pairs.jsonl:/mnt/e/nizam-data/rerank/out-rrh1a/out/scores-qwen3-8b.npy"

# 1 (hard1's slates were built without the gloss; its one glossed question keeps that)
if [ ! -f $W/.slates2 ]; then
  [ -d $W/rr-kaggle-v1 ] || mv $W/rr-kaggle $W/rr-kaggle-v1
  $PY tools/finetune/gpu_import.py pairs $W 2>&1 | tail -1 || exit 1
  touch $W/.slates2
fi
if [ ! -f $H/.slates2 ]; then
  NIZAM_DENSE_GLOSS=off $PY tools/finetune/gpu_import.py pairs $H 2>&1 | tail -1 || exit 1
  touch $H/.slates2
fi

# 2
score_topup() {   # $1 work, $2 kernel name; puts $1/topup/scores.npy
  [ -f $1/topup/scores.npy ] && return 0
  [ -s $1/topup/pairs.jsonl ] || return 0
  for a in $ACCS; do
    acc=$a; [ "$a" = m ] && acc=""
    KG_ACCOUNT=$acc $KG dsup rr-$2 $1/topup 2>&1 | tail -1
    push="KG_ACCOUNT=$acc KG_QUANT=nf4 $KG rrpush $2 rr-$2 qwen3-8b"
    out=$(eval "$push" 2>&1); echo "$out" | tail -1
    grep -qi quota <<< "$out" && { log "account $a: weekly GPU quota reached"; continue; }
    ok=""
    for i in $(seq 1 60); do
      sleep 60; s=$(rst "$acc" $2); log "$2=$s"
      case "$s" in RUNNING|COMPLETE) ok=1; break;; ERROR|CANCEL*) log "FAILED $2"; return 1;;
        QUEUED) KG_ACCOUNT=$acc $KG rrdelete $2 2>&1 | tail -1; sleep 60; eval "$push" 2>&1 | tail -1;; esac
    done
    [ -n "$ok" ] || { log "$2 never started"; return 1; }
    while true; do s=$(rst "$acc" $2); case "$s" in COMPLETE) break;; ERROR|CANCEL*) log "FAILED $2 $s"; return 1;; esac; sleep 120; done
    KG_ACCOUNT=$acc $KG rrfetch $2 >/dev/null 2>&1
    cp /mnt/e/nizam-data/rerank/out-$2/out/scores-qwen3-8b.npy $1/topup/scores.npy && { log "$2 scored"; return 0; }
    log "no scores for $2"; return 1
  done
  log "no account could run $2"; return 1
}
$PY tools/finetune/topup.py need $W $WSRC || exit 1
$PY tools/finetune/topup.py need $H $HSRC || exit 1
score_topup $W rbtop1 || exit 1
score_topup $H h1top1 || exit 1

# 3
wt=""; [ -f $W/topup/scores.npy ] && wt="$W/topup/pairs.jsonl:$W/topup/scores.npy"
ht=""; [ -f $H/topup/scores.npy ] && ht="$H/topup/pairs.jsonl:$H/topup/scores.npy"
$PY tools/finetune/topup.py final $W $WSRC $wt || exit 1
$PY tools/finetune/topup.py final $H $HSRC $ht || exit 1

# 4
SC=$W/rr-kaggle/scores.npy
$PY tools/finetune/build_prompts.py $F/v1gpu --gpu $W --src $F/v1 --rerank-scores $SC 2>&1 | tail -1
$PY tools/finetune/build_prompts.py $F/lw1gpu --gpu $W --src $F/lw1 --rerank-scores $SC --need-seed-unit 2>&1 | tail -1
$PY tools/finetune/rewrite_import.py $F/v3/rewrite /mnt/e/nizam-data/embed/out-rewrite1/out/results.json $F/v3gpu2 \
    --gpu $W --rerank-scores $SC --only-kept $F/v3 2>&1 | tail -1
A=$F/hard1-import/abstained.jsonl
if [ ! -f $A.before-topup ]; then
  cp $A $A.before-topup
  grep -v '"RETRIEVAL_DEGRADED"' $A.before-topup > $A
fi
NIZAM_DENSE_GLOSS=off $PY tools/finetune/rewrite_import.py $F/hard1 /mnt/e/nizam-data/embed/out-hard1/out/results.json \
    $F/hard1-import --gpu $H --rerank-scores $H/rr-kaggle/scores.npy 2>&1 | tail -1

# 5
for d in v1gpu lw1gpu v3gpu2 hard1-import; do $PY tools/finetune/difficulty.py $F/$d 2>&1 | tail -1; done
log "RB-FINISH-DONE"
