"""The Judge's own judgment, and what a higher court would do with it (D-429).

The player on the Bench pronounces the verdict and picks the points it rests on. The judgment is then read against the
record of that hearing, weighed by the same rules as every other (trial_judgment.weigh): the High Court reads the evidence,
leaves out what the law shuts out and what was never put to the accused, and says whether the result can stand. Every law
named is rendered from its record (INV-1); nothing here is written by a model.
"""
from __future__ import annotations

from .models import AppealReview, JudgmentAuthority, JudgmentFinding, TrialJudgment, TrialState
from .trial_judgment import CIRCUMSTANCE_OF, COMPENSATION, EXCLUDED, SentencingLaw, thresholds, weigh, witnesses_examined, worth

OUTCOME = {"ACQUIT": "acquitted", "LIFE": "life", "DEATH": "death"}
HEADLINE = {"acquitted": "Not guilty: acquitted", "life": "Guilty: imprisonment for life", "death": "Guilty: sentenced to death"}

COUNT = ("One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine")   # said aloud, so in words


def barred_facts(state: TrialState) -> set[str]:
    """Facts against the accused that were never put to him under s.342: they may not be used against him."""
    return {fact for key, facts in CIRCUMSTANCE_OF.items() if key not in state.circumstances_put for fact in facts}


def pronounce(state: TrialState, accounts: dict, law: SentencingLaw, verdict: str, grounds: list[str], reasons: str) -> TrialJudgment:
    """The judgment as the player gives it: the points chosen, the player's own reasons as written, and the order in law."""
    if verdict not in OUTCOME:
        raise ValueError("a judgment acquits, or convicts and passes a sentence")
    facts = {fact.id: (entry.witness_id, fact) for entry in state.testimony for fact in [accounts[entry.witness_id].facts.get(entry.fact_id)] if fact}
    chosen = [facts[key] for key in dict.fromkeys(grounds) if key in facts]
    if not chosen:
        raise ValueError("a judgment states the points it rests on: choose at least one")
    cite, outcome = law.cite, OUTCOME[verdict]
    called = {member.id: member.called_as for member in state.cast}
    findings = []
    for witness_id, fact in chosen:
        points, text = worth(fact)
        excluded = fact.kind in EXCLUDED
        findings.append(JudgmentFinding(text=fact.text if excluded else text, points=points, witness=called.get(witness_id, "PW-1"),
                                        effect="excluded" if excluded else "defence" if points > 0 else "prosecution" if points < 0 else "neutral"))
    paragraphs = ["The accused, Ahmed Khan, is charged with the qatl-i-amd of Bilal Hussain at his office in Lahore on the evening of 14 January 2026. "
                  f"The burden of proof lies on the prosecution throughout ({cite('SC-RAJA-KHURRAM-2020')}). {witnesses_examined(state)}".strip(),
                  "The Court rests its judgment on these points: " + " ".join(item.text for item in findings)]
    if reasons:
        paragraphs.append(reasons)
    authorities = ["SC-RAJA-KHURRAM-2020", "CRPC-367", "CRPC-265H"]
    if outcome == "acquitted":
        order = (f"The Court finds the accused not guilty and records his acquittal under {cite('CRPC-265H', '(1)')}. He shall be released forthwith if not "
                 "required in any other case.")
    else:
        sentence = "imprisonment for life" if outcome == "life" else "death"
        order = (f"The Court finds the accused guilty under {cite('CRPC-265H', '(2)')}. He is convicted under {cite('PPC-302', '(b)')} and sentenced to {sentence} "
                 f"as ta'zir. He shall pay {COMPENSATION} as compensation to the legal heirs of the deceased under {cite('CRPC-544A')}. ")
        order += (f"The period he has spent in custody shall count towards his sentence under {cite('CRPC-382B')}." if outcome == "life" else
                  f"Under {cite('CRPC-374')}, the proceedings shall be submitted to the High Court, and the sentence shall not be executed unless it is confirmed.")
        authorities += ["PPC-302", "CRPC-544A", "CRPC-382B" if outcome == "life" else "CRPC-374"]
    limits = thresholds(state.difficulty, state.length, state.role)
    return TrialJudgment(outcome=outcome, headline=HEADLINE[outcome], order=order, paragraphs=paragraphs, findings=findings,
                         doubt=weigh(state, accounts, barred=barred_facts(state)).doubt, acquit_at=limits["acquit"], life_at=limits["life"],
                         authorities=[JudgmentAuthority(**law.describe(key)) for key in authorities])


def review(state: TrialState, accounts: dict, law: SentencingLaw, judgment: TrialJudgment, grounds: list[str]) -> AppealReview:
    """The record read again. Two views may be open on a middling record, and then the trial court's stands."""
    cite, limits = law.cite, thresholds(state.difficulty, state.length, state.role)
    barred = barred_facts(state)
    weighed = weigh(state, accounts, barred=barred)
    # Close to the line two views are open, and an appeal does not turn on which one the trial Judge took.
    doubt, margin = weighed.doubt, max(1, round(limits["acquit"] * .15))
    convicted, authorities = judgment.outcome != "acquitted", ["CRPC-423"]
    paragraphs: list[str] = []
    strongest = [item.text for item in sorted((item for item in weighed.findings if item.effect == "defence" and item.source == "testimony"), key=lambda item: -abs(item.points))[:3]]
    against = [item.text for item in sorted((item for item in weighed.findings if item.effect == "prosecution"), key=lambda item: item.points)[:3]]

    paragraphs.append(f"The convict appeals under {cite('CRPC-410')}." if convicted else f"The State appeals against the acquittal under {cite('CRPC-417')}.")
    authorities.append("CRPC-410" if convicted else "CRPC-417")
    excluded_used = [item for item in judgment.findings if item.effect == "excluded"]
    if excluded_used:
        paragraphs.append(f"The judgment rests in part on evidence the law does not admit ({cite('QSO-71')}). " + " ".join(item.text for item in excluded_used) + " That part is left out.")
        authorities.append("QSO-71")
    unput = [key for key in ("motive", "cdr", "cctv", "recovery", "identification") if key not in state.circumstances_put]
    used_unput = [item for item in grounds if item in barred]
    if convicted and used_unput:
        paragraphs.append(f"The judgment uses against the accused what was never put to him under {cite('CRPC-342')}. He had no chance to explain it, so it cannot be used.")
        authorities.append("CRPC-342")
    wrong = [entry for entry in state.objection_record if entry.by == "judge" and entry.correct is False]
    if wrong:
        paragraphs.append(f"{COUNT[len(wrong) - 1] if len(wrong) <= len(COUNT) else 'Ten or more'} of the trial Judge's rulings on questions did not follow the Evidence Order.")

    if convicted and len(unput) >= 4:
        outcome, headline = "remanded", "Sent back"
        paragraphs.append(f"The examination of the accused was so bare that the trial cannot stand. The case goes back to be taken up again from that stage under {cite('CRPC-423')}.")
    elif convicted and doubt >= limits["acquit"] + margin:
        outcome, headline = "set_aside", "Conviction set aside"
        paragraphs.append("The record leaves a reasonable doubt that the judgment does not answer. " + " ".join(strongest) + f" The benefit of that doubt is the accused's as of right ({cite('SC-ASIA-BIBI-2019')}). He is acquitted.")
        authorities.append("SC-ASIA-BIBI-2019")
    elif judgment.outcome == "death" and doubt >= limits["life"]:
        outcome, headline = "altered", "Conviction upheld, sentence reduced to imprisonment for life"
        paragraphs.append("The conviction stands, but the record is not free from doubt, and that weighs in the sentence. " + " ".join(strongest[:2])
                          + f" The sentence of death is not confirmed under {cite('CRPC-374')}; imprisonment for life takes its place.")
        authorities.append("CRPC-374")
    elif not convicted and doubt < limits["life"] - margin:
        outcome, headline = "set_aside", "Acquittal set aside"
        paragraphs.append("The judgment gives the accused the benefit of a doubt that the record does not show. " + (" ".join(against) or "No link in the State's case was shaken in evidence."))
    else:
        outcome, headline = "upheld", "Judgment upheld"
        paragraphs.append("The result was open to the trial Judge on this record. " + (" ".join(strongest[:2]) if not convicted else " ".join(against[:2]) or "The circumstances, taken together, support the conviction.")
                          + (" The appeal is dismissed." if convicted else " The acquittal stands."))
    if not judgment.paragraphs[2:]:
        paragraphs.append(f"The Judge set out the points but not the reasons for choosing between them; {cite('CRPC-367')} asks for the reasons too.")
        authorities.append("CRPC-367")
    return AppealReview(outcome=outcome, headline=headline, paragraphs=paragraphs, authorities=list(dict.fromkeys(authorities)))
