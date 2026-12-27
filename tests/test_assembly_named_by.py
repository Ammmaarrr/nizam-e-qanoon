"""D-423: assembly adds a provision of the same law that names a governing unit, when it speaks to the question
(s.19 of the Sind Rented Premises Ordinance names s.14 and says the Controller issues notice: a question about notice).
The question's own content words decide; its frame and the drafting words every provision uses never do."""
from __future__ import annotations

from nizam.retrieval import assembly as A


def test_the_question_frame_and_drafting_words_are_not_content():
    t = A.question_terms("Can my landlord in Karachi evict me without notice?")
    assert {"landl", "evict", "notic"} <= t
    assert not t & {"can", "witho", "the", "shall", "secti"}


def test_a_provision_speaks_to_a_question_by_a_shared_stem():
    asked = A.question_terms("Can my landlord evict me without notice?")
    s19 = ("Where an application other than the application under section 14 is made to the Controller, he shall "
           "issue notice to the tenant to show cause within fifteen days")
    repairs = "The Controller may, by order in writing, direct that repairs be carried out to the premises."
    assert "notic" in A._stems(s19) & asked
    assert not A._stems(repairs) & asked              # names the unit, says nothing the question asks: not added


def test_named_by_is_one_per_unit_by_default():
    assert A.NAMED_BY_PER_UNIT == 1 and A.NAMED_BY_READ >= A.NAMED_BY_PER_UNIT
