"""Does the AMD card search, score and decide as the NVIDIA cards do? Run by `nq_amd.py check` (D-443).

1. The project's own clients open the service: the encoder must reproduce the corpus run's vectors, and the reranker must rank
   its reference pairs as it was measured (nizam/inference/remote.py, reranker.py). A card that fails is refused, as live.
2. All 305 golden DEV questions are searched on it, and each answer-or-decline decision is compared with the NVIDIA run's, under
   the one frozen threshold. The test split is never used, and the threshold is never moved to make a card pass (INV-2).

It passes only when no decision differs. The corpus grows: a baseline made before the last change to the laws can differ for that
reason alone, so make a fresh one on NVIDIA first (evals/gate_features.py --split dev --modes gpu --live) and give it as --baseline.
"""
from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]
MODE = "gpu-nf4"


def compare(ours: dict, theirs: dict, calibration: dict) -> dict:
    """the questions whose decision differs, the scores' distance, and the questions only one run holds"""
    from nizam.retrieval.gate import probability
    m = calibration["modes"][MODE]
    changed, moved, order = [], [], 0
    both = sorted(set(ours) & set(theirs))
    for case in both:
        a, b = (x[case]["modes"].get(MODE) for x in (ours, theirs))
        veto = [bool(x[case].get("veto")) for x in (ours, theirs)]
        if not a or not b:
            changed.append({"case": case, "why": "one run has no result"})
            continue
        pa, pb = probability(a["features"], m), probability(b["features"], m)
        if (pa >= m["tau"] and not veto[0]) != (pb >= m["tau"] and not veto[1]):
            changed.append({"case": case, "amd": round(pa, 3), "nvidia": round(pb, 3), "tau": m["tau"]})
        sa, sb = ({u["unit"]: u["rerank"] for u in x["bundle"]} for x in (a, b))
        moved += [abs(sa[u] - sb[u]) for u in set(sa) & set(sb) if sa[u] is not None and sb[u] is not None]
        order += list(sa) != list(sb)
    return {"questions": len(both), "decisions_changed": changed, "only_one_run": sorted(set(ours) ^ set(theirs)), "ten_sections_differ": order,
            "score_difference_median": round(statistics.median(moved), 4) if moved else None,
            "score_difference_max": round(max(moved), 4) if moved else None}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--baseline", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    from nizam.inference.remote import RemoteEncoder
    from nizam.inference.reranker import RemoteReranker
    RemoteEncoder()
    print("encoder: reproduces the corpus run's vectors")
    RemoteReranker()
    print("reranker: ranks its reference pairs as measured")
    run = a.out / "gate-features-dev-amd.json"
    done = subprocess.run([sys.executable, str(ROOT / "evals/gate_features.py"), "--split", "dev", "--modes", "gpu", "--gpu-precision", "nf4",
                           "--live", "--out", str(run)], cwd=ROOT)
    if done.returncode:
        return done.returncode
    theirs = json.loads(a.baseline.read_text(encoding="utf-8"))
    got = compare(json.loads(run.read_text(encoding="utf-8"))["cases"], theirs["cases"],
                  json.loads((ROOT / "nizam/retrieval/gate_calibration.json").read_text(encoding="utf-8")))
    (a.out / "check.json").write_text(json.dumps(got | {"baseline": a.baseline.name, "baseline_built": theirs.get("built")}, indent=1), encoding="utf-8")
    print(json.dumps(got, indent=1))
    ok = not got["decisions_changed"] and not got["only_one_run"]
    print("PASS: every decision is the NVIDIA one" if ok else f"NOT PASSED. If the laws changed after {theirs.get('built')}, remake the baseline first.")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
