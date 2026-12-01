"""The within-law pass (D-238): after the reranker has named the leading laws, search INSIDE them for units the global
slate never held.

Why: on dev, a third of the GPU gate's wrong answers had the right law at the top and the wrong section of it
(evals/results/wrong-law-dev-gpu-2026-12-01.json: Transfer of Property Act ss.111 and 118, Negotiable Instruments Act
s.31; Elections Act s.139 at rank 15). Across 10,808 laws the global dense window fills with near-misses from other
laws; inside one law the right section has only that law's sections to beat.

What it does, for the first LAWS distinct laws among the reranked bundle (docs/04 §5's generators, scoped to a law):
  1. dense: the question's vector (the one the slate was searched with, LexicalResult.qvec) against every chunk of
     the law, exactly (Session.law_dense_hits);
  2. headings: the question's lexical words -- its lay glosses included (D-189) -- against the law's own printed
     headings and marginal notes (Session.law_heading_hits);
  3. each collapsed to legal units (docs/04 §5), fused by RRF (k = 60), units already in the slate dropped;
  4. THE INV-5 GATE: every unit passes operative_units at the request's date and territory, as all candidates do;
  5. the first PER_LAW units of each law are returned, to be scored by the same reranker as the slate.

It never removes or reorders a slate unit; it adds at most LAWS x PER_LAW units, each marked by generator
('within_law', with its dense and heading ranks) so the trace shows where it came from (INV-3). A question the
citation fast path answered is left alone: the cited unit is the user's own identifier (docs/04 §2.2).
"""
from __future__ import annotations

import collections
import re
import time

from nizam.retrieval.lexical import RRF_K, LexicalResult, UnitCandidate, _collapse
from nizam.storage import unit_search

# (laws, units per law) a reranker device reads beyond its slate; None = off. The plan under test is fixed before any score
# (evals/results/within-law-rule-2026-12-01.json). The CPU reranker reads 10 units within a 1 s budget (D-101), so
# eight more would nearly double its time: it stays off there until measured.
CANDIDATE_PLAN = (2, 4)
# served: off on both devices until the rule's measurement adopts it and the gate is refitted with it -- the gate's
# calibration was fitted on slates without these units, so serving them first would gate scores it never saw
WITHIN_LAW = {"gpu": None, "cpu": None}
LOOK = 10            # the leading laws are read from the reranked bundle (gate.BUNDLE)
DENSE_UNITS = 30     # provisions read per pass from each signal
HEADING_UNITS = 30


def leading_laws(r: LexicalResult, n: int) -> list[str]:
    out: list[str] = []
    for c in r.candidates[:LOOK]:
        if c.rerank_score is not None and c.instrument_id not in out:
            out.append(c.instrument_id)
        if len(out) == n:
            break
    return out


def law_candidates(r: LexicalResult, laws: int, per_law: int, connect_fn=None) -> tuple[list[UnitCandidate], dict]:
    """units of the leading laws the slate does not hold, best first within each law, operative as at the date"""
    t = time.perf_counter()
    trace: dict = {"laws": [], "added": []}
    if any(c.via_citation for c in r.candidates):
        trace["skipped"] = "citation"
        return [], trace
    lead = leading_laws(r, laws)
    trace["laws"] = lead
    if not lead:
        return [], trace
    have = {c.unit_id for c in r.candidates}
    kwargs = {"connect_fn": connect_fn} if connect_fn else {}
    out: list[UnitCandidate] = []
    with unit_search.session(r.filters, **kwargs) as s:
        gen = s.generation(r.trace.get("dense_generation")) if r.trace.get("dense_generation") else None
        for inst in lead:
            ranks: dict = collections.defaultdict(dict)
            units: dict = {}
            lists = []
            if gen is not None and r.qvec is not None:
                lists.append(("dense", _collapse(s, s.law_dense_hits(r.qvec, gen, [inst], DENSE_UNITS))))
            words = re.findall(r"[A-Za-z0-9]+", r.spec.lexical or "")
            lists.append(("heading", _collapse(s, s.law_heading_hits(words, [inst], HEADING_UNITS))))
            fused: dict = collections.defaultdict(float)
            for name, lst in lists:
                for i, (u, _sc) in enumerate(lst, 1):
                    fused[u.unit_id] += 1.0 / (RRF_K + i)
                    ranks[u.unit_id][f"within_{name}"] = i
                    units[u.unit_id] = u
            order = [uid for uid in sorted(fused, key=lambda x: (-fused[x], x)) if uid not in have]
            picked = 0
            for i in range(0, len(order), 20):
                chunk = [units[uid] for uid in order[i:i + 20]]
                live = s.operative_units(chunk)
                for u in chunk:
                    if u.unit_id in live and picked < per_law:
                        picked += 1
                        out.append(UnitCandidate(u.unit_id, live[u.unit_id], u.instrument_id,
                                                 round(fused[u.unit_id], 6), 0,
                                                 dict(ranks[u.unit_id], within_law=picked)))
                if picked >= per_law:
                    break
    trace["added"] = [c.unit_id for c in out]
    trace["ms"] = round((time.perf_counter() - t) * 1000)
    return out, trace
