"""T2 (docs/05 §7; D-196): does what a claim cites support it? A multilingual NLI model, a FILTER and never proof.

    rendered = t2.apply(rendered, packet, nli=OnnxNLI(), calibration=t2.calibration())

For each claim that passed the renderer and T1: every cited item's text is cut into windows that fit the model with
the claim (line boundaries first, overlapping, so a clause is never read without its sentence), and each window is
scored as premise against the claim as hypothesis. The claim passes iff some window entails it at or above the
calibrated threshold. Otherwise it is rejected: `T2_CONTRADICTED` when a window contradicts it at or above the
contradiction threshold, else `T2_NOT_SUPPORTED`. The best scores are kept in the verdict (INV-3).

No calibration, no pass: without a calibration for the loaded model (model@revision@precision), every claim is
rejected `T2_UNCALIBRATED`, as an uncalibrated retrieval gate passes nothing (INV-2). coverage_limit claims carry no
support and are not scored. Whether the claims together answer the question is T4's (G2c).
"""
from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path

from nizam.generation.packet import EvidencePacket
from nizam.generation.render import RenderedDraft

CALIBRATION = Path(__file__).with_name("t2_calibration.json")
OVERLAP_LINES = 1


def calibration(path: Path | None = None) -> dict:
    p = Path(path or CALIBRATION)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"models": {}}


def windows(text: str, budget: int, count) -> list[str]:
    """text in windows of at most `budget` tokens (count: str -> tokens), cut at line ends, then sentence ends, then
    words; consecutive windows share OVERLAP_LINES line(s)"""
    units: list[str] = []
    for line in (text or "").split("\n"):
        if not line.strip():
            continue
        if count(line) <= budget:
            units.append(line)
            continue
        for sent in re.split(r"(?<=[.;:])\s+", line):
            if count(sent) <= budget:
                units.append(sent)
            else:
                words, cur = sent.split(), []
                for w in words:
                    if cur and count(" ".join(cur + [w])) > budget:
                        units.append(" ".join(cur))
                        cur = []
                    cur.append(w)
                if cur:
                    units.append(" ".join(cur))
    out, cur = [], []
    for u in units:
        if cur and count("\n".join(cur + [u])) > budget:
            out.append("\n".join(cur))
            cur = cur[-OVERLAP_LINES:] if OVERLAP_LINES else []
            if cur and count("\n".join(cur + [u])) > budget:
                cur = []
        cur.append(u)
    if cur:
        out.append("\n".join(cur))
    return out


def apply(rendered: RenderedDraft, packet: EvidencePacket, nli, calibration: dict | None = None) -> RenderedDraft:
    cal = (calibration if calibration is not None else globals()["calibration"]()).get("models", {}).get(nli.info.key)
    claims, verdicts = [], list(rendered.verdicts)
    jobs, spans = [], {}
    for c in rendered.claims:
        if c.status != "rendered" or not c.citations or cal is None:
            continue
        budget = max(64, nli.info.max_tokens - nli.tokens(c.text) - 8)
        start = len(jobs)
        for h in c.citations:
            for w in windows(packet.item(h).text, budget, nli.tokens):
                jobs.append((w, c.text))
        spans[c.claim_id] = (start, len(jobs))
    probs = nli.probabilities(jobs) if jobs else []
    for c in rendered.claims:
        if c.status != "rendered" or not c.citations:
            claims.append(c)
            continue
        if cal is None:
            why = f"T2_UNCALIBRATED: no calibration for {nli.info.key}"
            verdicts.append((c.claim_id, "T2", "reject", why))
            claims.append(replace(c, status="rejected", reason=why, quotes=()))
            continue
        a, z = spans[c.claim_id]
        got = probs[a:z]
        ent = max((p[0] for p in got), default=0.0)
        con = max((p[2] for p in got), default=0.0)
        if ent >= cal["tau_entail"]:
            verdicts.append((c.claim_id, "T2", "pass", f"entail {ent:.3f} over {z - a} window(s)"))
            claims.append(c)
            continue
        code = "T2_CONTRADICTED" if con >= cal["tau_contradiction"] else "T2_NOT_SUPPORTED"
        why = f"{code}: entail {ent:.3f} < {cal['tau_entail']}, contradiction {con:.3f}"
        verdicts.append((c.claim_id, "T2", "reject", why))
        claims.append(replace(c, status="rejected", reason=why, quotes=()))
    return replace(rendered, claims=tuple(claims), verdicts=tuple(verdicts))
