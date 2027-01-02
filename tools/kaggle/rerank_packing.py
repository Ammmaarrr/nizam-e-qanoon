"""The 8B reranker's ways of reading its sections, timed and scored side by side on a rented card (D-444, D-450).

The service (nizam/inference/gpu_service.py) sorts the pairs by length and fills batches of 16,000 padded tokens: on
golden-dev pairs about a fifth of that is padding, and every pair repeats the same opening. score_packed(), in the same
file, reads the opening once and sends the sections in a few runs of like length. This job measures the service's own code,
both ways; evals/rerank_packed_gate.py then replays every gate decision on golden dev from the scores it writes.

    python rerank_packing.py PAIRS.json RERANKER_DIR DEVICE OUT.jsonl [WAY,WAY]     # PAIRS.json: [{"id", "texts"}, ...]

WAY is served (as before), packedN (N runs, the opening read once) or groupedN (N runs, every row read whole).
"""
from __future__ import annotations

import json
import re
import sys
import time

WAYS = "served,packed3,packed5,packed8,grouped5"


def way(backend, name: str):
    """the way's scoring function; served and packedN are what the service itself runs under that setting"""
    from nizam.inference.gpu_service import score_packed
    kind, n = re.fullmatch(r"(served|packed|grouped)(\d*)", name).groups()
    if kind == "grouped":
        def grouped(texts):
            return score_packed(backend, texts, int(n), share=False, cap=backend.tokens_per_batch)
        return grouped

    def service(texts):
        backend.groups = int(n or 0)
        return backend.score(texts, shared_stream=True)
    return service


def main(pairs: str, bundle: str, device: str, out: str, names: str = WAYS) -> None:
    from pathlib import Path

    from nizam.inference.gpu_service import RerankerBackend
    backend = RerankerBackend(Path(bundle), device=device)
    torch, card = backend.torch, int(device)
    ways = {w: way(backend, w) for w in names.split(",")}
    rows = json.load(open(pairs, encoding="utf-8"))
    for f in ways.values():
        f(rows[0]["texts"][:8])                                        # the first call's set-up is not timed
    with open(out, "w", encoding="utf-8") as fh:
        for n, r in enumerate(rows):
            order = list(ways)
            for w in order[n % len(order):] + order[:n % len(order)]:  # no way is always first
                torch.cuda.reset_peak_memory_stats(card)
                torch.cuda.synchronize(card)
                t = time.perf_counter()
                s = ways[w](r["texts"])
                torch.cuda.synchronize(card)
                row = {"q": r["id"], "way": w, "s": round(time.perf_counter() - t, 3),
                       "peak_gib": round(torch.cuda.max_memory_allocated(card) / 2**30, 2), "scores": s}
                fh.write(json.dumps(row) + "\n")
                fh.flush()
            if n % 10 == 0:
                print(f"NQ_RERANK card {card}: {n + 1} of {len(rows)}", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:6])
