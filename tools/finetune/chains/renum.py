"""the rerank kernel needs pids 0..n-1 in each dataset: renumber every shard locally (the merge concatenates in shard
order, which is the global pid order, so nothing else changes)"""
import glob, json, os
W = "/mnt/e/nizam-data/finetune/gpu-rebuild-work/shards/"
for d in sorted(glob.glob(W + "p*/")):
    if os.path.exists(d + "scores.npy") or os.path.isdir(W.replace("shards/", "claims/") + os.path.basename(d.rstrip("/"))):
        print("skip (claimed or scored)", d)
        continue
    rows = [json.loads(x) for x in open(d + "pairs.jsonl", encoding="utf-8")]
    first = rows[0]["pid"]
    assert [r["pid"] for r in rows] == list(range(first, first + len(rows)))
    with open(d + "pairs.jsonl", "w", encoding="utf-8") as f:
        for i, r in enumerate(rows):
            r["pid"] = i
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(d, "from", first, "n", len(rows))
