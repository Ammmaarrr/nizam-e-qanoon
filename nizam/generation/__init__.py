"""L4, generation and grounding (docs/05). G0 as built (D-190): the trust path's first boundary.

    packet = from_grounding(retrieve(question, filters), extra_items=precedent_items)   # sealed evidence (L3 + L5)
    request = GenerationRequest(request_id, "legal_answer", packet, language="en")
    result = propose(request, provider)                         # Draft | GenerationFailure

What G0 guarantees, structurally:
  * Abstention never enters L4: a packet is built from a passing GroundingContext only (INV-2).
  * The model reads evidence as data, addressed by request-local handles E1..En; it holds no tools (docs/05 §4.1).
  * Its reply crosses into the system only as a Draft that passed T0: strict JSON, the request's own handles, bounded
    sizes, and no citation-shaped string, URL, markup, date, quotation or authority word in any text (INV-1). There is
    no repair: a reply that fails is a typed GenerationFailure (docs/05 §7 T0).

Not in G0 (docs/05 §13): the database renderer, T1-T4, persistence, the hosted or self-hosted provider adapters.
"""
