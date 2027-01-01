"""D-434: a recording is kept when it said its line, however the recogniser spelt it, and never when it said another thing."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "voices"))
from heard import changed, numbers, said  # noqa: E402

CALL = {"text": "My Lord, prosecution apna pehla gawah bulati hai. Sana Tariq, PW-1.", "say": "", "read": "माइ लॉर्ड, प्रॉसिक्यूशन अपना पहला गवाह बुलाती है. सना तारिक़, पी डब्ल्यू-एक."}
OATH = {"text": "Aap halaf par nahi hain.", "say": "", "read": "आप हलफ़ पर नहीं हैं."}


def test_one_line_written_in_several_right_ways():
    assert said(CALL, "माई लॉर्ड, प्रॉसिक्यूशन अपना पहला गवाह बुलाती है. सना तारिक, PW1")
    assert said({"text": "Objection, my Lord! Counsel gawah ko lead kar rahe hain.", "say": "", "read": "ऑब्जेक्शन, माइ लॉर्ड! काउंसल गवाह को लीड कर रहे हैं."},
                "Objection! My Lord! Council गवा को लीड कर रहे हैं.")


def test_another_thing_said_is_refused():
    assert not said(CALL, "माई लॉर्ड, प्रॉसिक्यूशन अपना पहला गवाह बुलाती है. सना तारिक, PW2")
    assert not said(CALL, "माई लॉर्ड, अपना पहला गवाह बुलाती है. सना तारिक, PW1")   # a word lost
    assert said(OATH, "आप हलफ पर नहीं हैं।") and not said(OATH, "आप हलफ पर हैं।")
    assert changed({"text": "You did not see his face.", "say": "You did not see his face."}, "You did see his face.")


def test_numbers_are_read_however_they_are_written():
    for written in ("section two sixty-five H", "Section 265H", "सेक्शन टू सिक्स्टी-फ़ाइव एच"):
        assert numbers(written)[0] == "265"
    assert numbers("eight thirty-nine")[0] == numbers("8.39")[0] == "839"
    assert numbers("nine hundred thousand rupees")[0] == numbers("900,000 rupees")[0]
    assert numbers("चौदह जनवरी दो हज़ार छब्बीस")[0] == numbers("14 जनवरी 2026")[0] == "142026"
    assert numbers("three-oh-two")[0] == numbers("तीन सौ दो")[0] == "302"
    assert numbers("रद्द-ओ-बदल")[0] == ""


def test_a_wrong_number_is_caught_though_the_caption_spells_it():
    left = {"text": "aath baj kar untalees minute par", "say": "", "read": "आठ बज कर उनतालीस मिनट पर"}
    assert not changed(left, "8 बज कर 39 मिनट पर") and changed(left, "8 बज कर 49 मिनट पर")


def test_a_ruling_that_lost_its_first_word_is_refused():
    ruling = {"text": "Overruled. Iska taalluq identification se hai. Gawah jawab dein.", "say": "", "read": "ओवरूल्ड. इसका ताल्लुक़ आइडेंटिफ़िकेशन से है. गवाह जवाब दें."}
    assert said(ruling, "ओवररूल्ड, इसका तालुक identification से है, गवाह जवाब दें")
    assert not said(ruling, "इसका तालुक identification से है गवाह जवाब दे")
