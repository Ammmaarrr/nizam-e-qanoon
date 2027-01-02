"""English as the subcontinent says it, for the live voice (D-434).

The live voice was trained on the region's languages. Given English spelled in Latin letters it answers in an accent of
nowhere near Lahore; given the same English spelled in Devanagari it reads it with the sounds of Hindi and Urdu, which is what
Pakistani English is: the tongue curled back for t and d, "th" said with the teeth, one sound for v and w, full vowels.
So each word's sounds (espeak's British English, the one taught here) are written in Devanagari, letter by letter, and the
model is asked to read that. Nothing here is shown to anyone: the screen keeps the English line.
"""
from __future__ import annotations

import re
import threading
from functools import lru_cache

CONSONANTS = {"tʃ": "च", "dʒ": "ज", "p": "प", "b": "ब", "t": "ट", "d": "ड", "k": "क", "ɡ": "ग", "f": "फ़", "v": "व", "θ": "थ", "ð": "द", "s": "स", "z": "ज़", "ʃ": "श",
              "ʒ": "ज़", "h": "ह", "m": "म", "n": "न", "ŋ": "ङ", "l": "ल", "ɹ": "र", "r": "र", "j": "य", "w": "व", "ɾ": "ट", "x": "ख़", "ɬ": "ल", "ʔ": ""}
# sound: (the sign after a consonant, the letter standing alone)
VOWELS = {"iː": ("ी", "ई"), "ɪ": ("ि", "इ"), "i": ("ी", "ई"), "ᵻ": ("ि", "इ"), "eɪ": ("े", "ए"), "ɛ": ("े", "ए"), "e": ("े", "ए"), "æ": ("ै", "ऐ"), "a": ("ै", "ऐ"), "aɪ": ("ाइ", "आइ"),
          "aʊ": ("ाउ", "आउ"), "ɑː": ("ा", "आ"), "ɑ": ("ा", "आ"), "ɒ": ("ॉ", "ऑ"), "ɔː": ("ॉ", "ऑ"), "ɔ": ("ॉ", "ऑ"), "ɔɪ": ("ॉइ", "ऑइ"), "əʊ": ("ो", "ओ"), "oʊ": ("ो", "ओ"),
          "ʊ": ("ु", "उ"), "uː": ("ू", "ऊ"), "u": ("ू", "ऊ"), "ʌ": ("", "अ"), "ə": ("", "अ"), "ɐ": ("", "अ"), "ɜː": ("र", "अर"), "ɚ": ("र", "अर"), "iə": ("िय", "इय"), "ɪə": ("ियर", "इयर"),
          "eə": ("ेयर", "एयर"), "ʊə": ("ुअर", "उअर"), "aɪə": ("ायर", "आयर"), "aʊə": ("ावर", "आवर"), "l̩": ("ल", "ल"), "n̩": ("न", "न")}
# Said in the r of the spelling: Pakistani English keeps it, where British English drops it ("court", "answer", "further").
KEPT_R = {"iə": "ियर", "ɔː": "ॉर", "ɑː": "ार", "ə": "र", "eə": "ेयर", "ɪə": "ियर", "ʊə": "ुअर", "ɜː": "र"}
WORDS = {"a": "अ", "an": "ऐन", "the": "द", "to": "टू", "of": "ऑफ़", "and": "ऐंड", "for": "फ़ॉर", "from": "फ़्रॉम", "i": "आई", "i'm": "आई एम", "was": "वॉज़", "were": "वर", "are": "आर", "is": "इज़", "my": "माइ",
         "lord": "लॉर्ड", "lordship": "लॉर्डशिप", "state": "स्टेट", "versus": "वर्सेस", "objection": "ऑब्जेक्शन", "court": "कोर्ट", "counsel": "काउंसल", "witness": "विटनेस", "your": "यौर", "or": "ऑर", "her": "हर",
         "ahmed": "अहमद", "khan": "ख़ान", "bilal": "बिलाल", "hussain": "हुसैन", "sana": "सना", "tariq": "तारिक़", "imran": "इमरान", "sadiq": "सादिक़", "lahore": "लाहौर", "punjab": "पंजाब", "pakistan": "पाकिस्तान",
         "raja": "राजा", "khurram": "ख़ुर्रम", "ali": "अली", "tayyaba": "तैयबा", "naveed": "नवीद", "asghar": "असग़र", "asia": "आसिया", "sadia": "सादिया", "kamran": "कामरान", "farhan": "फ़रहान", "siddiqui": "सिद्दीक़ी",
         "tahir": "ताहिर", "mehmood": "महमूद", "nadia": "नादिया", "rubina": "रुबीना", "ichhra": "इछरा", "chowkidar": "चौकीदार", "shalwar": "शलवार", "kameez": "क़मीज़", "qanoon": "क़ानून", "mrs": "मिसेज़",
         "crpc": "सी आर पी सी", "bibi": "बीबी", "minute": "मिनट", "minutes": "मिनट्स", "one": "वन", "supreme": "सुप्रीम", "balcony": "बालकनी", "statement": "स्टेटमेंट", "circumstance": "सर्कमस्टांस", "circumstances": "सर्कमस्टांसेज़", "supplementary": "सप्लीमेंट्री", "supplement": "सप्लीमेंट", "witnesses": "विटनेसेज़", "client": "क्लाइंट", "trial": "ट्रायल", "reliability": "रिलायबिलिटी", "police": "पुलिस", "hearsay": "हियरसे", "area": "एरिया", "wound": "वूंड", "wounds": "वूंड्स", "storeroom": "स्टोररूम",
         "forensic": "फ़ॉरेंसिक", "judgment": "जजमेंट", "report": "रिपोर्ट", "sources": "सोर्सेज़", "support": "सपोर्ट", "question": "क्वेश्चन", "questions": "क्वेश्चन्स", "start": "स्टार्ट", "second": "सेकंड", "mail": "मेल", "e-mail": "ई-मेल",
         "doctor": "डॉक्टर", "opinion": "ओपिनियन", "defence": "डिफ़ेंस", "unknown": "अननोन", "benefit": "बेनिफ़िट", "january": "जनवरी", "october": "अक्टूबर", "december": "दिसंबर", "laboratory": "लैबोरेटरी", "sir": "सर",
         "recovery": "रिकवरी", "relevant": "रेलेवेंट", "irrelevant": "इर्रेलेवेंट", "evidence": "एविडेंस", "identification": "आइडेंटिफ़िकेशन", "constable": "कॉन्स्टेबल", "constables": "कॉन्स्टेबल्स", "complainant": "कम्प्लेनेंट",
         "qanun": "क़ानून", "e": "ए", "shahadat": "शहादत", "qatl": "क़त्ल", "amd": "अम्द", "sahib": "साहिब", "sahiba": "साहिबा", "musammat": "मुसम्मात", "gulberg": "गुलबर्ग", "lakh": "लाख", "crore": "करोड़", "zameer": "ज़मीर"}
# Said with the long a of "father", as British-taught English has it; espeak gives them the short one.
_LONG_A = re.compile(r"^(?:past|last|ask|answer|fast|class|after|glass|pass|staff|path|bath|chance|can't|example|demand|command|branch|grant|advan|master|plaster|half|aunt)")
_SOUNDS = sorted([*VOWELS, *CONSONANTS], key=len, reverse=True)
_lock = threading.Lock()


@lru_cache(maxsize=1)
def _espeak():
    import espeakng_loader
    from phonemizer.backend import EspeakBackend
    from phonemizer.backend.espeak.wrapper import EspeakWrapper

    EspeakWrapper.set_library(espeakng_loader.get_library_path())
    if hasattr(EspeakWrapper, "set_data_path"):
        EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
    return EspeakBackend("en-gb", with_stress=False)


def _unsaid_r(english: str, sounds: list[str]) -> set[int]:
    """Which vowel sounds are followed by an r in the spelling that British English leaves unsaid ("court", "answers", "argue")."""
    letters = re.sub(r"(?<=[^aeiouy])e(?=s?$|d$)", "", english) if len(re.findall(r"[aeiouy]+", english)) > sum(s in VOWELS for s in sounds) else english
    groups = [bool(re.match(r"r(?![aeiouyr])|re?$|re?[sd]$", letters[found.end():])) for found in re.finditer(r"[aeiouy]+", letters)]
    vowels = [index for index, sound in enumerate(sounds) if sound in VOWELS]
    unsaid = [index for index in vowels if sounds[index] in KEPT_R and (index + 1 == len(sounds) or sounds[index + 1] != "ɹ")]
    if len(groups) == len(vowels):
        return {index for index, r in zip(vowels, groups) if r and index in unsaid}
    # the letters and the sounds do not pair off: an r is given to the long vowels, which hide one most often
    return set(sorted(unsaid, key=lambda index: sounds[index] in ("ə",))[: sum(groups)])


def spelled(sounds: str, english: str = "") -> str:
    """The sounds of one word in Devanagari; the English spelling tells where an r is to be kept."""
    parts, rest = [], re.sub(r"[ˈˌ‍\s]", "", sounds)
    while rest:
        sound = next((s for s in _SOUNDS if rest.startswith(s)), None)
        if sound is None:
            rest = rest[1:]
            continue
        parts.append(sound)
        rest = rest[len(sound):]
    kept = _unsaid_r(english, parts) if "r" in english else set()
    out, after_consonant = "", False
    for index, sound in enumerate(parts):
        if sound in VOWELS:
            sign, letter = VOWELS[sound]
            if index in kept:
                sign, letter = KEPT_R[sound], letter + ("" if letter.endswith("र") else "र")
            elif index == len(parts) - 1 and sound in ("ə", "ʌ", "ɐ"):
                sign = "ा"
            out += sign if after_consonant else letter
            after_consonant = index in kept   # the r is a consonant: what follows joins it
        else:
            letter = CONSONANTS[sound]
            if sound == "ŋ":   # before k or g it is a dot over the letter before; alone it carries its g, as it is said here
                out += "ं" + ("" if index + 1 < len(parts) and parts[index + 1] in ("k", "ɡ") else "ग")
                after_consonant = not out.endswith("ं")
                continue
            if after_consonant:
                out += "्"
            out += letter
            after_consonant = bool(letter) or after_consonant
    return out


@lru_cache(maxsize=8192)
def word(english: str) -> str:
    plain = english.lower().replace("’", "'")
    if plain in WORDS:
        return WORDS[plain]
    if plain.endswith("'s") and plain[:-2] in WORDS:
        owner = WORDS[plain[:-2]]   # by its last sound, not its last letter: "State's" ends in s, not z
        return owner + ("्स" if owner[-1] in "कखटठतथपफ" else "ज़")
    with _lock:
        sounds = _espeak().phonemize([plain], strip=True)[0]
    if _LONG_A.match(plain):
        sounds = re.sub(r"[aæ](?!ɪ|ʊ)", "ɑː", sounds, count=1)
    said = spelled(sounds, plain)
    if plain.endswith(("ment", "ments")):   # "-ment" is said with a full e here
        said = re.sub(r"मन्ट(?=(?:्स)?$)", "मेन्ट", said)
    return re.sub(r"न्(?=[टठडढसचज])", "ं", re.sub(r"म्(?=[पब])", "ं", said))   # as Hindi spells them, which is what the voices learnt


_LETTERS = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "ए बी सी डी ई एफ़ जी एच आई जे के एल एम एन ओ पी क्यू आर एस टी यू वी डब्ल्यू एक्स वाई ज़ेड".split()))


def in_devanagari(text: str) -> str:
    """An English line in Devanagari, its punctuation kept (that is where the voice breathes); any other script is left alone."""
    text = re.sub(r"\b((?:has|have|had|was|were|been|is|be|I've)(?: (?:not|never|already|just|all))?) read\b", r"\1 red", text)
    # letters said one by one: "FIR", "PPC", the D of "265-D", the W of "PW-1"
    text = re.sub(r"\b(?!I\b|A\s)[A-Z]{1,5}\b(?!['’])", lambda found: " ".join(_LETTERS[letter] for letter in found.group()) if len(found.group()) < 6 and found.group().lower() not in WORDS else found.group(), text)
    return re.sub(r"[A-Za-z]+(?:['’][A-Za-z]+)?", lambda found: word(found.group()), text)
