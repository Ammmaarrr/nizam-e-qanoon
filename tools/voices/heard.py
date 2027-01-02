"""Whether a recording said its line, judged by the sounds of what a recogniser wrote (D-434).

The render's own check compares letters, and a recogniser may write one spoken line in several right ways: "ऑब्जेक्शन" or
"Objection", "पी डब्ल्यू-एक" or "PW1", "गवाह" or "गवा". Here both sides become their consonants, letters of an abbreviation become
their names, and vowels, which the scripts disagree about most, are set aside. A word lost or added still shows, as a run of
consonants with nothing opposite it, and so does a "not" too many or too few, or a number that is not the line's own.
"""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

_DEVA = dict(zip("कखगघचछजझटठतथडढदधनणपफबभमरलवशषसङञंँ", "kkggccjjttttddddnnppbbmrlvsssnnnn"))
_LATIN = (("tion", "sn"), ("sion", "sn"), ("tch", "c"), ("dge", "j"), ("cc", "k"), ("sh", "s"), ("ch", "c"), ("ph", "p"), ("gh", "g"), ("kh", "k"), ("th", "t"), ("ck", "k"), ("wr", "r"), ("kn", "n"), ("qu", "kv"))
_LETTER = {"P": "p", "W": "dbl", "C": "s", "R": "r", "F": "p", "V": "v", "T": "t", "D": "d", "B": "b", "S": "s", "M": "m", "N": "n", "L": "l", "K": "k", "G": "j", "J": "j", "Q": "k", "X": "ks", "Z": "jd"}
LOST = 3   # consonants in a row with nothing opposite them: a word
_NOT = re.compile(r"(?<![\u0900-\u097F])(?:नहीं|नही|नहि|नॉट|मत|बग़ैर|बगैर|बगएर|बिना)(?![\u0900-\u0963\u0966-\u097F])|\b(?:not|never|nor|nahi|nahin|mat)\b|n['’]t\b", re.I)


def sounds(text: str) -> str:
    found = []
    for word in re.findall(r"[\u0900-\u097F]+|[A-Za-z']+", unicodedata.normalize("NFD", text).replace("ड\u093c", "र").replace("ढ\u093c", "र")):
        if word[0] > "\u08ff":
            found.append("".join(_DEVA.get(letter, "") for letter in word))
        elif word.isupper() and len(word) <= 4 and word != "I":
            found.append("".join(_LETTER.get(letter, "") for letter in word))
        else:
            word = word.lower().replace("'", "")
            for pair, sound in _LATIN:
                word = word.replace(pair, sound)
            word = re.sub(r"g(?=[eiy])", "j", re.sub(r"c(?=[eiy])", "s", word))
            found.append(word.translate(str.maketrans({"c": "k", "q": "k", "w": "v", "z": "j", "f": "p", "x": "ks", **{letter: None for letter in "aeiouyh"}})) if "ch" not in word else word)
    return re.sub(r"(.)\1+", r"\1", "".join(found))


_HINDI = """शून्य एक दो तीन चार पांच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस
छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चवालीस
पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ तिरसठ चौंसठ
पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी अस्सी इक्यासी बयासी तिरासी
चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे""".split()
_ENGLISH = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_BORROWED = "ज़ीरो वन टू थ्री फ़ोर फ़ाइव सिक्स सेवन एट नाइन टेन इलेवन ट्वेल्व थर्टीन फ़ोर्टीन फ़िफ़्टीन सिक्सटीन सेवंटीन एटीन नाइंटीन".split()
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "ट्वेंटी": 20, "थर्टी": 30,
         "फ़ॉर्टी": 40, "फ़ोर्टी": 40, "फ़िफ़्टी": 50, "सिक्सटी": 60, "सिक्स्टी": 60, "सेवंटी": 70, "एटी": 80, "नाइंटी": 90}
_SCALES = {"hundred": 100, "thousand": 1000, "lakh": 100000, "हंड्रेड": 100, "थाउज़ेंड": 1000, "सौ": 100, "हज़ार": 1000, "लाख": 100000}
_OTHER = {"oh": 0, "ओ": 0, "आट": 8, "ग्यारा": 11, "बारा": 12, "पैंतिस": 35, "छे": 6, "tenth": 10, "fourteenth": 14, "fifteenth": 15, "twentieth": 20, "छः": 6, "पन्द्रह": 15, "अट्ठारह": 18, "फ़ॉर": 4}


def _plain(word: str) -> str:
    """The word without the dots and nasals that writers of the script differ about."""
    return re.sub("[\u093c\u0901\u0902]", "", unicodedata.normalize("NFD", word.lower())).replace("\u0939\u094d\u0930", "\u0939\u0930")


_VALUES = {_plain(word): value for words in (_HINDI, _ENGLISH, _BORROWED) for value, word in enumerate(words)} | {_plain(word): value for word, value in (_TENS | _OTHER).items()}
_SCALE = {_plain(word): value for word, value in _SCALES.items()}
_WORD = re.compile(r"\d[\d,.:]*|[\u0900-\u0963]+|[A-Za-z']+")


def numbers(text: str) -> tuple[str, str]:
    """(every number said, as figures one after another; the text without them). "Two sixty-five", "265" and "टू सिक्स्टी-फ़ाइव" are
    all "265", so a wrong number shows whichever way either side is written."""
    figures: list[str] = []
    rest: list[str] = []
    whole, part, open_, tens = 0, 0, False, False   # the thousands, what is below them, whether a number is being read, whether it ended in tens

    def close() -> None:
        nonlocal whole, part, open_, tens
        if open_:
            figures.append(str(whole + part))
        whole, part, open_, tens = 0, 0, False, False

    for match in _WORD.finditer(re.sub(r"\b([PD]W)[ -]?A\b", r"\1 1", text)):   # "PW-ek", heard as a letter
        word = _plain(match.group())
        if word[0].isdigit():
            close()
            figures.append(re.sub(r"\D", "", word))
        elif word in _SCALE:
            size = _SCALE[word]
            if size == 100:
                part = (part or 1) * 100
            else:
                whole, part = whole + (part or 1) * size, 0
            open_, tens = True, False
        elif word in _VALUES and (open_ or word not in ("oh", "ओ")):   # "three-oh-two", but "रद्द-ओ-बदल" holds no nought
            value = _VALUES[word]
            if open_ and not (tens and 0 < value < 10 or value and part % 100 == 0 and (part or whole)):
                close()
            part, open_, tens = part + value, True, 20 <= value and value % 10 == 0 and word[0] < "\u0900" or word in _BORROWED_TENS
        elif not (word == "and" and open_ and part % 100 == 0 and part):
            close()
            rest.append(match.group())
    close()
    return "".join(figures), " ".join(rest)


_BORROWED_TENS = {_plain(word) for word in _TENS}


def changed(line: dict, heard: str) -> bool:
    """Whether what was heard says something else, however close its sounds: a "not" lost or added, or another number."""
    spoken = line.get("read") or line["say"]
    if numbers(spoken)[0] != numbers(heard)[0]:
        printed = "".join(re.findall(r"\d", line["text"]))   # a recogniser may write "two" as "to"; the caption's own figures then settle it
        written = re.findall(r"\d+", heard)
        if not printed or not written or any(run not in printed for run in written):
            return True
    return len(_NOT.findall(spoken)) != len(_NOT.findall(heard))


def said(line: dict, heard: str) -> bool:
    if changed(line, heard):
        return False
    want, got = sounds(numbers(line.get("read") or line["say"])[1]), sounds(numbers(heard)[1])
    match = SequenceMatcher(None, want, got, autojunk=False)
    if any(max(b - a, d - c) - min(b - a, d - c) >= LOST for tag, a, b, c, d in match.get_opcodes() if tag != "equal"):
        return False
    return match.ratio() >= (.75 if len(want) < 12 else .82)
