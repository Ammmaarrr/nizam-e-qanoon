#!/bin/bash
# D-238 test, read ONCE per configuration: the four arms (base, within, gloss, glosswithin) on the TEST split with the
# calibrations frozen on dev (evals/results/gate-cal-wl-{arm}-2026-12-02.json). Pending passage pairs are scored on Kaggle
# (main account, NF4 reranker) in rounds until none pends, then the arms are RE-RUN with every score, then evaluated.
# Restart-safe: every round that already has scores.npy (ds-wltest-1, 2, 3, ...) is reused; it resumes at the first round
# without. The earlier copy of this script stopped after round 5 without re-running the arms; this one loops until a run
# has no pending case.
# Rules that decide: evals/results/within-law-rule-2026-12-01.json and dense-gloss-rule-2026-12-01.json.
# Refuses while a replay is running (a replay changes passages under a test, D-242).
set -u -o pipefail
cd /mnt/e/Nizam_e_Qanoon
KG="bash tools/kaggle/kg.sh"; PY=.venv/bin/python
log() { echo "$(date +%H:%M) $*"; }
rst() { $KG rrstatus $1 2>&1 | tail -1 | grep -o 'KernelWorkerStatus\.[A-Z]*' | cut -d. -f2; }
R=/mnt/e/nizam-data/rerank
G=/mnt/e/nizam-data/embed/bundle-q8gloss:q.npy:questions.json
S="--gpu-precision nf4 --gpu-scores $R/ds-gnf4-all/pairs.jsonl:$R/ds-gnf4-all/scores.npy --gpu-scores $R/ds-within/pairs.jsonl:$R/ds-within/scores.npy --gpu-scores $R/ds-within-2/pairs.jsonl:$R/ds-within-2/scores.npy"
F=evals/results/gate-features-test-wl
if pgrep -f "nizam.workers.segment|post_replay|prs_venv|nizam.workers.chunk" >/dev/null; then log "REFUSING: a replay or post-replay step is running"; exit 1; fi
arms() {   # $1 = round; the pending pairs of this run go to ds-wltest-$1
  for arm in base within gloss glosswithin; do
    extra=""; env=""
    case $arm in within) extra="--within";; gloss) env="NIZAM_DENSE_GLOSS=on"; extra="--gpu-questions $G";;
      glosswithin) env="NIZAM_DENSE_GLOSS=on"; extra="--gpu-questions $G --within";; esac
    rm -f $F-$arm.json
    env $env $PY evals/gate_features.py --split test --modes gpu $S $extra --pending $R/ds-wltest-$1 \
        --out $F-$arm.json 2>&1 | grep -v "^  " | tail -2
    log "test arm $arm round $1"
  done
}
n=1
while [ -f $R/ds-wltest-$n/scores.npy ]; do S="$S --gpu-scores $R/ds-wltest-$n/pairs.jsonl:$R/ds-wltest-$n/scores.npy"; n=$((n+1)); done
round=$n
log "resuming at round $round"
while true; do
  [ $round -gt 14 ] && { log "more than 14 rounds: stop and look"; exit 1; }
  rm -rf $R/ds-wltest-$round              # a partial, unscored round is rebuilt from the arms
  arms $round
  P=$R/ds-wltest-$round
  [ -f $P/pairs.jsonl ] || { log "nothing pending after round $round: every arm is fully scored"; break; }
  $KG dsup rr-wltest$round $P 2>&1 | tail -1
  push="KG_QUANT=nf4 $KG rrpush rrwltest$round rr-wltest$round qwen3-8b"
  eval "$push" 2>&1 | tail -1
  ok=""
  for i in $(seq 1 40); do
    sleep 60; s=$(rst rrwltest$round); log "rrwltest$round=$s"
    case "$s" in RUNNING|COMPLETE) ok=1; break;; ERROR|CANCEL*) log FAILED; exit 1;;
      QUEUED) $KG rrdelete rrwltest$round 2>&1 | tail -1; sleep 60; eval "$push" 2>&1 | tail -1;; esac
  done
  [ -n "$ok" ] || { log "never started"; exit 1; }
  while true; do s=$(rst rrwltest$round); case "$s" in COMPLETE) break;; ERROR|CANCEL*) log "FAILED $s"; exit 1;; esac; sleep 120; done
  $KG rrfetch rrwltest$round >/dev/null 2>&1
  cp $R/out-rrwltest$round/out/scores-qwen3-8b.npy $P/scores.npy || { log "no scores"; exit 1; }
  S="$S --gpu-scores $P/pairs.jsonl:$P/scores.npy"
  round=$((round+1))
done
grep -c '"pending": true' $F-*.json
for arm in base within gloss glosswithin; do
  log "EVAL $arm"
  $PY evals/gate_eval.py --split test --modes gpu --features $F-$arm.json \
      --calibration evals/results/gate-cal-wl-$arm-2026-12-02.json --out evals/results/gate-eval-test-wl-$arm-2026-12-02.json 2>&1 | tail -6
done
for pr in "base within" "base gloss" "base glosswithin"; do
  set -- $pr
  $PY evals/features_paired.py $F-$1.json $F-$2.json --mode gpu --out evals/results/paired-test-wl-$1-$2-2026-12-02.json 2>&1 | tail -3
done
log "WLTEST-DONE"
