"""D-448 (31 Dec 2026): two faithful replies the checks refused live, and the neighbours that must still be refused."""
from __future__ import annotations

import pytest

from nizam.generation import t1

BANK = ("Provided that no such officer shall search, or cause search to be made, for anything which is in the custody of a bank "
        "or banker as defined in the Bankers' Books Evidence Act, 1891 (XVIII of 1891), and relates to the bank account of any "
        "person except,__\n(a) for the purpose of investigating an offence under sections 403, 406, 408 and 409 of the Pakistan "
        "Penal Code, with the prior permission in writing of a Sessions Judge; and\n(b) in other cases, with the prior permission "
        "in writing of the High Court.")
BANK_QUOTE = BANK.split(" except,__")[0]
WARD = ("A guardian of the person appointed or declared by the Court, unless he is the Collector or is a guardian appointed by "
        "will or other instrument, shall not, without the leave of the Court by which he was appointed or declared, remove the "
        "ward from the limits of its jurisdiction except for such purposes as may be prescribed.")
WIDOW = ("3. (1) When a Hindu dies intestate leaving separate property, his widow shall, subject to the provisions of "
         "sub-section (3), be entitled to the same share as a son.\n"
         "(2) When he had an interest in joint family property, his widow shall have the same interest.\n"
         "(3) Any interest devolving on a Hindu widow under this section shall be the limited interest known as a Hindu woman's estate.")
SHARE = "his widow shall, subject to the provisions of sub-section (3), be entitled to the same share as a son"


@pytest.mark.parametrize("claim,kept", [
    ("A police officer may not search for bank records without prior written permission from a Sessions Judge or the High Court.", True),
    ("A police officer may not search for bank records.", False),
    ("A police officer may not search for bank records without telling the account holder first.", False),
    ("A police officer may search for bank records with a warrant.", False),
])
def test_a_ban_without_the_permission_the_exception_names_keeps_the_exception(claim, kept):
    assert (t1.dropped_condition(claim, [BANK_QUOTE], [BANK]) is None) is kept


def test_who_the_rule_leaves_out_is_not_kept_by_another_without():
    claim = "A guardian shall not remove the ward from the Court's jurisdiction without the Court's leave, except for prescribed purposes."
    quote = "shall not, without the leave of the Court by which he was appointed or declared, remove the ward"
    assert t1.dropped_condition(claim, [quote], [WARD]) == "unless"


@pytest.mark.parametrize("others,told", [
    ([("The interest is a limited one.", ["shall be the limited interest known as a Hindu woman's estate"])], True),
    ([("She gets the same interest.", ["his widow shall have the same interest"])], False),
    ([], False),
])
def test_a_pointer_to_a_sub_section_is_told_by_the_claim_that_quotes_it(others, told):
    assert t1.qualifier_disclosed([SHARE], [WIDOW], others) is told


def test_a_pointer_to_another_section_is_never_told_by_a_neighbour():
    q = "The tenant shall, subject to section 10, be entitled to notice"
    assert t1.dropped_qualifier("The tenant is entitled to notice", [q])
    assert not t1.qualifier_disclosed([q], [q + "."], [("x", [q])])
