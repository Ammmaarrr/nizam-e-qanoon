"""Who speaks in which voice: each courtroom part has its own voice, pace and pitch, offline.

English (D-415): Kokoro-82M (Apache-2.0), run by kokoro-onnx. Its two Hindi voices reading English (hm_omega,
hm_psi; hf_alpha, hf_beta) keep the South Asian English D-411 chose L2-ARCTIC for, and the storyteller is its deepest
voice read slowly. Measured on the case's own lines (tools/kaggle/tts_bench): naturalness (UTMOS) 4.38 to 4.51 against
3.35 for the Piper L2-ARCTIC voices it replaces, and Whisper mishears 4 to 7% of words against 16%.
Urdu (D-411): Piper's ur_PK-fasih (male) and ur_PK-aegis_female (MIT); the bench found no better offline Urdu voice.
No voice imitates a real person.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

L2ARCTIC = "en_US-l2arctic-medium"
KOKORO = "kokoro-v1.0"            # voice_models/kokoro-v1.0.onnx with voices-v1.0.bin (setup_local_voice.py)
URDU_MALE = "ur_PK-fasih-medium"
URDU_FEMALE = "ur_PK-aegis_female-medium"


@dataclass(frozen=True)
class Casting:
    model: str
    speaker: str | None = None      # Piper: a speaker in the model's speaker_id_map; Kokoro: the voice, or a blend "a:.5+b:.5"
    length_scale: float = 1.0       # above 1 is slower
    semitones: float = 0.0          # pitch offset, kept within about two semitones so the voice stays natural
    noise_scale: float = 0.6        # Piper's prosody variation
    noise_w: float = 0.7            # Piper's rhythm variation; higher reads less flat
    room: float = .12               # how much of the courtroom's echo is mixed in; 0 is a dry voice-over


# The bench speaks slowest; State counsel brisk; the witness a little hesitant. Kokoro's voices are used at their own
# pitch: a resampled shift dulls them, so only the accused (the second Hindi male voice, which State counsel also has)
# is set a semitone lower. The noise settings are Piper's and apply to the Urdu voices only.
CAST: dict[str, dict[str, Casting]] = {
    "judge_01": {"en": Casting(KOKORO, "hm_omega", 1.08), "ur": Casting(URDU_MALE, None, 1.1, -1.5, .55, .6)},
    "prosecutor_01": {"en": Casting(KOKORO, "hm_psi", .96), "ur": Casting(URDU_MALE, None, .95, 1.0, .65, .8)},
    "defence_01": {"en": Casting(KOKORO, "hf_alpha", 1.0), "ur": Casting(URDU_FEMALE, None, .98, 0.0, .65, .8)},
    "witness_01": {"en": Casting(KOKORO, "hf_beta", 1.06), "ur": Casting(URDU_FEMALE, None, 1.06, 1.0, .7, .85)},
    # D-429: Kokoro has only two Hindi male voices, and the bench and State counsel have them. Each further witness is a
    # blend of one of the two with another Kokoro voice, so he keeps the South Asian English and still sounds like himself.
    "witness_02": {"en": Casting(KOKORO, "hm_psi:.55+am_michael:.45", 1.04), "ur": Casting(URDU_MALE, None, 1.0, -.5, .7, .8)},
    "witness_03": {"en": Casting(KOKORO, "hm_omega:.5+bm_george:.5", 1.0), "ur": Casting(URDU_MALE, None, 1.02, .5, .55, .65)},
    "witness_04": {"en": Casting(KOKORO, "hm_omega:.55+am_onyx:.45", .96), "ur": Casting(URDU_MALE, None, .93, -2.0, .6, .7)},
    "witness_05": {"en": Casting(KOKORO, "hm_psi:.5+am_eric:.5", 1.0), "ur": Casting(URDU_MALE, None, .98, 1.5, .7, .8)},
    # D-412/D-415: the storyteller who sets out the case before the court sits: Kokoro's deep am_fenrir read slowly (the
    # bench's best, 4.51), dry (no room: a voice-over, not a voice in the courtroom); and the naib court who calls the
    # court to order, quick and carried by the hall.
    "narrator_01": {"en": Casting(KOKORO, "am_fenrir", 1.14, 0.0, room=0.0), "ur": Casting(URDU_MALE, None, 1.15, -2.5, .5, .6, 0.0)},
    "clerk_01": {"en": Casting(KOKORO, "am_puck", .94, room=.2), "ur": Casting(URDU_MALE, None, .92, 2.0, .65, .8, .2)},
    # D-414: the accused answers the Court from the dock under CrPC s.342: quiet, a little slow, lower than State counsel.
    "accused_01": {"en": Casting(KOKORO, "hm_psi", 1.06, -1.0), "ur": Casting(URDU_MALE, None, 1.05, -1.0, .6, .75)},
}
DEFAULT_CAST = {"en": Casting(KOKORO, "hm_omega", 1.0), "ur": Casting(URDU_MALE)}

# How the English voices say Pakistani words they would otherwise blur (D-412), found by listening: each respelling is
# the one Whisper heard back as the word itself (unity/Tools/nq_listen.py). Applied to speech only, never to text shown.
SAY_AS = {
    r"\bBilal\b": "Bee-lahl",
    r"\bqatl-[ie]-amd\b": "kutl e umd",
}


_ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def _two(number: int) -> str:
    return _ONES[number] if number < 20 else _TENS[number // 10] + ("" if number % 10 == 0 else "-" + _ONES[number % 10])


def _section_number(match: re.Match) -> str:
    """A three-figure section or Article as counsel say it (D-415): 302 "three-oh-two", 265-D "two sixty-five D",
    100 "one hundred"; shorter numbers are left to the voice."""
    digits, suffix = match.group(1), match.group(2) or ""
    if len(digits) != 3:
        return match.group(0)
    head, rest = _ONES[int(digits[0])], int(digits[1:])
    said = f"{head} hundred" if rest == 0 else f"{head}-oh-{_ONES[rest]}" if rest < 10 else f"{head} {_two(rest)}"
    return said + (" " + suffix.lstrip("-") if suffix else "")


def _year(match: re.Match) -> str:
    """A year of the last millennium as a court reads it (D-415): 1898 "eighteen ninety-eight", 1900 "nineteen hundred",
    1905 "nineteen oh-five"; the voice alone says "one thousand eight hundred ninety-eight"."""
    century, rest = int(match.group(2)[:2]), int(match.group(2)[2:])
    said = f"{_two(century)} hundred" if rest == 0 else f"{_two(century)} oh-{_ONES[rest]}" if rest < 10 else f"{_two(century)} {_two(rest)}"
    return match.group(1) + said


# "s.342", "ss. 265-D", "Art. 133", "Arts. 133 to 138" before a number: the word, then the number as counsel say it
_SECTION_WORD = [(re.compile(r"\bss\.\s*(?=\d)"), "sections "), (re.compile(r"\bs\.\s*(?=\d)"), "section "),
                 (re.compile(r"\bArts\.\s*(?=\d)"), "Articles "), (re.compile(r"\bArt\.\s*(?=\d)"), "Article ")]
_SECTION_RUN = re.compile(r"\b(?:sections?|Articles?)\s+\d{1,3}(?:-?[A-Z]{1,2}\b)?(?:(?:\s*,\s*|\s+(?:to|and|or)\s+)\d{1,3}(?:-?[A-Z]{1,2}\b)?)*", re.I)
_NUMBER = re.compile(r"(?<![\d.])(\d{1,3})(-?[A-Z]{1,2}\b)?(?![\d.])")
_YEAR = re.compile(r"((?:,\s*|\b(?:in|of|since|until|before|after|year|Act|Ordinance|Order|Code)\s+))(1[1-9]\d\d)\b(?![\d.]\d)")


# D-434: what else a Pakistani court says otherwise than it is printed. A reported case is read out in full ("P L D twenty
# twenty-one Supreme Court six hundred"), "v." is "versus", and money is counted in lakh and crore.
_REPORTED = re.compile(r"\b(PLD|PLJ|KLR|NLR) (\d{4}) (SC|Supreme Court|FSC|Lahore|Karachi|Peshawar|Quetta|Islamabad|Lah|Kar|Pesh)\.? (\d{1,4})\b")
_SERIES = re.compile(r"\b(\d{4}) (SCMR|PCrLJ|P Cr\.? ?L ?J|YLR|MLD|CLC|PLC|SCP|PTD) (\d{1,4})\b")
_COURTS = {"SC": "Supreme Court", "FSC": "Federal Shariat Court", "Lah": "Lahore", "Kar": "Karachi", "Pesh": "Peshawar"}
_MONEY = re.compile(r"\b(?:Rs\.?|PKR)\s*(\d{1,3}(?:,\d{2,3})+|\d+)(?!\d)")
_CLAUSE_OF = re.compile(r"(\b(?:section|Article)\s+\d{1,3}(?:-?[A-Z]{1,2})?)\((\d{1,2}|[a-z])\)(?:\(([a-z]|[ivx]+)\))?", re.I)
_PLAIN = [(re.compile(r"\bMst\.\s"), "Musammat "), (re.compile(r"(?<=\s)v\.\s(?=[A-Z])"), "versus "), (re.compile(r"\b([PDC])W-(\d{1,2})\b"), lambda m: f"{m[1]} W {_two(int(m[2])) if int(m[2]) else m[2]}")]


def _full_year(number: int) -> str:
    century, rest = divmod(number, 100)
    if century == 20:
        return "two thousand" + (f" {_two(rest)}" if rest else "") if rest < 10 else f"twenty {_two(rest)}"
    return f"{_two(century)} hundred" if rest == 0 else f"{_two(century)} oh-{_ONES[rest]}" if rest < 10 else f"{_two(century)} {_two(rest)}"


def _page(number: int) -> str:
    if number < 100:
        return _two(number)
    if number < 1000:
        head, rest = divmod(number, 100)
        return f"{_ONES[head]} hundred" if rest == 0 else f"{_ONES[head]}-oh-{_ONES[rest]}" if rest < 10 else f"{_ONES[head]} {_two(rest)}"
    return _full_year(number)


def _money(match: re.Match) -> str:
    """Rs. 500,000 as "five lakh rupees"; an amount that does not come to round words is left as printed."""
    number, words = int(match.group(1).replace(",", "")), []
    for size, name in ((10_000_000, "crore"), (100_000, "lakh"), (1_000, "thousand"), (100, "hundred")):
        count, number = divmod(number, size)
        if count >= 100:
            return match.group(0)
        if count:
            words.append(f"{_two(count)} {name}")
    if number:
        words.append(_two(number))
    return " ".join(words or ["no"]) + " rupees"


def speakable(text: str, respell: bool = True) -> str:
    """The line as it is said. `respell`: also write a few names as Kokoro needs them to be written (SAY_AS)."""
    if respell:
        for pattern, spoken in SAY_AS.items():
            text = re.sub(pattern, spoken, text, flags=re.I)
    spelled = lambda letters: " ".join(letters.replace(".", "").replace(" ", "").upper())
    text = _REPORTED.sub(lambda m: f"{spelled(m[1])} {_full_year(int(m[2]))}, {_COURTS.get(m[3], m[3])}, {_page(int(m[4]))}", text)
    text = _SERIES.sub(lambda m: f"{_full_year(int(m[1]))} {spelled(m[2])} {_page(int(m[3]))}", text)
    text = _MONEY.sub(_money, text)
    text = _CLAUSE_OF.sub(lambda m: m[1] + (f", sub-section {_two(int(m[2]))}" if m[2].isdigit() else f" {m[2]}") + (f", clause {m[3]}" if m[3] else ""), text)
    for pattern, plain in _PLAIN:
        text = pattern.sub(plain, text)
    if not respell:   # a citation in brackets is read out in its place, between commas
        text = re.sub(r"\s*\(([^()]{12,})\)(?=([.,;:]?))", lambda m: f", {m[1]}" + ("" if m[2] else ","), text)
    for pattern, word in _SECTION_WORD:
        text = pattern.sub(word, text)
    text = _SECTION_RUN.sub(lambda run: _NUMBER.sub(_section_number, run.group(0)), text)
    return _YEAR.sub(_year, text)


_ARABIC_SCRIPT = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")


def is_urdu(text: str, language: str = "") -> bool:
    """Urdu by the request's language, or by the text itself: most of its letters in Arabic script."""
    if language.strip().lower().startswith("ur"):
        return True
    letters = sum(character.isalpha() for character in text)
    return letters > 0 and len(_ARABIC_SCRIPT.findall(text)) >= .5 * letters


def casting_for(character_id: str, urdu: bool) -> Casting:
    return CAST.get(character_id, DEFAULT_CAST)["ur" if urdu else "en"]


def blend(speaker: str) -> list[tuple[str, float]]:
    """The Kokoro voices a casting names, each with its share: "a" is one voice, "a:.6+b:.4" two mixed (D-429)."""
    parts = [part.partition(":") for part in speaker.split("+")]
    return [(name, float(share or 1)) for name, _, share in parts]


def shift_pitch(samples: np.ndarray, semitones: float) -> np.ndarray:
    """Raises or lowers pitch by resampling. The caller synthesises at length_scale * ratio so that, once
    resampled, the line keeps the pace the casting asked for."""
    if abs(semitones) < 1e-3 or samples.size < 2:
        return samples
    ratio = 2.0 ** (semitones / 12.0)
    positions = np.arange(0, samples.size - 1, ratio)
    return np.interp(positions, np.arange(samples.size), samples.astype(np.float64)).astype(np.float32)


def room_impulse(sample_rate: int, seconds: float = .32, seed: int = 7) -> np.ndarray:
    """A small panelled room: a fixed, decaying burst of reflections (the same every time)."""
    length = max(1, int(sample_rate * seconds))
    rng = np.random.default_rng(seed)
    decay = np.exp(-np.linspace(0.0, 7.0, length))
    impulse = rng.standard_normal(length) * decay
    impulse[: int(sample_rate * .012)] = 0.0          # the first reflection arrives after ~12 ms
    return (impulse / np.sqrt(np.sum(impulse ** 2))).astype(np.float32)


def add_room(samples: np.ndarray, sample_rate: int, wet: float = .12) -> np.ndarray:
    """Mixes a little of the room into the dry voice, then restores the dry line's peak level (no clipping).
    The tail is kept so no word is cut short."""
    if samples.size == 0 or wet <= 0:
        return samples
    dry = samples.astype(np.float32)
    impulse = room_impulse(sample_rate)
    size = dry.size + impulse.size - 1
    fft = 1 << (size - 1).bit_length()
    reverb = np.fft.irfft(np.fft.rfft(dry, fft) * np.fft.rfft(impulse, fft), fft)[:size].astype(np.float32)
    mixed = np.concatenate([dry, np.zeros(impulse.size - 1, np.float32)]) * (1.0 - wet) + reverb * wet
    peak, target = float(np.max(np.abs(mixed))), float(np.max(np.abs(dry)))
    return mixed * (target / peak) if peak > 0 else mixed
