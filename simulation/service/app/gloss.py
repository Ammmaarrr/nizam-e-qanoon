"""What counsel said in Urdu or Roman Urdu, in the English words the record is written in (D-433).

The witness's account, the closing's points and the objections are matched on English words, so a question put in Urdu
found nothing. Two readings are used together. When the court's model is up it renders the question in English, checked as
every rendering is (bilingual.render_english). And always, at once and offline, a lexicon of courtroom words
(legal/urdu_lexicon.txt) gives the English words behind the Urdu ones. Neither is shown or kept as what counsel said: the
transcript holds counsel's own words. A reading only decides which facts a question is about; the facts are fixed.

Roman Urdu has no fixed spelling, so its words are folded to a rough sound ("chehra", "chehrah", "chehrey" are one), and
Urdu endings of gender and number are dropped.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

LEXICON = Path(__file__).resolve().parents[2] / "legal" / "urdu_lexicon.txt"
_LETTERS = str.maketrans({"ي": "ی", "ى": "ی", "ئ": "ی", "ك": "ک", "ة": "ہ", "ه": "ہ", "ۂ": "ہ", "ۃ": "ہ", "أ": "ا", "إ": "ا", "آ": "ا", "ؤ": "و", "ۓ": "ے"})
_URDU = re.compile(r"[\u0600-\u06FF]")
# Words English does not have, which mark a Latin-script line as Urdu. "main", "to", "is", "us" and "the" are left out: English uses them.
_MARKERS = {"aap", "ap", "apka", "apki", "apko", "kya", "kia", "kyun", "kyon", "kiyun", "nahi", "nahin", "nahe", "hai", "hain", "hy", "hein", "tha", "thi", "thay", "thein",
            "ne", "ko", "ka", "ki", "ke", "se", "mein", "mai", "par", "aur", "ya", "yeh", "ye", "woh", "wo", "ussay", "uss", "unka", "unki", "uska", "uski", "iska", "iski",
            "kis", "kab", "kahan", "kaun", "kon", "kitne", "kitni", "kitna", "jab", "tab", "phir", "lekin", "magar", "sirf", "bhi", "hi", "koi", "kuch", "kisi", "raha", "rahi",
            "rahe", "gaya", "gayi", "gaye", "kiya", "kiye", "karte", "karti", "karta", "hua", "hui", "huay", "diya", "dia", "janab", "jnab", "sahib", "wala", "wale", "wali", "bataya",
            "dekha", "dekhi", "suna", "bataen", "bataye", "bolein", "hoon", "hun", "tak", "liye", "liya", "agar", "kyunke", "kyunkay", "mujhe", "hum", "humne", "unhon", "unhone"}


def language_of(text: str) -> str:
    """'ur' when most letters are Urdu script, 'roman' for Urdu in Latin letters, otherwise 'en'."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return "en"
    if sum(bool(_URDU.match(c)) for c in letters) * 2 > len(letters):
        return "ur"
    words = re.findall(r"[a-z]+", text.casefold())
    hits = [w for w in words if w in _MARKERS]
    # two different marker words, and enough of them, so an English line quoting one Urdu word stays English
    return "roman" if len(set(hits)) >= 2 and len(hits) * 5 >= len(words) else "en"


def _exact(word: str) -> str:
    """The word as spelled, one form for each letter."""
    if not _URDU.match(word):
        return re.sub(r"[^a-z0-9]", "", word.casefold())
    return "".join(c for c in unicodedata.normalize("NFKC", word) if not unicodedata.combining(c) and c not in "\u200c\u200d\u0640").translate(_LETTERS)


@lru_cache(maxsize=8192)
def _urdu_key(word: str) -> str:
    word = _exact(word)
    while True:
        short = re.sub(r"(?:وں|یں|یوں|یاں|[ایےہو]|ں)$", "", word)
        if short == word or len(short) < 2 or (len(short) < 3 and len(word) <= 3):
            return word
        word = short


@lru_cache(maxsize=8192)
def _roman_key(word: str) -> str:
    word = re.sub(r"[^a-z]", "", word.casefold())
    for a, b in (("ph", "f"), ("ck", "k"), ("q", "k"), ("w", "v"), ("x", "ks"), ("ee", "i"), ("oo", "u"), ("ou", "u"), ("au", "o"), ("ai", "e"), ("ay", "e"), ("ei", "e"), ("ey", "e"),
                 ("ie", "i"), ("iy", "i"), ("y", "i")):
        word = word.replace(a, b)
    word = re.sub(r"(.)\1+", r"\1", word)
    word = re.sub(r"(?<=[aeiou])h(?=[^aeiou]|$)", "", word)   # shehr, sher; gawah, gawa
    short = re.sub(r"(?:[aeiou]n?|on)$", "", word)
    word = short if len(short) >= 3 else word
    return word[:1] + re.sub(r"[aeiou]", "", word[1:]) if len(word) >= 5 else word


_WORD = re.compile(r"[\u0600-\u06FF\u200c]+|[A-Za-z']+|\d+")


def _keys(text: str) -> list[tuple[str, str, str]]:
    """(the word, its spelling, its sound or stem) for each word of a line."""
    found = _WORD.findall(unicodedata.normalize("NFC", text).replace("۔", " ").replace("؟", " ").replace("،", " "))
    return [(w, _exact(w), _urdu_key(w) if _URDU.match(w) else w if w.isdigit() else _roman_key(w)) for w in found]


@lru_cache(maxsize=1)
def _lexicon() -> tuple[dict[tuple[str, ...], str], dict[tuple[str, ...], str]]:
    """The words by their spelling, and by their stem: a word spelled as the lexicon spells it is that word, so "bata"
    (told) is never read as "batti" (light), which folds to the same stem."""
    spelled: dict[tuple[str, ...], str] = {}
    stems: dict[tuple[str, ...], str] = {}
    for line in LEXICON.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        english, urdu, roman = (part.strip() for part in line.split("|"))
        for form in [*urdu.split(","), *roman.split(",")]:
            words = _keys(form)
            for table, key in ((spelled, tuple(e for _w, e, _k in words)), (stems, tuple(k for _w, _e, k in words))):
                if key and english not in table.get(key, ""):
                    table[key] = f"{table[key]} {english}" if key in table else english
    return spelled, stems


_LONGEST = 5


def gloss(text: str) -> str:
    """The English words behind an Urdu or Roman Urdu line, in its order; '' for an English line. English words said inside
    it are kept. This is a list of words to match on, never a sentence to show."""
    if language_of(text) == "en":
        return ""
    (spelled, stems), words, out, i = _lexicon(), _keys(text), [], 0
    while i < len(words):
        for n in range(min(_LONGEST, len(words) - i), 0, -1):
            part = words[i:i + n]
            english = spelled.get(tuple(e for _w, e, _k in part))
            if english is None:
                english = stems.get(tuple(k for _w, _e, k in part))
            if english is not None:
                out += [english] if english != "-" else []
                i += n
                break
        else:
            word = words[i][0]
            if not _URDU.match(word) and word.casefold() not in _MARKERS:
                out.append(word)           # "CCTV", "FIR", a name, a number: already the record's word
            i += 1
    return " ".join(out)
