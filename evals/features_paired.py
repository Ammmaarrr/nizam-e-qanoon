"""features_paired.py BASE.json ARM.json [--mode gpu] [--only-changed] : two gate_features runs of one split, compared
case by case (D-238).

From each case's hit_ranks (gate_features: every gold unit's first rank in the served slate) it computes, for the
cases with gold that both runs scored:
  * NDCG@10 (binary gains, each gold unit credited once, ideal over min(|gold|, 10): evals/rerank_eval's definition),
  * recall@10 and recall@50,
  * sufficient (gate_features' label: every proposition has a necessary unit in the bundle),
then the paired bootstrap (evals/paired_bootstrap.paired, 10,000 resamples) of ARM - BASE for each, and the cases
that moved. `--only-changed` also reports the subset whose served slate differs between the runs.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evals.paired_bootstrap import paired  # noqa: E402


def metrics(m: dict) -> dict | None:
    ranks = m.get("hit_ranks") or {}
    if not ranks:
        return None
    rs = [r for r in ranks.values() if r]
    dcg = sum(1.0 / math.log2(r + 1) for r in rs if r <= 10)
    idcg = sum(1.0 / math.log2(i + 1) for i in range(1, min(len(ranks), 10) + 1))
    return {"ndcg10": dcg / idcg, "r10": sum(r <= 10 for r in rs) / len(ranks),
            "r50": sum(r <= 50 for r in rs) / len(ranks), "sufficient": float(m.get("sufficient", 0))}


def rows(path: Path, mode: str) -> dict:
    cases = json.loads(path.read_text(encoding="utf-8"))["cases"]
    out = {}
    for cid, c in cases.items():
        m = (c.get("modes") or {}).get(mode) or {}
        if m.get("pending") or "features" not in m:
            continue
        x = metrics(m)
        if x is not None:
            out[cid] = x | {"case": cid, "slate": [b["unit"] for b in m.get("bundle") or []]}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", type=Path)
    ap.add_argument("arm", type=Path)
    ap.add_argument("--mode", default="gpu")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    A, B = rows(a.base, a.mode), rows(a.arm, a.mode)
    both = sorted(set(A) & set(B))
    changed = [c for c in both if A[c]["slate"] != B[c]["slate"]]
    rep = {"base": str(a.base.name), "arm": str(a.arm.name), "mode": a.mode, "cases": len(both),
           "bundle_changed": len(changed), "only_in_base": len(set(A) - set(B)), "only_in_arm": len(set(B) - set(A))}
    for label, ids in (("all", both), ("changed", changed)):
        if not ids:
            continue
        ra, rb = [A[c] for c in ids], [B[c] for c in ids]
        rep[label] = {k: {"base": round(sum(r[k] for r in ra) / len(ra), 4),
                          "arm": round(sum(r[k] for r in rb) / len(rb), 4),
                          "diff": paired(ra, rb, k)} for k in ("ndcg10", "r10", "r50", "sufficient")}
    rep["moved"] = [{"case": c, "sufficient": [A[c]["sufficient"], B[c]["sufficient"]],
                     "ndcg10": [round(A[c]["ndcg10"], 3), round(B[c]["ndcg10"], 3)]}
                    for c in changed if A[c]["ndcg10"] != B[c]["ndcg10"] or A[c]["sufficient"] != B[c]["sufficient"]]
    print(json.dumps({k: v for k, v in rep.items() if k != "moved"}, indent=1))
    print(f"{len(rep['moved'])} cases moved:")
    for m in rep["moved"]:
        print("  ", m)
    if a.out:
        a.out.write_text(json.dumps(rep, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
