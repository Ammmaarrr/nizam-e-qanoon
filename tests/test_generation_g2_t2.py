"""G2b, T2 (docs/05 §7; D-196): a claim passes only if a window of what it cites entails it at or above the calibrated
threshold. No calibration for the loaded model, no pass. Pure tests with a fake NLI model."""
from __future__ import annotations

import json

import pytest

from nizam.generation import t1, t2
from nizam.generation.draft import propose
from nizam.generation.providers.fake import ScriptedProvider
from nizam.generation.render import render

from test_generation_g0 import _packet, _reply, _req
from test_generation_g1_render import FakeReader


class Info:
    key = "fake-nli@rev@int8"
    max_tokens = 200                                 # s.161 fits one window; windows() has its own test


class FakeNLI:
    """entails a hypothesis whose words all appear in the window; contradicts one that adds 'not'"""
    info = Info()

    def __init__(self):
        self.seen = []

    def tokens(self, text):
        return len(text.split())

    def probabilities(self, pairs):
        self.seen += pairs
        out = []
        for prem, hyp in pairs:
            pw = {w.strip(".,;:").lower() for w in prem.split()}
            hw = [w.strip(".,;:").lower() for w in hyp.split()]
            if "not" in hw and "not" not in pw:
                out.append((0.02, 0.08, 0.90))
            elif all(w in pw or w in ("the", "a", "provision", "allows") for w in hw):
                out.append((0.97, 0.02, 0.01))
            else:
                out.append((0.10, 0.85, 0.05))
        return out


CAL = {"models": {"fake-nli@rev@int8": {"tau_entail": 0.9, "tau_contradiction": 0.5}}}


def _rendered(texts):
    from test_generation_g0 import quote_whole_items
    d = quote_whole_items(_reply())               # T2 is under test here, not quoting: quote the whole items
    for (bi, ci), text in texts.items():
        d["blocks"][bi]["claims"][ci]["text"] = text
    draft = propose(_req(), ScriptedProvider(json.dumps(d)))
    return t1.apply(render(draft, _packet(), FakeReader()), _packet())


def test_windows_fit_the_budget_cut_at_lines_and_overlap():
    count = lambda s: len(s.split())                                   # noqa: E731
    text = "\n".join(f"line {i} " + "word " * 6 for i in range(10))
    ws = t2.windows(text, 20, count)
    assert all(count(w) <= 20 for w in ws) and len(ws) > 1
    assert ws[0].split("\n")[-1] == ws[1].split("\n")[0]                # one line of overlap
    long = "x " * 90
    assert all(count(w) <= 20 for w in t2.windows(long, 20, count))      # a line longer than the budget is split


def test_a_supported_claim_passes_an_unsupported_or_contradicted_one_is_rejected():
    r = _rendered({(0, 0): "whoever accepts any gratification shall be punished",
                   (1, 0): "whoever accepts any gratification shall not be punished",
                   (2, 0): "the offence needs a written complaint from the minister"})
    out = t2.apply(r, _packet(), FakeNLI(), CAL)
    by = {c.claim_id: c for c in out.claims}
    assert by["C1"].status == "rendered"
    assert by["C2"].status == "rejected" and by["C2"].reason.startswith("T2_CONTRADICTED")
    assert by["C3"].status == "rejected" and by["C3"].reason.startswith("T2_NOT_SUPPORTED")
    t2v = [v for v in out.verdicts if v[1] == "T2"]
    assert [(v[0], v[2]) for v in t2v] == [("C1", "pass"), ("C2", "reject"), ("C3", "reject")]
    assert "entail 0.970" in t2v[0][3]                                  # the score is kept (INV-3)


def test_no_calibration_for_the_loaded_model_passes_nothing():
    r = _rendered({(0, 0): "whoever accepts any gratification shall be punished"})
    reached = [c.claim_id for c in r.claims if c.status == "rendered"]
    out = t2.apply(r, _packet(), FakeNLI(), {"models": {"another@rev@int8": {"tau_entail": 0.1,
                                                                             "tau_contradiction": 0.5}}})
    assert reached and all(c.status == "rejected" and c.reason.startswith("T2_UNCALIBRATED")
                           for c in out.claims if c.claim_id in reached)


def test_a_claim_already_rejected_is_not_scored_again():
    r = _rendered({(1, 0): "the provision allows imprisonment for up to seven years"})   # T1 rejects 7 years
    nli = FakeNLI()
    out = t2.apply(r, _packet(), nli, CAL)
    c2 = {c.claim_id: c for c in out.claims}["C2"]
    assert c2.reason.startswith("T1_QUANTITY") and not any("seven" in h for _, h in nli.seen)
