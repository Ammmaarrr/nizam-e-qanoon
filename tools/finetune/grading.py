"""Grade one reply through the production checks (D-207): exactly what a served answer goes through.

    g = grade(packet, request_id, text, finish, reader)     # -> Grade

T0 (JSON, schema, handles, words, quotes located) -> the renderer against the reader (the database in production) ->
T1 -> T4 register -> T4 whole-answer gate. A reply is `verified` only when the gate returns a VerifiedAnswer.
The score orders verified candidates of one prompt: more verified claims and quotes, every qualification kept, then
the shorter reply (docs/05 §5.2: 4-7 claims is the normal answer).
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nizam.generation import t1, t4  # noqa: E402
from nizam.generation.contracts import Draft, GenerationRequest, ProviderCompletion  # noqa: E402
from nizam.generation.draft import propose  # noqa: E402
from nizam.generation.providers.fake import ScriptedProvider  # noqa: E402
from nizam.generation.render import render  # noqa: E402


@dataclass(frozen=True)
class Grade:
    verified: bool
    outcome: str                     # VERIFIED | T0 <code> | ANSWER_INCOMPLETE_AFTER_VERIFICATION
    reason: str = ""
    claims: int = 0
    rendered: int = 0
    quotes: int = 0
    qualifications: int = 0
    chars: int = 0
    rejected: tuple = field(default_factory=tuple)

    @property
    def score(self) -> tuple:
        return (self.rendered + 0.5 * self.quotes + self.qualifications, -self.chars)


def grade(packet, request_id: str, text: str, finish: str, reader) -> Grade:
    req = GenerationRequest(request_id=request_id, task="legal_answer", packet=packet)
    out = propose(req, ScriptedProvider(ProviderCompletion(text=text or "", finish=finish or "stop", model="candidate")))
    if not isinstance(out, Draft):
        return Grade(False, f"T0 {out.code}", out.detail[:300], chars=len(text or ""))
    rendered = t4.register(t1.apply(render(out, packet, reader), packet))
    final = t4.gate(rendered, packet)
    quotes = sum(1 for b in out.blocks for c in b.claims for s in c.support if s.quote)
    quals = sum(1 for b in out.blocks if b.kind == "qualification" for _ in b.claims)
    rej = tuple((c.claim_id, c.reason) for c in rendered.claims if c.status != "rendered")
    ok = isinstance(final, t4.VerifiedAnswer)
    return Grade(ok, "VERIFIED" if ok else final.code, "" if ok else "; ".join(final.reasons)[:300],
                 claims=len(rendered.claims), rendered=sum(c.status == "rendered" for c in rendered.claims),
                 quotes=quotes, qualifications=quals, chars=len(text or ""), rejected=rej)
