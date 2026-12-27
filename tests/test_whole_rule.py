"""D-425: a claim can be true and still leave out who a right belongs to, the days it gives, or what follows"""
from types import SimpleNamespace as NS

import pytest

from nizam.generation import whole_rule as W

KINDS = ("short_answer", "rule")
S14 = ("14. Delivery of vacant possession.\n"
       "  (1) Notwithstanding anything contained in this Ordinance, the landlord of a building who is a widow, or a minor whose "
       "both parents are dead or a salaried employee due to retire within the next six months or has retired or a person who has "
       "attained the age of sixty years, may, by notice in writing, inform the tenant that he or she needs the building for "
       "personal use and require him to deliver vacant possession within such time as may be specified in the notice, not being "
       "earlier than two months from the receipt thereof.\n"
       "  (3) Where the tenant has failed to deliver the possession of the building under sub-section (1), the Controller shall, on "
       "application by the landlord in this behalf, order eviction of the tenant.")
S19 = ("19. Procedure.\n  (1) Where an application has been made to the Controller, he shall issue a notice to the respondent to "
       "file written reply, if any, within such period not exceeding fifteen days of the receipt of the notice.")


def made(law: str, claim: str, quote: str, question: str = ""):
    a = law.index(quote)
    c = NS(claim_id="C1", text=claim, citations=("E1",), quotes=(NS(handle="E1", text=quote, start=a, end=a + len(quote)),))
    answer = NS(blocks=(NS(kind="rule", claims=(c,)),))
    return answer, NS(question=question, item=lambda _h: NS(kind="provision", text=law))


def test_a_right_given_to_some_is_not_told_as_everyones():
    a, p = made(S14, "A landlord who needs the building for personal use may give written notice.", "by notice in writing")
    h, words = W.holders(a, p, KINDS)["C1"]
    assert h == "E1" and words.startswith("the landlord of a building who is a widow") and words.endswith("sixty years")


def test_a_claim_that_says_who_is_left_alone():
    a, p = made(S14, "A landlord who is a widow, an orphaned minor whose parents are dead, a salaried employee who has retired or is "
                "due to retire within six months, or a person who has attained sixty years, may give written notice.",
                "by notice in writing")
    assert W.holders(a, p, KINDS) == {}


def test_an_excluded_person_is_told():
    law = ("37. Appeal. (1) An employee, other than the employee mentioned in section 2(h)(i), aggrieved by a final order may, "
           "within thirty days, prefer an appeal.")
    a, p = made(law, "An employee aggrieved by a final order may appeal within thirty days.", "prefer an appeal")
    assert W.holders(a, p, KINDS)["C1"][1] == "An employee, other than the employee mentioned in section 2(h)(i)"
    a, p = made(law, "An employee, except one the Act names, may appeal within thirty days.", "prefer an appeal")
    assert W.holders(a, p, KINDS) == {}


def test_the_days_to_reply_are_told_unless_said_of_that_section():
    a, p = made(S19, "The Controller must issue a notice to file a written reply.", "issue a notice to the respondent")
    assert "fifteen days" in W.times(a, p, KINDS, {"E1": "The Controller must send you a notice."})[0][1]
    assert W.times(a, p, KINDS, {"E1": "You get at most 15 days to reply."}) == []
    # fifteen days to pay the rent, told of another section, is not fifteen days to reply
    assert W.times(a, p, KINDS, {"E2": "rent unpaid for fifteen days"})


@pytest.mark.parametrize("law", [
    "2. (j) \"Journalist\" means any person who shall have worked within three years before the date.",
    "9. Whoever does so shall be punished with imprisonment for a term not exceeding six months.",
    "(b) that within two years after C's death he contested A's claim to the right."])
def test_definitions_punishments_and_illustrations_are_no_time_limit(law):
    a, p = made(law, "A rule.", law[5:30])
    assert W.times(a, p, KINDS, {}) == []


def test_what_follows_if_the_person_does_not_comply():
    a, p = made(S14, "A landlord may give written notice.", "by notice in writing")
    assert W.after(a, p, KINDS)[0][1].startswith("(3) Where the tenant has failed")
    a, p = made(S14, "The Controller orders eviction.", "order eviction of the tenant")
    assert W.after(a, p, KINDS) == []
