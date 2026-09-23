"""Translate a video's English transcript segments into Urdu with NLLB-200,
the same model already designated for Urdu<->English in ml/CLAUDE.md.

Design choices made specifically to avoid changing meaning:

  1. Runs at the individual transcript-SEGMENT level (before merging into
     turns), never on a big merged multi-language blob -- NLLB expects one
     source language per call, and translating a whole paragraph that
     switches languages mid-sentence is exactly how meaning gets silently
     mangled.
  2. Only segments tagged "en" (or the "hi" Urdu/Hindi-confusion artifact,
     treated as Urdu-equivalent) get machine-translated. Segments already
     tagged "ur" are left as-is -- no double translation.
  3. Segments tagged "ar" (the Quran recitation) are deliberately NOT
     machine-translated. A generic NLLB pass over scripture is not an
     authoritative rendering, and getting a sacred text's meaning subtly
     wrong is a much worse failure than leaving it in Arabic with a note.
  4. Segments containing a legal citation (PLD .../ Const.P. .../ Article ...)
     are NOT machine-translated at all. An earlier version tried protecting
     citations with placeholder tokens and restoring them after translation,
     but NLLB's tokenizer sometimes mangles the placeholder's underscores
     enough that the exact-string restore fails -- verified: one citation
     came back as a raw leaked "_CITATION_0__" token instead of "Article 63A"
     in real output. A visibly wrong placeholder is at least obvious; a
     silently wrong citation would not be. Given citations are exactly the
     highest-stakes content for "don't change the facts," these segments are
     skipped and flagged for manual translation instead.
  5. Two independent checks run BEFORE trusting a segment's audio-based "en"
     tag, because that tag alone was shown (on the sample clip) to mislabel
     content twice: an "en"-tagged segment can still contain embedded Urdu
     words the audio-language-detector missed, and transliterated Arabic
     ("Jannah tu'ad min tajri...") can pass as English by script alone.
       a. Script-purity: the decoded TEXT must be >=95% Latin-script
          characters. Any segment with a meaningful fraction of Arabic-script
          characters mixed in is mixed-language and is not translated.
       b. langdetect confirmation: an independent, text-based language
          detector (not the audio model) must also classify the text as
          English with reasonable confidence. Transliterated non-English
          text usually fails this even though it's all Latin letters.
     A segment that fails either check is left untranslated and marked
     "skipped" rather than translated on a guess -- a wrong translation is
     worse than no translation, since a wrong one looks authoritative.
  6. Output is bilingual (original text kept alongside the Urdu) and carries
     a translation_status field per segment, specifically so the translation
     can be checked against the source rather than trusted blind -- this
     script does not claim its own output is correct.

Usage:
    python 07_translate_to_urdu.py <video_id>

Writes:
    transcripts/<video_id>_bilingual.json  -- same segments, each with added
                                               "text_ur" and "translation_status" fields
"""
import json
import pathlib
import re
import sys

import ctranslate2
from langdetect import DetectorFactory, detect_langs
from langdetect.lang_detect_exception import LangDetectException
from transformers import AutoTokenizer

DetectorFactory.seed = 0  # deterministic langdetect output

HERE = pathlib.Path(__file__).parent
TRANSCRIPTS_DIR = HERE / "transcripts"

MODEL_NAME = "facebook/nllb-200-distilled-600M"
# int8-quantized ctranslate2 conversion of the same model (built via a one-off
# `python -m ctranslate2.converters.transformers` command, see the error message
# below for the exact invocation) -- same engine and technique already used for
# Whisper via faster-whisper, ~4x smaller and much faster on CPU than the plain
# transformers/PyTorch path.
CT2_MODEL_DIR = HERE / "models" / "nllb-200-distilled-600M-ct2"
LOCAL_MODEL_DIR = HERE / "models" / "nllb-200-distilled-600M"
SRC_LANG = "eng_Latn"
TGT_LANG = "urd_Arab"

MIN_LATIN_FRACTION = 0.95
MIN_LANGDETECT_ENGLISH_PROB = 0.80
MIN_WORDS_FOR_LANGDETECT = 6  # langdetect is unreliable below this -- verified: it called
                              # "And independent judiciary is vital." Dutch at 100% confidence,
                              # and "challenges." German at 100%. Short text doesn't carry
                              # enough signal for statistical language ID, in any tool.
ARABIC_SCRIPT_PATTERN = re.compile(r"[؀-ۿݐ-ݿ]")
LATIN_LETTER_PATTERN = re.compile(r"[A-Za-z]")
ANY_LETTER_PATTERN = re.compile(r"[^\W\d_]", re.UNICODE)


def is_confidently_english(text: str) -> tuple[bool, str]:
    """Returns (ok, reason). Script-purity always applies; langdetect only
    gets a vote on long-enough text, since it is unreliable on short
    fragments and short transcript segments are the norm here."""
    letters = ANY_LETTER_PATTERN.findall(text)
    if not letters:
        return False, "no alphabetic content"

    latin = LATIN_LETTER_PATTERN.findall(text)
    arabic_script = ARABIC_SCRIPT_PATTERN.findall(text)
    latin_fraction = len(latin) / len(letters)
    if arabic_script and latin_fraction < MIN_LATIN_FRACTION:
        return False, f"mixed script ({len(arabic_script)} Arabic-script chars amid Latin text)"

    if len(text.split()) < MIN_WORDS_FOR_LANGDETECT:
        return True, "confirmed English (short segment, script-purity only)"

    try:
        candidates = detect_langs(text)
    except LangDetectException:
        return False, "langdetect could not classify (too short/ambiguous)"
    top = candidates[0]
    if top.lang != "en" or top.prob < MIN_LANGDETECT_ENGLISH_PROB:
        return False, f"langdetect uncertain (top guess: {top.lang} @ {top.prob:.2f})"

    return True, "confirmed English"

CITATION_PATTERN = re.compile(
    r"(PLD\s+\d{4}\s+\w+\s+\d+"          # PLD 1991 Quetta 7
    r"|Const\.?P\.?\s*\d+/\d+"            # Const.P.76/2018
    r"|Article\s+\d+[A-Za-z]?"            # Article 175A
    r"|Reference\s+No\.?\s*\d+/\d+)",     # Reference No. 1/2011
    re.IGNORECASE,
)

QURANIC_NOTE = "[Quranic Arabic recitation -- not machine-translated; consult an authoritative Urdu translation of the Quran, not this pipeline]"


def translate_one(translator: ctranslate2.Translator, tokenizer, text: str) -> str:
    source_tokens = tokenizer.convert_ids_to_tokens(tokenizer.encode(text))
    result = translator.translate_batch([source_tokens], target_prefix=[[TGT_LANG]])
    target_tokens = result[0].hypotheses[0][1:]  # drop the target-language prefix token
    target_ids = tokenizer.convert_tokens_to_ids(target_tokens)
    return tokenizer.decode(target_ids, skip_special_tokens=True)


def translate_all(video_id: str) -> None:
    transcript = json.loads((TRANSCRIPTS_DIR / f"{video_id}.json").read_text(encoding="utf-8"))

    tokenizer_path = str(LOCAL_MODEL_DIR) if LOCAL_MODEL_DIR.exists() else MODEL_NAME
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_path, src_lang=SRC_LANG)

    if CT2_MODEL_DIR.exists():
        print(f"Loading quantized ctranslate2 model from {CT2_MODEL_DIR} ...")
        translator = ctranslate2.Translator(str(CT2_MODEL_DIR), device="cpu")
    else:
        raise SystemExit(
            f"{CT2_MODEL_DIR} not found. Convert it first:\n"
            f"  python -m ctranslate2.converters.transformers --model {LOCAL_MODEL_DIR} "
            f"--output_dir {CT2_MODEL_DIR} --quantization int8 "
            f"--copy_files tokenizer.json sentencepiece.bpe.model special_tokens_map.json tokenizer_config.json"
        )

    segments = transcript["segments"]
    counts = {"translated": 0, "skipped": 0, "quranic_excluded": 0, "already_urdu": 0}
    for index, segment in enumerate(segments):
        language = segment.get("language")
        text = segment["text"]

        if language == "ar":
            segment["text_ur"] = QURANIC_NOTE
            segment["translation_status"] = "quranic_excluded"
            counts["quranic_excluded"] += 1
        elif language in ("en", "hi"):
            if CITATION_PATTERN.search(text):
                segment["text_ur"] = text
                segment["translation_status"] = "skipped: contains legal citation, translate manually"
                counts["skipped"] += 1
                continue
            ok, reason = is_confidently_english(text)
            if not ok:
                segment["text_ur"] = text
                segment["translation_status"] = f"skipped: {reason}"
                counts["skipped"] += 1
                continue
            segment["text_ur"] = translate_one(translator, tokenizer, text)
            segment["translation_status"] = "translated"
            counts["translated"] += 1
        else:
            segment["text_ur"] = text  # already Urdu
            segment["translation_status"] = "already_urdu"
            counts["already_urdu"] += 1

        if (index + 1) % 50 == 0:
            print(f"  {index + 1}/{len(segments)} segments done")

    out_path = TRANSCRIPTS_DIR / f"{video_id}_bilingual.json"
    out_path.write_text(json.dumps(transcript, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {out_path}")
    print(f"Translated: {counts['translated']}, skipped as mixed/uncertain: {counts['skipped']}, "
          f"Quranic (excluded): {counts['quranic_excluded']}, already Urdu: {counts['already_urdu']}")


if __name__ == "__main__":
    translate_all(sys.argv[1] if len(sys.argv) > 1 else "bX1J4523-KI")
