"""D-233: the model reads omitted-unit counts, not provision ids; and the training selection measures whether an answer
keeps the law's own terms (tools/finetune/legal_terms.py)."""
from __future__ import annotations

import json
from datetime import date

from nizam.generation.contracts import Draft, GenerationRequest, ProviderCompletion
from nizam.generation.draft import propose
from nizam.generation.packet import EvidencePacket, PacketItem
from nizam.generation.prompt import _model_coverage, compile_prompt
from nizam.generation.providers.fake import ScriptedProvider
from tools.finetune.legal_terms import defined_terms, retention, terms_of

S161 = ("Whoever, being or expecting to be a public servant, accepts or obtains any gratification whatever, other than "
        "legal remuneration, as a motive or reward for doing any official act shall be punished with imprisonment "
        "of either description for a term which may extend to three years, or with fine, or with both.")


def _packet(*extra):
    items = (PacketItem(kind="provision", role="governing", key="k161", label="Pakistan Penal Code, 1860, s. 161",
                        text=S161, unit_id="u", version_ids=("v",), node_ids=("k161",)),) + extra
    return EvidencePacket(question="What is the punishment for taking a bribe?", as_of=date(2026, 12, 1),
                          territory=None, jurisdictions=("fed",), items=items,
                          coverage={"omitted": [{"provision": "5d63-uuid", "role": "governing", "reason": "budget",
                                                 "chars": 30515},
                                                {"provision": "f757-uuid", "role": "definition",
                                                 "reason": "inside ceeca796"},
                                                {"provision": "4ecf-uuid", "role": "reference", "reason": "budget"}],
                                    "continued_definitions": [{"provision": "dd2b-uuid", "siblings": 1}],
                                    "assembly_ms": 812.5, "budget_chars": 50000})


def _draft(p, claim_text, quote):
    reply = {"blocks": [{"block_id": "B1", "kind": "rule", "claims": [
        {"claim_id": "C1", "support": [{"handle": "E1", "role": "primary", "quote": quote}], "text": claim_text,
         "epistemic": "source_stated", "risk_tags": ["liberty"]}]}]}
    out = propose(GenerationRequest(request_id="r", task="legal_answer", packet=p),
                  ScriptedProvider(ProviderCompletion(text=json.dumps(reply), finish="stop", model="x")))
    assert isinstance(out, Draft), out
    return out


def test_findings_give_counts_by_role_and_reason_never_provision_ids():
    cov = _model_coverage(_packet().coverage)
    assert cov["omitted"] == {"definition: inside": 1, "governing: budget": 1, "reference: budget": 1}
    assert cov["continued_definitions"] == 1 and "assembly_ms" not in cov
    user = compile_prompt(GenerationRequest(request_id="r", task="legal_answer", packet=_packet())).messages[1]["content"]
    assert "5d63-uuid" not in user and "dd2b-uuid" not in user and '"governing: budget": 1' in user


def test_a_definitions_terms_are_read_from_its_opening_words():
    assert defined_terms('(f) "public servant" means a person holding office') == ("public servant",)
    assert defined_terms('(16) “Government” or “the Government” shall include both') == ("Government", "the Government")
    assert defined_terms("Nothing in this section applies to a minor.") == ()


def test_retention_counts_the_laws_terms_a_claim_keeps_from_its_quote():
    p = _packet()
    kept = _draft(p, "A public servant who accepts gratification (a bribe) faces imprisonment of up to three years.",
                  "being or expecting to be a public servant, accepts or obtains any gratification")
    assert retention(kept, p) == (2, 2)
    lost = _draft(p, "An official who takes a bribe can be jailed for up to three years.",
                  "being or expecting to be a public servant, accepts or obtains any gratification")
    assert retention(lost, p) == (0, 2)
    # an inflected form keeps the term: "imprisoned" for "imprisonment"
    inflected = _draft(p, "Such a person may be imprisoned for up to three years.",
                       "shall be punished with imprisonment of either description")
    assert retention(inflected, p) == (1, 1)


def test_the_quota_drops_only_examples_that_are_easy_on_both_counts():
    from tools.finetune.select_examples import apply_quota
    sft = ([dict(qid=f"e{i}", base_failed=False) for i in range(8)]          # easy tier, base never failed
           + [dict(qid="f1", base_failed=True), dict(qid="h1", base_failed=False)])
    tiers = {"h1": "hard"}
    rows, rep = apply_quota(sft, tiers, failed_share=0.25, hard_share=0.35)
    kept = {r["qid"] for r in rows}
    assert {"f1", "h1"} <= kept                       # a failed or hard example is never dropped
    # only h1 is medium/hard: 1/n >= 0.35 needs n <= 2, so all 8 easy-on-both-counts examples go
    assert rep["dropped_easy"] == 8 and kept == {"f1", "h1"} and rep["met"]
    # with nothing easy left to drop, the shortfall is reported, never padded
    rows, rep = apply_quota([dict(qid="e", base_failed=False)], {}, 0.4, 0.35)
    assert len(rows) == 0 or not rep["met"]


def test_a_definition_brings_its_own_term_and_generic_words_do_not_count():
    d1 = PacketItem(kind="provision", role="definition", key="d1", label="X Act, s. 2(a)",
                    text='(a) "occupier" means the person who has control', unit_id="u2", version_ids=("v",),
                    node_ids=("d1",))
    d2 = PacketItem(kind="provision", role="definition", key="d2", label="X Act, s. 2(b)",
                    text='(b) "person" includes a company', unit_id="u3", version_ids=("v",), node_ids=("d2",))
    vocab = terms_of(_packet(d1, d2))
    assert "occupier" in vocab and "person" not in vocab and "public servant" in vocab
