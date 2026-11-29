"""G2b with the real NLI model (D-196): skipped where the bundle or its calibration is not installed. A faithful
paraphrase of s.161 passes; the same claim with 'not' inserted is contradicted; an unrelated claim is unsupported."""
from __future__ import annotations

import json

import pytest

from nizam.generation import t1, t2
from nizam.generation.draft import propose
from nizam.generation.providers.fake import ScriptedProvider
from nizam.generation.render import render

from test_generation_g0 import _packet, _reply, _req
from test_generation_g1_render import FakeReader


@pytest.fixture(scope="module")
def nli():
    try:
        from nizam.inference.nli import OnnxNLI
        m = OnnxNLI()
    except Exception as exc:                                    # noqa: BLE001
        pytest.skip(f"NLI bundle not installed: {type(exc).__name__}")
    if m.info.key not in t2.calibration().get("models", {}):
        pytest.skip(f"no T2 calibration for {m.info.key}")
    return m


def test_the_real_model_passes_support_and_rejects_contradiction_and_the_unrelated(nli):
    d = _reply()
    claims = {(0, 0): "A public servant who accepts a gratification other than legal remuneration for an official "
                      "act shall be punished.",
              (1, 0): "A public servant who accepts a gratification for an official act shall not be punished.",
              (2, 0): "The offence can only be tried after the written sanction of the provincial government."}
    for (bi, ci), text in claims.items():
        d["blocks"][bi]["claims"][ci]["text"] = text
        d["blocks"][bi]["claims"][ci]["support"] = [{"handle": "E1", "role": "primary",
                                                     "quote": _packet().item("E1").text}]      # D-202: quote first
    d["blocks"][2]["kind"] = "qualification"                      # its claim cites a provision now
    draft = propose(_req(), ScriptedProvider(json.dumps(d)))
    r = t2.apply(t1.apply(render(draft, _packet(), FakeReader()), _packet()), _packet(), nli)
    by = {c.claim_id: c for c in r.claims}
    assert by["C1"].status == "rendered", by["C1"].reason
    assert by["C2"].status == "rejected" and by["C2"].reason.startswith("T2_CONTRADICTED"), by["C2"].reason
    assert by["C3"].status == "rejected", by["C3"].reason
