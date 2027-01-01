"""D-455: a section whose words for the reader's term stand past the reranker's cut is still judged on them. CrPC s.22-A(6),
the remedy when the police refuse an FIR, is the sixteenth line of a long section, and was ranked 33rd without it."""
from nizam.retrieval import aliases
from nizam.storage.unit_search import _holds


def test_a_lay_term_gives_its_statute_words_and_other_questions_give_none():
    late = aliases.lay_lines("The police are refusing to register my FIR about a theft")
    assert late and "registration" in late[0]
    assert aliases.lay_lines("What is the punishment for theft?") == []
    assert aliases.lay_lines("پولیس ایف آئی آر درج نہیں کر رہی") == []


def test_the_gloss_reads_as_before():
    assert aliases.lay_gloss("What is the punishment for bribery?") == ["gratification"]
    assert aliases.lay_gloss("minimum age of marriage for a child") == ["marriage"] or \
        "child" not in aliases.lay_gloss("minimum age of marriage for a child")


def test_which_line_holds_the_words():
    late = aliases.lay_lines("police refuse to register an FIR")
    assert _holds("(i) non-registration of a criminal case;", late)
    assert not _holds("(a) issue a certificate as to the identity of any person", late)


def test_the_reranker_reads_section_22a_sub_section_6():
    from nizam.storage import unit_search
    from nizam.storage.lexical import Filters
    from datetime import date
    with unit_search.session(Filters(as_of=date(2027, 1, 1))) as s:
        s.cur.execute("""select p.id::text, t.version_id::text from provision p join operative_provision t on t.provision_id = p.id
                          where p.label = '22A' and p.heading ilike 'Powers of Justices%%' and p.kind = 'section' limit 1""")
        uid, vid = s.cur.fetchone()
        plain = s.unit_passages([(uid, vid)], max_chars=800)[uid]
        shown: dict = {}
        late = s.unit_passages([(uid, vid)], max_chars=800, late=aliases.lay_lines("police refuse to register an FIR"),
                               shown=shown)[uid]
    # the soft hyphen stays as stored: the gate is calibrated on the text the reranker read (D-455)
    assert "registration of a criminal case" not in plain
    assert "registration of a criminal case" in late and "ex-officio Justice of the Peace" in late
    assert len(late) <= len(plain) + 10 and shown[uid] in late
