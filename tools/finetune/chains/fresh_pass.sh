#!/bin/bash
# D-253's freshness pass, for every set (D-259): slates rebuilt on the still corpus, the pairs no earlier run scored
# topped up in ONE Kaggle job, then every import again through the real retrieve() into finetune/fresh/ (the old sets stay).
# The corpus must not move: its chunk fingerprint is taken first and checked before the imports and at the end.
# Situations (v3, hard1) keep the unglossed vectors they were encoded with (5 of 1,759 would be glossed today).
# Restart-safe: a step whose marker exists is skipped. usage: ACCS="6 m" fresh_pass.sh
set -u -o pipefail
cd /mnt/e/Nizam_e_Qanoon
F=/mnt/e/nizam-data/finetune; R=$F/gpu-rebuild-work; H=$F/hard1-gpu-work; V=$F/v3gpu-work; L=$F/lw2-gpu-work
N=$F/fresh; T=$N/topup; KG="bash tools/kaggle/kg.sh"; PY=.venv/bin/python; ACCS=${ACCS:-"6 m"}
mkdir -p $N $T
log() { echo "$(date +%H:%M) $*"; }
fp() { ./nz psql -tAc "select count(*)||':'||coalesce(sum(hashtext(id::text)::bigint),0) from chunk" 2>/dev/null | grep -E '^[0-9]+:' ; }
still() { n=$(fp); [ -n "$n" ] && [ "$n" = "$(cat $N/corpus.fp)" ] || { log "STOP: the corpus moved ($n, was $(cat $N/corpus.fp))"; exit 1; }; }
[ -s $N/corpus.fp ] || fp > $N/corpus.fp
[ -s $N/corpus.fp ] || { log "STOP: no fingerprint"; exit 1; }
log "corpus $(cat $N/corpus.fp)"

# 0. keep every scored pair list that the rebuild below would overwrite
if [ ! -f $N/.kept ]; then
  mkdir -p $N/src
  cp $V/rr-kaggle/pairs.jsonl $N/src/v3.jsonl; cp /mnt/e/nizam-data/rerank/out-rrv3a/out/scores-qwen3-8b.npy $N/src/v3.npy
  for w in $R:rb $H:h1; do d=${w%%:*}; n=${w##*:}
    cp $d/rr-kaggle/pairs.jsonl $N/src/$n.jsonl; cp $d/rr-kaggle/scores.npy $N/src/$n.npy; done
  cp $L/pairs-1.jsonl $N/src/lw2.jsonl; cp $L/scores-1.npy $N/src/lw2.npy
  touch $N/.kept
fi
SRC="$N/src/v3.jsonl:$N/src/v3.npy $N/src/rb.jsonl:$N/src/rb.npy $N/src/h1.jsonl:$N/src/h1.npy $N/src/lw2.jsonl:$N/src/lw2.npy"

# 1. slates, two lanes
slate() {   # $1 work, $2 gloss
  m=$N/.slates-$(basename $1); [ -f $m ] && return 0
  NIZAM_DENSE_GLOSS=$2 $PY tools/finetune/gpu_import.py pairs $1 2>&1 | grep -v DataFusion | tail -1 || return 1
  touch $m; log "slates $(basename $1)"
}
( slate $L auto && slate $V off && slate $H off ) & p1=$!
slate $R auto & p2=$!
wait $p1 || { log "FAILED slates (lane 1)"; exit 1; }
wait $p2 || { log "FAILED slates (lane 2)"; exit 1; }
still

# 2. the new pairs of all four works in one dataset
if [ ! -f $T/.built ]; then
  for w in $L $V $H $R; do echo -n "$(basename $w) "; $PY tools/finetune/topup.py need $w $SRC || exit 1; done
  $PY - $T $L $V $H $R <<'PY' || exit 1
import json, sys
t, *works = sys.argv[1:]
seen, n = set(), 0
with open(t + "/pairs.jsonl", "w", encoding="utf-8") as f:
    for w in works:
        for x in open(w + "/topup/pairs.jsonl", encoding="utf-8"):
            r = json.loads(x)
            k = (" ".join(r["q"].split()), r["p"])
            if k in seen:
                continue
            seen.add(k)
            f.write(json.dumps(dict(pid=n, q=r["q"], p=r["p"]), ensure_ascii=False) + "\n")
            n += 1
print("top-up pairs", n)
PY
  touch $T/.built
fi
topup() {
  for a in $ACCS; do
    acc=$a; [ "$a" = m ] && acc=""; export KG_ACCOUNT=$acc
    out=$($KG dsup rr-fresh1 $T 2>&1 | tail -1); echo "$out"; grep -q ': private' <<< "$out" || { log "dataset not private on $a"; continue; }
    out=$(KG_QUANT=nf4 $KG rrpush rrfresh1 rr-fresh1 qwen3-8b 2>&1); echo "$out" | tail -1
    grep -qi "quota\|push error" <<< "$out" && { log "account $a refused"; continue; }
    ok=""
    for i in $(seq 1 60); do
      sleep 60; s=$($KG rrstatus rrfresh1 2>&1 | tail -1 | grep -o 'KernelWorkerStatus\.[A-Z]*' | cut -d. -f2); log "rrfresh1=$s"
      case "$s" in RUNNING|COMPLETE) ok=1; break;; ERROR|CANCEL*) return 1;;
        QUEUED) $KG rrdelete rrfresh1 2>&1 | tail -1; sleep 60; KG_QUANT=nf4 $KG rrpush rrfresh1 rr-fresh1 qwen3-8b 2>&1 | tail -1;; esac
    done
    [ -n "$ok" ] || return 1
    while true; do s=$($KG rrstatus rrfresh1 2>&1 | tail -1 | grep -o 'KernelWorkerStatus\.[A-Z]*' | cut -d. -f2)
      case "$s" in COMPLETE) break;; ERROR|CANCEL*) log "rrfresh1 $s"; return 1;; esac; sleep 120; done
    SC=/mnt/e/nizam-data/rerank/out-rrfresh1/out/scores-qwen3-8b.npy
    for t in 1 2 3; do $KG rrfetch rrfresh1 >/dev/null 2>&1; [ -s $SC ] && break; sleep 30; done
    cp $SC $T/scores.npy && return 0
  done
  return 1
}
if [ -s $T/pairs.jsonl ]; then
  [ -f $T/scores.npy ] || topup || { log "FAILED top-up"; exit 1; }
  SRC="$SRC $T/pairs.jsonl:$T/scores.npy"
fi
for w in $L $V $H $R; do $PY tools/finetune/topup.py final $w $SRC || exit 1; done
still

# 3. the imports
$PY - $V/items.jsonl $N/v3-cpu-refused <<'PY' || exit 1
import json, os, sys
os.makedirs(sys.argv[2], exist_ok=True)          # v3gpu is the 383 situations the CPU gate had refused, and only those
with open(sys.argv[2] + "/questions.jsonl", "w") as f:
    for x in open(sys.argv[1], encoding="utf-8"):
        f.write(json.dumps(dict(seed_request=json.loads(x)["request_id"])) + "\n")
PY
E=/mnt/e/nizam-data/embed; g() { grep -v DataFusion | tail -1; }
( $PY tools/finetune/build_prompts.py $N/v1gpu --gpu $R --src $F/v1 --rerank-scores $R/rr-kaggle/scores.npy 2>&1 | g &&
  $PY tools/finetune/build_prompts.py $N/lw1gpu --gpu $R --src $F/lw1 --rerank-scores $R/rr-kaggle/scores.npy --need-seed-unit 2>&1 | g &&
  $PY tools/finetune/build_prompts.py $N/lw2gpu --gpu $L --src $F/lw2 --rerank-scores $L/rr-kaggle/scores.npy --need-seed-unit 2>&1 | g
) & p1=$!
( $PY tools/finetune/rewrite_import.py $F/v3/rewrite $E/out-rewrite1/out/results.json $N/v3gpu2 --gpu $R \
    --rerank-scores $R/rr-kaggle/scores.npy --only-kept $F/v3 2>&1 | g &&
  NIZAM_DENSE_GLOSS=off $PY tools/finetune/rewrite_import.py $F/v3/rewrite $E/out-rewrite1/out/results.json $N/v3gpu --gpu $V \
    --rerank-scores $V/rr-kaggle/scores.npy --only-kept $N/v3-cpu-refused 2>&1 | g &&
  NIZAM_DENSE_GLOSS=off $PY tools/finetune/rewrite_import.py $F/hard1 $E/out-hard1/out/results.json $N/hard1-import --gpu $H \
    --rerank-scores $H/rr-kaggle/scores.npy 2>&1 | g
) & p2=$!
wait $p1 || { log "FAILED imports (lane 1)"; exit 1; }
wait $p2 || { log "FAILED imports (lane 2)"; exit 1; }
still

# 4. difficulty, then no packet may cite a unit the release does not serve
for d in v1gpu lw1gpu lw2gpu v3gpu2 v3gpu hard1-import; do echo -n "$d "; $PY tools/finetune/difficulty.py $N/$d 2>&1 | tail -1; done
$PY - $N <<'PY' || exit 1
import collections, json, sys
from pathlib import Path
sys.path.insert(0, ".")
from nizam.storage.db import connect
N = Path(sys.argv[1])
units, qids, codes = collections.defaultdict(set), collections.Counter(), {}
for d in ("v1gpu", "lw1gpu", "lw2gpu", "v3gpu2", "v3gpu", "hard1-import"):
    n = 0
    for x in open(N / d / "prompts.jsonl", encoding="utf-8"):
        r = json.loads(x); n += 1; qids[r["qid"]] += 1
        for i in r["packet"]["items"]:
            if i.get("unit_id"):
                units[i["unit_id"]].add((d, r["qid"]))
    p = N / d / "abstained.jsonl"
    codes[d] = dict(prompts=n, refused=dict(collections.Counter(json.loads(x)["code"] for x in open(p, encoding="utf-8"))) if p.exists() else {})
with connect() as c, c.cursor() as cur:
    cur.execute("SELECT id::text FROM v_release_provision WHERE id = ANY(%s::uuid[])", (list(units),))
    live = {x["id"] if isinstance(x, dict) else x[0] for x in cur.fetchall()}
bad = {p for u in units if u not in live for p in units[u]}
print(json.dumps(dict(sets=codes, total=sum(qids.values()), qid_clashes=sum(v > 1 for v in qids.values()),
                      cited_units=len(units), stale_prompts=len(bad)), indent=1))
PY
log "FRESH-PASS-DONE"
