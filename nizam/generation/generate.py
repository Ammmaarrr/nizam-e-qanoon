"""IGenerate (docs/05 §3.1, §4; D-197): one request through every tier, recorded.

    out = generate(request, provider, retrieval=retrieval_of(context))
    out -> VerifiedAnswer | AnswerIncomplete | GenerationFailure

propose (T0) -> render (citations from records, exact quotes) -> T1 -> T2 (NLI) -> T4 register -> T4 whole-answer
gate. Every outcome of a non-anonymous request is recorded with every verdict (INV-3); an anonymous request is never
recorded. Abstention never enters: the request's packet was built from a passing GroundingContext (INV-2).
"""
from __future__ import annotations

from nizam.generation import t1, t2, t4
from nizam.generation.contracts import Draft, GenerationRequest, LLMProvider
from nizam.generation.draft import propose
from nizam.generation.render import DatabaseReader, render


def generate(req: GenerationRequest, provider: LLMProvider, retrieval: dict, reader=None, nli=None,
             t2_calibration: dict | None = None, record: bool = True, connect_fn=None):
    draft = propose(req, provider)
    rendered = None
    out = draft
    if isinstance(draft, Draft):
        if nli is None:
            from nizam.inference.nli import nli as _nli
            nli = _nli()
        rendered = t1.apply(render(draft, req.packet, reader or DatabaseReader(connect_fn)), req.packet)
        rendered = t4.register(t2.apply(rendered, req.packet, nli, t2_calibration))
        out = t4.gate(rendered, req.packet)
    if record and not req.anonymous:
        from nizam.generation.record import PIPELINE, build
        from nizam.storage.generation_record import write_run
        pipeline = dict(PIPELINE, t2=getattr(getattr(nli, "info", None), "key", None), t4="nizam.t4/1",
                        answer="verified" if isinstance(out, t4.VerifiedAnswer) else getattr(out, "code", None))
        rec = build(req, draft, rendered, retrieval, pipeline=pipeline)       # sealed with the pipeline it ran
        write_run(rec, **({"connect_fn": connect_fn} if connect_fn else {}))
    return out
